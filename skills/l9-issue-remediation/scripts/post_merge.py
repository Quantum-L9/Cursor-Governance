#!/usr/bin/env python3
"""After a merge: confirm the fix at the default-branch tip and settle the run's issues.

``FIX_PUBLISHED`` ends here. The run's own record, ``--actions``, says which issues a merged
pull request fixes. Its text can only narrow that set: a recorded issue closes when the pull
request also names it with a closing keyword, and an issue it names without a record is
``NAMED_ONLY``. The fix is confirmed when the merge commit is on the default branch and every
file the pull request changed still has its merged content at the tip. A file changed since
the merge proves nothing either way, and neither do the files of a pull request that only
names an issue fixed earlier (``already_fixed``). Those issues need a ``--confirmation``
record read from the code.

Without ``--apply`` nothing is written. Each issue ends as one state:

- ``CLOSED``: closed now, with the evidence comment
- ``CLOSED_AT_MERGE``: GitHub closed it at merge; the evidence comment is added
- ``WOULD_CLOSE``: confirmed, preview only
- ``AWAITING_PUBLISHER_CLOSE``: bot-managed; its publisher closes it
- ``LEFT_ALONE``: closed as not planned or duplicate, or reopened after the merge;
  neither commented on nor closed, whatever a confirmation says
- ``NAMED_ONLY``: the run has no record of it, so it is not read and not touched
- ``NOT_CLOSED``: with the reason

A pull request the run did not record exits 2 as ``NOTHING_RECORDED``, or as
``NAMES_NO_ISSUE`` when it names none either. ``converge_run.py --post-merge`` reads the
result; it is the only way to a FIXED row.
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
    load_valid,
    output_path,
    pr_ref,
    read_json,
    refuse,
    require_valid,
    write_json,
)

_NAMES_ISSUE = re.compile(
    r"(?i)\b(fix(?:e[sd])?|close[sd]?|resolve[sd]?|refs):?[ \t]+"
    r"(?:https://github\.com/([\w.-]+/[\w.-]+)/issues/|([\w.-]+/[\w.-]+)?#)(\d+)"
)


RESULT_SCHEMA = "l9.issue-remediation.post-merge/v1"


def named_issues(text: str, repo: str) -> dict[str, bool]:
    """Every issue the pull request names, and whether with a closing keyword."""
    named: dict[str, bool] = {}
    for keyword, url, slug, number in _NAMES_ISSUE.findall(text):
        issue_id = f"{url or slug or repo}#{number}".lower()
        named[issue_id] = named.get(issue_id, False) or keyword.lower() != "refs"
    return named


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


#: What a refusal of the closing guard means here; any other one is NOT_CLOSED.
_REFUSED_AS = {
    "BOT_MANAGED": "AWAITING_PUBLISHER_CLOSE",
    "REOPENED_AFTER_MERGE": "LEFT_ALONE",
    "CLOSED_AS_NOT_PLANNED": "LEFT_ALONE",
    "CLOSED_AS_DUPLICATE": "LEFT_ALONE",
}


def settle(issue_id: str, pr: dict, given: dict, *, apply: bool) -> dict:
    """Settle one recorded issue. Raises SystemExit with the reason it stays as it is."""
    repo, _, number = issue_id.rpartition("#")
    owner, _, name = repo.partition("/")
    live = close._reread_issue(owner, name, int(number))
    close.refuse_unclosable(issue_id, live, pr["merged_at"])
    if not pr["named"].get(issue_id.lower()):
        raise refuse("NOT_NAMED", "the pull request has no closing keyword for it")
    if pr["record"][issue_id].get("already_fixed") and not given:
        # Its files say nothing about a fix that was there before it.
        raise refuse("CONFIRMATION_REQUIRED", "fixed before this pull request; read the tip")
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
    done = close.close_with_evidence(owner, name, int(number), body, pr["merged_at"])
    return {
        **row,
        "state": "CLOSED_AT_MERGE" if done.get("idempotent") else "CLOSED",
        "comment": done["comment"],
    }


def settle_all(pr_url: str, record: dict, confirmations: dict, *, apply: bool) -> dict:
    repo, number = pr_ref(pr_url)
    url = f"https://github.com/{repo}/pull/{number}"
    seen = close.observe_merged_pr(url, f"{repo}#0")
    if not seen["merged"]:
        raise refuse("NOT_MERGED", f"{repo}#{number}; its issues stay FIX_PUBLISHED")
    pr = {
        "repo": repo,
        "number": number,
        "url": url,
        "text": seen["text"],
        "named": named_issues(seen["text"], repo),
        "merge_commit_sha": seen["merge_commit_sha"],
        "merged_at": seen["merged_at"],
        "record": record,
    }
    mine = [
        row_id
        for row_id, done in record.items()
        if done.get("landed_pr") and pr_ref(done["landed_pr"].lower()) == (repo.lower(), number)
    ]
    rows = []
    # A finding or a unit is not an issue: its row stays FIX_PUBLISHED until re-verified.
    for issue_id in (row_id for row_id in mine if re.fullmatch(r"[^#]+#[0-9]+", row_id)):
        try:
            rows.append(settle(issue_id, pr, confirmations.get(issue_id) or {}, apply=apply))
        except SystemExit as exc:
            code = str(exc).removeprefix("BLOCKED: ").partition(":")[0]
            state = _REFUSED_AS.get(code, "NOT_CLOSED")
            reason = str(exc) if state == "NOT_CLOSED" else code
            rows.append({"issue": issue_id, "state": state, "reason": reason})
    recorded = {row_id.lower() for row_id in mine}
    rows += [
        {"issue": issue_id, "state": "NAMED_ONLY"}
        for issue_id in pr["named"]
        if issue_id not in recorded
    ]
    return {
        "schema": RESULT_SCHEMA,
        "outcome": "SETTLED" if mine else ("NOTHING_RECORDED" if rows else "NAMES_NO_ISSUE"),
        "merged_pr": pr["url"],
        "merge_commit": pr["merge_commit_sha"],
        "issues": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merged-pr", required=True, help="pull request URL")
    parser.add_argument(
        "--actions", required=True, help="the run's record; matches schemas/actions.schema.json"
    )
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
    record = load_valid(Path(args.actions), "actions")
    result = require_valid(
        settle_all(args.merged_pr, record, given, apply=args.apply), "post-merge", "result"
    )
    dest = write_json(output_path(args.output, "post-merge.json"), result)
    print(json.dumps({**result, "output": str(dest)}))
    unsettled = any(row["state"] == "NOT_CLOSED" for row in result["issues"])
    return 2 if unsettled or result["outcome"] != "SETTLED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
