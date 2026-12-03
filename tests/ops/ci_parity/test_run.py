"""run.py as a state machine: gate verdicts, receipt reuse, isolation, concurrency."""

from __future__ import annotations

import io
import json
import os
import signal
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import manifest  # noqa: E402
import run  # noqa: E402

# A stand-in shellcheck: reports every line containing BAD as an error and
# counts its invocations, so receipt reuse is observable.
FAKE_SHELLCHECK = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_COUNT"], "a") as fh:
    fh.write("x\\n")
comments = []
for path in [a for a in sys.argv[1:] if not a.startswith("-")]:
    for n, line in enumerate(open(path), 1):
        if "BAD" in line:
            comments.append(
                {"file": path, "line": n, "level": "error", "code": 1000, "message": "bad"}
            )
print(json.dumps({"comments": comments}))
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    fake = tmp_path / "fake-shellcheck"
    fake.write_text(FAKE_SHELLCHECK)
    fake.chmod(0o755)
    count = tmp_path / "count"
    count.write_text("")
    monkeypatch.setenv("FAKE_COUNT", str(count))
    (tmp_path / "inst").mkdir()
    (tmp_path / "inst" / "state.json").write_text(
        json.dumps({"shellcheck": {"version": "1", "path": str(fake)}})
    )
    yml = tmp_path / "tools.yaml"
    yml.write_text(
        "schema: l9.ci-parity.tools.v1\n"
        f"install_root: {tmp_path / 'inst'}\n"
        f"bin_dir: {tmp_path / 'bin'}\n"
        f"cache_root: {tmp_path / 'cache'}\n"
        "tools:\n  shellcheck:\n    version: '1'\n    method: release_binary\n"
        "    url: https://example.invalid/sc\n    sha256: '" + "0" * 64 + "'\n"
        "    binary: shellcheck\n    version_cmd: [--version]\n    expect: '1'\n"
        "lanes:\n  shellcheck:\n    tool: shellcheck\n    tier: fast\n    globs: ['*.sh']\n"
        "    block: [error]\n    weight: 1\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "a.sh").write_text("BAD legacy\nok\n")
    _git(repo, "add", "a.sh")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    return {"loaded": manifest.load(yml), "repo": repo, "base": base, "count": count}


def _calls(world: dict) -> int:
    return len(world["count"].read_text().splitlines())


def test_gate_blocks_only_a_new_finding_on_a_changed_line(
    world: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD new\n")
    _git(repo, "commit", "-q", "-am", "add bad")
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 2
    out = capsys.readouterr().out
    assert "BLOCK a.sh:3" in out and "BLOCK a.sh:1" not in out
    # Pre-existing debt never blocks, and is named rather than silently dropped.
    assert "WARN  pre-existing a.sh:1" in out


def test_pre_existing_debt_never_blocks(world: dict) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nfine\n")
    _git(repo, "commit", "-q", "-am", "clean change")
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 0


def test_receipt_is_reused_and_the_worktree_is_never_touched(world: dict) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD new\n")
    _git(repo, "commit", "-q", "-am", "add bad")
    (repo / "wip.txt").write_text("uncommitted edit in progress\n")
    before = _git(repo, "status", "--porcelain")
    assert run.mode_commit(world["loaded"], repo, "HEAD", world["base"], background=False) == 0
    first = _calls(world)
    assert first == 1
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 2
    assert _calls(world) == first  # push gate reused the commit-time receipt
    assert _git(repo, "status", "--porcelain") == before


def test_a_shallow_workspace_snapshot_sees_later_commits(world: dict, tmp_path: Path) -> None:
    """The snapshot of a shallow workspace must not freeze at its first commit.

    git ignores --shared/--local for a shallow source, so the cached clone is a
    copy with no alternates. Observed on a hosted (shallow) checkout: the first
    ci-parity run built the snapshot, and every run after the next commit failed
    `checkout --detach <sha>` with "reference is not a tree" (exit 128).
    """
    workspace = tmp_path / "shallow-ws"
    subprocess.run(
        ["git", "clone", "-q", "--depth", "1", f"file://{world['repo']}", str(workspace)],
        check=True,
        capture_output=True,
    )
    assert _git(workspace, "rev-parse", "--is-shallow-repository") == "true"
    cache = tmp_path / "snapcache"
    first = _git(workspace, "rev-parse", "HEAD")
    run.ensure_snapshot(workspace, cache, first)

    (workspace / "a.sh").write_text("ok\n")
    _git(workspace, "commit", "-q", "-am", "later commit")
    later = _git(workspace, "rev-parse", "HEAD")
    clone = run.ensure_snapshot(workspace, cache, later)
    assert _git(clone, "rev-parse", "HEAD") == later
    assert (clone / "a.sh").read_text() == "ok\n"


def test_fixing_the_finding_clears_the_gate(world: dict) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD new\n")
    _git(repo, "commit", "-q", "-am", "add bad")
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 2
    (repo / "a.sh").write_text("BAD legacy\nok\nfixed\n")
    _git(repo, "commit", "-q", "-am", "fix")
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 0


def test_absent_tool_is_a_skip_not_a_block(world: dict, capsys: pytest.CaptureFixture[str]) -> None:
    world["loaded"].state_path.write_text("{}")
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD new\n")
    _git(repo, "commit", "-q", "-am", "add bad")
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 0
    assert "not installed" in capsys.readouterr().out


def test_a_skip_receipt_is_rerun_once_the_tool_is_installed(world: dict) -> None:
    """A commit-time scan before install wrote `skip`; publish must not reuse it."""
    state = world["loaded"].state_path
    installed = state.read_text()
    state.write_text("{}")
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD new\n")
    _git(repo, "commit", "-q", "-am", "add bad")
    assert run.mode_commit(world["loaded"], repo, "HEAD", world["base"], background=False) == 0
    assert _calls(world) == 0  # tool absent: a skip receipt, no scan
    state.write_text(installed)
    assert run.mode_gate(world["loaded"], repo, "HEAD", world["base"]) == 2
    assert _calls(world) == 1


def test_file_mode_reports_only_the_edited_lines(
    world: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD edited\n")
    assert run.mode_file(world["loaded"], [str(repo / "a.sh")]) == 0
    out = capsys.readouterr().out
    assert "a.sh:3" in out and "a.sh:1" not in out


def test_weighted_semaphore_never_exceeds_capacity() -> None:
    sem = run.WeightedSemaphore(3)
    peak = [0]
    lock = threading.Lock()

    def work(weight: int) -> None:
        taken = sem.acquire(weight)
        with lock:
            peak[0] = max(peak[0], sem.used)
        time.sleep(0.02)
        sem.release(taken)

    threads = [threading.Thread(target=work, args=(w,)) for w in (1, 2, 3, 1, 2, 5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak[0] <= 3 and sem.used == 0


def test_a_newer_commit_cancels_the_older_run(tmp_path: Path) -> None:
    proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
    (tmp_path / "inflight.json").write_text(
        json.dumps({"sha": "old", "pid": proc.pid, "pgid": proc.pid})
    )
    run.cancel_older(tmp_path, "new")
    assert proc.wait(timeout=5) == -signal.SIGTERM


def test_same_commit_is_not_cancelled(tmp_path: Path) -> None:
    proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
    try:
        (tmp_path / "inflight.json").write_text(
            json.dumps({"sha": "same", "pid": proc.pid, "pgid": proc.pid})
        )
        run.cancel_older(tmp_path, "same")
        time.sleep(0.2)
        assert proc.poll() is None
    finally:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait()


def test_kill_switch_disables_every_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("L9_CI_PARITY", "0")
    assert run.main(["--gate", "HEAD"]) == 0
    assert "disabled" in capsys.readouterr().out


def test_missing_base_is_cannot_evaluate_not_the_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "f.txt").write_text("one\n")
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-q", "-m", "one")
    first = _git(repo, "rev-parse", "HEAD")
    (repo / "f.txt").write_text("two\n")
    _git(repo, "add", "f.txt")
    _git(repo, "commit", "-q", "-m", "two")
    head = _git(repo, "rev-parse", "HEAD")
    parent = _git(repo, "rev-parse", "HEAD^")
    monkeypatch.delenv("PR_BASE", raising=False)
    monkeypatch.delenv("L9_CI_PARITY_BASE", raising=False)
    assert run.resolve_base(repo, head, "does-not-exist") is None
    assert run.resolve_base(repo, head, "does-not-exist") != parent
    assert run.resolve_base(repo, head, first) == first
    shallow = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--depth", "1", f"file://{repo}", str(shallow)],
        check=True,
        capture_output=True,
    )
    shallow_head = _git(shallow, "rev-parse", "HEAD")
    assert run.resolve_base(shallow, shallow_head, "does-not-exist") is None
    loaded = manifest.load()
    # Unknown never passes: an unresolvable base fails the gate closed.
    assert run.mode_gate(loaded, repo, head, "does-not-exist") == run.EXIT_INCOMPLETE
    assert "BLOCK cannot-evaluate" in capsys.readouterr().out


def _tar_bytes(members: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, payload in members:
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    return buf.getvalue()


def test_extract_tar_inside_writes_only_members_that_stay_inside(tmp_path: Path) -> None:
    dest = tmp_path / "dest"
    dest.mkdir()
    raw = _tar_bytes([("nested/ok.txt", b"ok\n")])
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        run.extract_tar_inside(tar, dest)
    assert (dest / "nested" / "ok.txt").read_bytes() == b"ok\n"


def test_extract_tar_inside_refuses_a_member_that_escapes(tmp_path: Path) -> None:
    dest = tmp_path / "dest"
    dest.mkdir()
    outside = tmp_path / "outside.txt"
    raw = _tar_bytes([("ok.txt", b"ok\n"), ("../outside.txt", b"no\n")])
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        with pytest.raises(tarfile.TarError, match="outside destination"):
            run.extract_tar_inside(tar, dest)
    assert not outside.exists()
    assert not (dest / "ok.txt").exists()


def test_extract_tar_inside_refuses_a_link_that_points_outside(tmp_path: Path) -> None:
    dest = tmp_path / "dest"
    dest.mkdir()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo("link")
        info.type = tarfile.SYMTYPE
        info.linkname = "../outside.txt"
        tar.addfile(info)
    buf.seek(0)
    with tarfile.open(fileobj=buf) as tar:
        with pytest.raises(tarfile.TarError):
            run.extract_tar_inside(tar, dest)
    assert not (tmp_path / "outside.txt").exists()
    assert not (dest / "link").exists()


def test_manifest_bytes_change_the_runner_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    original = run._runner_digest()
    real = Path.read_bytes

    def wrapped(self: Path, *args: object, **kwargs: object) -> bytes:
        data = real(self, *args, **kwargs)
        if self.name == "manifest.py":
            return data + b"\n# semantic\n"
        return data

    monkeypatch.setattr(Path, "read_bytes", wrapped)
    changed = run._runner_digest()
    assert changed != original
    lane = manifest.load().lanes["semgrep-l9"]
    tool = manifest.load().tools[lane.tool]
    assert run.lane_digest(lane, tool)


# --- scanner process lifecycle (CIP-LIFECYCLE) --------------------------------

#: A grandchild that ignores SIGTERM, as semgrep-core outlived its parent: only
#: a SIGKILL to its process group ends it. It writes its pid once it is armed.
STUBBORN = (
    "import os, signal, sys, time\n"
    "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    "with open(sys.argv[1], 'w') as fh:\n"
    "    fh.write(str(os.getpid()))\n"
    "time.sleep(300)\n"
)

#: A scanner that starts the stubborn grandchild and then never finishes.
SLOW_SCANNER = f"""#!{sys.executable}
import os, subprocess, sys, time
subprocess.Popen([sys.executable, "-c", {STUBBORN!r}, os.environ["GRANDCHILD_PID"]])
time.sleep(300)
"""


def _dead(pid: int) -> bool:
    """Gone, or a zombie waiting for its (new) parent to reap it."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    stat = Path(f"/proc/{pid}/stat")
    try:
        return stat.read_text().rsplit(")", 1)[1].split()[0] == "Z"
    except (OSError, IndexError):
        return False


def _wait_dead(pid: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _dead(pid):
            return True
        time.sleep(0.05)
    return _dead(pid)


def _wait_pid_file(path: Path, timeout: float = 30) -> int:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file() and path.read_text().strip():
            return int(path.read_text())
        time.sleep(0.05)
    raise AssertionError(f"{path} was never written")


@pytest.fixture
def slow_world(tmp_path: Path) -> dict:
    """A commit whose only lane runs SLOW_SCANNER; returns paths for a driver."""
    scanner = tmp_path / "slow-shellcheck"
    scanner.write_text(SLOW_SCANNER)
    scanner.chmod(0o755)
    (tmp_path / "inst").mkdir()
    (tmp_path / "inst" / "state.json").write_text(
        json.dumps({"shellcheck": {"version": "1", "path": str(scanner)}})
    )
    yml = tmp_path / "tools.yaml"
    yml.write_text(
        "schema: l9.ci-parity.tools.v1\n"
        f"install_root: {tmp_path / 'inst'}\n"
        f"bin_dir: {tmp_path / 'bin'}\n"
        f"cache_root: {tmp_path / 'cache'}\n"
        "tools:\n  shellcheck:\n    version: '1'\n    method: release_binary\n"
        "    url: https://example.invalid/sc\n    sha256: '" + "0" * 64 + "'\n"
        "    binary: shellcheck\n    version_cmd: [--version]\n    expect: '1'\n"
        "lanes:\n  shellcheck:\n    tool: shellcheck\n    tier: fast\n    globs: ['*.sh']\n"
        "    block: [error]\n    weight: 1\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "a.sh").write_text("ok\n")
    _git(repo, "add", "a.sh")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / "a.sh").write_text("ok\nchanged\n")
    _git(repo, "commit", "-q", "-am", "change")
    loaded = manifest.load(yml)
    cache = run.cache_dir(loaded, run.repo_slug(repo))
    return {"yml": yml, "repo": repo, "base": base, "cache": cache, "tmp": tmp_path}


def _start_commit_run(world: dict, grace: float = 1.0) -> tuple[subprocess.Popen, int]:
    """`run.py --commit` as the hook's background child: its own session.

    Returns the run and the pid of its scanner's stubborn grandchild, once armed.
    """
    pid_file = world["tmp"] / "grandchild.pid"
    driver = (
        "import sys\n"
        f"sys.path.insert(0, {str(PKG)!r})\n"
        "from pathlib import Path\n"
        "import manifest, run\n"
        f"run.KILL_GRACE = {grace!r}\n"
        f"loaded = manifest.load(Path({str(world['yml'])!r}))\n"
        f"sys.exit(run.mode_commit(loaded, Path({str(world['repo'])!r}), 'HEAD', "
        f"{world['base']!r}, False))\n"
    )
    env = dict(os.environ, GRANDCHILD_PID=str(pid_file))
    proc = subprocess.Popen(
        [sys.executable, "-c", driver],
        env=env,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        grandchild = _wait_pid_file(pid_file)
    except AssertionError:
        os.killpg(proc.pid, signal.SIGKILL)
        raise
    return proc, grandchild


def _scrub(proc: subprocess.Popen, grandchild: int) -> None:
    for target in (proc.pid, grandchild):
        try:
            os.killpg(os.getpgid(target), signal.SIGKILL)
        except OSError:
            pass
    proc.wait(timeout=10)


def test_cancelling_a_commit_run_leaves_no_scanner_alive(slow_world: dict) -> None:
    proc, grandchild = _start_commit_run(slow_world)
    try:
        assert run.read_inflight(slow_world["cache"])["pgid"] == proc.pid
        assert run.recorded_groups(slow_world["cache"])  # the scanner group is on record
        run.cancel_older(slow_world["cache"], "a-newer-commit", grace=1.0)
        assert proc.wait(timeout=15) != 0
        assert _wait_dead(grandchild, 15), "the scanner's grandchild outlived the cancelled run"
        assert not run.recorded_groups(slow_world["cache"])
    finally:
        _scrub(proc, grandchild)


def test_sigterm_of_the_commit_run_takes_its_scanners_down(slow_world: dict) -> None:
    proc, grandchild = _start_commit_run(slow_world)
    try:
        os.kill(proc.pid, signal.SIGTERM)  # the run alone, not its group
        proc.wait(timeout=15)
        assert _wait_dead(grandchild, 15), "SIGTERM of the run left a scanner running"
        assert run.read_inflight(slow_world["cache"]) is None
    finally:
        _scrub(proc, grandchild)


def test_a_sigkilled_run_s_scanners_are_reaped_by_the_next_run(slow_world: dict) -> None:
    proc, grandchild = _start_commit_run(slow_world)
    try:
        os.kill(proc.pid, signal.SIGKILL)  # no handler runs: the scanner is orphaned
        proc.wait(timeout=10)
        assert not _dead(grandchild)
        reaped = run.reap_orphans(slow_world["cache"], grace=1.0)
        assert reaped
        assert _wait_dead(grandchild, 15)
        assert not run.recorded_groups(slow_world["cache"])
    finally:
        _scrub(proc, grandchild)


def test_a_lane_timeout_kills_the_scanner_s_whole_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run, "KILL_GRACE", 1.0)
    pid_file = tmp_path / "grandchild.pid"
    monkeypatch.setenv("GRANDCHILD_PID", str(pid_file))
    scanner = tmp_path / "scanner.py"
    scanner.write_text(SLOW_SCANNER.split("\n", 1)[1])
    ctx = type("Ctx", (), {"cache": tmp_path / "cache", "timeout": 2, "nice": False})()
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        run._run([sys.executable, str(scanner)], tmp_path, ctx)  # type: ignore[arg-type]
    assert time.monotonic() - started < 15
    grandchild = _wait_pid_file(pid_file)
    try:
        assert _wait_dead(grandchild, 10), "a timed-out lane left its scanner's child running"
        assert not run.recorded_groups(ctx.cache)
        assert not run._LIVE_GROUPS
    finally:
        try:
            os.kill(grandchild, signal.SIGKILL)
        except OSError:
            pass


def test_a_finished_scanner_s_leftover_children_are_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_file = tmp_path / "grandchild.pid"
    script = (
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, '-c', {STUBBORN!r}, {str(pid_file)!r}],\n"
        "                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        f"while not __import__('os').path.exists({str(pid_file)!r}): time.sleep(0.02)\n"
        "print('done')\n"
    )
    ctx = type("Ctx", (), {"cache": tmp_path / "cache", "timeout": 30, "nice": False})()
    proc = run._run([sys.executable, "-c", script], tmp_path, ctx)  # type: ignore[arg-type]
    grandchild = int(pid_file.read_text())
    assert proc.returncode == 0 and proc.stdout.strip() == "done"
    assert _wait_dead(grandchild, 10), "a scanner's daemonized child outlived it"


def test_a_foreground_commit_run_never_records_its_caller_s_group(
    slow_world: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only a run that leads its own group may have that group signalled by a newer run."""
    loaded = manifest.load(slow_world["yml"])
    ctx = run.build_context(loaded, slow_world["repo"], "HEAD", slow_world["base"], nice=False)
    assert ctx is not None
    seen: dict = {}

    def capture(_ctx: object, wait: float) -> list:
        seen.update(run.read_inflight(slow_world["cache"]) or {})
        return []

    monkeypatch.setattr(run, "scan_commit", capture)
    run._commit_run(ctx)
    expected = os.getpid() if os.getpgid(0) == os.getpid() else None
    assert seen["pgid"] == expected
