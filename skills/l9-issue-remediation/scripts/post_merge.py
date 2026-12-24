#!/usr/bin/env python3
"""After a merge: confirm the fix at the default-branch tip and settle each issue.

``FIX_PUBLISHED`` ends here. For every issue the merged pull request names, the fix is
confirmed when the merge commit is on the default branch and every file the pull request
changed still has its merged content at the tip. A file changed since the merge proves
nothing either way, so that issue needs a ``--confirmation`` record read from the code.

Without ``--apply`` nothing is written. Each issue ends as one state:

- ``CLOSED``: closed now, with the evidence comment
- ``CLOSED_AT_MERGE``: GitHub closed it at merge; the evidence comment is added
- ``WOULD_CLOSE``: confirmed, preview only
- ``AWAITING_PUBLISHER_CLOSE``: bot-managed; its publisher closes it
- ``NOT_CLOSED``: with the reason
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import close_resolved_issue as close  # noqa: E402
from cluster_rank import stable_cluster_id  # noqa: E402
from ownership import bot_managed_item  # noqa: E402
from pack_io import gh_api, gh_pages, output_path, read_json, refuse, write_json  # noqa: E402

_NAMES_ISSUE = re.compile(
    r"(?i)\b(?:fix(?:e[sd])?|close[sd]?|resolve[sd]?|refs)\s+"
    r"(?:https://github\.com/([\w.-]+/[\w.-]+)/issues/|([\w.-]+/[\w.-]+)?#)(\d+)"
)


def named_issues(text: str, repo: str) -> list[str]:
    """Issues the pull request closes or references, as ``owner/repo#n``."""
    found = [f"{url or slug or repo}#{number}" for url, slug, number in _NAMES_ISSUE.findall(text)]
    return list(dict.fromkeys(found))


def _blobs(repo: str, sha: str) -> dict[str, str]:
    tree = gh_api(f"repos/{repo}/git/trees/{sha}?recursive=1")
    if (
        not isinstance(tree, dict)
        or tree.get("truncated")
        or not isinstance(tree.get("tree"), list)
    ):
        raise refuse("TREE_UNREADABLE", f"{repo}@{sha}")
    return {str(row["path"]): str(row["sha"]) for row in tree["tree"] if row.get("type") == "blob"}


def confirm_at_tip(repo: str, number: str, merge_sha: str, tip: str) -> dict:
    """Facts showing the merged change is still what the default branch holds."""
    comparison = gh_api(f"repos/{repo}/compare/{merge_sha}...{tip}")
    status = comparison.get("status") if isinstance(comparison, dict) else ""
    if status not in {"ahead", "identical"}:
        raise refuse(
            "MERGE_NOT_ON_DEFAULT_BRANCH", f"{merge_sha} is {status or 'unknown'} to {tip}"
        )
    changed = [
        str(row.get("filename") or "") for row in gh_pages(f"repos/{repo}/pulls/{number}/files")
    ]
    merged, current = _blobs(repo, merge_sha), _blobs(repo, tip)
    moved = [path for path in changed if merged.get(path) != current.get(path)]
    if moved or not changed:
        raise refuse("FIX_CHANGED_SINCE_MERGE", ", ".join(moved[:5]) or "no changed file")
    present = [path for path in changed if path in current]
    if not present:
        raise refuse("ONLY_DELETIONS", "no merged file to inspect at the tip")
    return {
        "default_branch_sha": tip,
        "inspected_paths": present,
        "defect_gone": True,
        "observed": {
            "merge_commit": merge_sha,
            "merged_files_unchanged_at_tip": len(changed),
        },
    }


