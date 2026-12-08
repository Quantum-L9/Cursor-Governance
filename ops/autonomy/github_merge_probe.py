#!/usr/bin/env python3
"""Merge the way GitHub merges: no custom merge driver, ever.

Why this exists. Cursor-Governance marks its regenerated files ``merge=l9-generated``
in ``.gitattributes``, and ``ensure_git_merge_drivers.sh`` registers a keep-ours driver
for that name in every clone. Locally, two branches that both regenerated
``environment/program-execution/MANIFEST.json`` therefore merge "cleanly". GitHub never
runs a custom merge driver: its PR mergeability and its merge-queue group builds use
git's own text merge, so the same pair is a real conflict there. A probe that runs in a
configured clone answers the wrong question, and the merge queue then ejects the PR with
no reason (2026-12-07: #1573 and #1585, twice each).

This module answers the right question. Every merge runs in a throwaway bare git
directory that borrows the repository's object store through ``objects/info/alternates``
and has no config, no ``info/attributes``, no global or system config. An attribute that
names a driver nobody registered falls back to git's built-in text merge, which is what
GitHub does.

It also builds the *queue tip*: the base merged with each PR ahead in the queue, in
order, as GitHub's merge group would. A PR that merges cleanly onto ``main`` can still
conflict with an entry ahead of it, and that is exactly the PR the queue ejects.

The generated-path set is the union the rest of the repository already uses:
``sync_generated_artifacts.is_generated_path`` (the publish/board prefixes) and the paths
the BASE tree declares ``merge=l9-generated`` (``pr_overlap_check.declared_generated_paths``,
which cannot be widened by the branch under test). The two used to disagree, so the PE
manifests read as generated to the overlap gate and as hand-written to pr_board.

    probe --base <rev> --head <rev> [--ahead <rev> ...] [--json]
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE.parent / "scripts"
for _path in (str(_HERE), str(_SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from sync_generated_artifacts import is_generated_path  # noqa: E402

#: One merge must not hang a board or a queue run.
GIT_TIMEOUT_SECONDS = 60

#: Identity for the scratch commits that stand in for queue-group merges. They live only
#: in the throwaway git directory and are never written to the repository.
_SCRATCH_IDENTITY = {
    "GIT_AUTHOR_NAME": "l9-merge-probe",
    "GIT_AUTHOR_EMAIL": "merge-probe@invalid",
    "GIT_COMMITTER_NAME": "l9-merge-probe",
    "GIT_COMMITTER_EMAIL": "merge-probe@invalid",
}


class ProbeError(RuntimeError):
    """The probe could not answer. Callers fail closed on it."""


@dataclass
class ProbeResult:
    """What GitHub's own merge of ``head`` onto ``base`` (+ ``ahead``) would conflict on."""

    conflicts: list[str] = field(default_factory=list)
    #: ``base`` when no ``ahead`` was given, else ``tip``.
    against: str = "base"
    #: Entries of ``ahead`` (as given) that ``head`` conflicts with on their own.
    blockers: list[str] = field(default_factory=list)
    #: Entries of ``ahead`` that could not be merged onto the tip in front of them:
    #: GitHub will eject those itself, so they are skipped when building the tip.
    unbuildable_ahead: list[str] = field(default_factory=list)
    #: Conflicted paths the base declares regenerated (prefix set or merge=l9-generated).
    generated: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not self.conflicts

    @property
    def generated_only(self) -> bool:
        return bool(self.conflicts) and set(self.conflicts) <= set(self.generated)

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["clean"] = self.clean
        data["generated_only"] = self.generated_only
        return data


def _clean_env() -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") or key == "GIT_EXEC_PATH"
    }
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_ATTR_NOSYSTEM"] = "1"
    env.update(_SCRATCH_IDENTITY)
    return env


