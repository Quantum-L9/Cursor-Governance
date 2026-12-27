#!/usr/bin/env python3
"""Answer the handoff of l9-issue-remediation, item by item. Read-only.

Input: ``pr-handoff.json`` (skills/l9-issue-remediation/schemas/pr-handoff.schema.json).
Output: ``pr-handoff.receipt.json`` beside it (pr-handoff-receipt.schema.json).

- ``corrective_pr``: ACCEPTED when the pull request is open at the handed head, with the
  audit state of that head and the fleet command; MERGED when it already landed.
- ``workflow_defect``: ACCEPTED when every named file may be patched and is unchanged
  since the inspected tip, with a work order: where the fix lands and what it must carry.

REFUSED names why (``PR_CLOSED``, ``STALE_HEAD``, ``PROTECTED_PATH``, ``STALE_PATH``) and
UNREAD means GitHub did not answer. Exit 0 only when nothing is REFUSED or UNREAD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ISSUE_PACK = _HERE.parents[1] / "l9-issue-remediation" / "scripts"
for _path in (_ISSUE_PACK, _HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from pack_io import gh_api, load_valid, output_path, require_valid, write_json  # noqa: E402
from pr_landing import (  # noqa: E402
    decide_landing,
    open_pull_requests,
    publish_command,
    session_role,
)
from protocol import may_patch  # noqa: E402
from require_audit import bind  # noqa: E402

RECEIPT_SCHEMA = "l9.pr-remediation.issue-handoff-receipt/v1"
_FLEET = _HERE.parents[2] / "ops" / "autonomy" / "pr_fleet.py"
_POST_MERGE = _ISSUE_PACK / "post_merge.py"


def _answer(item: dict, state: str, revision: str, reason: str, next_step: str = "") -> dict:
    return {
        "id": item["id"],
        "state": state,
        "revision": revision,
        "reason": reason,
        "next": next_step,
    }


def accept_corrective_pr(item: dict) -> dict:
    live = gh_api(f"repos/{item['repo']}/pulls/{item['pr']}")
    head = str((live.get("head") or {}).get("sha") or "")
    url = f"https://github.com/{item['repo']}/pull/{item['pr']}"
    if live.get("merged_at"):
        step = f"python3 {_POST_MERGE} --merged-pr {url}"
        return _answer(item, "MERGED", head, "already merged; settle its issues", step)
    if str(live.get("state") or "") != "open":
        return _answer(item, "REFUSED", head, "PR_CLOSED: closed without a merge")
    if head != item["head_sha"]:
        return _answer(item, "REFUSED", head, f"STALE_HEAD: handed {item['head_sha']}")
    audit = str(bind(repo=item["repo"], heads={item["pr"]: head})["reason"])
    step = f"python3 {_FLEET} plan --repo {item['repo']} --board --json"
    return {**_answer(item, "ACCEPTED", head, "open at the handed head", step), "audit": audit}


def _content_sha(repo: str, path: str, ref: str) -> str:
    row = gh_api(f"repos/{repo}/contents/{path}?ref={ref}")
    return str(row.get("sha") or "") if isinstance(row, dict) else ""


def accept_workflow_defect(item: dict) -> dict:
    repo, inspected = item["repo"], item["tip_sha"]
    protected = [path for path in item["paths"] if not may_patch(path)]
    if protected:
        return _answer(item, "REFUSED", inspected, f"PROTECTED_PATH: {', '.join(protected)}")
    branch = str(gh_api(f"repos/{repo}").get("default_branch") or "")
    tip = str(gh_api(f"repos/{repo}/commits/{branch}").get("sha") or "")
    stale = [
        path
        for path in item["paths"]
        if tip != inspected and _content_sha(repo, path, inspected) != _content_sha(repo, path, tip)
    ]
    if stale:
        reason = f"STALE_PATH: {', '.join(stale)} changed since {inspected}; verify again"
        return _answer(item, "REFUSED", tip, reason)
    landing = decide_landing(
        item["issue"],
        open_pull_requests(repo),
        item["paths"],
        bot_managed=item["issue_reference"].startswith("Refs "),
    )
    order = {
        "repo": repo,
        "base": f"origin/{branch}",
        "action": landing["action"],
        "pull_request": landing.get("url") or "",
        "edit_paths": item["paths"],
        "observed": item["observed"],
        "pull_request_carries": item["issue_reference"],
        "publish": publish_command(session_role()),
    }
    answer = _answer(item, "ACCEPTED", inspected, "patchable and unchanged since the inspection")
    return {**answer, "next": "apply the work order on this skill's fix path", "work_order": order}


_ACCEPT = {"corrective_pr": accept_corrective_pr, "workflow_defect": accept_workflow_defect}


def accept(document: dict, digest: str) -> dict:
    """One answer per item. An unreadable item is reported, never assumed accepted."""
    answers = []
    for item in document["items"]:
        try:
            answers.append(_ACCEPT[item["kind"]](item))
        except SystemExit as exc:
            answers.append(_answer(item, "UNREAD", "", str(exc)))
    return {"schema": RECEIPT_SCHEMA, "handoff_sha256": digest, "items": answers}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--output", default="", help="default: beside --handoff")
    args = parser.parse_args(argv)
    document = load_valid(args.handoff, "pr-handoff")
    receipt = accept(document, hashlib.sha256(args.handoff.read_bytes()).hexdigest())
    require_valid(receipt, "pr-handoff-receipt", "receipt")
    name = f"{args.handoff.stem}.receipt.json"
    dest = write_json(output_path(args.output, name, beside=args.handoff.parent), receipt)
    states = {item["id"]: item["state"] for item in receipt["items"]}
    print(json.dumps({"ok": True, "receipt": str(dest), "states": states}))
    return 2 if {"REFUSED", "UNREAD"} & set(states.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
