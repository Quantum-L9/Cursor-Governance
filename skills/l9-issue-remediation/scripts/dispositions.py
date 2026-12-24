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


def _disposition(row: dict, done: dict) -> str:
    action = str(row.get("next_action") or "")
    verdict = str(_verification(row).get("verdict") or "")
    if action == "leave_standing":
        return "STANDING_TRACKER"
    if action in BLOCKED_ACTIONS:
        return "BLOCKED"
    if action == "await_publisher":
        return "AWAITING_PUBLISHER_CLOSE"
    if action == HANDOFF:
        return "HANDED_OFF" if row["id"] in (done.get("handed_off") or []) else "HANDOFF_OWED"
    if action == "patch":
        # Only post_merge.py, which read the merged pull request, settles an issue.
        if row["id"] in (done.get("settled") or []):
            return "FIXED"
        # A pull request is not a landing: the issue stays open until the merge.
        return "FIX_PUBLISHED" if done.get("landed_pr") else "FIX_OWED"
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
    """Every blocked row with its blocker, and which part of the blocker nobody named."""
    out = []
    for row in rows:
        if row.get("next_action") not in BLOCKED_ACTIONS:
            continue
        given = _verification(row).get("blocker") or {}
        named = {key: str(given.get(key) or "").strip() for key in BLOCKER_FIELDS}
        holds = row.get("contract_holds") or []
        named["name"] = named["name"] or str(
            row.get("architecture_reason") or (holds[0] if holds else "")
        )
        missing = [key for key in BLOCKER_FIELDS if not named[key]]
        out.append({"id": row["id"], **named, "missing": missing})
    return out


def _findings_as(findings: list[dict], actions: dict, wanted: set[str]) -> list[str]:
    return [
        row["id"] for row in findings if _disposition(row, actions.get(row["id"]) or {}) in wanted
    ]


def close_gaps(completeness: dict, issues: list[dict], findings: list[dict], actions: dict) -> dict:
    """Hold a finished verdict back while a finding is unverified or owed, or a blocker unnamed.

    ``UNVERIFIED`` is a recorded state, not a finished one: a counted finding nobody
    verified holds the run exactly as an unverified issue does.
    """
    if completeness.get("status") != "COMPLETE":
        return completeness
    owed = [
        issue_id
        for issue_id in _findings_as(findings, actions, {"FIX_OWED", "HANDOFF_OWED"})
        if not (actions.get(issue_id) or {}).get("commit")
    ]
    unnamed = [row["id"] for row in blocked_rows([*issues, *findings]) if row["missing"]]
    for reason, outstanding in (
        ("unverified", _findings_as(findings, actions, {"UNVERIFIED"})),
        ("finding_owed", owed),
        ("blocker_unnamed", unnamed),
    ):
        if outstanding:
            return {
                "complete": False,
                "status": "INCOMPLETE_CONVERGE",
                "reason": reason,
                "outstanding": outstanding,
                "exit_code": 2,
            }
    return completeness


def build_receipt(plan: dict, actions: dict, *, memory: str, friction: list[dict]) -> dict:
    """The run receipt: one disposition per open issue and per counted finding."""
    cluster_of = {
        str(member["id"]): str(cluster["id"])
        for cluster in plan["clusters"]
        for member in cluster["members"]
    }
    next_of = {
        str(member["id"]): member["next_action"]
        for cluster in plan["clusters"]
        for member in cluster["members"]
    }
    rows = [
        {**row, "next_action": next_of[row["id"]]} for row in plan["issues"] if row["id"] in next_of
    ]
    findings = plan["findings"]
    return {
        "schema": RECEIPT_SCHEMA,
        "pack_version": CONTRACT_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "status": plan["completeness"]["status"],
        "dispositions": [_row(row, actions.get(cluster_of[row["id"]]) or {}) for row in rows],
        "findings": [_row(row, actions.get(row["id"]) or {}) for row in findings],
        "blocked": blocked_rows([*rows, *findings]),
        "unreadable_links": {
            row["id"]: row["unreadable_links"] for row in rows if row.get("unreadable_links")
        },
        "memory": memory,
        "friction": friction,
    }
