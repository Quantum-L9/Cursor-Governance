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
HANDOFF = "handoff_pr_remediation"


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


def converge_complete(
    clusters: list[dict],
    actions: dict | None = None,
    *,
    intent: str = "converge",
    dry_run: bool = False,
    issues: list[dict] | None = None,
    findings: list[dict] | None = None,
    inventory: dict | None = None,
) -> dict:
    """``dispositions.run_status`` over planned clusters; this module decides nothing itself.

    Without ``issues`` the planned members carry their own fields, and a cluster without
    members is one row. A caller that passes no ``inventory`` vouches for a whole one.
    """
    from dispositions import issue_rows, run_status

    planned = [
        {**row, "members": row.get("members") or [{"next_action": "", **row}]} for row in clusters
    ]
    members = [member for row in planned for member in row["members"]]
    return run_status(
        [*issue_rows(planned, members if issues is None else issues), *(findings or [])],
        actions or {},
        {"complete": True} if inventory is None else inventory,
        preview=intent != "converge" or dry_run,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", help="JSON object for next_action")
    parser.add_argument("--clusters", help="plan written by converge_run.py; prints its status")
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
    plan = loaded if isinstance(loaded, dict) else {"clusters": loaded}
    clusters = plan.get("clusters")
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
        issues=plan.get("issues"),
        findings=plan.get("findings"),
        inventory=plan,
    )
    print(json.dumps(result))
    return int(result.get("exit_code") or 0)


if __name__ == "__main__":
    raise SystemExit(main())
