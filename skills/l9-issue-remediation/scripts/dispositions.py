#!/usr/bin/env python3
"""Turn a Converge plan into dispositions, blockers, a PR handoff and a run receipt.

Pure functions over the plan. Nothing here reads GitHub or changes it.
"""

from __future__ import annotations

from datetime import UTC, datetime

from converge_action import BLOCKED_ACTIONS, HANDOFF, next_action
from ownership import (
    CONTRACT_VERSION,
    apply_verification,
    finding_row,
    keeps_open,
    pipeline_paths,
)

HANDOFF_SCHEMA = "l9.issue-remediation.pr-handoff/v1"
RECEIPT_SCHEMA = "l9.issue-remediation.run-receipt/v1"
BLOCKER_FIELDS = ("name", "owner", "unblock_action")
#: Every disposition a row can have, and why it holds the run; None when it is settled.
#: The run status is computed from this table alone (``run_status``).
STATES: dict[str, str | None] = {
    "FIXED": None,
    "FIX_PUBLISHED": None,
    "CLOSE_PUBLISHED": None,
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
    "FIX_COMMITTED": "fix_unpublished",
    "MERGED_NOT_CLOSED": "not_closed",
    "CLOSE_OWED": "close_owed",
    "HANDOFF_OWED": "handoff_not_accepted",
    "REOPENED": "reopened_after_merge",
    "TRACKER_UNREAD": "findings_unread",
    "BLOCKER_UNNAMED": "blocker_unnamed",
}
#: What post_merge.py reported for an issue, as a disposition. ``NAMED_ONLY`` says nothing
#: about the issue, so its row keeps the state its own record gives it.
_AFTER_MERGE = {
    "CLOSED": "FIXED",
    "CLOSED_AT_MERGE": "FIXED",
    "LEFT_ALONE": "LEFT_ALONE",
    "AWAITING_PUBLISHER_CLOSE": "AWAITING_PUBLISHER_CLOSE",
    "WOULD_CLOSE": "MERGED_NOT_CLOSED",
    "NOT_CLOSED": "MERGED_NOT_CLOSED",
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


def action_record(issue: dict) -> dict:
    """The fields of an issue row that ``next_action`` decides from."""
    verification = _verification(issue)
    return {
        "standing": issue.get("standing"),
        "ownership": issue.get("ownership"),
        "verdict": verification.get("verdict") or issue.get("verdict") or "",
        "qualifying_evidence": verification.get(
            "qualifying_evidence", issue.get("qualifying_evidence")
        ),
        "current_code_confirmed": verification.get(
            "current_code_confirmed", issue.get("current_code_confirmed")
        ),
        "architecture": issue.get("architecture"),
        "architecture_hold": issue.get("architecture_hold"),
        "architecture_reason": issue.get("architecture_reason"),
        "contract_holds": issue.get("contract_holds"),
        "verification_bound": issue.get("verification_bound"),
        "bot_managed": issue.get("bot_managed"),
        "pipeline_paths": pipeline_paths(verification),
    }


def is_held(issue: dict) -> bool:
    """True when a bound verification leaves this issue to someone else.

    The same decision that makes its receipt row BLOCKED, whatever its ownership class.
    """
    if issue.get("verification_bound") is not True:
        return False
    return next_action(action_record(issue)) in BLOCKED_ACTIONS


def finding_rows(tracker: dict, verification: dict) -> list[dict]:
    """Verify and route each counted finding of a tracker on its own."""
    rows = []
    for finding in tracker.get("candidate_findings") or []:
        row = finding_row(tracker, finding)
        apply_verification(row, verification.get(row["id"]))
        row["next_action"] = next_action(action_record(row))
        rows.append(row)
    return rows


def whole_issue(row: dict) -> str:
    """The issue a row belongs to: its tracker, the issue it is a unit of, or itself."""
    return str(row.get("tracker") or row.get("parent") or row["id"])


def issue_reference(row: dict) -> str:
    """The line a pull request carries for this issue.

    One finding never closes its tracker, nor one unit its issue.
    """
    whole = whole_issue(row)
    stays_open = whole != row["id"] or keeps_open(row)
    return f"{'Refs' if stays_open else 'Fixes'} {whole}"


def pr_references(rows: list[dict], actions: dict) -> list[str]:
    """The lines the run's pull request carries, one per issue it fixes or lets close.

    An already-fixed issue is listed until it is closed: when no merged pull request
    names it, this run's own is the one that can.
    """
    lines = []
    for row in rows:
        done = actions.get(row["id"]) or {}
        whole = whole_issue(row) == row["id"]
        unclosed = whole and _already_fixed(row) and not done.get("closed")
        if row.get("next_action") == "patch" or unclosed:
            lines.append(issue_reference(row))
    return sorted(set(lines), key=lambda line: (line.split("#")[0], int(line.split("#")[1])))


def _already_fixed(row: dict) -> bool:
    verdict = _verification(row).get("verdict")
    return row.get("next_action") == "close" and verdict == "already-fixed"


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
                "issue": whole_issue(row),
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


def _after_merge(merge: dict) -> str:
    """The disposition post_merge.py's answer gives a row; empty when it gave none."""
    if merge.get("reason") == "REOPENED_AFTER_MERGE":
        return "REOPENED"
    return _AFTER_MERGE.get(str(merge.get("state") or ""), "")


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
        return "HANDED_OFF" if done.get("handed_off") else "HANDOFF_OWED"
    # What post_merge.py read of the merged pull request outranks what the run recorded.
    merged = _after_merge(done.get("merge") or {})
    if action == "patch":
        if merged:
            return merged
        if done.get("landed_pr"):
            return "FIX_PUBLISHED"
        return "FIX_COMMITTED" if done.get("commit") else "FIX_OWED"
    if action == "close":
        # A finding or a unit is no issue of its own to close, so its evidence settles it.
        closed = whole_issue(row) != row["id"] or done.get("closed") or merged == "FIXED"
        if closed:
            return _CLOSED_AS.get(verdict, "ALREADY_SATISFIED")
        if merged:
            return merged
        # The mark makes post_merge.py ask for a confirmation of the earlier fix.
        published = done.get("landed_pr") and done.get("already_fixed") is True
        return "CLOSE_PUBLISHED" if published and _already_fixed(row) else "CLOSE_OWED"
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
    if row.get("parent"):
        out["parent"] = row["parent"]
    if row.get("tracker"):
        finding = row["finding"]
        out |= {"tracker": row["tracker"], "rule": finding["rule"], "path": finding["path"]}
        out["alert_id"] = str(finding.get("alert_id") or "")
        if "line" in finding:
            out["line"] = finding["line"]
    return out


def blocked_rows(rows: list[dict]) -> list[dict]:
    """Every blocked row with its blocker."""
    return [
        {"id": row["id"], **_blocker(row)}
        for row in rows
        if row.get("next_action") in BLOCKED_ACTIONS
    ]


def issue_rows(clusters: list[dict], issues: list[dict]) -> list[dict]:
    """The receipt rows of the planned issues: one per issue, or one per unit of a split issue.

    A split issue keeps a row of its own only when the whole issue is to be closed.
    """
    by_id = {str(row.get("id") or ""): row for row in issues}
    rows = []
    for cluster in clusters:
        for member in cluster["members"]:
            issue = by_id[str(member["id"])]
            units = issue.get("finding_units") or []
            for unit in units:
                fields = ("next_action", "architecture_reason", "contract_holds")
                own = {key: unit.get(key) for key in fields}
                name = f"{issue['id']}/{unit['unit_id']}"
                rows.append({**issue, **own, "id": name, "parent": issue["id"]})
            if not units or member["next_action"] == "close":
                rows.append({**issue, "next_action": member["next_action"]})
    return rows


def inventory_gap(inventory: dict) -> list[str]:
    """What the inventory says it could not read; empty when it is whole."""
    errors = [str(error) for error in inventory.get("errors") or []]
    if errors:
        return errors
    if "complete" not in inventory:
        return ["the inventory does not say whether it is complete"]
    whole = inventory["complete"] is True and not inventory.get("partial")
    return [] if whole else ["the inventory is marked incomplete"]


def run_holds(rows: list[dict], actions: dict, inventory: dict) -> list[dict]:
    """Everything that keeps the run open: a gap in the inventory, and each unsettled row."""
    holds = [
        {"id": "inventory", "reason": "inventory_incomplete", "detail": gap}
        for gap in inventory_gap(inventory)
    ]
    for row in sorted(rows, key=lambda row: str(row["id"])):
        done = actions.get(row["id"]) or {}
        state = _disposition(row, done)
        reason = STATES[state]
        if reason:
            detail = (done.get("merge") or {}).get("reason") or state
            if state == "TRACKER_UNREAD":
                detail = f"{row['unread_findings']} counted findings are not listed readably"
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
    unread = {row["id"]: row["alerts_unread"] for row in rows if row.get("alerts_unread")}
    return {
        **({"alerts_unread": unread} if unread else {}),
        "schema": RECEIPT_SCHEMA,
        "pack_version": CONTRACT_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "status": plan["completeness"]["status"],
        "dispositions": [_row(row, actions.get(row["id"]) or {}) for row in rows],
        "findings": [_row(row, actions.get(row["id"]) or {}) for row in findings],
        "blocked": blocked_rows([*rows, *findings]),
        "holds": run_holds([*rows, *findings], actions, plan),
        "unreadable_links": {
            whole_issue(row): row["unreadable_links"] for row in rows if row.get("unreadable_links")
        },
        "memory": memory,
        "friction": friction,
    }
