#!/usr/bin/env python3
"""Refresh a PR whose only conflict with its base is in regenerated files.

The merge queue cannot fix this itself: GitHub builds merge groups with git's text
merge, never the clone-local ``l9-generated`` keep-ours driver, so two PRs that each
regenerated ``environment/program-execution/MANIFEST.json`` conflict there, and the
second is ejected (or held by ``stack_safe_merge.py --queue``). The fix is mechanical
and was being done by hand, PR by PR (2026-12-07: #1585, #1575, #1573, #1556, twice for
some): merge the base into the PR branch, keep ours on the regenerated files, rerun each
file's own generator, validate, and push the merge to the PR branch.

This tool does exactly that and nothing more:

* It refuses a PR from a fork, a PR that is in the merge queue (a push ejects it), a
  conflict that touches any non-generated path, and a generated path it has no
  generator for. Those are reported, never guessed at.
* It regenerates only with the generators the repository already owns (the table
  below) and runs their validators before anything is pushed.
* It pushes one fast-forward merge commit to the PR's own branch: no force, no rebase,
  no new files beyond the base's changes and the regenerated artifacts. A head that
  moved in the meantime makes the push fail rather than overwrite it.
* It re-probes the result the way GitHub merges (``github_merge_probe``) and refuses
  to push a merge that GitHub would still call conflicted.

    regen_refresh.py --repo <owner/name> --pr <n> [--catch-up] [--dry-run] [--json]

``--catch-up`` also refreshes a PR that is clean but behind its base, when a required
check never started on its head (2026-12-07, #1557: the org-required workflow had no run
at all on its head, so the board read "pending" for hours and the queue could not take
it). A real merge of the base is the only change that re-triggers it without an empty
commit or a close/reopen, both of which are forbidden.

Exit 0: refreshed (or nothing to do). 1: refused (reason printed). 2: could not run.
Run it from a clone of the repository, or set ``L9_QUEUE_REPO_PATH``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE.parent / "scripts"
for _path in (str(_HERE), str(_SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import github_merge_probe  # noqa: E402
from sync_generated_artifacts import GENERATED_ELSEWHERE, is_generated_path  # noqa: E402

PE = "environment/program-execution"
PE_MANIFESTS = frozenset(
    {
        f"{PE}/MANIFEST.json",
        f"{PE}/core/MANIFEST.yaml",
        f"{PE}/core/program-execution-controller-template/MANIFEST.yaml",
        f"{PE}/core/program-execution-blueprint-template/MANIFEST.yaml",
    }
)
DRIVER = "ops/scripts/git_merge_driver_generated.sh"
GIT_TIMEOUT = 300


@dataclass(frozen=True)
class Regenerator:
    """One owner of regenerated files: how to rewrite them and how to prove them."""

    name: str
    owns: Callable[[str], bool]
    #: Run in order, each as ``python <argv...>`` from the worktree root.
    commands: tuple[tuple[str, ...], ...]
    validators: tuple[tuple[str, ...], ...]


def _sync_owns(path: str) -> bool:
    return is_generated_path(path) and path not in GENERATED_ELSEWHERE


#: Every generator this tool may run. A generated conflict owned by none of them is
#: refused. PE order: the templates, then core, then root (.gitattributes documents it).
REGENERATORS: tuple[Regenerator, ...] = (
    Regenerator(
        name="program-execution-manifests",
        owns=lambda path: path in PE_MANIFESTS,
        commands=(
            (
                f"{PE}/core/scripts/generate_manifest.py",
                f"{PE}/core/program-execution-controller-template",
            ),
            (
                f"{PE}/core/scripts/generate_manifest.py",
                f"{PE}/core/program-execution-blueprint-template",
            ),
            (f"{PE}/core/scripts/generate_manifest.py", f"{PE}/core"),
            (f"{PE}/scripts/generate_manifest.py",),
        ),
        validators=(
            (f"{PE}/scripts/validate_manifest.py",),
            (
                f"{PE}/core/program-execution-controller-template/scripts/validate_controller.py",
                f"{PE}/core/program-execution-controller-template",
            ),
            (
                f"{PE}/core/program-execution-blueprint-template/scripts/validate_blueprint.py",
                f"{PE}/core/program-execution-blueprint-template",
            ),
            (f"{PE}/core/scripts/validate_pair.py", f"{PE}/core", "--mode", "template"),
        ),
    ),
    Regenerator(
        name="sync-generated-artifacts",
        owns=_sync_owns,
        commands=(("ops/scripts/sync_generated_artifacts.py", "--force"),),
        validators=(("ops/scripts/sync_generated_artifacts.py", "--check"),),
    ),
    # The ADR index is generated elsewhere (GENERATED_ELSEWHERE), by its own owner: two
    # PRs that each add an ADR both rewrite it, so a catch-up conflicts there (#2160).
    Regenerator(
        name="adr-identity",
        owns=lambda path: path == "docs/decisions/README.md",
        commands=(("ops/scripts/validate_adr_identity.py", "--write"),),
        validators=(("ops/scripts/validate_adr_identity.py",),),
    ),
)


class Refused(Exception):
    """A precondition does not hold; nothing was pushed."""


@dataclass
class Report:
    repo: str
    pr: int
    status: str = "UNKNOWN"
    reason: str = ""
    head_ref: str = ""
    old_head: str = ""
    new_head: str = ""
    base: str = ""
    conflicts: list[str] = field(default_factory=list)
    regenerated: list[str] = field(default_factory=list)
    changed_generated: list[str] = field(default_factory=list)
    pushed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def _run(argv: list[str], cwd: Path, *, env: dict[str, str] | None = None):
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        argv,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        timeout=GIT_TIMEOUT,
        env=env,
    )


def _git(cwd: Path, *args: str) -> str:
    proc = _run(["git", *args], cwd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        raise RuntimeError(f"git {args[0]} failed: " + (detail[-1] if detail else "?"))
    return proc.stdout.strip()


def _owner(path: str) -> Regenerator | None:
    return next((r for r in REGENERATORS if r.owns(path)), None)


def plan_regenerators(conflicts: list[str], touched: list[str]) -> list[Regenerator]:
    """The generators to run: owners of every conflicted path and of every generated path
    the PR itself changed (its manifest must describe the merged tree, not its own)."""
    names: list[str] = []
    for path in [*conflicts, *touched]:
        owner = _owner(path)
        if owner is not None and owner.name not in names:
            names.append(owner.name)
    return [r for r in REGENERATORS if r.name in names]


def check_conflicts(conflicts: list[str], generated: list[str]) -> None:
    """Refuse a conflict this tool must not resolve."""
    hand = sorted(set(conflicts) - set(generated))
    if hand:
        raise Refused("conflict in non-generated paths needs a real resolution: " + ", ".join(hand))
    orphan = sorted(path for path in conflicts if _owner(path) is None)
    if orphan:
        raise Refused("no generator this tool may run owns: " + ", ".join(orphan))


def _pull(repo: str, pr: str) -> dict[str, Any]:
    import stack_safe_merge as ssm  # noqa: PLC0415

    return ssm._pull(repo, pr)


def _queued(repo: str, pr: str) -> bool | None:
    import stack_safe_merge as ssm  # noqa: PLC0415

    return ssm.queue_state(repo, pr).get("queued")


def refresh(
    repo: str, pr: str, *, clone: Path, dry_run: bool = False, catch_up: bool = False
) -> Report:
    report = Report(repo=repo, pr=int(pr))
    view = _pull(repo, pr)
    head = view.get("head") or {}
    base = str((view.get("base") or {}).get("ref") or "")
    report.head_ref = str(head.get("ref") or "")
    report.old_head = str(head.get("sha") or "").lower()
    report.base = base
    if str(view.get("state") or "") != "open":
        raise Refused(f"#{pr} is not open")
    if str(((head.get("repo") or {}).get("full_name")) or "").lower() != repo.lower():
        raise Refused(f"#{pr} comes from a fork; its branch is not ours to push")
    if not base or not report.head_ref or len(report.old_head) != 40:
        raise Refused(f"#{pr} has no readable base, head branch or head sha")
    if _queued(repo, pr):
        raise Refused(f"#{pr} is in the merge queue; a push would eject it")

    _git(
        clone,
        "fetch",
        "-q",
        "--no-tags",
        "origin",
        f"+refs/heads/{base}:refs/remotes/origin/{base}",
        f"+refs/heads/{report.head_ref}:refs/l9-regen/head/{int(pr)}",
    )
    fetched = _git(clone, "rev-parse", f"refs/l9-regen/head/{int(pr)}")
    if fetched != report.old_head:
        raise Refused(
            f"#{pr} head moved while reading it ({report.old_head[:12]} -> {fetched[:12]})"
        )

    before = github_merge_probe.probe(clone, f"origin/{base}", report.old_head)
    report.conflicts = before.conflicts
    behind = (
        _run(
            ["git", "merge-base", "--is-ancestor", f"origin/{base}", report.old_head], clone
        ).returncode
        != 0
    )
    if before.clean and not (catch_up and behind):
        report.status, report.reason = "NOTHING_TO_DO", "merges onto the base as GitHub would"
        return report
    check_conflicts(before.conflicts, before.generated)
    merge_base = github_merge_probe.ensure_merge_base(clone, f"origin/{base}", report.old_head)
    touched = _git(clone, "diff", "--name-only", merge_base, report.old_head).splitlines()
    plan = plan_regenerators(before.conflicts, touched)

    scratch = Path(tempfile.mkdtemp(prefix=f"l9-regen-{int(pr)}-"))
    tree = scratch / "wt"
    try:
        _git(clone, "worktree", "add", "-q", "--detach", str(tree), report.old_head)
        # Keep ours on the regenerated files (the repository's own driver), then let
        # their generators rewrite them for the merged tree. Nothing is committed until
        # every generator and validator has passed.
        driver = f"bash {tree / DRIVER} %O %A %B %P"
        merge = _run(
            [
                "git",
                "-c",
                f"merge.l9-generated.driver={driver}",
                "merge",
                "--no-ff",
                "--no-commit",
                f"origin/{base}",
            ],
            tree,
        )
        unmerged = _git(tree, "diff", "--name-only", "--diff-filter=U").splitlines()
        if unmerged:
            raise Refused("merge left unmerged paths: " + ", ".join(unmerged))
        if not _in_merge(tree):
            raise RuntimeError("merge did not start: " + (merge.stderr or merge.stdout).strip())
        for regen in plan:
            for argv in regen.commands:
                step = _run([sys.executable, "-B", *argv], tree)
                if step.returncode != 0:
                    detail = step.stderr.strip()[-400:]
                    raise Refused(f"{regen.name}: {' '.join(argv)} failed: {detail}")
            for argv in regen.validators:
                check = _run([sys.executable, "-B", *argv], tree)
                if check.returncode != 0:
                    detail = (check.stdout + check.stderr).strip()[-400:]
                    raise Refused(f"{regen.name}: validator {argv[0]} failed: {detail}")
        report.regenerated = [r.name for r in plan]
        # What the generators changed on top of the merge result (worktree vs index).
        changed = _git(tree, "diff", "--name-only").splitlines()
        stray = sorted(path for path in changed if not _owner(path))
        if stray:
            raise Refused("a generator wrote outside its own files: " + ", ".join(stray))
        report.changed_generated = sorted(changed)
        if changed:
            _git(tree, "add", "--", *changed)
        _git(
            tree,
            "commit",
            "-q",
            "-m",
            f"merge origin/{base}; regenerate "
            + (", ".join(report.regenerated) or "nothing")
            + " (regen_refresh)",
        )
        report.new_head = _git(tree, "rev-parse", "HEAD")
        after = github_merge_probe.probe(clone, f"origin/{base}", report.new_head)
        if not after.clean:
            raise Refused("still conflicts as GitHub merges: " + ", ".join(after.conflicts))
        if dry_run:
            report.status, report.reason = "DRY_RUN", "refreshed locally; not pushed"
            return report
        _git(tree, "push", "-q", "origin", f"HEAD:refs/heads/{report.head_ref}")
        report.pushed = True
        report.status = "REFRESHED"
        report.reason = (
            f"merged origin/{base} into {report.head_ref}, regenerated "
            + ", ".join(report.regenerated)
            + "; CI reruns on the new head, then enqueue it again"
        )
        return report
    finally:
        _run(["git", "worktree", "remove", "--force", str(tree)], clone)
        shutil.rmtree(scratch, ignore_errors=True)


def _in_merge(tree: Path) -> bool:
    proc = _run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], tree)
    return proc.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--pr", required=True, help="pull request number")
    parser.add_argument("--dry-run", action="store_true", help="refresh locally, do not push")
    parser.add_argument(
        "--catch-up",
        action="store_true",
        help="also merge the base into a clean PR that is behind it (a stalled required check)",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    import stack_safe_merge as ssm  # noqa: PLC0415

    clone = ssm.queue_repo_clone(args.repo)
    if clone is None:
        print(
            f"FAIL: run from a clone of {args.repo} or set {ssm.QUEUE_REPO_PATH_ENV}",
            file=sys.stderr,
        )
        return 2
    try:
        report = refresh(
            args.repo, args.pr, clone=clone, dry_run=args.dry_run, catch_up=args.catch_up
        )
        code = 0
    except Refused as exc:
        report = Report(repo=args.repo, pr=int(args.pr), status="REFUSED", reason=str(exc))
        code = 1
    except (RuntimeError, github_merge_probe.ProbeError, subprocess.SubprocessError) as exc:
        report = Report(repo=args.repo, pr=int(args.pr), status="ERROR", reason=str(exc))
        code = 2
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    print(f"{report.status}: {args.repo}#{args.pr} -- {report.reason}", file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
