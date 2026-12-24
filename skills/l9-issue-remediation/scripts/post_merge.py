#!/usr/bin/env python3
"""After a merge: confirm the fix at the default-branch tip and settle each issue.

``FIX_PUBLISHED`` ends here. Only an issue the merged pull request names with a closing
keyword is a candidate; ``Refs`` never closes anything, and neither does a keyword in
code, an HTML comment or a quote. The fix is confirmed when the merge commit is on the
default branch and every file the pull request changed still has its merged content at the
tip. A file changed since the merge proves nothing either way, so that issue needs a
``--confirmation`` record read from the code. A pull request that names no issue is
``NAMES_NO_ISSUE`` with exit 2, never an empty success.

Without ``--apply`` nothing is written. Each issue ends as one state:

- ``CLOSED``: closed now, with the evidence comment
- ``CLOSED_AT_MERGE``: GitHub closed it at merge; the evidence comment is added
- ``WOULD_CLOSE``: confirmed, preview only
- ``AWAITING_PUBLISHER_CLOSE``: bot-managed; its publisher closes it
- ``LEFT_ALONE``: closed as not planned or duplicate, or reopened after the merge;
  neither commented on nor closed, whatever a confirmation says
- ``LEFT_OPEN``: only referenced, so not read and not touched
- ``NOT_CLOSED``: with the reason; a standing tracker or a pull request always ends here

``converge_run.py --post-merge`` reads the result; it is the only way to a FIXED row.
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
from pack_io import (  # noqa: E402
    gh_api,
    gh_pages,
    output_path,
    read_json,
    refuse,
    require_valid,
    write_json,
)

_NAMES_ISSUE = re.compile(
    r"(?i)\b(fix(?:e[sd])?|close[sd]?|resolve[sd]?|refs):?[ \t]+"
    r"(?:https://github\.com/([\w.-]+/[\w.-]+)/issues/|([\w.-]+/[\w.-]+)?#)(\d+)"
)
# What GitHub does not act on: a code fence, an HTML comment, a code span, a quoted line.
# One alternation, so whichever opens first swallows the others up to its own end.
_NOT_PROSE = re.compile(
    r"^ {0,3}(`{3,}|~{3,})[^`\n]*(?:\n(?!^ {0,3}\1[`~]*[ \t]*$)[^\n]*)*(?:\n[^\n]*)?"
    r"|<!--.*?(?:-->|\Z)"
    r"|(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\2(?!`)"
    r"|^ {0,3}>[^\n]*",
    re.MULTILINE | re.DOTALL,
)

RESULT_SCHEMA = "l9.issue-remediation.post-merge/v1"


def named_issues(parts: list[str], repo: str) -> tuple[list[str], list[str]]:
    """Issues the pull request closes, and those it only references, as ``owner/repo#n``.

    ``parts`` are its title, body and commit messages, each read on its own. The title
    counts because it becomes the message of the merge commit.
    """
    closing: dict[str, None] = {}
    referenced: dict[str, None] = {}
    for part in parts:
        for keyword, url, slug, number in _NAMES_ISSUE.findall(_NOT_PROSE.sub("|", part)):
            group = referenced if keyword.lower() == "refs" else closing
            group[f"{url or slug or repo}#{number}"] = None
    return list(closing), [issue_id for issue_id in referenced if issue_id not in closing]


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


def reopened_after(repo: str, number: str, merged_at: str) -> bool:
    """Whether the issue was last reopened after the merge; unknown counts as after."""
    times = [
        str(event.get("created_at") or "")
        for event in gh_pages(f"repos/{repo}/issues/{number}/events")
        if event.get("event") == "reopened"
    ]
    return not all(times) or max(times, default="~") > merged_at


def settle(issue_id: str, pr: dict, given: dict, *, apply: bool) -> dict:
    """Settle one named issue. Raises SystemExit with the reason it stays as it is."""
    repo, _, number = issue_id.rpartition("#")
    owner, _, name = repo.partition("/")
    live = close._reread_issue(owner, name, int(number))
    try:
        close.refuse_unclosable(issue_id, live)
    except SystemExit as exc:
        if "BLOCKED: BOT_MANAGED:" in str(exc):
            return {"issue": issue_id, "state": "AWAITING_PUBLISHER_CLOSE"}
        raise
    why = str(live.get("state_reason") or "")
    left = ""
    if str(live["state"]).lower() == "closed" and why in {"not_planned", "duplicate"}:
        left = f"CLOSED_AS_{why.upper()}"
    elif why == "reopened" and reopened_after(repo, number, pr["merged_at"]):
        left = "REOPENED_AFTER_MERGE"
    if left:
        return {"issue": issue_id, "state": "LEFT_ALONE", "reason": left}
    text = close.observe_issue_text(owner, name, int(number))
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
        "merged_at": seen["merged_at"],
    }
    closing, referenced = named_issues(seen["parts"], repo)
    rows = [{"issue": issue_id, "state": "LEFT_OPEN"} for issue_id in referenced]
    for issue_id in closing:
        try:
            rows.append(settle(issue_id, pr, confirmations.get(issue_id) or {}, apply=apply))
        except SystemExit as exc:
            rows.append({"issue": issue_id, "state": "NOT_CLOSED", "reason": str(exc)})
    return {
        "schema": RESULT_SCHEMA,
        "outcome": "SETTLED" if rows else "NAMES_NO_ISSUE",
        "merged_pr": pr["url"],
        "merge_commit": pr["merge_commit_sha"],
        "issues": rows,
    }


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
    result = require_valid(
        settle_all(args.merged_pr, given, apply=args.apply), "post-merge", "result"
    )
    dest = write_json(output_path(args.output, "post-merge.json"), result)
    print(json.dumps({**result, "output": str(dest)}))
    unsettled = any(row["state"] == "NOT_CLOSED" for row in result["issues"])
    return 2 if unsettled or result["outcome"] == "NAMES_NO_ISSUE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