def settle(issue_id: str, pr: dict, given: dict, *, apply: bool) -> dict:
    """Settle one named issue. Raises SystemExit with the reason it stays as it is."""
    repo, _, number = issue_id.rpartition("#")
    owner, _, name = repo.partition("/")
    text = close.observe_issue_text(owner, name, int(number))
    if bot_managed_item(text):
        return {"issue": issue_id, "state": "AWAITING_PUBLISHER_CLOSE"}
    if repo.lower() != pr["repo"].lower() and not given:
        raise refuse("FOREIGN_ISSUE", "needs its own --confirmation from its repository")
    tip = close.observe_default_branch_tip(issue_id)
    confirmation = given or {
        "issue": issue_id,
        **confirm_at_tip(repo, pr["number"], pr["merge_commit_sha"], tip),
    }
    paths = close.observe_inspected_paths(
        issue_id, list(confirmation.get("inspected_paths") or []), tip
    )
    evidence = f"{pr['url']}\n{pr['text']}"
    reason = close.validate_close(
        ownership="CODEBASE",
        status="fixed",
        reason="already-fixed",
        merged_pr=evidence,
        commit=None,
        proof=None,
        on_pr=None,
        issue=issue_id,
        merged=True,
        observed_repo=pr["repo"],
        current_code_confirmation=confirmation,
        observed_default_branch_sha=tip,
        issue_text=text,
        bound_repo=pr["repo"],
        existing_paths=paths,
    )
    row = {"issue": issue_id, "tip": tip, "observed": confirmation["observed"]}
    if not apply:
        return {**row, "state": "WOULD_CLOSE"}
    body = close.close_comment(
        {
            "cluster-id": stable_cluster_id([issue_id]),
            "ownership": "CODEBASE",
            "owning-repo": repo,
            "change": pr["url"],
            "resume": "none, merged",
            "remaining": "none",
        },
        evidence=close.confirmation_evidence(pr["url"], confirmation),
        cycle=1,
        reason=reason,
    )
    done = close.close_with_evidence(owner, name, int(number), body)
    return {
        **row,
        "state": "CLOSED_AT_MERGE" if done.get("idempotent") else "CLOSED",
        "comment": done["comment"],
    }


def settle_all(pr_url: str, confirmations: dict, *, apply: bool) -> dict:
    match = close._PR_URL.search(pr_url or "")
    if not match:
        raise refuse("INVALID_PR", "--merged-pr must be a pull request URL")
    repo, number = match.groups()
    seen = close.observe_merged_pr(pr_url, f"{repo}#0")
    if not seen["merged"]:
        raise refuse("NOT_MERGED", f"{repo}#{number}; its issues stay FIX_PUBLISHED")
    pr = {
        "repo": repo,
        "number": number,
        "url": f"https://github.com/{repo}/pull/{number}",
        "text": seen["text"],
        "merge_commit_sha": seen["merge_commit_sha"],
    }
    rows = []
    for issue_id in named_issues(seen["text"], repo):
        try:
            rows.append(settle(issue_id, pr, confirmations.get(issue_id) or {}, apply=apply))
        except SystemExit as exc:
            rows.append({"issue": issue_id, "state": "NOT_CLOSED", "reason": str(exc)})
    return {"merged_pr": pr["url"], "merge_commit": pr["merge_commit_sha"], "issues": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merged-pr", required=True, help="pull request URL")
    parser.add_argument(
        "--confirmation",
        default="",
        help="JSON object: issue id to a current-code confirmation read from the tip",
    )
    parser.add_argument("--apply", action="store_true", help="comment and close; default previews")
    parser.add_argument("--output", default="", help="default: post-merge.json in the run")
    args = parser.parse_args()
    given = read_json(Path(args.confirmation), "confirmation") if args.confirmation else {}
    if not isinstance(given, dict):
        raise refuse("INVALID_CONFIRMATION", "expected an object keyed by issue id")
    result = settle_all(args.merged_pr, given, apply=args.apply)
    dest = write_json(output_path(args.output, "post-merge.json"), result)
    print(json.dumps({**result, "output": str(dest)}))
    return 2 if any(row["state"] == "NOT_CLOSED" for row in result["issues"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
