#!/usr/bin/env python3
"""Branch inventory against origin: is this checkout safe to archive? (ARCHIVE-CHECK).

The CTO archive sweep ("archive idle agents whose work is pushed") trusted the host's
``unpushed_work`` flag, and that flag counts a merged local branch whose remote was deleted
as unpushed: a false positive (confirmed on session_01X2K62GCmude1UGE8b6cdPV). This module
replaces it with an inventory a child runs in its own checkout:

* origin's refs are mirrored with ``git fetch --prune`` into a private namespace
  (``refs/l9/inventory/origin/*``), so a cloud clone's single-branch refspec, a deleted
  upstream or a stale ``refs/remotes/origin/*`` cannot decide the answer;
* a branch, or a worktree's detached HEAD, with commits reachable from no origin ref is
  UNPUSHED; one whose upstream is gone is CLEAN only when its tip is reachable from an
  origin ref (merged into the default branch, or carried by another branch);
* uncommitted tracked changes are DIRTY;
* untracked files are listed and never block (scratch).

``clean`` is true only when every branch and worktree is CLEAN and origin was read. An
unreachable origin leaves ``clean`` false with ``origin.status`` UNKNOWN: fail closed on
the decision. The report is deterministic: sorted, no clock, no host state.

Residual, stated rather than hidden: a squash merge leaves the branch's commits reachable
from no origin ref, so a squash-merged branch whose remote was deleted reads UNPUSHED.
That errs toward keeping a session, never toward archiving unpushed work.

Exit codes: 0 clean, 1 not clean, 2 the inventory could not run.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

SCHEMA = "l9.branch-inventory/v1"
NAMESPACE = "refs/l9/inventory/origin"
FETCH_TIMEOUT_S = 120
GIT_TIMEOUT_S = 30
CLEAN, UNPUSHED, DIRTY = "CLEAN", "UNPUSHED", "DIRTY"


class InventoryError(RuntimeError):
    """The inventory could not be taken (not a repository, git missing)."""


def _git(root: Path, *args: str, timeout: int = GIT_TIMEOUT_S) -> tuple[int, str]:
    try:
        done = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 124, str(exc)
    return done.returncode, done.stdout if done.returncode == 0 else done.stderr


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def mirror_origin(root: Path) -> dict[str, Any]:
    """Mirror origin's branches into ``NAMESPACE``; UNKNOWN when origin cannot be read."""
    code, url = _git(root, "remote", "get-url", "origin")
    if code != 0:
        return {"status": "ABSENT", "refs": 0, "detail": "no origin remote"}
    code, out = _git(
        root,
        "fetch",
        "--quiet",
        "--no-tags",
        "--prune",
        "origin",
        f"+refs/heads/*:{NAMESPACE}/*",
        timeout=FETCH_TIMEOUT_S,
    )
    if code != 0:
        return {"status": "UNKNOWN", "refs": 0, "detail": out.strip()[:500]}
    code, refs = _git(root, "for-each-ref", "--format=%(refname)", f"{NAMESPACE}/")
    count = len(_lines(refs)) if code == 0 else 0
    return {"status": "READ", "refs": count, "detail": ""}


def unpushed_commits(root: Path, tip: str) -> list[str]:
    """Commits reachable from ``tip`` and from no mirrored origin ref, oldest first."""
    code, out = _git(root, "rev-list", "--reverse", tip, "--not", f"--glob={NAMESPACE}/*")
    if code != 0:
        raise InventoryError(f"git rev-list {tip}: {out.strip()}")
    return _lines(out)


def _upstream_state(root: Path, branch: str) -> str:
    """``tracking`` when the configured upstream still exists on origin, ``gone`` when it
    was configured and origin no longer carries it, ``none`` when never configured."""
    code, remote = _git(root, "config", "--get", f"branch.{branch}.remote")
    if code != 0 or not remote.strip():
        return "none"
    code, merge = _git(root, "config", "--get", f"branch.{branch}.merge")
    name = merge.strip().removeprefix("refs/heads/") if code == 0 else branch
    code, _ = _git(root, "rev-parse", "--verify", "--quiet", f"{NAMESPACE}/{name}")
    return "tracking" if code == 0 else "gone"


