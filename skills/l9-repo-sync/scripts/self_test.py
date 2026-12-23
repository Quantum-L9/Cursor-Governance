#!/usr/bin/env python3
"""Fixture self-test: /ff parks unique work and never deletes it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FF = ROOT / "scripts" / "ff.sh"


_HOST_LEAKS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_COMMON_DIR",
    "GIT_PREFIX",
    "GITHUB_ACTIONS",
    "GITHUB_EVENT_PATH",
    "GITHUB_WORKSPACE",
    "GOVERNANCE_GITHUB_BRANCH",
    "CURSOR_GOVERNANCE_DIR",
)


def run(
    cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    merged = dict(os.environ)
    for key in _HOST_LEAKS:
        merged.pop(key, None)
    # The fixtures assume `git init --bare` yields HEAD -> refs/heads/main; on a
    # host where init.defaultBranch is unset git uses master, the bare remote's
    # HEAD dangles, and clones land on an unborn branch instead of main.
    merged["GIT_CONFIG_COUNT"] = "2"
    merged["GIT_CONFIG_KEY_0"] = "init.defaultBranch"
    merged["GIT_CONFIG_VALUE_0"] = "main"
    merged["GIT_CONFIG_KEY_1"] = "core.excludesFile"
    merged["GIT_CONFIG_VALUE_1"] = ""
    if env:
        merged.update(env)
    return subprocess.run(
        cmd, cwd=str(cwd) if cwd else None, text=True, capture_output=True, env=merged
    )


def git(repo: Path, *args: str) -> None:
    proc = run(["git", "-C", str(repo), *args])
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")


def _init_clone(path: Path) -> None:
    run(["git", "init", str(path)])
    git(path, "config", "user.email", "test@example.com")
    git(path, "config", "user.name", "Test")


def _fail(msg: str) -> int:
    print(f"FAIL: {msg}", file=sys.stderr)
    return 1


def test_behind_with_colliding_and_hold() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "tracked.txt").write_text("v1\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        # A fresh bare repo points HEAD at the host's init.defaultBranch
        # (often master); a second clone would then check out nothing and
        # push its "ahead" commit to the wrong branch, silently voiding the
        # behind-origin premise of this scenario.
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        other = Path(tmp) / "other"
        run(["git", "clone", str(remote), str(other)])
        git(other, "config", "user.email", "test@example.com")
        git(other, "config", "user.name", "Test")
        (other / "tracked.txt").write_text("v2\n", encoding="utf-8")
        (other / "landed.md").write_text("now tracked on main\n", encoding="utf-8")
        git(other, "add", "tracked.txt", "landed.md")
        git(other, "commit", "-m", "ahead")
        git(other, "push")

        (clone / ".venv").mkdir()
        (clone / ".venv" / "pyvenv.cfg").write_text("home = /tmp\n", encoding="utf-8")
        (clone / ".env.local").write_text(
            "DEEPSEEK_API_KEY=sk-TEST-KEEP-NOT-REAL\n", encoding="utf-8"
        )
        (clone / ".claude").mkdir()
        (clone / ".claude" / "settings.local.json").write_text("{}\n", encoding="utf-8")
        (clone / "notes.untracked").write_text("keep me\n", encoding="utf-8")
        (clone / "landed.md").write_text("local untracked copy\n", encoding="utf-8")
        (clone / "tracked.txt").write_text("local-dirty\n", encoding="utf-8")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}", file=sys.stderr
            )
            return 1
        if not (clone / ".venv" / "pyvenv.cfg").is_file():
            return _fail(".venv was removed")
        if (clone / ".env.local").read_text(
            encoding="utf-8"
        ) != "DEEPSEEK_API_KEY=sk-TEST-KEEP-NOT-REAL\n":
            return _fail(".env.local was removed or changed")
        if (clone / ".claude" / "settings.local.json").read_text(encoding="utf-8") != "{}\n":
            return _fail(".claude/settings.local.json was removed or changed")
        if (clone / "notes.untracked").read_text(encoding="utf-8") != "keep me\n":
            return _fail("untracked file lost or changed")
        landed = (clone / "landed.md").read_text(encoding="utf-8")
        if landed != "now tracked on main\n":
            return _fail(
                "landed.md was not caught up from origin/main got="
                + repr(landed)
                + " stdout="
                + repr(proc.stdout)
            )
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "local-dirty\n":
            return _fail("unique dirty was not restored to its original home")
        committed = run(["git", "-C", str(clone), "show", "HEAD:tracked.txt"]).stdout
        if committed != "v2\n":
            return _fail("HEAD:tracked.txt must be origin/main after catch-up")
        if "class=unique" not in proc.stdout:
            return _fail("did not classify unique dirty tracked")
        if "restored parked tracked.txt to original home" not in proc.stdout:
            return _fail("missing restore-to-home log for unique dirty")
        refs = run(
            [
                "git",
                "-C",
                str(clone),
                "for-each-ref",
                "--format=%(refname)",
                "refs/l9/preserved/ff-dirty/",
            ]
        )
        if not refs.stdout.strip():
            return _fail("dirty-tracked was not parked")
    return 0


def test_ignored_colliding_untracked_is_parked() -> int:
    """A gitignored colliding copy must not hide a path origin/main now tracks.

    The fixture ignores `landed.md` via `.gitignore`; `run()` pins
    `core.excludesFile` to empty, so this scenario is about gitignore rather
    than excludesfile. `ls-files --others` would miss it; intersecting the
    index with origin's tree does not.
    """
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "tracked.txt").write_text("v1\n", encoding="utf-8")
        (clone / ".gitignore").write_text("landed.md\n", encoding="utf-8")
        git(clone, "add", "tracked.txt", ".gitignore")
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        other = Path(tmp) / "other"
        run(["git", "clone", str(remote), str(other)])
        git(other, "config", "user.email", "test@example.com")
        git(other, "config", "user.name", "Test")
        (other / "landed.md").write_text("now tracked on main\n", encoding="utf-8")
        git(other, "add", "-f", "landed.md")
        git(other, "commit", "-m", "track landed.md")
        git(other, "push")

        (clone / "landed.md").write_text("local ignored copy\n", encoding="utf-8")
        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        landed = (clone / "landed.md").read_text(encoding="utf-8")
        if landed != "now tracked on main\n":
            return _fail("ignored colliding untracked was not caught up got=" + repr(landed))
        hold_hits = list(home.joinpath(".cursor/l9-ff-hold").rglob("landed.md"))
        if not any(p.read_text(encoding="utf-8") == "local ignored copy\n" for p in hold_hits):
            return _fail("ignored colliding bytes were not copied to l9-ff-hold")
        if "parked untracked-that-main-tracks: landed.md" not in proc.stdout:
            return _fail("missing park log for ignored colliding path")
    return 0


def _origin_clone_and_peer(tmp: Path) -> tuple[Path, Path, Path]:
    """A bare origin on `main` with one base commit, a clone, and a peer clone.

    The peer pushes to origin so the clone falls behind; every behind-origin
    scenario starts from this shape.
    """
    remote = tmp / "remote.git"
    clone = tmp / "clone"
    run(["git", "init", "--bare", str(remote)])
    run(["git", "clone", str(remote), str(clone)])
    git(clone, "config", "user.email", "test@example.com")
    git(clone, "config", "user.name", "Test")
    (clone / "tracked.txt").write_text("v1\n", encoding="utf-8")
    git(clone, "add", "tracked.txt")
    git(clone, "commit", "-m", "base")
    git(clone, "branch", "-M", "main")
    git(clone, "push", "-u", "origin", "main")
    git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

    other = tmp / "other"
    run(["git", "clone", str(remote), str(other)])
    git(other, "config", "user.email", "test@example.com")
    git(other, "config", "user.name", "Test")
    return remote, clone, other


def _velocity_fixture(tmp: Path, origin_paths: int) -> tuple[Path, Path]:
    """A clone behind origin/main by `origin_paths` newly tracked files."""
    remote, clone, other = _origin_clone_and_peer(tmp)
    for i in range(origin_paths):
        (other / f"landed{i:03d}.md").write_text(f"origin {i}\n", encoding="utf-8")
    git(other, "add", "-A")
    git(other, "commit", "-m", f"track {origin_paths} paths")
    git(other, "push")
    return clone, remote


def _shim_bin(tmp: Path, name: str, body: str) -> Path:
    """A PATH-prepended wrapper for `name`, resolved against the real binary."""
    bin_dir = tmp / f"shim-{name}"
    bin_dir.mkdir(parents=True, exist_ok=True)
    real = subprocess.run(
        ["bash", "-lc", f"command -v {name}"], text=True, capture_output=True
    ).stdout.strip()
    shim = bin_dir / name
    shim.write_text(body.replace("@REAL@", real), encoding="utf-8")
    shim.chmod(0o755)
    return bin_dir


_GIT_COUNTER = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$L9_GIT_LOG"
exec @REAL@ "$@"
"""


