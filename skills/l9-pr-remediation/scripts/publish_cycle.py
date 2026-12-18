#!/usr/bin/env python3
"""Make the one remediation commit of a cycle and write its receipt. Never pushes.

Run once per PR, after every ``fix`` cluster of the validated plan is applied in the
working tree::

    publish_cycle.py --repo owner/name --pr N --plan plan.json [--workspace .]

It refuses, exits 1 and changes nothing when:

- the PR is not open (``pr_live.check``);
- local HEAD is not the PR's live head: an unpublished commit already exists, which is
  how commit-per-finding is stopped;
- the cycle's trailer ``Remediation-Cycle: {repo}#{pr}/cycle-N`` is already on the PR;
- a ``fix`` path of the plan has no change in the working tree (the fix was not done);
- a tracked path outside the plan's ``fix`` paths is dirty (it is never scooped);
- the ADR-0052 footprint decision cannot be made, or refuses for a reason other than
  scope expansion.

Otherwise it stages exactly the ``fix`` paths, judges the candidate commit with the same
decision ``make pr`` applies before it pushes (``first_publication_gate
.open_pr_update_decision``), and makes ONE commit whose message it generates from the
plan. A fix inside the PR's footprint commits on the PR branch and publishes with
``make pr``; a fix outside it commits on a child branch ``{branch}--fix`` and publishes
with ``PR_STACK=auto PR_REMEDIATE=0 make pr``. The receipt
``.l9/pr/cycle-{pr}.json`` (``l9.pr-remediation.cycle.v1``) names the commit and the
publish command; Gate E and ``reply_threads.py --push-receipt`` read it.

When the ``make pr`` gate then fails on a real finding, repair it in the working tree
and run ``publish_cycle.py --repo owner/name --pr N --amend``: the repair joins the same,
still-unpublished commit (refused once the commit was pushed).

Git runs inside this script, as it does inside ``open_pr_after_gate.sh``: the agent types
no git command. No push, no gate run, and commit verification is never bypassed.
The receipt is evidence of what was committed; it grants no publish authority
(L9-EVIDENCE-001).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, NoReturn

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[2]
for _path in (_HERE, _ROOT / "ops" / "autonomy", _ROOT / "ops" / "scripts", _ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import pr_live  # noqa: E402
import protocol  # noqa: E402

GIT_TIMEOUT_S = 60
GH_TIMEOUT_S = 60
RECEIPT_DIR = Path(".l9") / "pr"
CHILD_SUFFIX = "--fix"
_CYCLE_RE = re.compile(r"/cycle-(\d+)\s*$")


class Refused(Exception):
    """A refusal: the tree and the branches are left as they were."""


def _fail(msg: str) -> NoReturn:
    print(f"REFUSED: {msg}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def _git(
    root: Path, *args: str, env: dict[str, str] | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(root), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_S,
        env=env,
    )
    if check and proc.returncode != 0:
        raise Refused(f"git {args[0]} failed: {(proc.stderr or proc.stdout).strip()[:300]}")
    return proc


def _gh_get(path: str) -> Any:
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["gh", "api", "--method", "GET", path],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=GH_TIMEOUT_S,
    )
    if proc.returncode != 0:
        raise Refused(f"gh api {path} failed: {(proc.stderr or proc.stdout).strip()[:300]}")
    return json.loads(proc.stdout or "null")


def pr_commits(repo: str, pr: int) -> list[dict[str, Any]]:
    """The PR's commits as GitHub serves them (REST, paged; GitHub caps the list at 250)."""
    out: list[dict[str, Any]] = []
    for page in range(1, 4):
        batch = _gh_get(f"repos/{repo}/pulls/{pr}/commits?per_page=100&page={page}")
        if not isinstance(batch, list):
            raise Refused("the PR commit list is not a list")
        out.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < 100:
            break
    return out


def footprint_decision(root: Path, branch: str, source: str) -> dict[str, Any]:
    """The ADR-0052 decision ``make pr`` applies to an update of an open PR."""
    import first_publication_gate

    return first_publication_gate.open_pr_update_decision(root, branch, source=source)


