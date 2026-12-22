#!/usr/bin/env python3
"""Run a test command on one git tree of an audit, once, and cache the result.

The probes of an audit test the same trees again and again: the head for validation, the
base for discrimination and CI causality, every merged tree, and the verifier the same heads
once more. This script keys a run by the git TREE it tests and the exact command, so each
(tree, command) pair executes once per run directory; every later caller, lane or verifier,
reads the record instead.

  run_tests.py --run-dir RUN --clone CLONE --ref REF [--env K=V ...] [--fresh] -- COMMAND...

REF is a commit or tree sha, ``pr/N`` (the frozen head of PR N), ``base:N`` (PR N's base
sha from its snapshot), or ``merged:A+B[+C]`` (the merge-tree of those PR heads).

Layout under RUN:
  work/mt/                      shared, no-checkout scratch clone of CLONE (merge-tree writes here,
                                never into CLONE's object store)
  work/trees/<tree>/            the tree checked out once, as a git checkout sharing work/mt's
                                objects (so ``git ls-files`` works inside it), stamped .l9-tree
  work/slots/<i>.lock           one per running test command (see below)
  runs/tests/<tree>/<key>.json  the record (schemas/test-run.schema.json); <key>.log the output

The command runs inside the checked-out tree with its bytecode sent to RUN/work/pycache
(PYTHONPYCACHEPREFIX) and pytest's cache provider off, so the shared tree stays as checked out
while a second command on it does not compile the same modules again. A record is written only after the
command exits: an interrupted run leaves none and is re-run. ``--fresh`` re-runs a cached
pair and keeps the earlier record beside the new one. Two callers of one pair never run it
twice: the second waits on the first's lock and reads its record.

At most SLOTS test commands of one run directory execute at a time, however many lanes ask:
SLOTS is ``L9_PR_AUDIT_TEST_SLOTS``, else the CPU count. A caller waits for a free slot; a
cached record never takes one.

Prints the record path then the record; exits with the command's exit code (cached or not).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "l9.pr-audit.test-run/v1"
SHA = re.compile(r"^[0-9a-f]{40}$")
LOCK_POLL_S = 0.5
LOCK_STALE_S = 6 * 3600
IDENT = ("-c", "user.name=l9-pr-audit", "-c", "user.email=l9-pr-audit@invalid")
COUNTS = {
    "passed": re.compile(r"(\d+) passed"),
    "failed": re.compile(r"(\d+) failed"),
    "errors": re.compile(r"(\d+) errors?\b"),
}


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and done.returncode != 0:
        raise SystemExit(f"FAIL: git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


class Lock:
    """An atomic mkdir lock. A holder whose pid is gone, or older than LOCK_STALE_S, is stale."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def try_acquire(self) -> bool:
        """Take the lock if it is free (or its holder is stale); never wait."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                self.path.mkdir()
                (self.path / "pid").write_text(str(os.getpid()))
                return True
            except FileExistsError:
                if not self._stale():
                    return False
                shutil.rmtree(self.path, ignore_errors=True)
        return False

    def __enter__(self) -> Lock:
        while not self.try_acquire():
            time.sleep(LOCK_POLL_S)
        return self

    def _stale(self) -> bool:
        try:
            pid = int((self.path / "pid").read_text())
            age = time.time() - self.path.stat().st_mtime
        except (OSError, ValueError):
            return False  # being created right now: wait
        if age > LOCK_STALE_S:
            return True
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        return False

    def __exit__(self, *_: object) -> None:
        shutil.rmtree(self.path, ignore_errors=True)


def slots() -> int:
    """How many test commands of one run directory may execute at once (at least 1)."""
    raw = os.environ.get("L9_PR_AUDIT_TEST_SLOTS", "").strip()
    try:
        wanted = int(raw) if raw else (os.cpu_count() or 1)
    except ValueError:
        raise SystemExit(f"FAIL: L9_PR_AUDIT_TEST_SLOTS={raw!r} is not an integer") from None
    return max(1, wanted)


class Slot:
    """One of the run's SLOTS execution slots: RUN/work/slots/<i>.lock, held while a command runs."""

    def __init__(self, run: Path) -> None:
        self.dir = run / "work" / "slots"
        self.held: Lock | None = None

    def __enter__(self) -> Slot:
        while True:
            for i in range(slots()):
                lock = Lock(self.dir / f"{i}.lock")
                if lock.try_acquire():
                    self.held = lock
                    return self
            time.sleep(LOCK_POLL_S)

    def __exit__(self, *exc: object) -> None:
        if self.held is not None:
            self.held.__exit__(*exc)
            self.held = None