def branch_entries(root: Path, origin_read: bool) -> list[dict[str, Any]]:
    code, out = _git(
        root, "for-each-ref", "--format=%(refname:short)\t%(objectname)", "refs/heads/"
    )
    if code != 0:
        raise InventoryError(f"git for-each-ref: {out.strip()}")
    entries = []
    for line in sorted(_lines(out)):
        name, tip = line.split("\t", 1)
        entry: dict[str, Any] = {
            "branch": name,
            "tip": tip,
            "upstream": _upstream_state(root, name) if origin_read else "unknown",
        }
        if origin_read:
            commits = unpushed_commits(root, tip)
            entry["status"] = UNPUSHED if commits else CLEAN
            entry["unpushed_commits"] = commits
        else:
            entry["status"] = "UNKNOWN"
            entry["unpushed_commits"] = []
        entries.append(entry)
    return entries


def _worktrees(root: Path) -> list[dict[str, str]]:
    code, out = _git(root, "worktree", "list", "--porcelain")
    if code != 0:
        raise InventoryError(f"git worktree list: {out.strip()}")
    found: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in out.splitlines() + [""]:
        if not line.strip():
            if current.get("worktree"):
                found.append(current)
            current = {}
            continue
        key, _, value = line.partition(" ")
        current[key] = value
    return found


def worktree_entries(root: Path, origin_read: bool) -> list[dict[str, Any]]:
    entries = []
    for tree in sorted(_worktrees(root), key=lambda item: item["worktree"]):
        path = Path(tree["worktree"])
        entry: dict[str, Any] = {
            "path": str(path),
            "branch": tree.get("branch", "").removeprefix("refs/heads/") or None,
            "head": tree.get("HEAD") or None,
        }
        if "bare" in tree or "prunable" in tree or not path.is_dir():
            entry.update(status=CLEAN, dirty=[], untracked=[], note="bare or missing")
            entries.append(entry)
            continue
        code, out = _git(path, "status", "--porcelain=v1", "-z", "--untracked-files=all")
        if code != 0:
            raise InventoryError(f"git status in {path}: {out.strip()}")
        dirty, untracked = [], []
        records = iter(item for item in out.split("\0") if item)
        for record in records:
            code_xy, path_name = record[:2], record[3:]
            if code_xy == "??":
                untracked.append(path_name)
            elif code_xy != "!!":
                dirty.append(path_name)
            if "R" in code_xy or "C" in code_xy:
                next(records, None)  # the rename/copy source path follows as its own field
        entry["dirty"] = sorted(dirty)
        entry["untracked"] = sorted(untracked)
        detached = entry["branch"] is None and entry["head"]
        commits = unpushed_commits(path, entry["head"]) if detached and origin_read else []
        entry["unpushed_commits"] = commits
        if dirty:
            entry["status"] = DIRTY
        elif commits:
            entry["status"] = UNPUSHED
        elif detached and not origin_read:
            entry["status"] = "UNKNOWN"
        else:
            entry["status"] = CLEAN
        entries.append(entry)
    return entries


def inventory(root: Path, *, fetch: bool = True) -> dict[str, Any]:
    """The deterministic inventory of ``root``'s branches and worktrees against origin."""
    code, top = _git(root, "rev-parse", "--show-toplevel")
    if code != 0:
        raise InventoryError(f"{root} is not a git repository")
    repo = Path(top.strip())
    origin = mirror_origin(repo) if fetch else {"status": "READ", "refs": None, "detail": ""}
    origin_read = origin["status"] == "READ"
    branches = branch_entries(repo, origin_read)
    trees = worktree_entries(repo, origin_read)
    blocking = sorted(
        {f"branch {b['branch']}: {b['status']}" for b in branches if b["status"] != CLEAN}
        | {f"worktree {t['path']}: {t['status']}" for t in trees if t["status"] != CLEAN}
        | ({f"origin: {origin['status']}"} if origin["status"] == "UNKNOWN" else set())
    )
    return {
        "schema": SCHEMA,
        "repository": str(repo),
        "origin": origin,
        "clean": not blocking,
        "blocking": blocking,
        "branches": branches,
        "worktrees": trees,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="branch_inventory.py",
        description="Inventory local branches and worktrees against origin (archive check).",
    )
    parser.add_argument("roots", nargs="*", type=Path, default=[Path.cwd()])
    parser.add_argument(
        "--no-fetch",
        action="store_true",
        help="trust the existing inventory mirror (tests); the default re-reads origin",
    )
    args = parser.parse_args(argv)
    reports = []
    try:
        for root in args.roots:
            reports.append(inventory(root, fetch=not args.no_fetch))
    except InventoryError as exc:
        print(json.dumps({"schema": SCHEMA, "error": str(exc)}, sort_keys=True))
        return 2
    payload: dict[str, Any] = (
        reports[0]
        if len(reports) == 1
        else {
            "schema": SCHEMA,
            "clean": all(r["clean"] for r in reports),
            "repositories": reports,
        }
    )
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
