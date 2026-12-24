#!/usr/bin/env python3
"""Choose the next Converge action after verification.

Returns the required next step and does not mutate GitHub.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

CODEBASEISH = frozenset({"CODEBASE", "CROSS_REPO"})
HUMANISH = frozenset({"HUMAN", "EXTERNAL", "ARCHITECTURE"})


#: Work that waits on someone else. The run records the blocker and goes on.
BLOCKED_ACTIONS = frozenset({"ask_human", "leave_ci", "leave_contract"})
DRAINED = BLOCKED_ACTIONS | {"leave_standing", "await_publisher"}
HANDOFF = "handoff_pr_remediation"
UNVERIFIED = frozenset({"report", "classify"})


def next_action(record: dict) -> str:
    """Return the required next step for one verified issue or cluster."""
    if record.get("standing") is True:
        return "leave_standing"
    if record.get("verification_bound") is False:
        return "report"
    ownership = str(record.get("ownership") or "").strip().upper()
    verdict = str(record.get("verdict") or "").strip()
    # A bot-managed issue is closed by its publisher on the next green run.
    close = "await_publisher" if record.get("bot_managed") else "close"
    if ownership in {"CI_PIPELINE", *HUMANISH} and record.get("verification_bound") is not True:
        # Labels and phrases are hints. Only a bound verification drains an issue.
        return "report"
    if record.get("architecture_hold") is True or record.get("architecture_reason"):
        return "ask_human"
    if record.get("contract_holds"):
        return "leave_contract"
    if ownership == "CI_PIPELINE" and verdict == "exists":
        return HANDOFF if record.get("pipeline_paths") else "leave_ci"
    if ownership in HUMANISH:
        return "ask_human"
    if verdict == "already-fixed":
        if (
            record.get("qualifying_evidence") is True
            and record.get("current_code_confirmed") is True
        ):
            return close
        return "leave_open"
    if verdict == "exists" and ownership in CODEBASEISH:
        return "patch"
    if verdict == "exists" and ownership in {"", "UNKNOWN"}:
        return "classify"
    if verdict in {"duplicate", "superseded", "not-reproducible", "does-not-exist"}:
        if record.get("qualifying_evidence") is True:
            return close
        return "leave_open"
    return "report"


def _incomplete(cluster_id: str, **extra: object) -> dict:
    return {
        "complete": False,
        "status": "INCOMPLETE_CONVERGE",
        "cluster": cluster_id,
        "exit_code": 2,
        **extra,
    }


def _member_needs_patch(member: dict) -> bool:
    if member.get("next_action") == "patch":
        return True
    units = member.get("finding_units")
    return any(
        isinstance(unit, dict)
        and unit.get("next_action") == "patch"
        and unit.get("automatable") is not False
        for unit in (units if isinstance(units, list) else [])
    )


def converge_complete(
    clusters: list[dict],
    actions: dict | None = None,
    *,
    intent: str = "converge",
    dry_run: bool = False,
) -> dict:
    """Mark a mutation run incomplete while any required member outcome is outstanding.

    With planned members, every member whose next action is ``close`` must be in
    the recorded ``closed_issues`` and any patchable member or finding unit needs
    a recorded commit or landed PR. A cluster-wide ``closed`` stands for a single
    required closure only, so one closed member never drains its siblings.
    """
    if intent != "converge" or dry_run:
        return {"complete": True, "status": "REPORT_ALLOWED", "exit_code": 0}
    recorded = actions or {}
    # Verification is Converge's first obligation. A member still at report or
    # classify was never verified (or never classified after verification), so
    # the run has work left whatever its cluster's automatable flag says.
    unverified = sorted(
        str(member.get("id") or "")
        for cluster in clusters
        for member in (cluster.get("members") or [])
        if isinstance(member, dict) and member.get("next_action") in UNVERIFIED
    )
    if unverified:
        first = next(
            str(cluster.get("id") or "")
            for cluster in clusters
            for member in (cluster.get("members") or [])
            if isinstance(member, dict) and member.get("next_action") in UNVERIFIED
        )
        return _incomplete(first, outstanding=unverified, reason="unverified")
    for cluster in clusters:
        cluster_id = str(cluster.get("id") or "")
        done = recorded.get(cluster_id) or {}
        action = str(cluster.get("next_action") or "")
        members = [m for m in (cluster.get("members") or []) if isinstance(m, dict)]
        # Member obligations bind whatever the cluster flag says: a cluster held
        # by one HUMAN member can still carry a verified CODEBASE patch or close.
        if members:
            required = sorted(
                str(m.get("id") or "") for m in members if m.get("next_action") == "close"
            )
            closed = {str(item) for item in (done.get("closed_issues") or [])}
            if not closed and done.get("closed") and len(required) == 1:
                closed = set(required)
            outstanding = [issue for issue in required if issue not in closed]
            if outstanding:
                return _incomplete(cluster_id, outstanding=outstanding)
            handed = {str(item) for item in (done.get("handed_off") or [])}
            waiting = sorted(
                str(m.get("id") or "") for m in members if m.get("next_action") == HANDOFF
            )
            if set(waiting) - handed:
                return _incomplete(
                    cluster_id,
                    outstanding=sorted(set(waiting) - handed),
                    reason="handoff_not_accepted",
                )
            if any(_member_needs_patch(m) for m in members) and not (
                done.get("commit") or done.get("landed_pr")
            ):
                return _incomplete(cluster_id, outstanding=["patch"])
            if (
                cluster.get("automatable")
                and action not in DRAINED | {HANDOFF}
                and str(cluster.get("verdict") or "") == "exists"
                and not required
                and not (closed or done.get("commit") or done.get("landed_pr"))
            ):
                return _incomplete(cluster_id)
            continue
        if not cluster.get("automatable"):
            continue
        if action in DRAINED:
            continue
        if action == "close" and not done.get("closed"):
            return _incomplete(cluster_id)
        verdict = str(cluster.get("verdict") or "")
        if verdict != "exists":
            continue
        if not (done.get("closed") or done.get("commit") or done.get("landed_pr")):
            return _incomplete(cluster_id)
    return {"complete": True, "status": "COMPLETE", "exit_code": 0}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", help="JSON object for next_action")
    parser.add_argument("--clusters", help="JSON list or {clusters: [...]} for completeness")
    parser.add_argument("--actions", default="", help="JSON object of recorded cluster actions")
    parser.add_argument("--intent", choices=["converge", "diagnose"], default="converge")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.record:
        payload = json.loads(Path(args.record).read_text(encoding="utf-8"))
        print(json.dumps({"action": next_action(payload)}))
        return 0
    if not args.clusters:
        raise SystemExit("BLOCKED: provide --record or --clusters")
    loaded = json.loads(Path(args.clusters).read_text(encoding="utf-8"))
    clusters = loaded.get("clusters") if isinstance(loaded, dict) else loaded
    if not isinstance(clusters, list):
        raise SystemExit("BLOCKED: clusters payload must be a list")
    actions = {}
    if args.actions:
        actions = json.loads(Path(args.actions).read_text(encoding="utf-8"))
    result = converge_complete(
        [row for row in clusters if isinstance(row, dict)],
        actions if isinstance(actions, dict) else {},
        intent=args.intent,
        dry_run=args.dry_run,
    )
    print(json.dumps(result))
    return int(result.get("exit_code") or 0)


if __name__ == "__main__":
    raise SystemExit(main())