def scratch_clone(run: Path, clone: Path) -> Path:
    """RUN/work/mt: a shared no-checkout clone carrying the audited clone's PR head refs."""
    mt = run / "work" / "mt"
    with Lock(run / "work" / "mt.lock"):
        if not (mt / "HEAD").exists() and not (mt / ".git").exists():
            subprocess.run(
                ["git", "clone", "--quiet", "--no-checkout", "--shared", str(clone), str(mt)],
                check=True,
            )
        git(mt, "fetch", "--quiet", "origin", "+refs/remotes/origin/pr/*:refs/remotes/origin/pr/*")
    return mt


def _frozen_heads(run: Path) -> dict[int, str]:
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    return {p["pr"]: p["head_sha"] for p in frozen["prs"] + frozen.get("external_prs", [])}


def resolve(run: Path, mt: Path, ref: str) -> dict:
    """{tree_sha, commit_sha|None, merged_from}: what REF tests, as a git tree."""
    heads = _frozen_heads(run)
    commit: str | None
    merged_from: list[str] = []
    if ref.startswith("pr/"):
        commit = heads[int(ref[3:])]
    elif ref.startswith("base:"):
        snap = json.loads((run / "snapshots" / f"pr-{int(ref[5:])}.json").read_text())
        commit = snap["base_sha"]
    elif ref.startswith("merged:"):
        merged_from = [heads[int(n)] for n in ref[7:].split("+")]
        if len(merged_from) < 2:
            raise SystemExit("FAIL: merged: names at least two PRs")
        tree = None
        base = merged_from[0]
        rest = merged_from[1:]
        for i, other in enumerate(rest):
            done = subprocess.run(
                ["git", "-C", str(mt), "merge-tree", "--write-tree", base, other],
                capture_output=True,
                text=True,
            )
            if done.returncode != 0:
                raise SystemExit(f"FAIL: {ref} does not merge cleanly:\n{done.stdout.strip()}")
            tree = done.stdout.split()[0]
            if i < len(rest) - 1:
                # Fold the next PR in on top of the merge so far (scratch clone only).
                base = git(
                    mt,
                    *IDENT,
                    "commit-tree",
                    tree,
                    "-p",
                    base,
                    "-p",
                    other,
                    "-m",
                    f"l9-pr-audit {ref}",
                )
        return {"tree_sha": tree, "commit_sha": None, "merged_from": merged_from}
    else:
        commit = ref
    kind = git(mt, "cat-file", "-t", commit)
    if kind == "tree":
        return {"tree_sha": commit, "commit_sha": None, "merged_from": []}
    if kind != "commit":
        raise SystemExit(f"FAIL: {ref} resolves to a {kind}, not a commit or tree")
    commit = git(mt, "rev-parse", commit)
    return {
        "tree_sha": git(mt, "rev-parse", f"{commit}^{{tree}}"),
        "commit_sha": commit,
        "merged_from": merged_from,
    }


def extract(run: Path, mt: Path, tree: str, commit: str | None = None) -> Path:
    """RUN/work/trees/<tree>: a git checkout of the tree, made once and stamped with its sha.

    It is a repository of its own that borrows the scratch clone's objects (an alternate, as
    ``git clone --shared`` sets up), detached at COMMIT, so commands that ask git about the
    tree (``git ls-files``) work as they do in CI. It is not made with ``git clone``: git
    ignores ``--shared`` when the source is shallow and then copies only what the source's
    branches reach, which leaves out the PR heads. A tree with no commit of its own (a merged
    tree, a bare tree sha) gets a parentless one in the scratch clone.
    """
    dest = run / "work" / "trees" / tree
    stamp = dest / ".l9-tree"
    with Lock(run / "work" / "trees" / f"{tree}.lock"):
        if stamp.is_file() and stamp.read_text().strip() == tree:
            return dest
        if commit is None:
            commit = git(mt, *IDENT, "commit-tree", tree, "-m", f"l9-pr-audit tree {tree}")
        tmp = Path(tempfile.mkdtemp(prefix=f".{tree[:12]}-", dir=dest.parent))
        try:
            git(tmp, "init", "--quiet")
            objects = Path(git(mt, "rev-parse", "--path-format=absolute", "--git-path", "objects"))
            (tmp / ".git" / "objects" / "info" / "alternates").write_text(f"{objects}\n")
            shallow = Path(git(mt, "rev-parse", "--path-format=absolute", "--git-path", "shallow"))
            if shallow.is_file():  # the same history boundary as the clone it borrows from
                shutil.copyfile(shallow, tmp / ".git" / "shallow")
            git(tmp, "checkout", "--quiet", "--detach", commit)
            # The stamp is the audit's, not the tree's: keep `git status` in the checkout clean.
            with (tmp / ".git" / "info" / "exclude").open("a") as fh:
                fh.write("/.l9-tree\n")
            (tmp / ".l9-tree").write_text(tree + "\n")
            if dest.exists():
                shutil.rmtree(dest)
            tmp.rename(dest)
        finally:
            if tmp.exists():  # a failed checkout leaves nothing behind
                shutil.rmtree(tmp, ignore_errors=True)
    return dest


