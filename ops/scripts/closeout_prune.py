#!/usr/bin/env python3
"""Sanctioned close-out deletions: a stale gate receipt, merged branches.

Routine close-out has two deletions that used to be done by hand, with a raw
``rm`` or ``git branch -D``, and were rightly refused as unreviewed
destruction. This script is the mechanical, ledgered path for both.

``receipt --workspace W``
    Removes ``W/.l9/pr/gate-failure.json`` when the failure it records names
    no failed pytest node, no failed pre-commit hook and no dirty path: an
    environment or routing block (a timed-out lane, an unreachable service)
    that pins a tree nothing in it can fix. Any other receipt -- red,
    unreadable, or of an unknown shape -- is kept unless ``--reason`` is given.
    Never touches any other file.

``branches --repo R``
    Lists local branches whose tip is an ancestor of the fetched origin default
    branch, or whose pull request merged at exactly that tip (REST
    ``gh api``), and the worktrees checked out on them. With ``--apply`` it
    removes a worktree only when clean (no tracked or untracked change), then
    deletes the branch with ``git branch -d`` (never ``-D``). Unmerged, dirty,
    current and default branches are always kept and listed with the reason.

Both default to a dry run that prints exactly what would be removed.
``--apply`` is required to delete anything, and every ``--apply`` action is
appended to ``.l9/pr/closeout-ledger.jsonl`` before (removal) or as (refusal)
it happens. A merge state that cannot be determined stays UNKNOWN and the
branch is kept.

Stdlib only; runs under ``python3 -I``.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LEDGER_SCHEMA = "l9.closeout_ledger.v1"
RECEIPT_REL = Path(".l9") / "pr" / "gate-failure.json"
LEDGER_REL = Path(".l9") / "pr" / "closeout-ledger.jsonl"
RED_FIELDS = ("failed_nodes", "failed_hooks", "dirty_paths")
GITHUB_REMOTE = re.compile(r"github\.com[:/](?P<slug>[^/\s]+/[^/\s]+?)(?:\.git)?/?$")


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def append_ledger(ledger: Path, entry: dict[str, Any]) -> None:
    """Append one JSON line. Raises on failure so no action runs unrecorded."""
    record = {"schema": LEDGER_SCHEMA, "at": utc_now(), **entry}
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


# ---------------------------------------------------------------------------
# receipt
# ---------------------------------------------------------------------------


def classify_receipt(raw: bytes) -> tuple[str, str]:
    """Return (verdict, detail): verdict is ``environment``, ``red`` or ``unknown``.

    ``environment`` needs every red field present as an empty list. A field that
    is missing or not a list is not proof of emptiness, so it is ``unknown``.
    """
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return "unknown", f"receipt is not valid JSON ({exc.__class__.__name__})"
    if not isinstance(doc, dict):
        return "unknown", "receipt is not a JSON object"
    named: list[str] = []
    for field in RED_FIELDS:
        value = doc.get(field)
        if not isinstance(value, list):
            return "unknown", f"receipt field {field!r} is missing or not a list"
        if value:
            named.append(f"{field}={json.dumps(value)}")
    if named:
        return "red", "; ".join(named)
    failure_class = doc.get("failure_class", "")
    return "environment", f"no failed node, hook or dirty path (failure_class={failure_class!r})"


def cmd_receipt(args: argparse.Namespace) -> int:
    workspace = Path(args.workspace).expanduser().resolve()
    receipt = workspace / RECEIPT_REL
    ledger = workspace / LEDGER_REL
    reason = args.reason
    if reason is not None and not reason.strip():
        print("FAIL: --reason must not be empty", file=sys.stderr)
        return 2
    if not receipt.is_file():
        print(f"OK: no gate receipt at {receipt}")
        return 0
    raw = receipt.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    verdict, detail = classify_receipt(raw)
    removable = verdict == "environment" or reason is not None
    basis = "environment block" if verdict == "environment" else f"{verdict} receipt"
    if not args.apply:
        word = "WOULD REMOVE" if removable else "KEEP"
        why = basis if reason is None else f"{basis}, reason: {reason}"
        print(f"{word}: {receipt} ({why}; {detail}; sha256={digest})")
        if not removable:
            print("  pass --reason '<text>' to remove it anyway; the reason is ledgered")
        print("DRY RUN: nothing removed; pass --apply to act")
        return 0
    entry: dict[str, Any] = {
        "kind": "receipt",
        "workspace": str(workspace),
        "path": str(receipt),
        "sha256": digest,
        "verdict": verdict,
        "detail": detail,
    }
    if reason is not None:
        entry["reason"] = reason
    if not removable:
        append_ledger(ledger, {**entry, "action": "refused"})
        print(f"REFUSED: {receipt} is a {verdict} receipt ({detail}); pass --reason to remove it")
        return 1
    if receipt.read_bytes() != raw:
        print(f"FAIL: {receipt} changed while being evaluated; nothing removed", file=sys.stderr)
        return 1
    append_ledger(ledger, {**entry, "action": "removed"})
    receipt.unlink()
    print(f"REMOVED: {receipt} ({basis}; sha256={digest}); ledger {ledger}")
    return 0


# ---------------------------------------------------------------------------
# branches
# ---------------------------------------------------------------------------


def git(repo: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *argv],
        capture_output=True,
        text=True,
        check=False,
    )


def git_out(repo: Path, *argv: str) -> str:
    proc = git(repo, *argv)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def default_branch(repo: Path) -> str:
    head = git_out(repo, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if head.startswith("origin/"):
        return head.removeprefix("origin/")
    for name in ("main", "master"):
        if (
            git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}").returncode
            == 0
        ):
            return name
    return ""


def worktrees(repo: Path) -> list[dict[str, Any]]:
    """Parse ``git worktree list --porcelain``; the first entry is the main one."""
    rows: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    for line in git_out(repo, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if current:
                rows.append(current)
            current = {}
            continue
        key, _, value = line.partition(" ")
        if key == "worktree":
            current = {"path": value, "main": not rows}
        elif key == "branch":
            current["branch"] = value.removeprefix("refs/heads/")
        elif key in ("locked", "prunable", "bare", "detached"):
            current[key] = value or True
    return rows


def worktree_dirt(path: str) -> str:
    """Empty string when the worktree is clean; otherwise why it is not."""
    if not Path(path).is_dir():
        return "worktree directory is missing (run `git worktree prune`)"
    proc = git(Path(path), "status", "--porcelain", "--untracked-files=all")
    if proc.returncode != 0:
        return f"git status failed: {proc.stderr.strip() or proc.returncode}"
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if lines:
        return f"worktree has {len(lines)} tracked or untracked change(s)"
    return ""


def github_slug(repo: Path, override: str) -> str:
    if override:
        return override
    match = GITHUB_REMOTE.search(git_out(repo, "remote", "get-url", "origin"))
    return match.group("slug") if match else ""


def pr_merged_at_tip(slug: str, branch: str, tip: str) -> tuple[bool | None, str]:
    """(merged?, detail) from REST pulls; None means the state is UNKNOWN."""
    owner = slug.split("/", 1)[0]
    try:
        proc = subprocess.run(
            [
                "gh",
                "api",
                "-X",
                "GET",
                f"repos/{slug}/pulls",
                "-f",
                "state=closed",
                "-f",
                f"head={owner}:{branch}",
                "-f",
                "per_page=100",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"merge state UNKNOWN: gh api unavailable ({exc.__class__.__name__})"
    if proc.returncode != 0:
        return None, f"merge state UNKNOWN: gh api failed ({proc.stderr.strip()[:200]})"
    try:
        pulls = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return None, "merge state UNKNOWN: gh api returned non-JSON"
    if not isinstance(pulls, list):
        return None, "merge state UNKNOWN: gh api returned an unexpected shape"
    merged = [p for p in pulls if isinstance(p, dict) and p.get("merged_at")]
    for pull in merged:
        if (pull.get("head") or {}).get("sha") == tip:
            return True, f"PR #{pull.get('number')} merged at this tip"
    if merged:
        numbers = ", ".join(f"#{p.get('number')}" for p in merged)
        return False, f"PR {numbers} merged, but the local tip has commits beyond its head"
    return False, "no merged PR for this branch"


def git_d_target(repo: Path, branch: str) -> tuple[str, bool]:
    """Mirror `git branch -d`: merged into its upstream if set, else into HEAD."""
    upstream = git_out(
        repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{branch}@{{upstream}}"
    )
    target = upstream or "HEAD"
    ok = git(repo, "merge-base", "--is-ancestor", f"refs/heads/{branch}", target).returncode == 0
    return target, ok


def worktree_blockers(trees: list[dict[str, Any]]) -> list[str]:
    blocked: list[str] = []
    for tree in trees:
        if tree.get("locked"):
            blocked.append(f"{tree['path']}: worktree is locked")
            continue
        dirt = worktree_dirt(tree["path"])
        if dirt:
            blocked.append(f"{tree['path']}: {dirt}")
    return blocked


def plan_branches(repo: Path, args: argparse.Namespace) -> dict[str, Any]:
    default = default_branch(repo)
    if not default:
        raise SystemExit(
            "FAIL: cannot resolve origin's default branch (no origin/HEAD, main or master)"
        )
    fetch_note = ""
    if not args.no_fetch:
        fetched = git(repo, "fetch", "--quiet", "origin", default)
        if fetched.returncode != 0:
            fetch_note = f"fetch of origin/{default} failed; judged against the last fetched tip"
    base = f"refs/remotes/origin/{default}"
    current = git_out(repo, "symbolic-ref", "--quiet", "--short", "HEAD")
    trees = worktrees(repo)
    slug = "" if args.no_pr_lookup else github_slug(repo, args.github_repo)
    refs = git_out(repo, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads")
    plan: list[dict[str, Any]] = []
    for line in refs.splitlines():
        branch, _, tip = line.partition(" ")
        if args.pattern and not any(fnmatch.fnmatchcase(branch, pat) for pat in args.pattern):
            continue
        on = [t for t in trees if t.get("branch") == branch]
        row: dict[str, Any] = {"branch": branch, "tip": tip, "worktrees": [t["path"] for t in on]}
        plan.append(row)
        if branch == default:
            row.update(action="keep", reason=f"default branch ({default})")
            continue
        if branch == current:
            row.update(action="keep", reason="current branch of the repository checkout")
            continue
        main_tree = [t for t in on if t.get("main")]
        if main_tree:
            row.update(
                action="keep", reason=f"checked out in the main worktree {main_tree[0]['path']}"
            )
            continue
        if git(repo, "merge-base", "--is-ancestor", tip, base).returncode == 0:
            row["merged"] = f"tip is an ancestor of origin/{default}"
        elif slug:
            merged, detail = pr_merged_at_tip(slug, branch, tip)
            if not merged:
                row.update(action="keep", reason=detail)
                continue
            row["merged"] = detail
        else:
            row.update(action="keep", reason=f"not merged into origin/{default} (no PR lookup)")
            continue
        blocked = worktree_blockers(on)
        if blocked:
            row.update(action="keep", reason="; ".join(blocked))
            continue
        target, accepted = git_d_target(repo, branch)
        if not accepted:
            row.update(
                action="keep",
                reason=f"merged, but `git branch -d` would refuse: tip not merged into {target}",
            )
            continue
        row.update(action="delete", reason=row["merged"])
    return {"repo": str(repo), "default": default, "fetch_note": fetch_note, "branches": plan}


def apply_branches(repo: Path, plan: dict[str, Any], ledger: Path) -> int:
    failures = 0
    for row in plan["branches"]:
        if row["action"] != "delete":
            continue
        base_entry = {
            "kind": "branch",
            "repo": str(repo),
            "branch": row["branch"],
            "tip": row["tip"],
        }
        removed_all = True
        for path in row["worktrees"]:
            dirt = worktree_dirt(path)
            entry = {**base_entry, "kind": "worktree", "path": path}
            if dirt:
                append_ledger(ledger, {**entry, "action": "refused", "detail": dirt})
                row.update(action="keep", reason=f"{path}: {dirt}")
                removed_all = False
                break
            append_ledger(ledger, {**entry, "action": "removed", "detail": "clean worktree"})
            proc = git(repo, "worktree", "remove", path)
            if proc.returncode != 0:
                append_ledger(ledger, {**entry, "action": "failed", "detail": proc.stderr.strip()})
                row.update(
                    action="keep", reason=f"git worktree remove failed: {proc.stderr.strip()}"
                )
                removed_all = False
                break
        if not removed_all:
            failures += 1
            continue
        append_ledger(ledger, {**base_entry, "action": "deleted", "detail": row["reason"]})
        proc = git(repo, "branch", "-d", row["branch"])
        if proc.returncode != 0:
            append_ledger(ledger, {**base_entry, "action": "failed", "detail": proc.stderr.strip()})
            row.update(action="keep", reason=f"git branch -d refused: {proc.stderr.strip()}")
            failures += 1
            continue
        row["action"] = "deleted"
    return failures


def render(plan: dict[str, Any], applied: bool) -> None:
    if plan["fetch_note"]:
        print(f"WARN: {plan['fetch_note']}")
    verbs = {"delete": "WOULD DELETE", "deleted": "DELETED", "keep": "KEEP"}
    for row in plan["branches"]:
        print(f"{verbs[row['action']]}: {row['branch']} @ {row['tip'][:12]} ({row['reason']})")
        for path in row["worktrees"]:
            if row["action"] == "delete":
                print(f"  WOULD REMOVE worktree: {path}")
            elif row["action"] == "deleted":
                print(f"  REMOVED worktree: {path}")
            else:
                print(f"  worktree kept: {path}")
    if not applied:
        print("DRY RUN: nothing removed; pass --apply to act")


def cmd_branches(args: argparse.Namespace) -> int:
    repo_arg = Path(args.repo).expanduser().resolve()
    top = git_out(repo_arg, "rev-parse", "--show-toplevel")
    if not top:
        print(f"FAIL: {repo_arg} is not a git repository", file=sys.stderr)
        return 2
    repo = Path(top)
    ledger = repo / LEDGER_REL
    plan = plan_branches(repo, args)
    failures = apply_branches(repo, plan, ledger) if args.apply else 0
    if args.json:
        print(json.dumps({**plan, "applied": bool(args.apply), "ledger": str(ledger)}, indent=2))
    else:
        render(plan, bool(args.apply))
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n", 1)[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    receipt = sub.add_parser("receipt", help="remove an environment-block gate receipt")
    receipt.add_argument("--workspace", default=os.environ.get("WS") or ".")
    receipt.add_argument(
        "--reason", default=None, help="remove a non-environment receipt; ledgered"
    )
    receipt.add_argument("--apply", action="store_true")
    receipt.set_defaults(func=cmd_receipt)

    branches = sub.add_parser("branches", help="delete merged branches and their clean worktrees")
    branches.add_argument("--repo", default=os.environ.get("WS") or ".")
    branches.add_argument("--apply", action="store_true")
    branches.add_argument(
        "--pattern", action="append", default=[], help="only branches matching this glob"
    )
    branches.add_argument(
        "--github-repo", default="", help="OWNER/NAME for the PR lookup (default: origin)"
    )
    branches.add_argument("--no-pr-lookup", action="store_true", help="judge by ancestry only")
    branches.add_argument(
        "--no-fetch", action="store_true", help="do not fetch the origin default branch"
    )
    branches.add_argument("--json", action="store_true")
    branches.set_defaults(func=cmd_branches)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
