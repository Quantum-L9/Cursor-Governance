"""Lane PEC-5: campaign isolation never writes into a read-only governance clone.

Inside a PEC container the executor's governance clone is mounted read-only (design C6 / HX3),
and step 8 ``make campaign`` failed in ``isolate_worktree``: ``git fetch origin main`` could not
open ``.git/FETCH_HEAD``. Authority reads stay on that clone; the git state isolation writes
moves to a writable clone under the run's L9 home (or ``L9_CAMPAIGN_ISOLATE_ROOT``).

Each case runs the real ``isolate_worktree`` in a child process against real git repositories:
a bare "remote", a primary clone of it (the governance clone) and a writable L9 home. The
primary is made read-only by the strongest means available: a read-only bind mount in a user
namespace (``unshare -rm``, the same EROFS a container mount gives, and the only way that
binds root), else file permissions when not running as root.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
RUN_CAMPAIGN = SCRIPTS / "run_campaign.py"
CAMPAIGN_ID = "demo-readonly-v1"
AUTHORITY_FILES = (
    "environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml",
    "environment/program-execution/campaigns/CAMPAIGN_STATUS.yaml",
)
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}

# The child process: load the real run_campaign.py from *source* (so a test can run the base
# revision's code), record every git command and every write-mode open, run isolate_worktree.
DRIVER = textwrap.dedent(
    """
    import builtins, json, os, sys
    from pathlib import Path

    source, real, primary, worktree, l9_home, out, campaign_id = sys.argv[1:8]
    sys.path.insert(0, str(Path(real).parent))
    import types
    mod = types.ModuleType("run_campaign_under_test")
    mod.__file__ = real
    sys.modules[mod.__name__] = mod
    exec(compile(Path(source).read_text(), real, "exec"), mod.__dict__)

    primary_root = os.path.realpath(primary)
    writes, commands = [], []
    real_open, real_os_open = builtins.open, os.open

    def _note(path, writing):
        if writing:
            full = os.path.realpath(os.fspath(path))
            if full == primary_root or full.startswith(primary_root + os.sep):
                writes.append(full)

    def spy_open(file, mode="r", *a, **k):
        if isinstance(file, (str, bytes, os.PathLike)):
            _note(file, any(c in mode for c in "wax+"))
        return real_open(file, mode, *a, **k)

    def spy_os_open(path, flags, *a, **k):
        _note(path, flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
        return real_os_open(path, flags, *a, **k)

    builtins.open, os.open = spy_open, spy_os_open
    real_run_cmd = mod.run_cmd

    def spy_run_cmd(cmd, **kw):
        commands.append([str(c) for c in cmd])
        return real_run_cmd(cmd, **kw)

    mod.run_cmd = spy_run_cmd
    mod.ensure_workspace_wired = lambda workspace: None  # wiring is not under test
    kwargs = {}
    if "writable_root" in mod.isolate_worktree.__code__.co_varnames:
        kwargs["writable_root"] = Path(l9_home)
    result = {"commands": commands, "writes_under_primary": writes}
    try:
        got = mod.isolate_worktree(Path(primary), campaign_id, Path(worktree), **kwargs)
        result.update(ok=True, worktree=str(got))
    except Exception as exc:  # the refusal is the evidence
        result.update(ok=False, error=f"{type(exc).__name__}: {exc}")
    builtins.open, os.open = real_open, real_os_open
    Path(out).write_text(json.dumps(result))
    """
)


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_IDENTITY},
    ).stdout.strip()


def _tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file() or p.is_symlink()):
        digest.update(str(path.relative_to(root)).encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def _files(root: Path, skip: Path) -> set[str]:
    return {
        str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and skip not in p.parents
    }


def _unshare_works(scratch: Path) -> bool:
    probe = scratch / "probe"
    probe.mkdir(parents=True, exist_ok=True)
    if shutil.which("unshare") is None:
        return False
    proc = subprocess.run(
        [
            "unshare",
            "-rm",
            "sh",
            "-c",
            f"mount --bind -o ro {probe} {probe} && ! touch {probe}/x",
        ],
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Path]:
    remote = tmp_path / "remote.git"
    seed = tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(seed)], check=True)
    for rel in AUTHORITY_FILES:
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        (seed / rel).write_text(f"# authority {Path(rel).name}\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "authority")
    git(seed, "push", "-q", str(remote), "main")
    primary = tmp_path / "governance"
    subprocess.run(["git", "clone", "-q", str(remote), str(primary)], check=True)
    l9_home = tmp_path / "l9"
    l9_home.mkdir()
    return {
        "tmp": tmp_path,
        "remote": remote,
        "primary": primary,
        "l9_home": l9_home,
        "worktree": l9_home / "gov-worktrees" / CAMPAIGN_ID,
    }


def run_isolate(
    world: dict[str, Path],
    *,
    readonly: bool,
    source: Path = RUN_CAMPAIGN,
    env: dict[str, str] | None = None,
) -> dict:
    tmp = world["tmp"]
    driver = tmp / "driver.py"
    driver.write_text(DRIVER)
    out = tmp / "result.json"
    argv = [
        sys.executable,
        str(driver),
        str(source),
        str(RUN_CAMPAIGN),
        str(world["primary"]),
        str(world["worktree"]),
        str(world["l9_home"]),
        str(out),
        CAMPAIGN_ID,
    ]
    child_env = {**os.environ, **GIT_IDENTITY}
    child_env.pop("L9_CAMPAIGN_ISOLATE_ROOT", None)
    child_env.update(env or {})
    if readonly and _unshare_works(tmp / "probe-root"):
        primary = world["primary"]
        shell = f'mount --bind -o ro {primary} {primary} && exec "$@"'
        argv = ["unshare", "-rm", "sh", "-c", shell, "sh", *argv]
    elif readonly:
        subprocess.run(["chmod", "-R", "a-w", str(world["primary"])], check=True)
    try:
        subprocess.run(argv, check=True, env=child_env, capture_output=True, text=True)
    finally:
        if readonly:
            subprocess.run(["chmod", "-R", "u+w", str(world["primary"])], check=False)
    return json.loads(out.read_text())


def _readonly_available(tmp: Path) -> bool:
    return _unshare_works(tmp / "probe-root") or os.geteuid() != 0


# --- 1. a read-only governance clone: isolate succeeds, writes only under the L9 home -----


def test_isolate_against_a_readonly_governance_clone_writes_only_under_the_writable_root(
    world: dict[str, Path],
) -> None:
    if not _readonly_available(world["tmp"]):
        pytest.skip("cannot make a clone read-only here: root without user namespaces")
    before = _tree_digest(world["primary"])
    outside = _files(world["tmp"], world["l9_home"])
    result = run_isolate(world, readonly=True)
    assert result["ok"], result.get("error")
    worktree = world["worktree"]
    assert Path(result["worktree"]) == worktree
    assert git(worktree, "rev-parse", "--abbrev-ref", "HEAD") == f"feat/{CAMPAIGN_ID}"
    assert git(worktree, "rev-parse", "HEAD") == git(world["remote"], "rev-parse", "main")
    # Nothing in the governance clone changed, and nothing new appeared outside the L9 home
    # except this test's own driver files.
    assert _tree_digest(world["primary"]) == before
    created = _files(world["tmp"], world["l9_home"]) - outside
    assert created <= {"driver.py", "result.json"}
    # The isolate's git state lives in the writable clone, never the primary's .git.
    clone = world["l9_home"] / "isolate-clones" / world["primary"].name
    assert git(clone, "remote", "get-url", "origin") == str(world["remote"])
    common = Path(git(worktree, "rev-parse", "--git-common-dir")).resolve()
    assert common == (clone / ".git").resolve()


# --- 2. authority files are never opened for write -----------------------------------------


def test_authority_files_are_never_opened_for_write(world: dict[str, Path]) -> None:
    if not _readonly_available(world["tmp"]):
        pytest.skip("cannot make a clone read-only here: root without user namespaces")
    before = {rel: (world["primary"] / rel).read_bytes() for rel in AUTHORITY_FILES}
    result = run_isolate(world, readonly=True)
    assert result["ok"], result.get("error")
    assert result["writes_under_primary"] == []
    assert {rel: (world["primary"] / rel).read_bytes() for rel in AUTHORITY_FILES} == before
    # Every git command that writes git state ran against the writable clone.
    primary = str(world["primary"])
    writing = {"fetch", "worktree", "branch", "clone"}
    for cmd in result["commands"]:
        if cmd[:3] == ["git", "-C", primary]:
            assert cmd[3] not in writing, cmd


# --- 3. a normal host: the isolate's git commands and paths are byte-identical -------------

# The command sequence origin/main da96851 runs for a fresh isolate from a writable clone.
BASE_COMMANDS = [
    ["git", "-C", "{primary}", "fetch", "origin", "main"],
    ["git", "-C", "{primary}", "rev-parse", "origin/main"],
    ["git", "-C", "{primary}", "worktree", "list", "--porcelain"],
    [
        "git",
        "-C",
        "{primary}",
        "worktree",
        "add",
        "-B",
        f"feat/{CAMPAIGN_ID}",
        "{worktree}",
        "origin/main",
    ],
    ["git", "-C", "{worktree}", "rev-parse", "--verify", f"origin/campaign/{CAMPAIGN_ID}"],
    ["git", "-C", "{worktree}", "rev-parse", "--verify", f"campaign/{CAMPAIGN_ID}"],
    ["git", "-C", "{worktree}", "branch", f"campaign/{CAMPAIGN_ID}", "origin/main"],
]


def _expected(world: dict[str, Path]) -> list[list[str]]:
    names = {"{primary}": str(world["primary"]), "{worktree}": str(world["worktree"])}
    return [[names.get(part, part) for part in cmd] for cmd in BASE_COMMANDS]


def test_a_writable_clone_without_override_runs_exactly_the_base_commands(
    world: dict[str, Path],
) -> None:
    result = run_isolate(world, readonly=False)
    assert result["ok"], result.get("error")
    assert result["commands"] == _expected(world)
    assert Path(result["worktree"]) == world["worktree"]
    assert not (world["l9_home"] / "isolate-clones").exists()


def test_the_base_revision_runs_the_same_commands(world: dict[str, Path]) -> None:
    """Where origin/main is reachable, the golden sequence is checked against its code."""
    root = SCRIPTS.parents[2]
    shown = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "show",
            "origin/main:environment/program-execution/scripts/run_campaign.py",
        ],
        capture_output=True,
        check=False,
    )
    if shown.returncode != 0:
        pytest.skip("origin/main is not available in this checkout")
    base = world["tmp"] / "run_campaign_base.py"
    base.write_bytes(shown.stdout)
    result = run_isolate(world, readonly=False, source=base)
    assert result["ok"], result.get("error")
    assert result["commands"] == _expected(world)


# --- 4. an explicit writable root isolates from a clone even on a writable host -----------


def test_an_explicit_isolate_root_moves_git_writes_off_the_primary(
    world: dict[str, Path],
) -> None:
    root = world["tmp"] / "explicit-root"
    before = _tree_digest(world["primary"])
    result = run_isolate(world, readonly=False, env={"L9_CAMPAIGN_ISOLATE_ROOT": str(root)})
    assert result["ok"], result.get("error")
    assert _tree_digest(world["primary"]) == before
    clone = root / "isolate-clones" / world["primary"].name
    common = Path(git(world["worktree"], "rev-parse", "--git-common-dir")).resolve()
    assert common == (clone / ".git").resolve()