def plan_body(plan: dict[str, Any]) -> dict[str, Any]:
    body = plan.get("remediation_plan")
    return body if isinstance(body, dict) else plan


def _clean_path(raw: Any) -> str:
    text = str(raw or "").strip()
    text = re.sub(r":\d+(?::\d+)?$", "", text)  # path:line[:col]
    return text.removeprefix("./")


def fix_scope(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """The plan's ``fix`` findings and the files their clusters name."""
    body = plan_body(plan)
    findings = [f for f in body.get("findings") or [] if isinstance(f, dict)]
    fixes = [f for f in findings if str(f.get("disposition") or "") == "fix"]
    fix_ids = {str(f.get("id")) for f in fixes}
    paths: set[str] = set()
    for cluster in body.get("clusters") or []:
        if not isinstance(cluster, dict):
            continue
        if fix_ids & {str(x) for x in cluster.get("finding_ids") or []}:
            paths.update(p for p in (_clean_path(x) for x in cluster.get("files") or []) if p)
    return fixes, sorted(paths)


def _line(item: dict[str, Any], *keys: str) -> str:
    for key in keys:
        text = str(item.get(key) or "").strip()
        if text:
            return text.splitlines()[0][:160]
    return "no description in the plan"


def commit_message(plan: dict[str, Any], repo: str, pr: int, cycle: int) -> str:
    body = plan_body(plan)
    findings = [f for f in body.get("findings") or [] if isinstance(f, dict)]
    fixes = [f for f in findings if str(f.get("disposition") or "") == "fix"]
    deferred = [f for f in findings if str(f.get("disposition") or "") == "defer"]
    lines = [f"fix(pr-remediation): resolve {len(fixes)} findings", "", "Fixes:"]
    lines += [
        f"- {f.get('id')}: {_line(f, 'summary', 'message', 'action', 'root_cause')}" for f in fixes
    ]
    if deferred:
        lines += ["", "Deferred:"]
        lines += [
            f"- {f.get('id')}: {_line(f, 'defer_reason', 'reason', 'root_cause', 'evidence')}"
            for f in deferred
        ]
    lines += ["", protocol.cycle_trailer(repo, pr, cycle), ""]
    # Finding text is quoted into the message; a quoted `[skip ci]` would stop every
    # workflow on the PR's new head, so markers are made inert.
    return protocol.defuse_ci_skip("\n".join(lines))


def _porcelain(root: Path) -> list[tuple[str, str]]:
    """(status, path) for every changed path, untracked included, renames as their target."""
    raw = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    entries = [e for e in raw.split("\0") if e]
    out: list[tuple[str, str]] = []
    skip = False
    for entry in entries:
        if skip:
            skip = False
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in "RC":
            skip = True  # -z prints the rename source as the next entry
        out.append((status, path))
    return out


def _existing_cycles(commits: list[dict[str, Any]], repo: str, pr: int) -> set[int]:
    prefix = f"{protocol.CYCLE_TRAILER_KEY}: {repo}#{pr}/cycle-"
    found: set[int] = set()
    for item in commits:
        message = str((item.get("commit") or {}).get("message") or item.get("message") or "")
        for line in message.splitlines():
            line = line.strip()
            if line.startswith(prefix) and (match := _CYCLE_RE.search(line)):
                found.add(int(match.group(1)))
    return found


def _candidate_commit(root: Path, paths: list[str], message: str) -> tuple[str, str]:
    """(commit sha, tree sha) of the would-be commit, built on a temporary index.

    The real index, the working tree and every ref stay untouched, so the footprint
    decision can judge the exact revision before any branch moves."""
    index = _git(root, "rev-parse", "--git-path", "index").stdout.strip()
    index_path = Path(index) if Path(index).is_absolute() else root / index
    with tempfile.TemporaryDirectory() as scratch:
        temp_index = Path(scratch) / "index"
        if index_path.is_file():
            temp_index.write_bytes(index_path.read_bytes())
        env = {**os.environ, "GIT_INDEX_FILE": str(temp_index)}
        _git(root, "read-tree", "HEAD", env=env)
        _git(root, "add", "--", *paths, env=env)
        tree = _git(root, "write-tree", env=env).stdout.strip()
    sha = _git(root, "commit-tree", tree, "-p", "HEAD", "-m", message).stdout.strip()
    return sha, tree


def run(
    repo: str, pr: int, plan: dict[str, Any], root: Path, cycle: int | None = None
) -> dict[str, Any]:
    errors = protocol.validate_plan(plan)
    if errors:
        raise Refused("plan is not valid: " + "; ".join(errors[:5]))
    fixes, paths = fix_scope(plan)
    if not fixes:
        raise Refused("the plan has no disposition=fix finding: nothing to commit")
    if not paths:
        raise Refused("the plan's fix clusters name no files")

    live = pr_live.check(repo, pr)
    if live.get("status") != "open":
        raise Refused(f"{repo}#{pr} is {live.get('status')}: {live.get('reason') or ''}".strip())
    live_head = str(live.get("head") or "")
    head = _git(root, "rev-parse", "HEAD").stdout.strip()
    if head != live_head:
        raise Refused(
            f"local HEAD {head[:12]} is not the PR's live head {live_head[:12]}: an "
            "unpublished commit already exists (one commit per cycle), or the branch is stale"
        )
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch in {"", "HEAD"}:
        raise Refused("HEAD is detached; run from the PR branch")

    commits = pr_commits(repo, pr)
    existing = _existing_cycles(commits, repo, pr)
    number = cycle if cycle is not None else max(existing, default=0) + 1
    if number in existing:
        raise Refused(
            f"{protocol.cycle_trailer(repo, pr, number)} is already on the PR: one push per cycle"
        )

    changed = _porcelain(root)
    tracked_dirty = {path for status, path in changed if status != "??"}
    any_change = {path for _, path in changed}
    untouched = [path for path in paths if path not in any_change]
    if untouched:
        raise Refused(f"planned fix paths have no change in the working tree: {untouched}")
    foreign = sorted(
        path for path in tracked_dirty - set(paths) if not path.startswith(str(RECEIPT_DIR))
    )
    if foreign:
        raise Refused(f"tracked paths outside the plan's fix paths are dirty: {foreign}")

    message = commit_message(plan, repo, pr, number)
    candidate, tree = _candidate_commit(root, paths, message)
    decision = footprint_decision(root, branch, candidate)
    kind = str(decision.get("kind") or "")
    if decision.get("allowed"):
        publish, target = protocol.PUBLISH_IN_SCOPE, branch
    elif kind == "scope_expansion":
        publish, target = protocol.PUBLISH_SCOPE_EXPANSION, f"{branch}{CHILD_SUFFIX}"
        if _git(root, "rev-parse", "--verify", "-q", f"refs/heads/{target}", check=False).stdout:
            raise Refused(f"child branch {target} already exists; publish or remove it first")
    else:
        raise Refused(f"footprint decision {kind or 'unknown'}: {decision.get('reason') or ''}")

    if target != branch:
        _git(root, "switch", "-c", target)
    _git(root, "add", "--", *paths)
    proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", "-C", str(root), "commit", "-q", "-F", "-"],  # noqa: S607
        input=message,
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT_S,
    )
    if proc.returncode != 0:
        raise Refused(f"git commit failed: {(proc.stderr or proc.stdout).strip()[:300]}")
    commit_sha = _git(root, "rev-parse", "HEAD").stdout.strip()
    if _git(root, "rev-parse", "HEAD^{tree}").stdout.strip() != tree:
        raise Refused("the commit's tree differs from the judged candidate; do not publish it")

    receipt = {
        "schema": protocol.CYCLE_RECEIPT_SCHEMA,
        "repo": repo,
        "pr": pr,
        "cycle": number,
        "branch": target,
        "pr_branch": branch,
        "head_before": head,
        "commit_sha": commit_sha,
        "fix_ids": [str(f.get("id")) for f in fixes],
        "paths": paths,
        "footprint": kind or "in_footprint",
        "publish": publish,
    }
    out = root / RECEIPT_DIR / f"cycle-{pr}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    receipt["receipt_path"] = str(out)
    return receipt


