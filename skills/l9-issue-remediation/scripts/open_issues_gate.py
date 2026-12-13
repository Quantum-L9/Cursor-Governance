#!/usr/bin/env python3
"""Handoff gate for /l9-pr-remediation.

Diagnose never chains. A partial or errored inventory cannot look empty
and cannot become handoff-eligible. Converge may start PR remediation for
PRs this run created without waiting for HUMAN, EXTERNAL, or CI_PIPELINE
leftovers to close.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pr_landing import pr_matches_issue

LEFTOVER_CLASSES = frozenset({"HUMAN", "EXTERNAL", "CI_PIPELINE", "UNKNOWN", "ARCHITECTURE"})


def inventory_refusal(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return "inventory_incomplete"
    errors = payload.get("errors") or []
    if isinstance(errors, list) and errors:
        return "inventory_errors"
    if payload.get("complete") is not True or payload.get("partial") is True:
        return "inventory_incomplete"
    if not isinstance(payload.get("issues"), list):
        return "inventory_incomplete"
    return None


def may_chain_pr_remediation(
    open_issue_count: int,
    intent: str,
    *,
    inventory_complete: bool = True,
    errors: list | None = None,
    created_prs: int = 0,
    leftover_only: bool = False,
    awaiting_landing: bool = False,
) -> dict:
    intent_norm = (intent or "").strip().lower()
    if intent_norm in {"diagnose", "auditor"}:
        return {
            "chain": False,
            "status": "DIAGNOSE_NO_CHAIN",
            "open_issues": open_issue_count,
            "reason": "diagnose_never_chains",
        }
    if intent_norm not in {"converge", "remediator"}:
        raise SystemExit("BLOCKED: --intent must be converge|remediator|diagnose|auditor")
    if open_issue_count < 0:
        raise SystemExit("BLOCKED: open_issue_count must be >= 0")
    if errors:
        return {
            "chain": False,
            "status": "PARTIAL_INVENTORY",
            "open_issues": open_issue_count,
            "reason": "inventory_errors",
        }
    if not inventory_complete:
        return {
            "chain": False,
            "status": "PARTIAL_INVENTORY",
            "open_issues": open_issue_count,
            "reason": "inventory_incomplete",
        }
    if created_prs > 0 and (open_issue_count == 0 or leftover_only):
        return {
            "chain": True,
            "status": "CHAIN_PR_REMEDIATION",
            "open_issues": open_issue_count,
            "reason": "created_prs_ready",
            "leftovers_reported": True,
        }
    if awaiting_landing and open_issue_count > 0:
        return {
            "chain": True,
            "status": "CHAIN_PR_REMEDIATION",
            "open_issues": open_issue_count,
            "reason": "corrective_prs_awaiting_landing",
            "leftovers_reported": True,
        }
    if created_prs > 0 and open_issue_count > 0 and not leftover_only:
        return {
            "chain": False,
            "status": "BLOCKED_OPEN_ISSUES",
            "open_issues": open_issue_count,
            "reason": "automatable_issues_remain",
        }
    if open_issue_count == 0:
        return {
            "chain": True,
            "status": "CHAIN_PR_REMEDIATION",
            "open_issues": 0,
            "reason": "open_issues_zero",
        }
    if leftover_only:
        return {
            "chain": False,
            "status": "LEFTOVERS_REPORTED",
            "open_issues": open_issue_count,
            "reason": "leftover_human_external_ci_remain",
        }
    return {
        "chain": False,
        "status": "BLOCKED_OPEN_ISSUES",
        "open_issues": open_issue_count,
        "reason": "no_created_prs_and_open_issues_remain",
    }


def _count_from_issues_json(path: Path) -> tuple[int, dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        refusal = inventory_refusal(payload)
        if refusal:
            raise SystemExit(f"BLOCKED: {refusal}")
        issues = payload.get("issues")
        if isinstance(issues, list):
            return sum(
                1 for row in issues if isinstance(row, dict) and _open_mutation_row(row)
            ), payload
    if isinstance(payload, list):
        raise SystemExit("BLOCKED: inventory_incomplete")
    raise SystemExit("BLOCKED: cannot read open issue count from issues JSON")


def _pr_awaiting_or_landed(pr: dict) -> bool:
    state = str(pr.get("state") or "").upper()
    merged = bool(pr.get("mergedAt") or pr.get("merged") or state == "MERGED")
    if state == "CLOSED" and not merged:
        return False
    return state in {"OPEN", "MERGED"} or merged


def issue_covered_by_corrective_pr(issue: dict, prs: list[dict]) -> bool:
    """True when a valid corrective PR names this issue and is open or merged."""
    issue_id = str(issue.get("id") or "")
    if not issue_id:
        return False
    for pr in prs:
        if not isinstance(pr, dict) or not _pr_awaiting_or_landed(pr):
            continue
        if pr_matches_issue(pr, issue_id, None):
            return True
    return False


def _open_mutation_row(row: dict) -> bool:
    """Closed and context-only rows are not part of the open mutation queue."""
    if row.get("open_mutation") is False or row.get("cluster_context") is True:
        return False
    return str(row.get("state") or "OPEN").upper() != "CLOSED"


def automatable_issues_awaiting_landing(payload: dict, prs: list[dict]) -> bool:
    """True when every remaining automatable issue is covered by a corrective PR."""
    issues = payload.get("issues") or []
    if not isinstance(issues, list) or not prs:
        return False
    saw_automatable = False
    for row in issues:
        if not isinstance(row, dict):
            return False
        if not _open_mutation_row(row):
            continue
        ownership = str(row.get("ownership") or "UNKNOWN").upper()
        if ownership in LEFTOVER_CLASSES:
            continue
        saw_automatable = True
        if not issue_covered_by_corrective_pr(row, prs):
            return False
    return saw_automatable


def load_corrective_prs(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("prs"), list):
        rows = payload["prs"]
    else:
        raise SystemExit("BLOCKED: corrective PR evidence must be a list")
    return [row for row in rows if isinstance(row, dict)]


def leftover_only_from_payload(payload: dict) -> bool:
    issues = payload.get("issues") or []
    if not isinstance(issues, list) or not issues:
        return False
    saw = False
    for row in issues:
        if not isinstance(row, dict):
            return False
        if not _open_mutation_row(row):
            continue
        saw = True
        if row.get("standing") is True:
            continue
        ownership = str(row.get("ownership") or "UNKNOWN").upper()
        if row.get("ownership_source") != "verification" and ownership == "UNKNOWN":
            return False
        if ownership not in LEFTOVER_CLASSES:
            return False
    return saw


def standing_leftovers(payload: dict) -> list[str]:
    """Return standing issue ids that remain open leftovers."""
    issues = payload.get("issues") or []
    if not isinstance(issues, list):
        return []
    return [
        str(row.get("id") or "")
        for row in issues
        if isinstance(row, dict) and row.get("standing") is True and row.get("id")
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--intent",
        required=True,
        choices=["converge", "remediator", "diagnose", "auditor"],
    )
    parser.add_argument("--open-issues", type=int, help="explicit open issue count")
    parser.add_argument("--issues", help="issues.json from issue_ingest.py")
    parser.add_argument("--created-prs", type=int, default=0)
    parser.add_argument("--leftover-only", action="store_true")
    parser.add_argument(
        "--corrective-prs",
        help="JSON list of corrective PRs whose identities cover issues awaiting landing",
    )
    args = parser.parse_args()
    payload: dict = {}
    if args.open_issues is None and not args.issues:
        raise SystemExit("BLOCKED: provide --open-issues or --issues")
    if not args.issues:
        print(
            json.dumps(
                {
                    "chain": False,
                    "status": "PARTIAL_INVENTORY",
                    "open_issues": args.open_issues,
                    "reason": "inventory_incomplete",
                }
            )
        )
        return 2
    path = Path(args.issues)
    if not path.is_file():
        print(
            json.dumps(
                {
                    "chain": False,
                    "status": "PARTIAL_INVENTORY",
                    "reason": f"BLOCKED: issues file missing: {path}",
                }
            )
        )
        return 2
    try:
        count, payload = _count_from_issues_json(path)
    except SystemExit as exc:
        print(
            json.dumps(
                {
                    "chain": False,
                    "status": "PARTIAL_INVENTORY",
                    "reason": str(exc),
                }
            )
        )
        return 2
    issues = payload.get("issues")
    if isinstance(issues, list):
        count = sum(1 for row in issues if isinstance(row, dict) and _open_mutation_row(row))
    if args.open_issues is not None and args.open_issues != count:
        print(
            json.dumps(
                {
                    "chain": False,
                    "status": "PARTIAL_INVENTORY",
                    "open_issues": count,
                    "reason": "count_inconsistent_with_inventory",
                }
            )
        )
        return 2
    complete = payload.get("complete") is True and payload.get("partial") is not True
    errors = list(payload.get("errors") or [])
    inventory_leftover = leftover_only_from_payload(payload)
    # An explicit leftover-only flag cannot override contradictory inventory evidence.
    leftover_only = inventory_leftover
    standing = standing_leftovers(payload)
    corrective: list[dict] = []
    if args.corrective_prs:
        corrective_path = Path(args.corrective_prs)
        if not corrective_path.is_file():
            print(
                json.dumps(
                    {
                        "chain": False,
                        "status": "PARTIAL_INVENTORY",
                        "reason": "corrective_pr_evidence_missing",
                    }
                )
            )
            return 2
        try:
            corrective = load_corrective_prs(corrective_path)
        except (OSError, json.JSONDecodeError, SystemExit) as exc:
            print(
                json.dumps(
                    {
                        "chain": False,
                        "status": "PARTIAL_INVENTORY",
                        "reason": str(exc),
                    }
                )
            )
            return 2
    awaiting_landing = automatable_issues_awaiting_landing(payload, corrective)
    decision = may_chain_pr_remediation(
        count,
        args.intent,
        inventory_complete=complete,
        errors=errors,
        created_prs=args.created_prs,
        leftover_only=leftover_only,
        awaiting_landing=awaiting_landing,
    )
    if standing:
        decision["standing_leftovers"] = standing
        decision["leftover_kind"] = "standing"
    print(json.dumps(decision))
    return 0 if decision["chain"] or decision["status"] == "DIAGNOSE_NO_CHAIN" else 2


if __name__ == "__main__":
    raise SystemExit(main())
