#!/usr/bin/env python3
"""Turn a Converge plan into dispositions, blockers, a PR handoff and a run receipt.

Pure functions over the plan. Nothing here reads GitHub or changes it.
"""

from __future__ import annotations

from datetime import UTC, datetime

from converge_action import BLOCKED_ACTIONS, HANDOFF, next_action
from ownership import CONTRACT_VERSION, apply_verification, finding_row, pipeline_paths

HANDOFF_SCHEMA = "l9.issue-remediation.pr-handoff/v1"
RECEIPT_SCHEMA = "l9.issue-remediation.run-receipt/v1"
BLOCKER_FIELDS = ("name", "owner", "unblock_action")
#: Every disposition a row can have, and why it holds the run; None when it is settled.
#: The run status is computed from this table alone (``run_status``).
STATES: dict[str, str | None] = {
    "FIXED": None,
    "FIX_PUBLISHED": None,
    "FIX_COMMITTED": None,
    "ALREADY_SATISFIED": None,
    "DUPLICATE": None,
    "SUPERSEDED": None,
    "DISPROVED": None,
    "LEFT_ALONE": None,
    "STANDING_TRACKER": None,
    "AWAITING_PUBLISHER_CLOSE": None,
    "HANDED_OFF": None,
    "BLOCKED": None,
    "UNVERIFIED": "unverified",
    "FIX_OWED": "fix_owed",
    "CLOSE_OWED": "close_owed",
    "HANDOFF_OWED": "handoff_not_accepted",
    "REOPENED": "reopened_after_merge",
    "TRACKER_UNREAD": "findings_unread",
    "BLOCKER_UNNAMED": "blocker_unnamed",
}
_CLOSED_AS = {
    "already-fixed": "ALREADY_SATISFIED",
    "duplicate": "DUPLICATE",
    "superseded": "SUPERSEDED",
    "not-reproducible": "DISPROVED",
    "does-not-exist": "DISPROVED",
}


def _verification(row: dict) -> dict:
    record = row.get("verification")
    return record if isinstance(record, dict) else {}


def finding_rows(tracker: dict, verification: dict, action_record) -> list[dict]:
    """Verify and route each counted finding of a tracker on its own."""
    rows = []
    for finding in tracker.get("candidate_findings") or []:
        row = finding_row(tracker, finding)
        apply_verification(row, verification.get(row["id"]))
        row["next_action"] = next_action(action_record(row))
        rows.append(row)
    return rows


def issue_reference(row: dict) -> str:
    """The line a pull request carries for this issue.

    A closing keyword would close a bot-managed issue at merge, before its publisher
    has seen the job pass, and a tracker is never closed by one finding.
    """
    keep_open = row.get("bot_managed") or row.get("tracker")
    return f"{'Refs' if keep_open else 'Fixes'} {row.get('tracker') or row['id']}"


def handoff_items(rows: list[dict]) -> list[dict]:
    """Executable work orders for verified defects whose repair is a workflow file."""
    items = []
    for row in rows:
        if row.get("next_action") != HANDOFF:
            continue
        record = _verification(row)
        items.append(
            {
                "id": row["id"],
                "kind": "workflow_defect",
                "repo": str(row.get("owning_repo") or row.get("repo") or ""),
                "issue": str(row.get("tracker") or row["id"]),
                "tip_sha": record["tip_sha"],
                "paths": pipeline_paths(record),
                "observed": record["observed"],
                "issue_reference": issue_reference(row),
            }
        )
    return items


def _blocker(row: dict) -> dict:
    """The blocker of a blocked row, and which part of it nobody named."""
    given = _verification(row).get("blocker") or {}
    named = {key: str(given.get(key) or "").strip() for key in BLOCKER_FIELDS}
    holds = row.get("contract_holds") or []
    named["name"] = named["name"] or str(
        row.get("architecture_reason") or (holds[0] if holds else "")
    )
    return {**named, "missing": [key for key in BLOCKER_FIELDS if not named[key]]}


def _disposition(row: dict, done: dict) -> str:
    action = str(row.get("next_action") or "")
    verdict = str(_verification(row).get("verdict") or "")
    if action == "leave_standing":
        return "TRACKER_UNREAD" if row.get("unread_findings") else "STANDING_TRACKER"
    if action in BLOCKED_ACTIONS:
        return "BLOCKER_UNNAMED" if _blocker(row)["missing"] else "BLOCKED"
    if action == "await_publisher":
        return "AWAITING_PUBLISHER_CLOSE"
    if action == HANDOFF:
        return "HANDED_OFF" if row["id"] in (done.get("handed_off") or []) else "HANDOFF_OWED"
    if action == "patch":
        # Only post_merge.py, which read the merged pull request, settles an issue.
        if row["id"] in (done.get("settled") or []):
            return "FIXED"
        if row["id"] in (done.get("reopened") or []):
            return "REOPENED"
        if row["id"] in (done.get("left_alone") or []):
            return "LEFT_ALONE"
        # A pull request is not a landing: the issue stays open until the merge.
        if done.get("landed_pr"):
            return "FIX_PUBLISHED"
        return "FIX_COMMITTED" if done.get("commit") else "FIX_OWED"
    if action == "close":
        # A finding has no issue of its own to close, so its evidence settles it.
        closed = row.get("tracker") or row["id"] in (done.get("closed_issues") or [])
        return _CLOSED_AS.get(verdict, "ALREADY_SATISFIED") if closed else "CLOSE_OWED"
    return "UNVERIFIED"


