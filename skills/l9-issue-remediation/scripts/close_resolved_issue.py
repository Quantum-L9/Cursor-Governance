#!/usr/bin/env python3
"""Close a GitHub issue that is already resolved — evidence-gated.

Posts the canonical unblock comment (status=fixed) then `gh issue close`.
HUMAN/EXTERNAL require superseded|duplicate|already-fixed|not-reproducible|does-not-exist
plus proof that names the issue.
Never prints tokens. Stdlib + gh CLI.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import post_issue_comment as comment  # noqa: E402

HUMANISH = frozenset({"HUMAN", "EXTERNAL"})
ALLOWED_HUMAN_REASONS = frozenset(
    {"superseded", "duplicate", "already-fixed", "not-reproducible", "does-not-exist"}
)
PROOF_REASONS = frozenset(
    {"superseded", "duplicate", "already-fixed", "not-reproducible", "does-not-exist"}
)
CLOSE_NOW_REASONS = frozenset(
    {"already-fixed", "duplicate", "superseded", "not-reproducible", "does-not-exist"}
)


def _issue_number(issue_id: str) -> str:
    if "#" not in (issue_id or ""):
        return ""
    return issue_id.rsplit("#", 1)[-1]


def evidence_names_issue(evidence: str, issue_id: str) -> bool:
    """True when evidence text names this issue with a number boundary."""
    number = _issue_number(issue_id)
    if not number or not evidence:
        return False
    repo = issue_id.rsplit("#", 1)[0] if "#" in issue_id else ""
    patterns = [
        rf"(?<!\d)#{re.escape(number)}(?!\d)",
        rf"(?<!\d){re.escape(issue_id)}(?!\d)",
        rf"issues/{re.escape(number)}(?!\d)",
    ]
    if repo:
        patterns.append(rf"{re.escape(repo)}#{re.escape(number)}(?!\d)")
    return any(re.search(pattern, evidence, flags=re.IGNORECASE) for pattern in patterns)


def classify_reproduction(
    *,
    reproduced: bool,
    missing_condition: str | None = None,
    path_absent: bool = False,
    path_inaccessible: bool = False,
    intermittent: bool = False,
    disproved: bool = False,
) -> str:
    """Distinguish disproved defects from failures that cannot currently be reproduced."""
    if missing_condition or path_inaccessible or intermittent:
        return "unresolved"
    if reproduced:
        return "exists"
    if disproved and path_absent:
        return "does-not-exist"
    if disproved:
        return "not-reproducible"
    return "unresolved"


def validate_close(
    *,
    ownership: str,
    status: str,
    reason: str | None,
    merged_pr: str | None,
    commit: str | None,
    proof: str | None,
    on_pr: str | None,
    issue: str | None = None,
    merged: bool | None = None,
    on_default_branch: bool | None = None,
    addresses_issue: bool | None = None,
    names_issue: bool | None = None,
    missing_condition: str | None = None,
    disproof_verified: bool | None = None,
) -> str:
    """Return the resolved reason or raise SystemExit."""
    if status != "fixed":
        raise SystemExit("BLOCKED: close requires --status fixed")
    if on_pr and not merged_pr and not commit:
        raise SystemExit("BLOCKED: an open PR is not closure evidence")
    if missing_condition and (reason in {"not-reproducible", "does-not-exist"} or not reason):
        raise SystemExit("BLOCKED: failure to reproduce under missing conditions stays unresolved")

    evidence = merged_pr or commit or proof
    if not evidence:
        raise SystemExit("BLOCKED: close requires evidence (--merged-pr, --commit, or --proof)")

    issue_id = issue or ""
    named = bool(names_issue)
    if issue_id and evidence_names_issue(str(evidence), issue_id):
        named = True
    if not named:
        raise SystemExit("BLOCKED: closure evidence must name the issue")

    resolved = reason or "already-fixed"
    if resolved not in PROOF_REASONS and reason:
        raise SystemExit(
            "BLOCKED: --reason must be superseded|duplicate|already-fixed|"
            "not-reproducible|does-not-exist"
        )

    if merged_pr:
        if merged is not True:
            raise SystemExit("BLOCKED: merged PR evidence requires a merged pull request")
        if addresses_issue is False:
            raise SystemExit("BLOCKED: merged PR must name and address this issue")
    if commit:
        if on_default_branch is not True:
            raise SystemExit("BLOCKED: commit evidence must be on the default branch")
        if addresses_issue is not True:
            raise SystemExit("BLOCKED: commit evidence must address this issue")
    if proof and not merged_pr and not commit:
        if resolved in {"not-reproducible", "does-not-exist"}:
            if disproof_verified is not True:
                raise SystemExit("BLOCKED: disproof evidence is required")
            if missing_condition:
                raise SystemExit(
                    "BLOCKED: failure to reproduce under missing conditions stays unresolved"
                )
        elif resolved in {"already-fixed", "duplicate", "superseded"}:
            if disproof_verified is not True and addresses_issue is not True:
                raise SystemExit("BLOCKED: nonempty proof text is not closure evidence")
        else:
            raise SystemExit("BLOCKED: nonempty proof text is not closure evidence")

    own = (ownership or "").upper()
    if own in HUMANISH:
        if reason not in ALLOWED_HUMAN_REASONS:
            raise SystemExit(
                "BLOCKED: HUMAN/EXTERNAL close requires --reason "
                "superseded|duplicate|already-fixed|not-reproducible|does-not-exist plus proof"
            )
    if reason and reason not in PROOF_REASONS:
        raise SystemExit(
            "BLOCKED: --reason must be superseded|duplicate|already-fixed|"
            "not-reproducible|does-not-exist"
        )
    return resolved


def diagnose_may_close(**kwargs: object) -> bool:
    """Diagnose closes only when the corrected evidence rules pass."""
    try:
        validate_close(**kwargs)  # type: ignore[arg-type]
    except SystemExit:
        return False
    return True


def _gh_close(owner: str, repo: str, number: int) -> None:
    if not shutil.which("gh"):
        raise SystemExit("BLOCKED: gh CLI not found on PATH")
    try:
        subprocess.check_call(
            [
                "gh",
                "issue",
                "close",
                str(number),
                "--repo",
                f"{owner}/{repo}",
                "--reason",
                "completed",
            ],
            timeout=60,
        )
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"BLOCKED: gh issue close failed: {exc}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"BLOCKED: gh issue close error: {exc}") from exc


def _reread_issue(owner: str, repo: str, number: int) -> dict:
    if not shutil.which("gh"):
        raise SystemExit("BLOCKED: gh CLI not found on PATH")
    try:
        raw = subprocess.check_output(
            [
                "gh",
                "issue",
                "view",
                str(number),
                "--repo",
                f"{owner}/{repo}",
                "--json",
                "number,state,closedAt,url",
            ],
            text=True,
            timeout=60,
        )
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"BLOCKED: gh issue view failed: {exc}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"BLOCKED: gh issue view error: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"BLOCKED: gh issue view returned non-JSON: {exc}") from exc
    return payload if isinstance(payload, dict) else {}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", required=True, help="owner/repo#number")
    parser.add_argument("--cluster-id", required=True)
    parser.add_argument("--ownership", required=True)
    parser.add_argument("--owning-repo", required=True)
    parser.add_argument("--change", required=True)
    parser.add_argument("--resume", required=True)
    parser.add_argument("--remaining", default="none")
    parser.add_argument("--cycle", type=int, default=1)
    parser.add_argument("--status", choices=["fixed", "partial", "blocked"], default="fixed")
    parser.add_argument(
        "--reason",
        choices=sorted(PROOF_REASONS),
        help="required for HUMAN/EXTERNAL",
    )
    parser.add_argument("--merged-pr", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--on-pr", default="", help="open PR URL; never sufficient alone")
    parser.add_argument("--proof", default="")
    parser.add_argument("--merged", action="store_true")
    parser.add_argument("--on-default-branch", action="store_true")
    parser.add_argument("--addresses-issue", action="store_true")
    parser.add_argument("--names-issue", action="store_true")
    parser.add_argument("--disproof-verified", action="store_true")
    parser.add_argument("--missing-condition", default="")
    parser.add_argument("--intent", choices=["converge", "diagnose"], default="converge")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    owner, repo, number = comment._parse_issue(args.issue)
    ownership = comment._require_safe("ownership", args.ownership)
    issue_id = f"{owner}/{repo}#{number}"
    kwargs = dict(
        ownership=ownership,
        status=args.status,
        reason=args.reason,
        merged_pr=args.merged_pr or None,
        commit=args.commit or None,
        proof=args.proof or None,
        on_pr=args.on_pr or None,
        issue=issue_id,
        merged=True if args.merged else None,
        on_default_branch=True if args.on_default_branch else None,
        addresses_issue=True if args.addresses_issue else None,
        names_issue=True if args.names_issue else None,
        missing_condition=args.missing_condition or None,
        disproof_verified=True if args.disproof_verified else None,
    )
    if args.intent == "diagnose" and not diagnose_may_close(**kwargs):
        raise SystemExit("BLOCKED: Diagnose refuses a weak close")
    resolved_reason = validate_close(**kwargs)

    cluster_id = comment._require_safe("cluster-id", args.cluster_id)
    owning_repo = comment._require_safe("owning-repo", args.owning_repo)
    change = comment._require_safe("change", args.change)
    resume = comment._require_safe("resume", args.resume)
    remaining = comment._require_safe("remaining", args.remaining)
    evidence_ref = args.merged_pr or args.commit or args.proof or ""

    marker = (
        f"<!-- l9-issue-remediation: cluster={cluster_id}; "
        f"cycle={args.cycle}; status={args.status}; close={resolved_reason} -->"
    )
    body = f"""## l9-issue-remediation unblock

**Cluster:** {cluster_id}
**Ownership:** {ownership}
**Owning repo:** {owning_repo}
**Change:** {change}
**Evidence:** {comment._clean(evidence_ref)}
**Unblocked for resume:** {resume}
**Remaining:** {remaining}

{marker}
"""
    payload = {
        "ok": True,
        "issue": issue_id,
        "action": "close",
        "reason": resolved_reason,
        "dry_run": args.dry_run,
    }
    if args.dry_run:
        print(body)
        print(json.dumps(payload))
        return 0

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("BLOCKED: GITHUB_TOKEN or GH_TOKEN required to close issues")

    existing = comment._list_comment_bodies(owner, repo, number, token)
    if not comment.comment_already_posted(existing, body):
        comment._post_comment(owner, repo, number, body, token)
    _gh_close(owner, repo, number)
    state = _reread_issue(owner, repo, number)
    payload["state_after"] = state.get("state")
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