def _run_ff_counting(tmp: Path, clone: Path, log: Path) -> subprocess.CompletedProcess[str]:
    home = tmp / "home"
    home.mkdir(exist_ok=True)
    bin_dir = _shim_bin(tmp, "git", _GIT_COUNTER)
    return run(
        ["bash", str(FF)],
        env={
            "CURSOR_GOVERNANCE_DIR": str(clone),
            "HOME": str(home),
            "L9_GIT_LOG": str(log),
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        },
    )


def test_origin_only_scan_is_fixed_cost() -> int:
    """The performance objective, measured — not asserted in a comment.

    The old shape ran one `git ls-files --error-unmatch` per origin path. The
    repaired scan enumerates twice regardless of how many paths origin tracks,
    so the number of enumeration processes must not grow with that count.
    This measures the enumeration calls only; asserting a total git count for
    all of /ff would couple the test to unrelated responsibilities.
    """
    counts: dict[int, int] = {}
    for n in (4, 40):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            clone, _ = _velocity_fixture(tmp, n)
            log = tmp / f"git-{n}.log"
            log.write_text("", encoding="utf-8")
            proc = _run_ff_counting(tmp, clone, log)
            if proc.returncode != 0:
                return _fail(f"ff.sh rc={proc.returncode} (n={n})\n{proc.stdout}\n{proc.stderr}")
            lines = log.read_text(encoding="utf-8").splitlines()
            if any("--error-unmatch" in line for line in lines):
                return _fail(f"per-path `ls-files --error-unmatch` returned (n={n})")
            counts[n] = sum(1 for line in lines if " ls-files" in line or " ls-tree" in line)
    if counts[4] != counts[40]:
        return _fail(
            "origin-only scan is not fixed cost: "
            f"{counts[4]} enumeration calls for 4 paths vs {counts[40]} for 40"
        )
    return 0


_FAILING = """#!/usr/bin/env bash
echo "@NAME@: injected failure" >&2
exit 9
"""


def _injected_failure_preserves_work(tool: str) -> int:
    """A failed origin-only computation must abort BEFORE reset --keep."""
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        clone, _ = _velocity_fixture(tmp, 3)
        # A gitignored local copy of a path origin now tracks: the exact bytes
        # a silent empty result would let reset --keep overwrite.
        (clone / ".gitignore").write_text("landed000.md\n", encoding="utf-8")
        git(clone, "add", ".gitignore")
        git(clone, "commit", "-m", "ignore landed000")
        (clone / "landed000.md").write_text("UNIQUE LOCAL WORK\n", encoding="utf-8")
        home = tmp / "home"
        home.mkdir()
        bin_dir = _shim_bin(tmp, tool, _FAILING.replace("@NAME@", tool))
        proc = run(
            ["bash", str(FF)],
            env={
                "CURSOR_GOVERNANCE_DIR": str(clone),
                "HOME": str(home),
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            },
        )
        if proc.returncode == 0:
            return _fail(f"{tool} failure did not stop /ff (rc=0)\n{proc.stdout}\n{proc.stderr}")
        body = (clone / "landed000.md").read_text(encoding="utf-8")
        if body != "UNIQUE LOCAL WORK\n":
            return _fail(f"{tool} failure lost unique untracked work: {body!r}")
    return 0


def test_comm_failure_blocks_destructive_sync() -> int:
    """Process substitution used to swallow this; an empty set is not a result."""
    return _injected_failure_preserves_work("comm")


def test_sort_failure_blocks_destructive_sync() -> int:
    return _injected_failure_preserves_work("sort")


