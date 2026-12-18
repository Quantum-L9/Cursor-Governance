#!/usr/bin/env python3
"""Is this PR still open at the head I am working on? One REST read. Stdlib only.

A remediation lane that keeps testing or publishes onto a PR that merged,
closed, or moved under it wastes the run at best and pushes onto a dead branch
at worst. This is the cheap check to run first:

    pr_live.py check --repo <owner/name> --pr <n> [--head <sha>]

The read goes through ``stack_safe_merge.merged_state`` (``GET
repos/{repo}/pulls/{n}``, REST only), so ``merged``, ``state`` and the head
come from one response.

Exit codes:

    0  open, and at ``--head`` when one was given
    3  merged or closed (prints who and when, EST): stop work on that PR
    4  the head moved: re-plan
    5  the state could not be read: neither open nor closed is assumed

Offline / tests: ``L9_STACK_PROBE_FILE`` (the ``merged_state`` probe). A probe
entry that states no ``state`` or no full head sha is exit 5, never "open".
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_OPS_AUTONOMY = Path(__file__).resolve().parents[3] / "ops" / "autonomy"
if str(_OPS_AUTONOMY) not in sys.path:
    sys.path.insert(0, str(_OPS_AUTONOMY))
import stack_safe_merge  # noqa: E402

EXIT_OPEN = 0
EXIT_GONE = 3
EXIT_HEAD_MOVED = 4
EXIT_UNAVAILABLE = 5

#: Fixed UTC-5, labelled EST. Not a daylight-saving zone on purpose: the label
#: printed is always the offset applied.
EST = timezone(timedelta(hours=-5), "EST")
MIN_HEAD_PREFIX = 7


def est(timestamp: str | None) -> str:
    """``2026-12-18T15:04:05Z`` -> ``2026-12-18 10:04 AM EST``; unknown when unparseable."""
    text = str(timestamp or "").strip()
    if not text:
        return "time not reported"
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return f"time unparseable ({text})"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)  # noqa: UP017
    return moment.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")


def _unavailable(base: dict[str, Any], reason: str) -> dict[str, Any]:
    return {**base, "status": "unavailable", "exit_code": EXIT_UNAVAILABLE, "reason": reason}


def check(repo: str, pr: str | int, head: str = "") -> dict[str, Any]:
    """One observation of ``repo#pr``. Never raises; ``exit_code`` carries the verdict."""
    expected = str(head or "").strip().lower()
    base: dict[str, Any] = {"repo": repo, "pr": int(pr), "expected_head": expected or None}
    if expected and len(expected) < MIN_HEAD_PREFIX:
        return _unavailable(base, f"--head needs at least {MIN_HEAD_PREFIX} characters")
    try:
        observed = stack_safe_merge.merged_state(repo, str(pr))
    except RuntimeError as exc:
        return _unavailable(base, f"pull request state could not be read ({exc})")
    state = str(observed.get("state") or "").strip().lower()
    live_head = str(observed.get("head") or "").strip().lower()
    base["head"] = live_head or None
    if observed.get("merged"):
        return {
            **base,
            "status": "merged",
            "exit_code": EXIT_GONE,
            "by": observed.get("merged_by") or "not reported",
            "when_est": est(observed.get("merged_at")),
            "merge_commit_sha": observed.get("merge_commit_sha"),
        }
    if state == "closed":
        return {
            **base,
            "status": "closed",
            "exit_code": EXIT_GONE,
            # GET pulls/{n} names who merged, never who closed without merging.
            "by": "not reported by the pulls endpoint",
            "when_est": est(observed.get("closed_at")),
        }
    if state != "open":
        return _unavailable(
            base, f"pull request state is {state or 'absent'!r}, not open or closed"
        )
    if not live_head:
        return _unavailable(base, "the read reported no full head sha")
    if expected and not live_head.startswith(expected):
        return {**base, "status": "head_moved", "exit_code": EXIT_HEAD_MOVED}
    return {**base, "status": "open", "exit_code": EXIT_OPEN}


def render(result: dict[str, Any]) -> str:
    """One line a person can act on."""
    ref = f"{result['repo']}#{result['pr']}"
    status = result["status"]
    if status == "open":
        return f"OPEN: {ref} at {result['head']}"
    if status == "merged":
        commit = result.get("merge_commit_sha") or "merge commit not reported"
        return (
            f"MERGED: {ref} by {result['by']} at {result['when_est']} ({commit}). "
            "Stop work on this PR."
        )
    if status == "closed":
        return (
            f"CLOSED: {ref} at {result['when_est']} (closed by: {result['by']}). "
            "Stop work on this PR."
        )
    if status == "head_moved":
        return f"HEAD MOVED: {ref} is at {result['head']}, not {result['expected_head']}. Re-plan."
    return f"UNAVAILABLE: {ref}: {result['reason']}. Neither open nor closed is assumed."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check", help="one REST read of the PR's live state")
    p_check.add_argument("--repo", required=True, help="owner/name")
    p_check.add_argument("--pr", required=True, type=int)
    p_check.add_argument("--head", default="", help="the head sha this work is based on")
    p_check.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = check(args.repo, args.pr, args.head)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    else:
        stream = sys.stdout if result["exit_code"] == EXIT_OPEN else sys.stderr
        print(render(result), file=stream, flush=True)
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