def _evidence(row: dict, done: dict) -> str:
    record = _verification(row)
    landed = done.get("landed_pr") or done.get("commit")
    if landed:
        return str(landed)
    if row.get("bind_error"):
        return f"verification not bound: {row['bind_error']}"
    if record.get("tip_sha"):
        return f"{record['tip_sha']} {', '.join(record.get('inspected_paths') or [])}"
    return "tracker label, title or marker" if row.get("standing") else "no verification record"


def _row(row: dict, done: dict) -> dict:
    out = {
        "id": row["id"],
        "disposition": _disposition(row, done),
        "next_action": str(row.get("next_action") or ""),
        "evidence": _evidence(row, done),
    }
    if row.get("tracker"):
        finding = row["finding"]
        out |= {"tracker": row["tracker"], "rule": finding["rule"], "path": finding["path"]}
        out["alert_id"] = str(finding.get("alert_id") or "")
    return out


def blocked_rows(rows: list[dict]) -> list[dict]:
    """Every blocked row with its blocker."""
    return [
        {"id": row["id"], **_blocker(row)}
        for row in rows
        if row.get("next_action") in BLOCKED_ACTIONS
    ]


def issue_rows(clusters: list[dict], issues: list[dict]) -> list[dict]:
    """Every planned issue with its next action and the cluster its actions are keyed by."""
    by_id = {str(row.get("id") or ""): row for row in issues}
    return [
        {
            **by_id[str(member["id"])],
            "next_action": member["next_action"],
            "cluster": str(cluster["id"]),
        }
        for cluster in clusters
        for member in cluster["members"]
    ]


def _done(row: dict, actions: dict) -> dict:
    """What the run recorded for a row: by finding id, or by the cluster of an issue."""
    return actions.get(row["id"] if row.get("tracker") else row["cluster"]) or {}


def inventory_gap(inventory: dict) -> list[str]:
    """What the inventory says it could not read; empty when it is whole."""
    errors = [str(error) for error in inventory.get("errors") or []]
    if errors:
        return errors
    whole = inventory.get("complete", True) is True and not inventory.get("partial")
    return [] if whole else ["the inventory is marked incomplete"]


def run_holds(rows: list[dict], actions: dict, inventory: dict) -> list[dict]:
    """Everything that keeps the run open: a gap in the inventory, and each unsettled row."""
    holds = [
        {"id": "inventory", "reason": "inventory_incomplete", "detail": gap}
        for gap in inventory_gap(inventory)
    ]
    for row in sorted(rows, key=lambda row: str(row["id"])):
        state = _disposition(row, _done(row, actions))
        reason = STATES[state]
        if reason:
            unread = row.get("unread_findings") if state == "TRACKER_UNREAD" else 0
            detail = f"{unread} counted findings are not listed readably" if unread else state
            holds.append({"id": row["id"], "reason": reason, "detail": detail})
    return holds


def run_status(rows: list[dict], actions: dict, inventory: dict, *, preview: bool) -> dict:
    """The run's status, computed from the rows the receipt shows and from nothing else.

    COMPLETE needs a whole inventory and every row, issue or counted finding, in a
    settled state of ``STATES``.
    """
    if preview:
        return {"complete": True, "status": "REPORT_ALLOWED", "exit_code": 0}
    holds = run_holds(rows, actions, inventory)
    if holds:
        return {
            "complete": False,
            "status": "INCOMPLETE_CONVERGE",
            "reason": holds[0]["reason"],
            "outstanding": [hold["id"] for hold in holds],
            "exit_code": 2,
        }
    return {"complete": True, "status": "COMPLETE", "exit_code": 0}


def build_receipt(plan: dict, actions: dict, *, memory: str, friction: list[dict]) -> dict:
    """The run receipt: one disposition per open issue and per counted finding."""
    rows = issue_rows(plan["clusters"], plan["issues"])
    findings = plan["findings"]
    return {
        "schema": RECEIPT_SCHEMA,
        "pack_version": CONTRACT_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "status": plan["completeness"]["status"],
        "dispositions": [_row(row, _done(row, actions)) for row in rows],
        "findings": [_row(row, _done(row, actions)) for row in findings],
        "blocked": blocked_rows([*rows, *findings]),
        "holds": run_holds([*rows, *findings], actions, plan),
        "unreadable_links": {
            row["id"]: row["unreadable_links"] for row in rows if row.get("unreadable_links")
        },
        "memory": memory,
        "friction": friction,
    }
