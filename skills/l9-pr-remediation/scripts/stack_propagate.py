#!/usr/bin/env python3
"""Carry a parent PR's fix up its stack, layer by layer. Stdlib only. Never pushes.

    stack_propagate.py --repo <owner/name> --from <n> [--proves <file>]

When PR ``n`` gains a fix, every PR stacked on it needs that fix merged in,
bottom to top. Doing it by hand meant one merge per layer, one test run per
layer in series, and a file-scope check done by eye. This tool does the same
steps once, in order, and stops at the first thing a person must decide.

The stack is the ``stack_edges`` of ``pr_fleet.py plan`` (one REST inventory).
For each PR above ``n``, bottom to top:

  1. a wired worktree at the PR's fetched head (``ops/scripts/worktree_add_wired.sh``,
     detached, so a branch already checked out elsewhere is never taken);
  2. ``pr_live.py check`` against that head: merged or closed stops the run,
     and so does a head that moved;
  3. ``git merge --no-edit <parent>``. No rebase. A conflict stops the run and
     is left in the worktree as evidence, unresolved;
  4. when the merge left ``.l9/pr/regen-required.txt`` non-empty, regenerate
     (``ops/scripts/sync_generated_artifacts.py --force``) and commit only the
     generated paths that changed;
  5. File-Scope: the layer's diff against its parent may name only files in
     the PR's own file list. A wider diff stops the run.

Then every layer's tests run CONCURRENTLY, one lane per layer: the layer's
"Proves the fix" commands first, then the scoped suite with ``-n auto``.

Proof commands are an explicit input: ``--proves`` names a JSON file mapping a
PR number to its commands. This tool never executes text it scraped from a PR
comment; the caller copies the commands it has read and accepts.

The receipt is ``.l9/pr/stack-propagate.json``. On success the ordered push
commands are printed. Each is a plain ``git push`` the agent runs itself, so
the publication gate judges every push. This tool never pushes, rebases,
forces, or resolves a conflict.

Exit codes:

    0  every layer merged, in scope, and its tests passed
    3  a layer is merged or closed
    4  a layer's head moved since the fetch: re-plan
    5  telemetry missing or unreadable (plan, file list, PR state)
    6  merge conflict
    7  a layer's diff names files outside its PR's file list
    8  a test command failed, or a layer had nothing to run
    9  a git, worktree or regeneration step failed

Offline / tests: ``L9_PR_FLEET_PROBE_FILE`` (the plan) and
``L9_STACK_PROBE_FILE`` (PR state).
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_GOV_ROOT = Path(__file__).resolve().parents[3]
for _path in (str(_GOV_ROOT / "ops" / "autonomy"), str(_GOV_ROOT / "ops" / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import pr_fleet  # noqa: E402
import pr_live  # noqa: E402
from sync_generated_artifacts import is_generated_path  # noqa: E402

SCHEMA = "l9.stack_propagate.v1"
RECEIPT = Path(".l9") / "pr" / "stack-propagate.json"
REGEN_MARKER = Path(".l9") / "pr" / "regen-required.txt"
WIRED_WORKTREE_SCRIPT = _GOV_ROOT / "ops" / "scripts" / "worktree_add_wired.sh"
REGEN_ARGV = (sys.executable, "ops/scripts/sync_generated_artifacts.py", "--force")
DEFAULT_TEST_TIMEOUT_SEC = 1800
GIT_TIMEOUT_SEC = 300
OUTPUT_TAIL_CHARS = 2000

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_GONE = pr_live.EXIT_GONE
EXIT_HEAD_MOVED = pr_live.EXIT_HEAD_MOVED
EXIT_UNAVAILABLE = pr_live.EXIT_UNAVAILABLE
EXIT_CONFLICT = 6
EXIT_SCOPE = 7
EXIT_TESTS = 8
EXIT_OPERATION = 9

WorktreeCreator = Callable[[Path, Path, str], None]


class Stop(Exception):
    """The run cannot continue; ``exit_code`` and ``reason`` go into the receipt."""

    def __init__(self, exit_code: int, reason: str, detail: str, pr: int | None = None) -> None:
        super().__init__(detail)
        self.exit_code = exit_code
        self.reason = reason
        self.detail = detail
        self.pr = pr


def _now() -> str:
    return datetime.now(tz=timezone.utc).isoformat()  # noqa: UP017


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(  # noqa: S603
            ["git", *args],  # noqa: S607
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SEC,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Stop(EXIT_OPERATION, "git_failed", f"git {' '.join(args)}: {exc}") from exc
    if check and proc.returncode != 0:
        raise Stop(
            EXIT_OPERATION,
            "git_failed",
            f"git {' '.join(args)} exited {proc.returncode}: {proc.stderr.strip()}",
        )
    return proc


def wired_worktree_argv(path: Path, start: str) -> list[str]:
    """The sanctioned worktree creator, detached at ``start``."""
    return ["bash", str(WIRED_WORKTREE_SCRIPT), "--detach", str(path), start]


def create_wired_worktree(repo_root: Path, path: Path, start: str) -> None:
    """Default worktree seam: ``ops/scripts/worktree_add_wired.sh`` from the governance root."""
    if not WIRED_WORKTREE_SCRIPT.is_file():
        raise Stop(EXIT_OPERATION, "worktree_failed", f"{WIRED_WORKTREE_SCRIPT} is missing")
    try:
        proc = subprocess.run(  # noqa: S603
            wired_worktree_argv(path, start),
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SEC * 4,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Stop(EXIT_OPERATION, "worktree_failed", str(exc)) from exc
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip()[-OUTPUT_TAIL_CHARS:]
        raise Stop(EXIT_OPERATION, "worktree_failed", f"exit {proc.returncode}: {tail}")


# ---------------------------------------------------------------------------
# stack
# ---------------------------------------------------------------------------


def stack_above(plan: dict[str, Any], from_pr: int) -> list[dict[str, Any]]:
    """PRs stacked on ``from_pr``, bottom to top, each with its parent number.

    A branching stack is walked breadth-first, lowest PR number first, so a
    parent is always prepared before any of its children.
    """
    prs = {int(pr["number"]): pr for pr in plan.get("prs") or []}
    if "stack_edges" not in plan or not isinstance(plan["stack_edges"], list):
        raise Stop(EXIT_UNAVAILABLE, "plan_unavailable", "the fleet plan carries no stack_edges")
    if from_pr not in prs:
        raise Stop(
            EXIT_UNAVAILABLE,
            "plan_unavailable",
            f"#{from_pr} is not an open PR in the fleet plan; its stack cannot be read",
            from_pr,
        )
    children: dict[int, list[int]] = {}
    for edge in plan["stack_edges"]:
        children.setdefault(int(edge["parent"]), []).append(int(edge["child"]))
    ordered: list[dict[str, Any]] = []
    queue = [from_pr]
    seen = {from_pr}
    while queue:
        parent = queue.pop(0)
        for child in sorted(children.get(parent, [])):
            if child in seen:
                raise Stop(EXIT_UNAVAILABLE, "plan_unavailable", f"stack cycle at #{child}", child)
            seen.add(child)
            ordered.append({**prs[child], "parent": parent})
            queue.append(child)
    return ordered


def load_proves(path: Path | None) -> dict[int, list[list[str]]]:
    """``{"<pr>": ["cmd ...", ["argv", ...]]}`` -> argv lists per PR. Raises ValueError."""
    if path is None:
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"--proves {path} is unreadable ({exc})") from exc
    if not isinstance(payload, dict):
        raise ValueError("--proves must be a JSON object mapping a PR number to its commands")
    out: dict[int, list[list[str]]] = {}
    for key, commands in payload.items():
        try:
            number = int(key)
        except ValueError as exc:
            raise ValueError(f"--proves key {key!r} is not a PR number") from exc
        if not isinstance(commands, list):
            raise ValueError(f"--proves #{number} must be a list of commands")
        argvs: list[list[str]] = []
        for command in commands:
            if isinstance(command, str):
                argv = shlex.split(command)
            elif isinstance(command, list) and all(isinstance(part, str) for part in command):
                argv = list(command)
            else:
                raise ValueError(f"--proves #{number}: a command is a string or a list of strings")
            if not argv:
                raise ValueError(f"--proves #{number}: empty command")
            argvs.append(argv)
        out[number] = argvs
    return out


def derive_suite(files: Sequence[str], worktree: Path) -> list[str]:
    """Test paths that own this PR's files: the skill's suite, and test files it touches."""
    dirs: list[str] = []
    for name in files:
        parts = Path(name).parts
        if len(parts) >= 2 and parts[0] == "skills":
            candidate = f"tests/skills/{parts[1].replace('-', '_')}"
            if candidate not in dirs and (worktree / candidate).is_dir():
                dirs.append(candidate)
    singles = [
        name
        for name in files
        if name.startswith("tests/")
        and Path(name).name.startswith("test_")
        and name.endswith(".py")
        and (worktree / name).is_file()
        and not any(name.startswith(f"{d}/") for d in dirs)
    ]
    return [*dirs, *sorted(set(singles))]


def suite_argv(paths: Sequence[str]) -> list[str]:
    return [sys.executable, "-m", "pytest", *paths, "-q", "-p", "no:cacheprovider", "-n", "auto"]


# ---------------------------------------------------------------------------
# one layer
# ---------------------------------------------------------------------------


def _dirty_paths(worktree: Path) -> list[str]:
    out = _git(worktree, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    paths: list[str] = []
    entries = out.split("\0")
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC":
            index += 1  # the rename/copy source follows as its own field
    return paths


def _merge(layer: dict[str, Any], worktree: Path, parent_sha: str) -> None:
    before = layer["head_before"]
    message = f"Merge #{layer['parent_pr']} into #{layer['pr']} ({layer['branch']})"
    proc = _git(worktree, "merge", "--no-edit", "-m", message, parent_sha, check=False)
    if proc.returncode != 0:
        conflicted = [
            line
            for line in _git(
                worktree, "diff", "--name-only", "--diff-filter=U", check=False
            ).stdout.splitlines()
            if line
        ]
        if conflicted:
            layer["merge"] = {"result": "conflict", "sha": None, "conflicted_paths": conflicted}
            raise Stop(
                EXIT_CONFLICT,
                "merge_conflict",
                f"#{layer['pr']} conflicts with #{layer['parent_pr']} in: {', '.join(conflicted)}."
                f" Left unresolved in {worktree}",
                layer["pr"],
            )
        layer["merge"] = {"result": "failed", "sha": None, "conflicted_paths": []}
        raise Stop(
            EXIT_OPERATION,
            "git_failed",
            f"git merge exited {proc.returncode}: {(proc.stderr or proc.stdout).strip()}",
            layer["pr"],
        )
    after = _git(worktree, "rev-parse", "HEAD").stdout.strip()
    layer["merge"] = {
        "result": "up_to_date" if after == before else "merged",
        "sha": after,
        "conflicted_paths": [],
    }


def _regenerate(layer: dict[str, Any], worktree: Path, regen_argv: Sequence[str]) -> None:
    marker = worktree / REGEN_MARKER
    required = marker.is_file() and bool(marker.read_text(encoding="utf-8").strip())
    layer["regen"] = {"required": required, "ran": False, "paths": [], "commit": None}
    if not required:
        return
    layer["regen"]["marker_paths"] = sorted(set(marker.read_text(encoding="utf-8").split()))
    dirty_before = set(_dirty_paths(worktree))
    try:
        proc = subprocess.run(  # noqa: S603
            list(regen_argv),
            cwd=worktree,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SEC * 2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Stop(EXIT_OPERATION, "regen_failed", str(exc), layer["pr"]) from exc
    layer["regen"]["ran"] = True
    layer["regen"]["argv"] = list(regen_argv)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip()[-OUTPUT_TAIL_CHARS:]
        raise Stop(EXIT_OPERATION, "regen_failed", f"exit {proc.returncode}: {tail}", layer["pr"])
    changed = sorted(set(_dirty_paths(worktree)) - dirty_before)
    foreign = [path for path in changed if not is_generated_path(path)]
    if foreign:
        raise Stop(
            EXIT_OPERATION,
            "regen_failed",
            "regeneration changed paths that are not generated artifacts, nothing committed: "
            + ", ".join(foreign),
            layer["pr"],
        )
    if changed:
        _git(worktree, "add", "--", *changed)
        _git(
            worktree,
            "commit",
            "-m",
            f"chore(generated): regenerate after merging #{layer['parent_pr']}",
            "--",
            *changed,
        )
        layer["regen"]["commit"] = _git(worktree, "rev-parse", "HEAD").stdout.strip()
    layer["regen"]["paths"] = changed
    marker.unlink()


def _scope(layer: dict[str, Any], worktree: Path, parent_sha: str, files: Sequence[str]) -> None:
    diff = sorted(
        line
        for line in _git(worktree, "diff", "--name-only", parent_sha, "HEAD").stdout.splitlines()
        if line
    )
    # A generated artifact this run's own regeneration committed is derived
    # state, not a widened change; it is named separately, never hidden.
    regenerated = set(layer["regen"]["paths"])
    allowed = set(files)
    outside = [path for path in diff if path not in allowed and path not in regenerated]
    layer["scope"] = {
        "ok": not outside,
        "diff_files": diff,
        "outside": outside,
        "regenerated_outside_list": sorted(regenerated - allowed),
    }
    if outside:
        raise Stop(
            EXIT_SCOPE,
            "scope_widened",
            f"#{layer['pr']} differs from #{layer['parent_pr']} in files outside its PR file "
            f"list: {', '.join(outside)}",
            layer["pr"],
        )


def prepare_layer(
    repo: str,
    pr: dict[str, Any],
    parent_sha: str,
    *,
    repo_root: Path,
    worktree: Path,
    create_worktree: WorktreeCreator,
    regen_argv: Sequence[str],
    layer: dict[str, Any],
) -> None:
    """Steps 1-5 for one layer, recorded into ``layer``. Raises Stop."""
    number = int(pr["number"])
    files = [str(name) for name in pr.get("files") or []]
    if not files:
        raise Stop(
            EXIT_UNAVAILABLE,
            "file_list_unavailable",
            f"the plan carries no file list for #{number}; its scope cannot be checked",
            number,
        )
    if worktree.exists():
        raise Stop(EXIT_OPERATION, "worktree_failed", f"{worktree} already exists", number)
    worktree.parent.mkdir(parents=True, exist_ok=True)
    create_worktree(repo_root, worktree, f"origin/{layer['branch']}")
    layer["head_before"] = _git(worktree, "rev-parse", "HEAD").stdout.strip()

    live = pr_live.check(repo, number, layer["head_before"])
    layer["live"] = live
    if live["exit_code"] != pr_live.EXIT_OPEN:
        raise Stop(int(live["exit_code"]), f"layer_{live['status']}", pr_live.render(live), number)

    _merge(layer, worktree, parent_sha)
    _regenerate(layer, worktree, regen_argv)
    _scope(layer, worktree, parent_sha, files)
    layer["head_after"] = _git(worktree, "rev-parse", "HEAD").stdout.strip()
    layer["changed"] = layer["head_after"] != layer["head_before"]


# ---------------------------------------------------------------------------
# tests, one lane per layer
# ---------------------------------------------------------------------------


def _run_command(kind: str, argv: list[str], cwd: Path, timeout: int) -> dict[str, Any]:
    started_at, started = _now(), time.time()
    try:
        proc = subprocess.run(  # noqa: S603
            argv, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False
        )
        exit_code: int | None = proc.returncode
        tail = (proc.stdout + proc.stderr)[-OUTPUT_TAIL_CHARS:]
    except subprocess.TimeoutExpired:
        exit_code, tail = None, f"timed out after {timeout}s"
    except OSError as exc:
        exit_code, tail = None, f"could not start: {exc}"
    ended = time.time()
    return {
        "kind": kind,
        "argv": argv,
        "exit_code": exit_code,
        "passed": exit_code == 0,
        "started_at": started_at,
        "ended_at": _now(),
        "started_ts": started,
        "ended_ts": ended,
        "duration_s": round(ended - started, 3),
        "output_tail": "" if exit_code == 0 else tail,
    }


def _test_layer(
    layer: dict[str, Any], commands: list[tuple[str, list[str]]], timeout: int
) -> list[dict[str, Any]]:
    worktree = Path(layer["worktree"])
    return [_run_command(kind, argv, worktree, timeout) for kind, argv in commands]


def run_tests(
    layers: list[dict[str, Any]],
    files_by_pr: dict[int, list[str]],
    proves: dict[int, list[list[str]]],
    *,
    timeout: int,
) -> None:
    """Every layer's commands, layers in parallel; proves first, then the scoped suite."""
    plans: list[list[tuple[str, list[str]]]] = []
    for layer in layers:
        commands = [("proves", argv) for argv in proves.get(layer["pr"], [])]
        suite = derive_suite(files_by_pr[layer["pr"]], Path(layer["worktree"]))
        layer["suite_paths"] = suite
        if suite:
            commands.append(("suite", suite_argv(suite)))
        plans.append(commands)
    with ThreadPoolExecutor(max_workers=max(1, len(layers))) as pool:
        results = list(
            pool.map(lambda pair: _test_layer(pair[0], pair[1], timeout), zip(layers, plans))  # noqa: B905
        )
    for layer, records in zip(layers, results, strict=True):
        layer["tests"] = records
        layer["untested"] = not records
        layer["tests_ok"] = bool(records) and all(record["passed"] for record in records)