def test_comm_runs_under_c_collation() -> int:
    """`comm` must compare in the collation its inputs were sorted with.

    Asserted by recording the environment the child actually receives, rather
    than by installing a non-C locale that may not exist on the host.
    """
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        clone, _ = _velocity_fixture(tmp, 3)
        home = tmp / "home"
        home.mkdir()
        seen = tmp / "comm-env.log"
        bin_dir = _shim_bin(
            tmp,
            "comm",
            '#!/usr/bin/env bash\nprintf \'%s\\n\' "LC_ALL=${LC_ALL-unset}" >> "$L9_COMM_ENV"\n'
            'exec @REAL@ "$@"\n',
        )
        proc = run(
            ["bash", str(FF)],
            env={
                "CURSOR_GOVERNANCE_DIR": str(clone),
                "HOME": str(home),
                "L9_COMM_ENV": str(seen),
                # A hostile ambient collation the child must not inherit.
                "LC_COLLATE": "en_US.UTF-8",
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            },
        )
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        if not seen.is_file():
            return _fail("comm was never invoked — the origin-only scan did not run")
        lines = [line for line in seen.read_text(encoding="utf-8").splitlines() if line]
        if not lines or any(line != "LC_ALL=C" for line in lines):
            return _fail(f"comm did not run under LC_ALL=C: {lines}")
    return 0


def _leaked_scan_temps() -> list[Path]:
    return sorted(Path(tempfile.gettempdir()).glob("l9-ff-*"))


def test_scan_temp_files_are_cleaned_on_success_and_failure() -> int:
    """mktemp files must not survive either path."""
    before = set(_leaked_scan_temps())
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        clone, _ = _velocity_fixture(tmp, 3)
        home = tmp / "home"
        home.mkdir()
        proc = run(["bash", str(FF)], env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)})
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
    leaked = set(_leaked_scan_temps()) - before
    if leaked:
        return _fail(f"scan temp files leaked on success: {sorted(str(p) for p in leaked)}")
    if _injected_failure_preserves_work("comm") != 0:
        return 1
    leaked = set(_leaked_scan_temps()) - before
    if leaked:
        return _fail(f"scan temp files leaked on failure: {sorted(str(p) for p in leaked)}")
    return 0


def test_repeated_invocation_is_stable() -> int:
    """Two /ff runs in a row stay correct; nothing is cached between them."""
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        clone, remote = _velocity_fixture(tmp, 3)
        home = tmp / "home"
        home.mkdir()
        env = {"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)}
        for attempt in (1, 2):
            proc = run(["bash", str(FF)], env=env)
            if proc.returncode != 0:
                return _fail(f"ff.sh rc={proc.returncode} on run {attempt}\n{proc.stderr}")
        # New origin content after the first catch-up must be observed fresh.
        other = tmp / "other"
        (other / "later.md").write_text("added after the first ff\n", encoding="utf-8")
        git(other, "add", "later.md")
        git(other, "commit", "-m", "later")
        git(other, "push")
        proc = run(["bash", str(FF)], env=env)
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode} on the third run\n{proc.stderr}")
        if not (clone / "later.md").is_file():
            return _fail("a later origin commit was not picked up on the next invocation")
    return 0


def test_non_overlapping_dirty_still_parks() -> int:
    """origin changes A; clone dirties B. Triple-dot would miss B; reset --keep must still run."""
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "a.txt").write_text("a1\n", encoding="utf-8")
        (clone / "b.txt").write_text("b1\n", encoding="utf-8")
        git(clone, "add", "a.txt", "b.txt")
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        # Same defaultBranch pitfall as above: pin the bare remote's HEAD so
        # the second clone lands on main and its push really advances it.
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        other = Path(tmp) / "other"
        run(["git", "clone", str(remote), str(other)])
        git(other, "config", "user.email", "test@example.com")
        git(other, "config", "user.name", "Test")
        (other / "a.txt").write_text("a2\n", encoding="utf-8")
        git(other, "add", "a.txt")
        git(other, "commit", "-m", "change a only")
        git(other, "push")

        (clone / "b.txt").write_text("b-local-unique\n", encoding="utf-8")
        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}", file=sys.stderr
            )
            return 1
        if run(["git", "-C", str(clone), "show", "HEAD:a.txt"]).stdout != "a2\n":
            return _fail("did not catch up a.txt on HEAD")
        if (clone / "b.txt").read_text(encoding="utf-8") != "b-local-unique\n":
            return _fail("unique b.txt was not restored to its original home")
        if run(["git", "-C", str(clone), "show", "HEAD:b.txt"]).stdout != "b1\n":
            return _fail("HEAD:b.txt must stay the committed tip after restore")
        if "class=unique" not in proc.stdout:
            return _fail("unique b.txt dirt was not classified")
        hold_hits = list(home.joinpath(".cursor/l9-ff-hold").rglob("b.txt"))
        if not any(p.read_text(encoding="utf-8") == "b-local-unique\n" for p in hold_hits):
            return _fail("unique b.txt bytes were not copied to l9-ff-hold")
    return 0


