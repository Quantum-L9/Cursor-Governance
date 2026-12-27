#!/usr/bin/env python3
"""Catch a PR up to its base where GitHub needs it, parent before child. REST only.

The one owner of a branch that is behind its base (``pr_board.py`` names this script
in the ``fix`` verdict's ``owner``). It runs once after the fleet plan and before
wave 1 of a Converge run::

    catch_up.py --repo owner/name [--fleet .l9/pr/fleet.json] [--pr N ...] [--dry-run]

Every update-branch makes a new head, and every new head a new CI run. So a PR that is
only behind is left alone: its CI result stands (founder rule 2026-12-24, "avoid
duplicating CI runs PERIOD"). It is caught up only when GitHub would refuse it otherwise:

- its base requires an up-to-date head (``up_to_date_rule``: a strict ruleset that names a
  check, or GitHub reporting the PR ``behind``); or
- it conflicts with its base, which goes to its lane as ``conflicted`` without a call.

For every PR in the fleet census (``pr_fleet.py plan`` writes ``.l9/pr/fleet.json``):

1. Read the PR live (``GET pulls/{n}``): state, head sha and *base ref*, because a base
   can be retargeted mid-run.
2. Order parents before children with ``pr_fleet.stack_edges`` over the live base refs.
3. ``GET compare/{base}...{head}``; a PR with ``behind_by > 0`` is behind. Behind alone is
   not a reason: see above.
4. ``PUT pulls/{n}/update-branch`` with ``expected_head_sha`` pinned to the live head.
   The direction is always base into head: the parent's branch merges into the child,
   never a child into its parent, and never a PR into its base. A child is updated only
   after its parent's head has moved (the parent's catch-up landed).

Skipped, with the reason recorded:

- a base under a merge queue (``board=wait``: the queue rebuilds the merge group);
- a child whose parent was squash- or rebase-merged (the ``rebase --onto`` rule);
- a child whose parent's catch-up conflicted or did not land;
- a PR that is not behind, is behind a base that does not mind, or is no longer open;
- a PR that ``--pr`` does not name, when ``--pr`` is given.

A ``422`` from update-branch is ``conflicted``: that lane's first cycle item becomes
``git merge origin/<base>`` with the conflicts resolved properly (generated paths through
``ops/autonomy/regen_refresh.py``). A ``422`` naming ``expected_head_sha`` is a head that
moved under the run: skipped, re-plan.

Receipt ``.l9/pr/catch-up.json`` (``l9.pr-remediation.catch-up.v1``): ``order``,
``updated``, ``conflicted``, ``skipped`` (each with ``reason``) and ``new_heads``.
``--dry-run`` reads everything and writes the receipt but sends no ``PUT``.

No force-push, no git command, no merge transport: update-branch adds one merge commit
on top of the PR branch and rewrites no history.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[3]
_OPS_AUTONOMY = _ROOT / "ops" / "autonomy"
if str(_OPS_AUTONOMY) not in sys.path:
    sys.path.insert(0, str(_OPS_AUTONOMY))
import pr_fleet  # noqa: E402
import up_to_date_rule  # noqa: E402

SCHEMA = "l9.pr-remediation.catch-up.v1"
RECEIPT = Path(".l9") / "pr" / "catch-up.json"
GH_TIMEOUT_S = 60
#: How long a child waits for its parent's update-branch to move the parent head.
PARENT_WAIT_S = 120.0
POLL_S = 3.0
#: How long GitHub gets to compute whether a PR conflicts.
MERGEABLE_WAIT_S = 30.0


class CatchUpError(Exception):
    """The run cannot be judged (unreadable census or live state)."""


def _run_gh(argv: list[str]) -> tuple[int, str]:
    """(exit code, stdout+stderr). The test seam; REST only."""
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            argv, capture_output=True, text=True, timeout=GH_TIMEOUT_S, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, f"gh failed: {exc}"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def _get(path: str) -> Any:
    code, out = _run_gh(["gh", "api", "--method", "GET", path])
    if code != 0:
        raise CatchUpError(f"GET {path} failed: {out.strip()[:300]}")
    try:
        return json.loads(out or "null")
    except json.JSONDecodeError as exc:
        raise CatchUpError(f"GET {path} is not JSON") from exc


def live_pr(repo: str, number: int) -> dict[str, Any]:
    doc = _get(f"repos/{repo}/pulls/{number}")
    if not isinstance(doc, dict):
        raise CatchUpError(f"PR #{number} read is not an object")
    head = doc.get("head") if isinstance(doc.get("head"), dict) else {}
    base = doc.get("base") if isinstance(doc.get("base"), dict) else {}
    return {
        "number": number,
        "state": str(doc.get("state") or ""),
        "merged": bool(doc.get("merged")),
        "merge_commit_sha": str(doc.get("merge_commit_sha") or ""),
        "headRefName": str(head.get("ref") or ""),
        "headRefOid": str(head.get("sha") or ""),
        "baseRefName": str(base.get("ref") or ""),
        "mergeable": doc.get("mergeable"),
        "mergeable_state": str(doc.get("mergeable_state") or "").lower(),
    }


def settled_pr(repo: str, number: int) -> dict[str, Any]:
    """The live PR once GitHub computed ``mergeable``; None still after MERGEABLE_WAIT_S."""
    deadline = time.monotonic() + MERGEABLE_WAIT_S
    while True:
        pr = live_pr(repo, number)
        if pr["mergeable"] is not None or time.monotonic() >= deadline:
            return pr
        time.sleep(POLL_S)


def behind_by(repo: str, base: str, head: str) -> int:
    doc = _get(f"repos/{repo}/compare/{base}...{head}")
    if not isinstance(doc, dict) or not isinstance(doc.get("behind_by"), int):
        raise CatchUpError(f"compare {base}...{head[:12]} carries no behind_by")
    return int(doc["behind_by"])


def base_rules(repo: str, base: str) -> list[Any]:
    """The branch's active rules. Anything but a list is unreadable, never "no rule"."""
    rules = _get(f"repos/{repo}/rules/branches/{base}")
    if not isinstance(rules, list):
        raise CatchUpError(f"rules of {base} are not a list")
    return rules