def run_key(argv: list[str], env: dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps({"argv": argv, "env": dict(sorted(env.items()))}, sort_keys=True).encode()
    ).hexdigest()[:32]


def parse_counts(text: str) -> dict[str, int | None]:
    tail = "\n".join(text.strip().splitlines()[-5:])
    return {k: (int(m.group(1)) if (m := rx.search(tail)) else None) for k, rx in COUNTS.items()}


def run_once(
    run: Path,
    clone: Path,
    ref: str,
    argv: list[str],
    env: dict[str, str] | None = None,
    fresh: bool = False,
) -> tuple[Path, dict]:
    """The record of ``argv`` on REF's tree: read from the cache, or executed once and cached."""
    env = env or {}
    mt = scratch_clone(run, clone)
    target = resolve(run, mt, ref)
    tree = target["tree_sha"]
    key = run_key(argv, env)
    out_dir = run / "runs" / "tests" / tree
    record_path = out_dir / f"{key}.json"
    with Lock(out_dir / f"{key}.lock"):
        if record_path.is_file() and not fresh:
            record = json.loads(record_path.read_text())
            if target["commit_sha"] and target["commit_sha"] not in record["commits"]:
                record["commits"].append(target["commit_sha"])
                record_path.write_text(json.dumps(record, indent=1))
            return record_path, record
        if record_path.is_file():
            previous = json.loads(record_path.read_text())
            stamp = previous["started_at"].replace(":", "").replace("-", "")
            record_path.rename(out_dir / f"{key}.{stamp}.json")
        tree_dir = extract(run, mt, tree, target["commit_sha"])
        log = out_dir / f"{key}.log"
        child_env = {
            **os.environ,
            "PYTHONPYCACHEPREFIX": str((run / "work" / "pycache").resolve()),
            "PYTEST_ADDOPTS": " ".join(
                x for x in (os.environ.get("PYTEST_ADDOPTS", ""), "-p no:cacheprovider") if x
            ),
            **env,
        }
        # A governed session exports PYTHONDONTWRITEBYTECODE=1, which would defeat the prefix.
        if "PYTHONDONTWRITEBYTECODE" not in env:
            child_env.pop("PYTHONDONTWRITEBYTECODE", None)
        with Slot(run):
            started = datetime.now(UTC)
            t0 = time.monotonic()
            with log.open("w") as fh:
                done = subprocess.run(
                    argv, cwd=tree_dir, env=child_env, stdout=fh, stderr=subprocess.STDOUT
                )
            duration = round(time.monotonic() - t0, 3)
        text = log.read_text(errors="replace")
        record = {
            "schema": SCHEMA,
            "ref": ref,
            "tree_sha": tree,
            "commits": [target["commit_sha"]] if target["commit_sha"] else [],
            "merged_from": target["merged_from"],
            "argv": argv,
            "command": shlex.join(argv),
            "env": env,
            "exit_code": done.returncode,
            "result": "PASS" if done.returncode == 0 else "FAIL",
            **parse_counts(text),
            "duration_s": duration,
            "started_at": started.isoformat(timespec="seconds"),
            "log_path": log.relative_to(run).as_posix(),
            "git_checkout": True,
        }
        tmp = record_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, indent=1))
        tmp.rename(record_path)
    return record_path, record


def ci_owned(run: Path, ref: str, argv: list[str]) -> bool:
    """Whether ARGV on REF is exactly the planned run of a tree CI already tested."""
    path = run / "lanes.plan.json"
    trees = json.loads(path.read_text()).get("trees", {}) if path.is_file() else {}
    return any(
        e.get("ci_owned") and e["ref"] == ref and e["argv"] == argv
        for entries in trees.values()
        for e in entries
    )


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--clone", type=Path, required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--env", action="append", default=[], metavar="K=V")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    argv = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not argv:
        ap.error("give the command after --")
    if not args.fresh and ci_owned(args.run_dir, args.ref, argv):
        ap.error(
            f"CI already ran this selection on {args.ref} (ci_owned in lanes.plan.json): cite the "
            "PR's check runs. Pass --fresh to run it here anyway, for example to test for a flake"
        )
    env = dict(item.split("=", 1) for item in args.env)
    path, record = run_once(args.run_dir, args.clone, args.ref, argv, env, args.fresh)
    print(path.relative_to(args.run_dir).as_posix())
    print(json.dumps(record, indent=1))
    return int(record["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