def test_deleted_suffix_file_is_user_data_not_tombstone() -> int:
    """A parked file literally named `*.deleted` is user data, never a marker.

    Deletion state must travel through hold metadata that cannot collide with
    a repo-relative path. The fixture pairs each collision shape with a real
    tracked deletion: `artifact.deleted` (modified) beside an untouched
    sibling `artifact`, and `gone.txt.deleted` (modified) beside the deleted
    `gone.txt` — the exact name the old suffix tombstone would have written.
    """
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "tracked.txt").write_text("v1\n", encoding="utf-8")
        (clone / "artifact").write_text("sibling-committed\n", encoding="utf-8")
        (clone / "artifact.deleted").write_text("committed\n", encoding="utf-8")
        (clone / "gone.txt").write_text("will be deleted locally\n", encoding="utf-8")
        (clone / "gone.txt.deleted").write_text("committed twin\n", encoding="utf-8")
        git(
            clone,
            "add",
            "tracked.txt",
            "artifact",
            "artifact.deleted",
            "gone.txt",
            "gone.txt.deleted",
        )
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        other = Path(tmp) / "other"
        run(["git", "clone", str(remote), str(other)])
        git(other, "config", "user.email", "test@example.com")
        git(other, "config", "user.name", "Test")
        (other / "tracked.txt").write_text("v2\n", encoding="utf-8")
        git(other, "add", "tracked.txt")
        git(other, "commit", "-m", "origin ahead")
        git(other, "push")

        (clone / "artifact.deleted").write_text("modified-local\n", encoding="utf-8")
        (clone / "gone.txt.deleted").write_text("modified-twin\n", encoding="utf-8")
        (clone / "gone.txt").unlink()

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        if run(["git", "-C", str(clone), "show", "HEAD:tracked.txt"]).stdout != "v2\n":
            return _fail("did not catch up tracked.txt on HEAD")
        got = (clone / "artifact.deleted").read_text(encoding="utf-8")
        if got != "modified-local\n":
            return _fail(f"artifact.deleted did not return with its modified bytes: {got!r}")
        if not (clone / "artifact").is_file():
            return _fail("sibling `artifact` was removed — `.deleted` suffix read as a tombstone")
        sibling = (clone / "artifact").read_text(encoding="utf-8")
        if sibling != "sibling-committed\n":
            return _fail(f"sibling `artifact` was altered: {sibling!r}")
        got = (clone / "gone.txt.deleted").read_text(encoding="utf-8")
        if got != "modified-twin\n":
            return _fail(f"gone.txt.deleted did not return with its modified bytes: {got!r}")
        if (clone / "gone.txt").exists():
            return _fail("real tracked deletion of gone.txt was not reproduced")
        if run(["git", "-C", str(clone), "show", "HEAD:gone.txt"]).returncode != 0:
            return _fail("HEAD:gone.txt must still exist; the deletion is worktree state")
        if "restored parked deletion for gone.txt to original home" not in proc.stdout:
            return _fail("missing restore-deletion log for gone.txt")
        if "restored parked artifact.deleted to original home" not in proc.stdout:
            return _fail("missing restore log for artifact.deleted")
        hold = home / ".cursor" / "l9-ff-hold"
        suffix_hits = {p.name: p.read_text(encoding="utf-8") for p in hold.rglob("*.deleted")}
        if suffix_hits != {
            "artifact.deleted": "modified-local\n",
            "gone.txt.deleted": "modified-twin\n",
        }:
            return _fail(f"hold encodes deletion state in the filename namespace: {suffix_hits}")
        receipt = json.loads(
            (clone / ".l9" / "ff-restore-receipt.json").read_text(encoding="utf-8")
        )
        restored = set(receipt.get("restored_tracked", []))
        if not {"gone.txt", "artifact.deleted", "gone.txt.deleted"} <= restored:
            return _fail(f"restore receipt missing parked paths: {sorted(restored)}")
        if "artifact" in restored:
            return _fail("restore receipt claims the untouched sibling `artifact` was restored")
    return 0


def test_already_at_tip_leaves_dirty() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "tracked.txt").write_text("tip\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        (clone / "tracked.txt").write_text("unique-at-tip\n", encoding="utf-8")
        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}", file=sys.stderr
            )
            return 1
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "unique-at-tip\n":
            return _fail("already-at-tip dirty unique work was discarded")
        if "leave_at_tip" not in proc.stdout:
            return _fail("already-at-tip dirt was not classified leave_at_tip")
    return 0


def test_unrelated_history_with_dirty() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])

        seed = Path(tmp) / "seed"
        _init_clone(seed)
        (seed / "tracked.txt").write_text("origin\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "origin base")
        git(seed, "branch", "-M", "main")
        git(seed, "remote", "add", "origin", str(remote))
        git(seed, "push", "-u", "origin", "main")

        _init_clone(clone)
        (clone / "tracked.txt").write_text("other-history\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "unrelated")
        git(clone, "branch", "-M", "main")
        git(clone, "remote", "add", "origin", str(remote))
        git(clone, "fetch", "origin")
        (clone / "tracked.txt").write_text("local-unique-unrelated\n", encoding="utf-8")
        (clone / ".venv").mkdir()
        (clone / ".venv" / "pyvenv.cfg").write_text("home = /tmp\n", encoding="utf-8")
        (clone / "notes.untracked").write_text("keep\n", encoding="utf-8")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}", file=sys.stderr
            )
            return 1
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "local-unique-unrelated\n":
            return _fail("unrelated-history unique dirt was not restored to its original home")
        if run(["git", "-C", str(clone), "show", "HEAD:tracked.txt"]).stdout != "origin\n":
            return _fail("HEAD:tracked.txt must be origin/main after unrelated-history catch-up")
        if (clone / "notes.untracked").read_text(encoding="utf-8") != "keep\n":
            return _fail("untracked lost on unrelated-history catch-up")
        if not (clone / ".venv" / "pyvenv.cfg").is_file():
            return _fail(".venv removed on unrelated-history catch-up")
        hold_hits = list(home.joinpath(".cursor/l9-ff-hold").rglob("tracked.txt"))
        if not any(p.read_text(encoding="utf-8") == "local-unique-unrelated\n" for p in hold_hits):
            return _fail("unrelated-history unique dirt was not held")
    return 0


def test_origin_tracked_env_local_does_not_clobber() -> int:
    """If origin starts tracking .env.local, /ff must not move or overwrite the local copy."""
    with tempfile.TemporaryDirectory() as tmp:
        remote, clone, other = _origin_clone_and_peer(Path(tmp))
        (other / "tracked.txt").write_text("v2\n", encoding="utf-8")
        (other / ".env.local").write_text(
            "DEEPSEEK_API_KEY=sk-ORIGIN-SHOULD-NOT-WIN\n", encoding="utf-8"
        )
        git(other, "add", "tracked.txt", ".env.local")
        git(other, "commit", "-m", "origin tracks env.local")
        git(other, "push")

        (clone / ".env.local").write_text(
            "DEEPSEEK_API_KEY=sk-TEST-KEEP-NOT-REAL\n", encoding="utf-8"
        )
        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}",
                file=sys.stderr,
            )
            return 1
        if (clone / ".env.local").read_text(
            encoding="utf-8"
        ) != "DEEPSEEK_API_KEY=sk-TEST-KEEP-NOT-REAL\n":
            return _fail("local .env.local was clobbered by origin")
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "v2\n":
            return _fail("did not catch up tracked.txt")
    return 0