def has_merge_queue(rules: list[Any]) -> bool:
    """Same test as ``pr_board.base_has_merge_queue`` on the branch's active rules."""
    return any(isinstance(rule, dict) and rule.get("type") == "merge_queue" for rule in rules)


def squash_merged(repo: str, pr: dict[str, Any]) -> bool:
    """A merged PR whose merge commit has one parent (squash or rebase merge)."""
    if not pr.get("merged") or not pr.get("merge_commit_sha"):
        return False
    doc = _get(f"repos/{repo}/commits/{pr['merge_commit_sha']}")
    parents = doc.get("parents") if isinstance(doc, dict) else None
    return isinstance(parents, list) and len(parents) == 1


def update_branch(repo: str, number: int, head: str) -> tuple[str, str]:
    """``("updated"|"conflicted"|"head_moved", detail)`` for one update-branch call."""
    code, out = _run_gh(
        [
            "gh",
            "api",
            "--method",
            "PUT",
            f"repos/{repo}/pulls/{number}/update-branch",
            "-f",
            f"expected_head_sha={head}",
        ]
    )
    detail = out.strip()[:300]
    if code == 0:
        return "updated", detail
    if "expected_head_sha" in out:
        return "head_moved", detail
    if "422" in out or "conflict" in out.lower():
        return "conflicted", detail
    raise CatchUpError(f"update-branch #{number} failed: {detail}")


def wait_for_move(repo: str, number: int, old_head: str, timeout: float) -> str:
    """The new head once it differs from ``old_head``; empty after ``timeout``."""
    deadline = time.monotonic() + timeout
    while True:
        head = live_pr(repo, number)["headRefOid"]
        if head and head != old_head:
            return head
        if time.monotonic() >= deadline:
            return ""
        time.sleep(POLL_S)


def _load_fleet(path: Path, repo: str) -> dict[str, Any]:
    try:
        fleet = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatchUpError(f"cannot read fleet receipt {path}: {exc}") from exc
    if not isinstance(fleet, dict) or fleet.get("repo") != repo:
        raise CatchUpError(f"fleet receipt {path} is not for {repo}: run pr_fleet.py plan")
    return fleet


def _order(
    census: list[dict[str, Any]], live: dict[int, dict[str, Any]]
) -> tuple[list[int], dict[int, int]]:
    """Parents before children over the live base refs; census order otherwise."""
    current = []
    for pr in census:
        number = int(pr["number"])
        if number not in live or live[number]["state"] != "open":
            continue
        current.append(
            {
                "number": number,
                "createdAt": str(pr.get("createdAt") or ""),
                "headRefName": live[number]["headRefName"],
                "headRefOid": live[number]["headRefOid"],
                "baseRefName": live[number]["baseRefName"],
                "contains": list(pr.get("contains") or []),
            }
        )
    edges = pr_fleet.stack_edges(current)
    return pr_fleet.merge_order(current, edges), {e["child"]: e["parent"] for e in edges}


