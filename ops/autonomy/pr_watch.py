#!/usr/bin/env python3
"""Bounded live observation owner for one waiting pull request.

Watch is not recon. This helper polls live ``pr_board.py``, rewrites
``.l9/pr/board-<n>.json`` every snapshot, and exits on a bound terminal or
timeout. It never merges, pushes, edits repository files, or resolves threads.

Probe: ``L9_PR_BOARD_PROBE_FILE`` (same offline board probe) or live ``gh``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import pr_board  # noqa: E402

DEFAULT_BACKOFF_SECONDS = 5.0
DEFAULT_MAX_SNAPSHOTS = 40
WATCH_SCHEMA = "l9.pr-watch.receipt.v1"

TERMINAL_MERGE = "board_merge"
TERMINAL_RED = "required_check_red"
TERMINAL_HEAD = "head_moved"
TERMINAL_CLOSED = "pr_closed_or_merged"
TERMINAL_BLOCKED = "live_probe_unavailable"
TERMINAL_TIMEOUT = "timeout"


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _live_facts(repo: str, pr: str) -> dict[str, Any]:
    return pr_board.collect(repo, pr)


def _snapshot(repo: str, pr: str, root: Path) -> dict[str, Any]:
    facts = _live_facts(repo, pr)
    verdict = pr_board.board_for(repo, pr)
    path = pr_board.write_receipt(verdict, root)
    verdict["receipt"] = str(path)
    view = facts.get("view") if isinstance(facts.get("view"), dict) else {}
    verdict["_view"] = view
    return verdict


def _terminal_for(verdict: dict[str, Any], assigned_head: str) -> str | None:
    view = verdict.get("_view") if isinstance(verdict.get("_view"), dict) else {}
    live_head = str(verdict.get("head_sha") or view.get("headRefOid") or "").strip()
    state = str(verdict.get("pr_state") or view.get("state") or "").upper()
    merged = bool(verdict.get("merged") or view.get("merged"))
    if state in {"CLOSED", "MERGED"} or merged:
        return TERMINAL_CLOSED
    if live_head and assigned_head and live_head != assigned_head:
        return TERMINAL_HEAD
    failing = [str(item) for item in (verdict.get("failing_required") or []) if str(item)]
    if failing or str(verdict.get("board") or "") == pr_board.FIX:
        return TERMINAL_RED
    if str(verdict.get("board") or "") == pr_board.MERGE and live_head == assigned_head:
        return TERMINAL_MERGE
    reason = str(verdict.get("reason") or "")
    if "telemetry unavailable" in reason:
        return TERMINAL_BLOCKED
    return None


def watch(
    repo: str,
    pr: str,
    head_sha: str,
    *,
    root: Path | None = None,
    max_snapshots: int = DEFAULT_MAX_SNAPSHOTS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleeper: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """Poll until a bound terminal. Never merge."""
    workspace = root or Path.cwd()
    pause = sleeper or _sleep
    last: dict[str, Any] | None = None
    snapshots = 0
    delay = backoff_seconds
    while snapshots < max_snapshots:
        snapshots += 1
        try:
            last = _snapshot(repo, pr, workspace)
        except (pr_board.BoardError, RuntimeError, OSError) as exc:
            receipt = {
                "schema": WATCH_SCHEMA,
                "repo": repo,
                "pr": int(pr) if str(pr).isdigit() else pr,
                "assigned_head": head_sha,
                "head_sha": "",
                "terminal": TERMINAL_BLOCKED,
                "status": "blocked",
                "snapshots": snapshots,
                "reason": f"live probe unavailable ({exc})",
                "board": None,
            }
            return receipt
        terminal = _terminal_for(last, head_sha)
        if terminal is not None:
            status = {
                TERMINAL_MERGE: "completed",
                TERMINAL_RED: "completed",
                TERMINAL_HEAD: "blocked",
                TERMINAL_CLOSED: "completed",
                TERMINAL_BLOCKED: "blocked",
            }[terminal]
            return _result(repo, pr, head_sha, last, terminal, status, snapshots)
        if snapshots < max_snapshots:
            pause(delay)
            delay = min(delay * 1.5, 30.0)
    assert last is not None
    return _result(repo, pr, head_sha, last, TERMINAL_TIMEOUT, "partial", snapshots)


def _result(
    repo: str,
    pr: str,
    head_sha: str,
    verdict: dict[str, Any],
    terminal: str,
    status: str,
    snapshots: int,
) -> dict[str, Any]:
    board = {key: value for key, value in verdict.items() if key != "_view"}
    return {
        "schema": WATCH_SCHEMA,
        "repo": repo,
        "pr": int(pr) if str(pr).isdigit() else pr,
        "assigned_head": head_sha,
        "head_sha": str(verdict.get("head_sha") or ""),
        "terminal": terminal,
        "status": status,
        "snapshots": snapshots,
        "board": board,
        "reason": str(verdict.get("reason") or terminal),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--pr", required=True, help="pull request number")
    parser.add_argument("--head-sha", required=True, help="assigned live head SHA")
    parser.add_argument("--workspace", type=Path, default=None)
    parser.add_argument("--max-snapshots", type=int, default=DEFAULT_MAX_SNAPSHOTS)
    parser.add_argument("--backoff-seconds", type=float, default=DEFAULT_BACKOFF_SECONDS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    receipt = watch(
        args.repo,
        args.pr,
        args.head_sha,
        root=args.workspace,
        max_snapshots=args.max_snapshots,
        backoff_seconds=args.backoff_seconds,
    )
    if args.json:
        print(json.dumps(receipt, indent=2, sort_keys=True))
    else:
        print(
            f"watch={receipt['status']} terminal={receipt['terminal']} "
            f"pr={receipt['pr']} head={receipt['head_sha']}"
        )
    if receipt["status"] == "blocked":
        return 2
    if receipt["status"] == "partial":
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