def test_feature_branch_switches_to_main() -> int:
    """Off-main clone: catch up main, return to the feature branch, restore dirt."""
    with tempfile.TemporaryDirectory() as tmp:
        remote, clone, other = _origin_clone_and_peer(Path(tmp))
        (other / "tracked.txt").write_text("v2\n", encoding="utf-8")
        git(other, "add", "tracked.txt")
        git(other, "commit", "-m", "origin ahead")
        git(other, "push")

        git(clone, "checkout", "-b", "feat/unique")
        (clone / "feature.txt").write_text("only-on-feature\n", encoding="utf-8")
        git(clone, "add", "feature.txt")
        git(clone, "commit", "-m", "unique feature commit")
        feature_sha = run(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip()
        (clone / "tracked.txt").write_text("feature-dirty\n", encoding="utf-8")
        (clone / ".venv").mkdir()
        (clone / ".venv" / "pyvenv.cfg").write_text("home = /tmp\n", encoding="utf-8")
        (clone / "notes.untracked").write_text("keep me\n", encoding="utf-8")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}",
                file=sys.stderr,
            )
            return 1
        branch = run(["git", "-C", str(clone), "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
        if branch != "feat/unique":
            return _fail(f"expected HEAD restored to feat/unique, got {branch}")
        main_sha = run(["git", "-C", str(clone), "rev-parse", "refs/heads/main"]).stdout.strip()
        origin_sha = run(["git", "-C", str(clone), "rev-parse", "origin/main"]).stdout.strip()
        if main_sha != origin_sha:
            return _fail("main ref must be at origin/main after catch-up")
        if run(["git", "-C", str(clone), "show", "main:tracked.txt"]).stdout != "v2\n":
            return _fail("main:tracked.txt must be origin/main after catch-up")
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "feature-dirty\n":
            return _fail("feature dirty was not restored to its original home")
        if not (clone / "feature.txt").is_file():
            return _fail("feature-only tracked file missing after switch-back")
        still = run(["git", "-C", str(clone), "rev-parse", "feat/unique"]).stdout.strip()
        if still != feature_sha:
            return _fail("feature branch tip moved; unique commits must stay")
        if "step 0 switched feat/unique -> main" not in proc.stdout:
            return _fail("missing step 0 switch log")
        if "restored HEAD to feat/unique after catch-up" not in proc.stdout:
            return _fail("missing switch-back log")
        hold_hits = list(home.joinpath(".cursor/l9-ff-hold").rglob("tracked.txt"))
        if not any(p.read_text(encoding="utf-8") == "feature-dirty\n" for p in hold_hits):
            return _fail("feature dirty bytes were not copied to l9-ff-hold")
        if (clone / "notes.untracked").read_text(encoding="utf-8") != "keep me\n":
            return _fail("untracked file lost across switch")
        if not (clone / ".venv" / "pyvenv.cfg").is_file():
            return _fail(".venv was removed")
        preserve = run(
            [
                "git",
                "-C",
                str(clone),
                "for-each-ref",
                "--format=%(refname)",
                "refs/l9/preserved/ff/",
            ]
        )
        if preserve.stdout.strip():
            return _fail("must not park feature commits as l9/ff-preserve-*")
    return 0


def _force_shallow(repo: Path) -> None:
    """Mark a local clone shallow. ``git clone --depth`` is a no-op on file://."""
    git_dir = Path(run(["git", "-C", str(repo), "rev-parse", "--git-dir"]).stdout.strip())
    if not git_dir.is_absolute():
        git_dir = repo / git_dir
    head = run(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()
    (git_dir / "shallow").write_text(f"{head}\n", encoding="utf-8")


def _preserve_refs(clone: Path) -> str:
    return run(
        [
            "git",
            "-C",
            str(clone),
            "for-each-ref",
            "--format=%(refname)",
            "refs/l9/preserved/ff/",
        ]
    ).stdout.strip()


def test_shallow_behind_never_preserves() -> int:
    """SHA-unequal shallow clone must not create l9/ff-preserve-* from rev-list."""
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        seed = Path(tmp) / "seed"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(seed)])
        git(seed, "config", "user.email", "test@example.com")
        git(seed, "config", "user.name", "Test")
        (seed / "tracked.txt").write_text("c0\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "c0")
        git(seed, "branch", "-M", "main")
        (seed / "tracked.txt").write_text("c1\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "c1")
        git(seed, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        shallow = Path(tmp) / "shallow"
        run(["git", "clone", str(remote), str(shallow)])
        git(shallow, "config", "user.email", "test@example.com")
        git(shallow, "config", "user.name", "Test")
        _force_shallow(shallow)
        shallow_flag = run(
            ["git", "-C", str(shallow), "rev-parse", "--is-shallow-repository"]
        ).stdout.strip()
        if shallow_flag != "true":
            return _fail(f"fixture clone is not shallow, got {shallow_flag!r}")

        (seed / "tracked.txt").write_text("c2\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "c2")
        git(seed, "push")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(shallow), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}",
                file=sys.stderr,
            )
            return 1
        if (shallow / "tracked.txt").read_text(encoding="utf-8") != "c2\n":
            return _fail("shallow clone did not catch up via reset --keep")
        if _preserve_refs(shallow):
            return _fail("ancestor-only shallow must not write l9/ff-preserve-*")
        if "HEAD ancestor of origin" not in proc.stdout:
            return _fail("missing shallow ancestor-only log")
    return 0


def test_shallow_at_tip_leaves_dirty() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        seed = Path(tmp) / "seed"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(seed)])
        git(seed, "config", "user.email", "test@example.com")
        git(seed, "config", "user.name", "Test")
        (seed / "tracked.txt").write_text("base\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "base")
        git(seed, "branch", "-M", "main")
        (seed / "tracked.txt").write_text("tip\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "tip")
        git(seed, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        shallow = Path(tmp) / "shallow"
        run(["git", "clone", str(remote), str(shallow)])
        git(shallow, "config", "user.email", "test@example.com")
        git(shallow, "config", "user.name", "Test")
        _force_shallow(shallow)
        if (
            run(["git", "-C", str(shallow), "rev-parse", "--is-shallow-repository"]).stdout.strip()
            != "true"
        ):
            return _fail("at-tip fixture clone is not shallow")
        (shallow / "tracked.txt").write_text("unique-shallow-tip\n", encoding="utf-8")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(shallow), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}",
                file=sys.stderr,
            )
            return 1
        if (shallow / "tracked.txt").read_text(encoding="utf-8") != "unique-shallow-tip\n":
            return _fail("SHA-equal shallow at-tip discarded dirty work")
        if _preserve_refs(shallow):
            return _fail("SHA-equal shallow must not preserve")
        if "leave_at_tip" not in proc.stdout:
            return _fail("SHA-equal shallow dirt was not leave_at_tip")
    return 0


def test_full_history_unique_tip_preserves() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        clone = Path(tmp) / "clone"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(clone)])
        git(clone, "config", "user.email", "test@example.com")
        git(clone, "config", "user.name", "Test")
        (clone / "tracked.txt").write_text("origin\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        git(clone, "branch", "-M", "main")
        git(clone, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        (clone / "extra.txt").write_text("unique-on-main\n", encoding="utf-8")
        git(clone, "add", "extra.txt")
        git(clone, "commit", "-m", "unique main commit")
        unique_sha = run(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip()

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            print(
                f"FAIL: ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}",
                file=sys.stderr,
            )
            return 1
        if not _preserve_refs(clone):
            return _fail("full-history unique tip must write l9/ff-preserve-*")
        parked = run(
            [
                "git",
                "-C",
                str(clone),
                "for-each-ref",
                "--format=%(objectname)",
                "refs/l9/preserved/ff/",
            ]
        ).stdout.strip()
        if unique_sha not in parked:
            return _fail("preserve ref must point at the unique tip")
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "origin\n":
            return _fail("reset --keep did not return main to origin")
        if (clone / "extra.txt").is_file():
            return _fail("unique file must leave main after preserve+reset")
    return 0


def test_colliding_plan_stays_in_place_and_reset_proceeds() -> int:
    """An untracked docs/plans path origin starts tracking must not abort reset --keep.

    Local bytes stay at that path. A later behind catch-up with the same path
    dirty-tracked must also finish and keep those bytes.
    """
    with tempfile.TemporaryDirectory() as tmp:
        remote, clone, other = _origin_clone_and_peer(Path(tmp))
        (other / "tracked.txt").write_text("v2\n", encoding="utf-8")
        plan = other / "docs" / "plans"
        plan.mkdir(parents=True)
        (plan / "collide.md").write_text("origin plan\n", encoding="utf-8")
        git(other, "add", "tracked.txt", "docs/plans/collide.md")
        git(other, "commit", "-m", "ahead")
        git(other, "push")

        local_plan = clone / "docs" / "plans"
        local_plan.mkdir(parents=True)
        (local_plan / "collide.md").write_text("local plan\n", encoding="utf-8")
        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        if (local_plan / "collide.md").read_text(encoding="utf-8") != "local plan\n":
            return _fail("colliding plan bytes were overwritten or dropped")
        head = run(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip()
        origin = run(["git", "-C", str(clone), "rev-parse", "origin/main"]).stdout.strip()
        if head != origin:
            return _fail(f"catch-up did not reach origin/main {head} != {origin}")
        if "plan path restored in place: docs/plans/collide.md" not in proc.stdout:
            return _fail("missing in-place restore log\n" + proc.stdout)
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "v2\n":
            return _fail("non-plan tracked file was not caught up")

        (other / "tracked.txt").write_text("v3\n", encoding="utf-8")
        git(other, "add", "tracked.txt")
        git(other, "commit", "-m", "further")
        git(other, "push")
        proc2 = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)},
        )
        if proc2.returncode != 0:
            return _fail(f"second ff.sh rc={proc2.returncode}\n{proc2.stdout}\n{proc2.stderr}")
        if (local_plan / "collide.md").read_text(encoding="utf-8") != "local plan\n":
            return _fail("dirty tracked plan was not left in place on the second catch-up")
        head2 = run(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip()
        origin2 = run(["git", "-C", str(clone), "rev-parse", "origin/main"]).stdout.strip()
        if head2 != origin2:
            return _fail("second catch-up did not reach origin/main")
        if (clone / "tracked.txt").read_text(encoding="utf-8") != "v3\n":
            return _fail("second catch-up did not take the non-plan tip")
    return 0


HISTORY_PATHS = (
    "workflows/Dags-Harvest/DAG-Harvest-6-MAKE DAGS.md",
    "intelligence/context-memory/sessions/index.json",
)


def _untrack_fixture(tmp: Path) -> tuple[Path, Path, dict[str, str]]:
    """Clone tracks history files; origin then untracks and ignores them."""
    _, clone, other = _origin_clone_and_peer(tmp)
    ordinary = "docs/ordinary.md"
    for rel in (*HISTORY_PATHS, ordinary):
        (other / rel).parent.mkdir(parents=True, exist_ok=True)
        (other / rel).write_text(f"history of {rel}\n", encoding="utf-8")
    git(other, "add", "--", *HISTORY_PATHS, ordinary)
    git(other, "commit", "-m", "track history")
    git(other, "push")
    git(clone, "pull", "--ff-only")
    git(other, "rm", "--cached", "--quiet", "--", *HISTORY_PATHS)
    git(other, "rm", "--quiet", "--", ordinary)
    (other / ".gitignore").write_text(
        ".l9/*\n" + "".join(f"/{rel}\n" for rel in HISTORY_PATHS), encoding="utf-8"
    )
    git(other, "add", ".gitignore")
    git(other, "commit", "-m", "untrack history")
    git(other, "push")
    home = tmp / "home"
    home.mkdir()
    return clone, other, {"CURSOR_GOVERNANCE_DIR": str(clone), "HOME": str(home)}


def _check_history(clone: Path, expected: dict[str, str]) -> str:
    for rel, body in expected.items():
        path = clone / rel
        if not path.is_file():
            return f"preserved history was deleted: {rel}"
        if path.read_text(encoding="utf-8") != body:
            return f"preserved history bytes changed: {rel}"
    return ""


def test_untracked_history_survives_catch_up() -> int:
    """Origin stops tracking preserved history: the local files must stay.

    An ordinary deleted file still goes away, a local edit is kept, and a second
    catch-up leaves the now-ignored files alone.
    """
    for edited in (False, True):
        with tempfile.TemporaryDirectory() as raw:
            clone, other, env = _untrack_fixture(Path(raw))
            expected = {rel: f"history of {rel}\n" for rel in HISTORY_PATHS}
            if edited:
                expected[HISTORY_PATHS[0]] = "local edit\n"
                (clone / HISTORY_PATHS[0]).write_text("local edit\n", encoding="utf-8")
            for attempt in ("first", "second"):
                proc = run(["bash", str(FF)], env=env)
                if proc.returncode != 0:
                    return _fail(
                        f"{attempt} ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}"
                    )
                problem = _check_history(clone, expected)
                if problem:
                    return _fail(f"edited={edited} {attempt}: {problem}\n{proc.stdout}")
                (other / "tracked.txt").write_text(f"after {attempt}\n", encoding="utf-8")
                git(other, "add", "tracked.txt")
                git(other, "commit", "-m", f"after {attempt}")
                git(other, "push")
            if (clone / "docs/ordinary.md").exists():
                return _fail("an ordinary file deleted on origin must still be deleted")
            tracked = run(["git", "-C", str(clone), "ls-files", "--", *HISTORY_PATHS]).stdout
            status = run(["git", "-C", str(clone), "status", "--porcelain"]).stdout
            if tracked or status:
                return _fail(f"history must be untracked and ignored: {tracked!r} {status!r}")
    return 0


def test_untracked_history_survives_from_feature_branch() -> int:
    """The step 0 switch and the switch back must not lose history either."""
    with tempfile.TemporaryDirectory() as raw:
        clone, _, env = _untrack_fixture(Path(raw))
        git(clone, "checkout", "-b", "feat/old")
        (clone / HISTORY_PATHS[0]).write_text("local edit\n", encoding="utf-8")
        expected = {
            HISTORY_PATHS[0]: "local edit\n",
            HISTORY_PATHS[1]: f"history of {HISTORY_PATHS[1]}\n",
        }
        proc = run(["bash", str(FF)], env=env)
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        problem = _check_history(clone, expected)
        if problem:
            return _fail(f"feature branch: {problem}\n{proc.stdout}")
        held = Path(env["HOME"]) / ".cursor/l9-ff-hold"
        if len([p for p in held.rglob("history/**/*") if p.is_file()]) != len(HISTORY_PATHS):
            return _fail("hold must keep a copy of every preserved history file")
    return 0


def _ff_shelf() -> Path:
    return ROOT / "scripts" / "ff_shelf.py"


def test_ff_shelf_list_and_rsync_argv() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "clone"
        _init_clone(clone)
        (clone / "tracked.txt").write_text("t\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        campaigns = clone / "environment" / "program-execution" / "campaigns"
        campaigns.mkdir(parents=True)
        (campaigns / "note.md").write_text("campaign leftover\n", encoding="utf-8")
        (clone / "docs" / "plans").mkdir(parents=True)
        (clone / "docs" / "plans" / "left.md").write_text("plan leftover\n", encoding="utf-8")
        (clone / "TODO.md").write_text("queue leftover\n", encoding="utf-8")
        (clone / "docs" / "plans" / "tracked.md").write_text("tracked-v1\n", encoding="utf-8")
        git(clone, "add", "docs/plans/tracked.md")
        git(clone, "commit", "-m", "track plan")
        (clone / "docs" / "plans" / "tracked.md").write_text("tracked-dirty\n", encoding="utf-8")
        (clone / "docs" / "plans" / "gone.md").write_text("will-delete\n", encoding="utf-8")
        git(clone, "add", "docs/plans/gone.md")
        git(clone, "commit", "-m", "track gone")
        (clone / "docs" / "plans" / "gone.md").unlink()
        (clone / "root-queue.md").write_text("not corpus leftover\n", encoding="utf-8")
        shelf = Path(tmp) / "shelf"
        proc = run(
            [
                sys.executable,
                str(_ff_shelf()),
                "--clone",
                str(clone),
                "--dry-run",
                "--stamp",
                "20260905T000000Z",
                "--shelf-worktree",
                str(shelf),
                "--author",
                "tester",
            ]
        )
        if proc.returncode != 0:
            return _fail(f"ff_shelf dry-run failed: {proc.stderr or proc.stdout}")
        data = json.loads(proc.stdout)
        list_path = Path(data["list_path"])
        if list_path.resolve() != (clone / ".l9" / "ff-shelf-untracked.txt").resolve():
            return _fail(f"list must land under clone .l9/, got {list_path}")
        if not list_path.is_file():
            return _fail("list file was not written")
        listed = list_path.read_text(encoding="utf-8").splitlines()
        campaign_note = "environment/program-execution/campaigns/note.md"
        if campaign_note in listed:
            return _fail(f"PE campaigns are not corpus keep-list: {listed}")
        if any(item.startswith("docs/plans/") for item in listed):
            return _fail(f"plan files must stay put, listed={listed}")
        if "TODO.md" not in listed:
            return _fail(f"root task-queue file must be shelved, listed={listed}")
        if any(item.startswith("docs/plans/") for item in data.get("deleted", [])):
            return _fail(f"deleted plans must not be shelved, deleted={data.get('deleted')}")
        if "untracked corpus" in " ".join(data.get("commit") or []):
            return _fail(f"commit message still says untracked: {data.get('commit')}")
        if "leftover corpus" not in " ".join(data.get("commit") or []):
            return _fail(f"commit must say leftover corpus: {data.get('commit')}")
        if "root-queue.md" in listed:
            return _fail("non-corpus root file must not be shelved")
        rsync = data["rsync"]
        joined = " ".join(rsync)
        if "<(" in joined:
            return _fail("rsync must not use process substitution")
        files_from = next((a for a in rsync if a.startswith("--files-from=")), "")
        if files_from != f"--files-from={list_path}":
            return _fail(f"files-from must be the in-clone list, got {files_from}")
        if files_from.startswith("--files-from=/tmp/") and "/.l9/" not in files_from:
            return _fail("files-from must not be a /tmp path")
        add = data["add"]
        if "--pathspec-from-file=" + str(list_path) not in add:
            return _fail("add must use --pathspec-from-file alone")
        if "commit" in add or "status" in add or "&&" in " ".join(add):
            return _fail("add command must not also commit or status")
    return 0


def test_ff_shelf_append_not_restamp() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "clone"
        _init_clone(clone)
        (clone / "tracked.txt").write_text("t\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        (clone / "docs" / "plans").mkdir(parents=True)
        (clone / "docs" / "plans" / "left.md").write_text("plan leftover\n", encoding="utf-8")
        (clone / "TODO.md").write_text("queue leftover\n", encoding="utf-8")
        prs = [
            {
                "number": 1,
                "headRefName": "feat/ff-shelf-old",
                "author": {"login": "tester"},
                "updatedAt": "2026-09-01T00:00:00Z",
            },
            {
                "number": 2,
                "headRefName": "feat/ff-shelf-newer",
                "author": {"login": "tester"},
                "updatedAt": "2026-09-05T00:00:00Z",
            },
            {
                "number": 3,
                "headRefName": "feat/ff-shelf-other",
                "author": {"login": "someone-else"},
                "updatedAt": "2026-09-06T00:00:00Z",
            },
        ]
        pr_path = Path(tmp) / "prs.json"
        pr_path.write_text(json.dumps(prs), encoding="utf-8")
        proc = run(
            [
                sys.executable,
                str(_ff_shelf()),
                "--clone",
                str(clone),
                "--dry-run",
                "--stamp",
                "20260905T999999Z",
                "--author",
                "tester",
                "--open-shelf-prs",
                str(pr_path),
            ]
        )
        if proc.returncode != 0:
            return _fail(f"ff_shelf append dry-run failed: {proc.stderr or proc.stdout}")
        data = json.loads(proc.stdout)
        if data.get("action") != "append":
            return _fail(f"expected append, got {data.get('action')}")
        if data.get("branch") != "feat/ff-shelf-newer":
            return _fail(f"must append newest same-author shelf PR, got {data.get('branch')}")
        if data.get("branch") == "feat/ff-shelf-20260905T999999Z":
            return _fail("must not cut a second stamp")
    return 0


def test_ff_shelf_empty_author_stamps() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "clone"
        _init_clone(clone)
        (clone / "tracked.txt").write_text("t\n", encoding="utf-8")
        git(clone, "add", "tracked.txt")
        git(clone, "commit", "-m", "base")
        (clone / "docs" / "plans").mkdir(parents=True)
        (clone / "docs" / "plans" / "left.md").write_text("plan leftover\n", encoding="utf-8")
        (clone / "TODO.md").write_text("queue leftover\n", encoding="utf-8")
        prs = [
            {
                "number": 3,
                "headRefName": "feat/ff-shelf-other",
                "author": {"login": "someone-else"},
                "updatedAt": "2026-09-06T00:00:00Z",
            }
        ]
        pr_path = Path(tmp) / "prs.json"
        pr_path.write_text(json.dumps(prs), encoding="utf-8")
        proc = run(
            [
                sys.executable,
                str(_ff_shelf()),
                "--clone",
                str(clone),
                "--dry-run",
                "--stamp",
                "20260905TstampZ",
                "--author",
                "",
                "--open-shelf-prs",
                str(pr_path),
            ]
        )
        if proc.returncode != 0:
            return _fail(f"empty-author dry-run failed: {proc.stderr or proc.stdout}")
        data = json.loads(proc.stdout)
        if data.get("action") != "stamp":
            return _fail(f"empty author must stamp, got {data.get('action')}")
        if data.get("branch") != "feat/ff-shelf-20260905TstampZ":
            return _fail(f"empty author must not append foreign shelf, got {data.get('branch')}")
    return 0


def test_shallow_unique_head_preserves() -> int:
    """Shallow clone with a unique local commit must park HEAD before reset."""
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "remote.git"
        seed = Path(tmp) / "seed"
        run(["git", "init", "--bare", str(remote)])
        run(["git", "clone", str(remote), str(seed)])
        git(seed, "config", "user.email", "test@example.com")
        git(seed, "config", "user.name", "Test")
        (seed / "tracked.txt").write_text("c0\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "c0")
        git(seed, "branch", "-M", "main")
        git(seed, "push", "-u", "origin", "main")
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")

        shallow = Path(tmp) / "shallow"
        run(["git", "clone", str(remote), str(shallow)])
        git(shallow, "config", "user.email", "test@example.com")
        git(shallow, "config", "user.name", "Test")
        (shallow / "unique.txt").write_text("mine\n", encoding="utf-8")
        git(shallow, "add", "unique.txt")
        git(shallow, "commit", "-m", "unique")
        unique_sha = run(["git", "-C", str(shallow), "rev-parse", "HEAD"]).stdout.strip()
        _force_shallow(shallow)

        (seed / "tracked.txt").write_text("c1\n", encoding="utf-8")
        git(seed, "add", "tracked.txt")
        git(seed, "commit", "-m", "c1")
        git(seed, "push")

        home = Path(tmp) / "home"
        home.mkdir()
        proc = run(
            ["bash", str(FF)],
            env={"CURSOR_GOVERNANCE_DIR": str(shallow), "HOME": str(home)},
        )
        if proc.returncode != 0:
            return _fail(f"ff.sh rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
        parked = _preserve_refs(shallow)
        if not parked:
            return _fail("shallow unique HEAD must write l9/ff-preserve-*")
        parked_sha = run(
            ["git", "-C", str(shallow), "rev-parse", parked.splitlines()[0]]
        ).stdout.strip()
        if parked_sha != unique_sha:
            return _fail("preserve ref must point at the unique shallow tip")
        if "preserve unique HEAD" not in proc.stdout:
            return _fail("missing shallow unique-HEAD log")
    return 0


def main() -> int:
    struct = run([sys.executable, str(ROOT / "scripts" / "validate_pack_structure.py")])
    if struct.returncode != 0:
        print(struct.stderr or struct.stdout, file=sys.stderr)
        return 1

    for name, fn in (
        ("behind_colliding", test_behind_with_colliding_and_hold),
        ("ignored_colliding", test_ignored_colliding_untracked_is_parked),
        ("scan_fixed_cost", test_origin_only_scan_is_fixed_cost),
        ("scan_comm_failure", test_comm_failure_blocks_destructive_sync),
        ("scan_sort_failure", test_sort_failure_blocks_destructive_sync),
        ("scan_c_collation", test_comm_runs_under_c_collation),
        ("scan_temp_cleanup", test_scan_temp_files_are_cleaned_on_success_and_failure),
        ("scan_repeatable", test_repeated_invocation_is_stable),
        ("non_overlapping_dirty", test_non_overlapping_dirty_still_parks),
        ("deleted_suffix_is_user_data", test_deleted_suffix_file_is_user_data_not_tombstone),
        ("already_at_tip", test_already_at_tip_leaves_dirty),
        ("unrelated_history", test_unrelated_history_with_dirty),
        ("keep_env_local", test_origin_tracked_env_local_does_not_clobber),
        ("colliding_plan", test_colliding_plan_stays_in_place_and_reset_proceeds),
        ("untracked_history", test_untracked_history_survives_catch_up),
        ("untracked_history_feature", test_untracked_history_survives_from_feature_branch),
        ("feature_branch_switch", test_feature_branch_switches_to_main),
        ("shallow_behind", test_shallow_behind_never_preserves),
        ("shallow_at_tip", test_shallow_at_tip_leaves_dirty),
        ("full_history_unique", test_full_history_unique_tip_preserves),
        ("ff_shelf_rsync", test_ff_shelf_list_and_rsync_argv),
        ("ff_shelf_append", test_ff_shelf_append_not_restamp),
        ("ff_shelf_empty_author", test_ff_shelf_empty_author_stamps),
        ("shallow_unique_head", test_shallow_unique_head_preserves),
    ):
        rc = fn()
        if rc != 0:
            print(f"FAIL: {name}", file=sys.stderr)
            return rc

    print("PASS: self_test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