def push_command(layer: dict[str, Any]) -> str:
    return shlex.join(
        ["git", "-C", layer["worktree"], "push", "origin", f"HEAD:refs/heads/{layer['branch']}"]
    )


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------


def propagate(
    repo: str,
    from_pr: int,
    *,
    workspace: Path,
    worktree_root: Path,
    from_ref: str = "",
    proves: dict[int, list[list[str]]] | None = None,
    create_worktree: WorktreeCreator | None = None,
    regen_argv: Sequence[str] = REGEN_ARGV,
    test_timeout: int = DEFAULT_TEST_TIMEOUT_SEC,
    run_id: str = "",
) -> dict[str, Any]:
    """Run the whole propagation and return the receipt (also written to disk)."""
    run = run_id or datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # noqa: UP017
    receipt: dict[str, Any] = {
        "schema": SCHEMA,
        "repo": repo,
        "from_pr": from_pr,
        "from_ref": None,
        "from_sha": None,
        "run_id": run,
        "started_at": _now(),
        "status": "running",
        "exit_code": None,
        "stop": None,
        "layers": [],
        "proves_unused": [],
        "push_commands": [],
        "pushed": False,
    }
    layers: list[dict[str, Any]] = receipt["layers"]
    try:
        repo_root = Path(_git(workspace, "rev-parse", "--show-toplevel").stdout.strip())
        try:
            plan = pr_fleet.plan(repo)
        except pr_fleet.FleetError as exc:
            raise Stop(EXIT_UNAVAILABLE, "plan_unavailable", str(exc)) from exc
        stack = stack_above(plan, from_pr)
        by_number = {int(pr["number"]): pr for pr in plan["prs"]}
        proofs = proves or {}
        receipt["proves_unused"] = sorted(set(proofs) - {int(pr["number"]) for pr in stack})
        if not stack:
            receipt.update(status="no_children", exit_code=EXIT_OK)
            return receipt

        branches = sorted({by_number[from_pr]["headRefName"], *(pr["headRefName"] for pr in stack)})
        _git(
            repo_root,
            "fetch",
            "origin",
            *(f"+refs/heads/{name}:refs/remotes/origin/{name}" for name in branches),
        )
        parent_ref = from_ref or f"origin/{by_number[from_pr]['headRefName']}"
        receipt["from_ref"] = parent_ref
        tips = {
            from_pr: _git(
                repo_root, "rev-parse", "--verify", f"{parent_ref}^{{commit}}"
            ).stdout.strip()
        }
        receipt["from_sha"] = tips[from_pr]

        for pr in stack:
            number, parent = int(pr["number"]), int(pr["parent"])
            worktree = worktree_root / run / f"pr-{number}"
            layer: dict[str, Any] = {
                "pr": number,
                "branch": pr["headRefName"],
                "base_branch": pr["baseRefName"],
                "parent_pr": parent,
                "parent_sha": tips[parent],
                "worktree": str(worktree),
                "head_before": None,
                "head_after": None,
                "changed": False,
                "live": None,
                "merge": {"result": "not_run", "sha": None, "conflicted_paths": []},
                "regen": {"required": False, "ran": False, "paths": [], "commit": None},
                "scope": None,
                "tests": [],
                "tests_ok": False,
                "untested": True,
            }
            layers.append(layer)
            prepare_layer(
                repo,
                pr,
                tips[parent],
                repo_root=repo_root,
                worktree=worktree,
                create_worktree=create_worktree or create_wired_worktree,
                regen_argv=regen_argv,
                layer=layer,
            )
            tips[number] = layer["head_after"]

        files_by_pr = {int(pr["number"]): [str(f) for f in pr["files"]] for pr in stack}
        run_tests(layers, files_by_pr, proofs, timeout=test_timeout)
        failed = [layer["pr"] for layer in layers if not layer["tests_ok"]]
        if failed:
            untested = [layer["pr"] for layer in layers if layer["untested"]]
            detail = "tests failed or did not run for: " + ", ".join(f"#{n}" for n in failed)
            if untested:
                detail += " (nothing to run for: " + ", ".join(f"#{n}" for n in untested) + ")"
            raise Stop(EXIT_TESTS, "tests_failed", detail, failed[0])
        receipt["push_commands"] = [push_command(layer) for layer in layers if layer["changed"]]
        receipt.update(status="ok", exit_code=EXIT_OK)
    except Stop as stop:
        receipt.update(
            status="stopped",
            exit_code=stop.exit_code,
            stop={"pr": stop.pr, "reason": stop.reason, "detail": stop.detail},
        )
    finally:
        receipt["ended_at"] = _now()
        _write_receipt(receipt, workspace)
    return receipt