def amend(repo: str, pr: int, root: Path) -> dict[str, Any]:
    """Fold a repair of a failed ``make pr`` gate into the cycle's still-unpublished commit.

    The ``make pr`` gate is the local verify, and it runs after the commit. When it fails
    on a real finding, the repair goes into the same commit, so a cycle still publishes
    exactly one: allowed only while the receipt's commit is HEAD, its parent is the
    PR's live head (nothing was pushed), and every change is in the receipt's paths."""
    path = root / RECEIPT_DIR / f"cycle-{pr}.json"
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Refused(f"no cycle receipt to amend ({path}): {exc}") from exc
    errors = protocol.validate_cycle_receipt(receipt)
    if errors:
        raise Refused("cycle receipt invalid: " + "; ".join(errors))
    if receipt["repo"] != repo or int(receipt["pr"]) != pr:
        raise Refused(f"cycle receipt is for {receipt['repo']}#{receipt['pr']}")
    head = _git(root, "rev-parse", "HEAD").stdout.strip()
    if head != receipt["commit_sha"]:
        raise Refused("HEAD is not the receipt's cycle commit")
    if _git(root, "rev-parse", "HEAD^").stdout.strip() != receipt["head_before"]:
        raise Refused("the cycle commit does not sit on the head it was made from")
    live = pr_live.check(repo, pr)
    if live.get("status") != "open":
        raise Refused(f"{repo}#{pr} is {live.get('status')}")
    if str(live.get("head") or "") != receipt["head_before"]:
        raise Refused(
            "the PR's live head is no longer the cycle's base: the commit was published "
            "(or the PR moved); a published commit is never amended"
        )
    paths = [str(x) for x in receipt.get("paths") or []]
    changed = _porcelain(root)
    tracked = {p for status, p in changed if status != "??"}
    foreign = sorted(p for p in tracked - set(paths) if not p.startswith(str(RECEIPT_DIR)))
    if foreign:
        raise Refused(f"changes outside the cycle's paths: {foreign}")
    if not ({p for _, p in changed} & set(paths)):
        raise Refused("nothing to amend: no change in the cycle's paths")
    _git(root, "add", "--", *paths)
    _git(root, "commit", "-q", "--amend", "--no-edit")
    receipt["commit_sha"] = _git(root, "rev-parse", "HEAD").stdout.strip()
    receipt["amended"] = int(receipt.get("amended") or 0) + 1
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    receipt["receipt_path"] = str(path)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--plan", type=Path, help="validated remediation plan (not with --amend)")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--cycle", type=int, help="default: the PR's highest cycle + 1")
    parser.add_argument(
        "--amend",
        action="store_true",
        help="fold a repair of a failed make pr gate into the unpublished cycle commit",
    )
    args = parser.parse_args(argv)
    if args.amend:
        try:
            receipt = amend(args.repo, args.pr, args.workspace.resolve())
        except Refused as exc:
            _fail(str(exc))
        print(json.dumps(receipt, indent=2))
        print("NEXT (two separate tool calls):")
        print("  python3 ops/autonomy/l4_local.py authorize-release")
        print(f"  {receipt['publish']}")
        return 0
    if args.plan is None:
        _fail("--plan is required")
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        _fail(f"cannot read plan {args.plan}: {exc}")
    if not isinstance(plan, dict):
        _fail("plan is not an object")
    try:
        receipt = run(args.repo, args.pr, plan, args.workspace.resolve(), args.cycle)
    except Refused as exc:
        _fail(str(exc))
    print(json.dumps(receipt, indent=2))
    print("NEXT (two separate tool calls):")
    print("  python3 ops/autonomy/l4_local.py authorize-release")
    print(f"  {receipt['publish']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
