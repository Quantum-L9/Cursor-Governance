#!/usr/bin/env python3
"""Is an open pull request in its base's merge queue? One command, live evidence (MQ-E-LIVE).

    python3 ops/autonomy/queue_membership.py --repo <owner/name> --pr <n> [--base <branch>]
    python3 ops/autonomy/queue_membership.py --repo <owner/name> --branch <head branch>

Prints one line and exits:

- 0  not queued (no open PR for the branch; not a merge-queue base in
     ops/config/merge-queue.json; no live merge_queue rule, printed as a ``WARN:`` line;
     or, under a live rule, no merge-group ref and no latest ``added_to_merge_queue``);
- 20 queued (a live rule and this PR's ``gh-readonly-queue/<base>/pr-<n>-`` ref, or a latest
     timeline add);
- 21 the PR or its base could not be read; 22 the queue file; 23 the live rule; 24 the refs;
     25 the timeline. Unknown is never "not queued".

``make pr`` (``ops/scripts/open_pr_after_gate.sh``), the execution gate
(``ops/autonomy/local_execution_gate.py``) and the auditor all run this command before a push
to a PR branch. The implementation is ``stack_safe_merge.queue_membership``; this entry only
parses arguments, so it is a read, not a merge transport. It reads; it never pushes, enqueues,
dequeues or merges.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import stack_safe_merge  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--pr", default="", help="the pull request number")
    target.add_argument("--branch", default="", help="the head branch of an open PR")
    parser.add_argument("--base", default="", help="the PR's base (saves one read)")
    args = parser.parse_args(argv)
    code, line = stack_safe_merge.queue_membership(
        args.repo, pr=args.pr, branch=args.branch, base=args.base
    )
    print(" ".join(line.split()))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