def run(
    repo: str,
    fleet: dict[str, Any],
    *,
    dry_run: bool = False,
    parent_wait: float = PARENT_WAIT_S,
    only: frozenset[int] = frozenset(),
) -> dict[str, Any]:
    census = [pr for pr in fleet.get("prs") or [] if isinstance(pr, dict)]
    if not census:
        raise CatchUpError("the fleet census names no PR")
    live = {int(pr["number"]): live_pr(repo, int(pr["number"])) for pr in census}
    order, parents = _order(census, live)
    # Children of a parent that left the census as squash-merged: the receipt's edges.
    census_parent = {
        int(e["child"]): int(e["parent"]) for e in fleet.get("stack_edges") or [] if "child" in e
    }
    receipt: dict[str, Any] = {
        "schema": SCHEMA,
        "repo": repo,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),  # noqa: UP017
        "dry_run": dry_run,
        "order": order,
        "updated": [],
        "conflicted": [],
        "skipped": [],
        "new_heads": {},
    }
    for number, pr in sorted(live.items()):
        if pr["state"] != "open":
            receipt["skipped"].append({"pr": number, "reason": f"not open ({pr['state']})"})
    outcome: dict[int, str] = {}
    rules_cache: dict[str, list[Any]] = {}

    def skip(number: int, reason: str) -> None:
        outcome[number] = "skipped"
        receipt["skipped"].append({"pr": number, "reason": reason})

    for number in order:
        if only and number not in only:
            skip(number, "not named by --pr")
            continue
        pr = live[number]
        old_parent = census_parent.get(number)
        if old_parent is not None and old_parent in live and live[old_parent]["state"] != "open":
            if squash_merged(repo, live[old_parent]):
                skip(number, f"parent #{old_parent} was squash-merged: rebase --onto, not catch-up")
                continue
        parent = parents.get(number)
        if parent is not None:
            parent_outcome = outcome.get(parent)
            if parent_outcome == "conflicted":
                skip(number, f"parent #{parent} catch-up conflicted; its lane resolves it first")
                continue
            if parent_outcome == "updated" and not dry_run:
                moved = str(receipt["new_heads"].get(str(parent)) or "")
                if not moved:
                    skip(number, f"parent #{parent} head did not move within {parent_wait:.0f}s")
                    continue
        base = pr["baseRefName"]
        if base not in rules_cache:
            rules_cache[base] = base_rules(repo, base)
        if has_merge_queue(rules_cache[base]):
            skip(number, f"base {base} has a merge queue: the queue rebuilds the merge group")
            continue
        head = live_pr(repo, number)["headRefOid"] if not dry_run else pr["headRefOid"]
        if behind_by(repo, base, head) <= 0:
            skip(number, "not behind its base")
            continue
        if not up_to_date_rule.rules_require(rules_cache[base]):
            now = settled_pr(repo, number)
            if now["mergeable"] is False:
                outcome[number] = "conflicted"
                receipt["conflicted"].append(
                    {"pr": number, "base": base, "head": head, "reason": "conflicts with its base"}
                )
                continue
            if now["mergeable_state"] != "behind":
                skip(
                    number,
                    "GitHub has not said whether it conflicts; run again"
                    if now["mergeable"] is None
                    else f"behind, but {base} does not require an up-to-date head: "
                    "its CI result stands",
                )
                continue
        if dry_run:
            outcome[number] = "updated"
            receipt["updated"].append({"pr": number, "base": base, "head_before": head})
            continue
        status, detail = update_branch(repo, number, head)
        if status == "conflicted":
            outcome[number] = "conflicted"
            receipt["conflicted"].append(
                {"pr": number, "base": base, "head": head, "reason": detail}
            )
            continue
        if status == "head_moved":
            skip(number, f"head moved under the run ({detail}); re-plan")
            continue
        outcome[number] = "updated"
        receipt["updated"].append({"pr": number, "base": base, "head_before": head})
        new_head = wait_for_move(repo, number, head, parent_wait)
        if new_head:
            receipt["new_heads"][str(number)] = new_head
    return receipt


def write_receipt(receipt: dict[str, Any], root: Path) -> Path:
    path = root / RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--fleet", type=Path, default=None, help="default .l9/pr/fleet.json")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument(
        "--pr", type=int, action="append", default=[], help="only this PR (repeatable)"
    )
    parser.add_argument("--dry-run", action="store_true", help="read only; send no PUT")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    fleet_path = args.fleet or args.workspace / ".l9" / "pr" / "fleet.json"
    try:
        receipt = run(
            args.repo,
            _load_fleet(fleet_path, args.repo),
            dry_run=args.dry_run,
            only=frozenset(args.pr),
        )
    except CatchUpError as exc:
        print(f"FAIL: {exc}", file=sys.stderr, flush=True)
        return 2
    receipt["receipt"] = str(write_receipt(receipt, args.workspace))
    if args.json:
        print(json.dumps(receipt, indent=2))
    else:
        verb = "would update" if args.dry_run else "updated"
        print(f"order: {receipt['order']}")
        print(f"{verb}: {[item['pr'] for item in receipt['updated']]}")
        print(f"conflicted: {[item['pr'] for item in receipt['conflicted']]}")
        for item in receipt["skipped"]:
            print(f"skipped #{item['pr']}: {item['reason']}")
        print(f"receipt: {receipt['receipt']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