def _run(argv: Sequence[str], *, cwd: Path | None = None, env: dict[str, str] | None = None):
    try:
        return subprocess.run(  # noqa: S603 - fixed argv, no shell
            list(argv),
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_SECONDS,
            env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProbeError(f"{argv[0]} failed to run: {exc}") from exc


def resolve(repo: Path, rev: str) -> str:
    """The commit ``rev`` names in ``repo`` (refs live there, not in the scratch dir)."""
    proc = _run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"])
    sha = (proc.stdout or "").strip()
    if proc.returncode != 0 or len(sha) != 40:
        raise ProbeError(f"cannot resolve {rev!r} in {repo}")
    return sha


@contextlib.contextmanager
def scratch_git(repo: Path) -> Iterator[Path]:
    """A bare git dir that sees ``repo``'s objects and none of its config or drivers."""
    proc = _run(
        ["git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-path", "objects"]
    )
    objects = (proc.stdout or "").strip()
    if proc.returncode != 0 or not objects or not Path(objects).is_dir():
        raise ProbeError(f"cannot locate the object store of {repo}")
    env = _clean_env()
    with tempfile.TemporaryDirectory(prefix="l9-merge-probe-") as scratch:
        gitdir = Path(scratch) / "probe.git"
        init = _run(["git", "init", "-q", "--bare", str(gitdir)], env=env)
        if init.returncode != 0:
            raise ProbeError("cannot create the scratch git directory")
        alternates = gitdir / "objects" / "info" / "alternates"
        alternates.parent.mkdir(parents=True, exist_ok=True)
        alternates.write_text(objects + "\n", encoding="utf-8")
        attributes = gitdir / "info" / "attributes"
        if attributes.exists():
            attributes.unlink()
        yield gitdir


def _merge_tree(gitdir: Path, ours: str, theirs: str) -> tuple[str, list[str]]:
    """(tree oid, conflicted paths) of git's own merge of two commits."""
    proc = _run(
        [
            "git",
            f"--git-dir={gitdir}",
            "-c",
            f"core.attributesFile={os.devnull}",
            "merge-tree",
            "--write-tree",
            "--name-only",
            "--no-messages",
            ours,
            theirs,
        ],
        env=_clean_env(),
    )
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    if proc.returncode not in (0, 1) or not lines:
        detail = (proc.stderr or "").strip().splitlines()
        raise ProbeError(
            f"git merge-tree {ours[:12]} {theirs[:12]} failed: "
            + (detail[0] if detail else f"exit {proc.returncode}")
        )
    tree, paths = lines[0], lines[1:]
    if proc.returncode == 0:
        return tree, []
    return tree, sorted(dict.fromkeys(paths))


def _commit_tree(gitdir: Path, tree: str, *parents: str) -> str:
    argv = ["git", f"--git-dir={gitdir}", "commit-tree", tree, "-m", "l9 merge probe"]
    for parent in parents:
        argv += ["-p", parent]
    proc = _run(argv, env=_clean_env())
    sha = (proc.stdout or "").strip()
    if proc.returncode != 0 or len(sha) != 40:
        raise ProbeError("cannot write a scratch merge commit")
    return sha


#: How far a shallow clone is deepened, per attempt and in total, to find a merge base.
DEEPEN_STEP = 200
DEEPEN_ATTEMPTS = 8


def _is_shallow(repo: Path) -> bool:
    proc = _run(["git", "-C", str(repo), "rev-parse", "--is-shallow-repository"])
    return (proc.stdout or "").strip() == "true"


def ensure_merge_base(repo: Path, ours: str, theirs: str) -> str:
    """The merge base of two commits, deepening a shallow clone until it exists.

    A shallow clone (CI checkouts, cloud sessions) often lacks the common ancestor, and git
    then merges as if the two sides were unrelated: the answer looks like one but is not.
    Never answer from that state. Raises ProbeError when no merge base can be found.
    """
    for attempt in range(DEEPEN_ATTEMPTS + 1):
        proc = _run(["git", "-C", str(repo), "merge-base", ours, theirs])
        sha = (proc.stdout or "").strip()
        if proc.returncode == 0 and len(sha) == 40:
            return sha
        if attempt == DEEPEN_ATTEMPTS or not _is_shallow(repo):
            break
        _run(
            [
                "git",
                "-C",
                str(repo),
                "fetch",
                "-q",
                "--no-tags",
                f"--deepen={DEEPEN_STEP}",
                "origin",
            ]
        )
    raise ProbeError(f"no merge base for {ours[:12]} and {theirs[:12]} in {repo}")


def generated_subset(repo: Path, base: str, paths: Sequence[str]) -> list[str]:
    """The members of ``paths`` that the BASE tree treats as regenerated."""
    import pr_overlap_check  # noqa: PLC0415 - heavy import, only when there is a conflict

    unique = sorted({p for p in paths if p})
    declared = pr_overlap_check.declared_generated_paths(repo, base, unique) if unique else set()
    return [p for p in unique if p in declared or is_generated_path(p)]


def probe(repo: Path, base: str, head: str, ahead: Sequence[str] = ()) -> ProbeResult:
    """Conflicts of ``head`` merged onto ``base`` followed by each of ``ahead``, as GitHub would.

    ``ahead`` is the queue in front of ``head`` (oldest first). An entry that does not
    merge onto the tip before it is recorded in ``unbuildable_ahead`` and skipped, since
    GitHub ejects it and builds the rest without it.
    """
    repo = Path(repo)
    base_sha = resolve(repo, base)
    head_sha = resolve(repo, head)
    ahead_shas = [(rev, resolve(repo, rev)) for rev in ahead]
    result = ProbeResult(against="tip" if ahead_shas else "base")
    for _, sha in [*ahead_shas, (head, head_sha)]:
        ensure_merge_base(repo, base_sha, sha)
    with scratch_git(repo) as gitdir:
        tip = base_sha
        for rev, sha in ahead_shas:
            tree, conflicts = _merge_tree(gitdir, tip, sha)
            if conflicts:
                result.unbuildable_ahead.append(rev)
                continue
            tip = _commit_tree(gitdir, tree, tip, sha)
        _, conflicts = _merge_tree(gitdir, tip, head_sha)
        result.conflicts = conflicts
        if conflicts and ahead_shas:
            # Who does it collide with? Each entry ahead, merged alone onto the base.
            for rev, sha in ahead_shas:
                if rev in result.unbuildable_ahead:
                    continue
                pair_tree, pair_conflicts = _merge_tree(gitdir, base_sha, sha)
                if pair_conflicts:
                    continue
                pair_tip = _commit_tree(gitdir, pair_tree, base_sha, sha)
                _, against_entry = _merge_tree(gitdir, pair_tip, head_sha)
                if set(against_entry) & set(conflicts):
                    result.blockers.append(rev)
    if result.conflicts:
        result.generated = generated_subset(repo, base_sha, result.conflicts)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".", help="repository path (default: cwd)")
    parser.add_argument("--base", required=True, help="base revision, e.g. origin/main")
    parser.add_argument("--head", required=True, help="revision to merge")
    parser.add_argument(
        "--ahead", action="append", default=[], help="queue entry ahead (repeatable, in order)"
    )
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    try:
        result = probe(Path(args.repo), args.base, args.head, args.ahead)
    except ProbeError as exc:
        print(f"UNKNOWN: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    elif result.clean:
        print(f"CLEAN: {args.head} merges onto {result.against} as GitHub would")
    else:
        kind = "generated-only" if result.generated_only else "real"
        print(f"CONFLICT ({kind}) against {result.against}: " + ", ".join(result.conflicts))
        if result.blockers:
            print("  collides with: " + ", ".join(result.blockers))
    return 0 if result.clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
