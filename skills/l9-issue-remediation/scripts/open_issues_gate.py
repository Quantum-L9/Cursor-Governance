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

LEFTOVER_CLASSES = frozenset({"HUMAN", "EXTERNAL", "CI_PIPELINE", "UNKNOWN", "ARCHITECTURE"})


def inventory_refusal(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return "inventory_incomplete"
    errors = payload.get("errors") or []
    if isinstance(errors, list) and errors:
        return "inventory_errors"
    if payload.get("complete") is not True or payload.get("partial") is True:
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
        if "open_issues" in payload:
            return int(payload["open_issues"]), payload
        if "issue_count" in payload:
            return int(payload["issue_count"]), payload
        issues = payload.get("issues") or []
        if isinstance(issues, list):
            return len(issues), payload
    if isinstance(payload, list):
        raise SystemExit("BLOCKED: inventory_incomplete")
    raise SystemExit("BLOCKED: cannot read open issue count from issues JSON")


def leftover_only_from_payload(payload: dict) -> bool:
    issues = payload.get("issues") or []
    if not isinstance(issues, list) or not issues:
        return False
    classes = {
        str(row.get("ownership") or "UNKNOWN").upper() for row in issues if isinstance(row, dict)
    }
    return bool(classes) and classes <= LEFTOVER_CLASSES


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
    args = parser.parse_args()
    payload: dict = {}
    if args.open_issues is None and not args.issues:
        raise SystemExit("BLOCKED: provide --open-issues or --issues")
    if args.open_issues is not None and not args.issues:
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
    if args.open_issues is not None:
        count = args.open_issues
        complete = True
        errors: list = []
        leftover_only = args.leftover_only
    else:
        path = Path(args.issues)
        if not path.is_file():
            raise SystemExit(f"BLOCKED: issues file missing: {path}")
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
        complete = payload.get("complete") is True and payload.get("partial") is not True
        errors = list(payload.get("errors") or [])
        leftover_only = args.leftover_only or leftover_only_from_payload(payload)
    decision = may_chain_pr_remediation(
        count,
        args.intent,
        inventory_complete=complete,
        errors=errors,
        created_prs=args.created_prs,
        leftover_only=leftover_only,
    )
    print(json.dumps(decision))
    return 0 if decision["chain"] or decision["status"] == "DIAGNOSE_NO_CHAIN" else 2


if __name__ == "__main__":
    raise SystemExit(main())