def _write_receipt(receipt: dict[str, Any], workspace: Path) -> Path:
    path = workspace / RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def render(receipt: dict[str, Any], workspace: Path) -> str:
    lines = [
        f"stack_propagate {receipt['repo']} from #{receipt['from_pr']}: {receipt['status']}"
        f" (started {pr_live.est(receipt['started_at'])},"
        f" ended {pr_live.est(receipt.get('ended_at'))})"
    ]
    for layer in receipt["layers"]:
        tests = layer["tests"]
        passed = sum(1 for record in tests if record["passed"])
        lines.append(
            f"  #{layer['pr']} {layer['branch']}: merge {layer['merge']['result']},"
            f" regen {'ran' if layer['regen']['ran'] else 'not needed'},"
            f" scope {'ok' if (layer['scope'] or {}).get('ok') else 'not passed'},"
            f" tests {passed}/{len(tests)}"
        )
    if receipt["stop"]:
        lines.append(f"STOP ({receipt['stop']['reason']}): {receipt['stop']['detail']}")
    lines.append(f"receipt: {workspace / RECEIPT}")
    if receipt["status"] == "ok":
        if receipt["push_commands"]:
            lines.append("push, in this order (this tool did not push):")
            lines.extend(f"  {command}" for command in receipt["push_commands"])
        else:
            lines.append("nothing to push: every layer already contained its parent")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--from", dest="from_pr", required=True, type=int, help="the fixed PR")
    parser.add_argument(
        "--from-ref",
        default="",
        help="commit carrying the fix (default: origin/<head branch of --from>)",
    )
    parser.add_argument(
        "--proves",
        type=Path,
        default=None,
        help='JSON file: {"<pr>": ["command", ...]} run in that layer before its suite',
    )
    parser.add_argument("--workspace", type=Path, default=Path.cwd(), help="a checkout of --repo")
    parser.add_argument(
        "--worktree-root",
        type=Path,
        default=Path.home() / ".l9" / "stack-propagate",
        help="layer worktrees go under <root>/<run-id>/pr-<n>",
    )
    parser.add_argument("--test-timeout", type=int, default=DEFAULT_TEST_TIMEOUT_SEC)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        proves = load_proves(args.proves)
    except ValueError as exc:
        print(f"FAIL: {exc}", file=sys.stderr, flush=True)
        return EXIT_USAGE
    workspace = args.workspace.resolve()
    receipt = propagate(
        args.repo,
        args.from_pr,
        workspace=workspace,
        worktree_root=args.worktree_root.expanduser().resolve(),
        from_ref=args.from_ref,
        proves=proves,
        test_timeout=args.test_timeout,
    )
    if args.json:
        print(json.dumps(receipt, indent=2, sort_keys=True), flush=True)
    else:
        stream = sys.stdout if receipt["exit_code"] == EXIT_OK else sys.stderr
        print(render(receipt, workspace), file=stream, flush=True)
    return int(receipt["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
