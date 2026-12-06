"""UVS-1: the uv-environment state directory is relocatable (L9_UV_ENV_STATE_DIR).

The writer (ops/scripts/ensure_uv_environment.sh) keeps its lock, install marker and
detached-run logs in ``$GOV_ROOT/.l9`` unless L9_UV_ENV_STATE_DIR names another directory,
so a governance clone mounted read-only (PEC invariant C6) can still be bootstrapped. Every
reader resolves the same directory with the same default.

The writer runs for real against a fixture governance root, with a stub ``uv`` on PATH that
creates ``.venv/bin/python3``. "Nothing written under $GOV" is proven by a snapshot of the
tree, so it also holds where the test runs as root and chmod cannot stop a write.
"""

from __future__ import annotations

import fcntl
import os
import shutil
import stat
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from ops.memory import environment_heal as heal  # noqa: E402
from ops.memory import venv_ready as vr  # noqa: E402

WRITER = REPO / "ops/scripts/ensure_uv_environment.sh"
SHELL_READER = REPO / "ops/scripts/lib/venv_ready.sh"
LOCK_HELPER = REPO / "ops/scripts/uv_environment_lock.py"
ENV = "L9_UV_ENV_STATE_DIR"

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or sys.platform == "win32", reason="POSIX shell required"
)

STUB_UV = """#!/usr/bin/env bash
case "$1" in
  --version) echo "uv 0.0.0-uvs1-test" ;;
  sync)
    case " $* " in *" --help "*) exit 0 ;; esac
    mkdir -p .venv/bin
    ln -sf "$UVS1_PYTHON" .venv/bin/python3
    ;;
  *) exit 0 ;;
esac
"""


def _gov(tmp_path: Path) -> Path:
    gov = tmp_path / "gov"
    gov.mkdir()
    (gov / "pyproject.toml").write_text('[project]\nname = "fixture"\nversion = "0"\n')
    (gov / "uv.lock").write_text('version = 1\n[[package]]\nname = "fixture"\n')
    return gov


def _env(tmp_path: Path, state: Path | None = None, **extra: str) -> dict[str, str]:
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    uv = bindir / "uv"
    uv.write_text(STUB_UV)
    uv.chmod(0o755)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in (ENV, "GITHUB_ACTIONS", "CI", "_L9_UV_ENV_LOCKED")
    }
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    env["UVS1_PYTHON"] = shutil.which("python3") or sys.executable
    env["L9_UV_ENV_LOCK_WAIT_S"] = "30"
    if state is not None:
        env[ENV] = str(state)
    env.update(extra)
    return env


def _run(gov: Path, env: dict[str, str], mode: str = "apply") -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(WRITER), str(gov), mode],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _snapshot(root: Path) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        out[str(path.relative_to(root))] = (info.st_mode, info.st_mtime_ns)
    return out


def _chmod_tree(root: Path, writable: bool) -> None:
    for path in [root, *root.rglob("*")]:
        if path.is_symlink():
            continue
        mode = path.lstat().st_mode
        bits = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH
        path.chmod((mode | stat.S_IWUSR) if writable else (mode & ~bits))


@pytest.fixture
def synced(tmp_path: Path) -> Iterator[Path]:
    """A governance root whose venv the writer already built (cached on the next run)."""
    gov = _gov(tmp_path)
    first = _run(gov, _env(tmp_path))
    assert first.returncode == 0, first.stderr
    assert (gov / ".venv/.l9-uv-fingerprint").is_file()
    yield gov
    _chmod_tree(gov, writable=True)


# --- unset: today's paths, byte for byte -----------------------------------------------------


def test_unset_writer_keeps_its_state_under_gov_l9(synced: Path, tmp_path: Path) -> None:
    result = _run(synced, _env(tmp_path))
    assert result.returncode == 0, result.stderr
    assert (synced / ".l9/uv-environment.lock").is_file()
    assert not (synced / ".l9/uv-environment.installing").exists()
    assert not list((synced / ".l9").glob("uv-environment.*.log"))


def test_unset_readers_resolve_main_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "gov"
    monkeypatch.delenv(ENV, raising=False)
    # The exact paths main 9fc7b0f hard-codes.
    assert vr.uv_lock_path(root) == root / ".l9/uv-environment.lock" == root / vr.LOCK_REL
    assert vr.uv_in_progress_path(root) == root / vr.IN_PROGRESS_REL
    assert heal.uv_env_lock(root) == root / heal.UV_ENV_LOCK_REL
    assert _shell_state_dir(root, os.environ) == str(root / ".l9")
    assert _helper_state_dir(root, os.environ) == str(root / ".l9")
    # An empty value is unset, exactly as the writer's ${VAR:-default}.
    empty = {**os.environ, ENV: ""}
    assert vr.state_dir(root, empty) == root / ".l9"
    assert _shell_state_dir(root, empty) == str(root / ".l9")
    assert _helper_state_dir(root, empty) == str(root / ".l9")


# --- set: nothing under a read-only $GOV -----------------------------------------------------


def test_set_with_read_only_gov_writes_nothing_under_gov(synced: Path, tmp_path: Path) -> None:
    state = tmp_path / "pec-uv-state"
    _chmod_tree(synced, writable=False)
    before = _snapshot(synced)
    result = _run(synced, _env(tmp_path, state))
    after = _snapshot(synced)
    assert result.returncode == 0, result.stdout + result.stderr
    assert after == before, sorted(set(after) ^ set(before))
    assert (state / "uv-environment.lock").is_file()
    assert not (state / "uv-environment.installing").exists()
    assert not list(state.glob("uv-environment.*.log"))


def test_set_keeps_a_failed_install_marker_in_the_state_dir(synced: Path, tmp_path: Path) -> None:
    state = tmp_path / "state"
    # Force a resync whose interpreter cannot run: verification fails, the marker must stay.
    (synced / ".venv/.l9-uv-fingerprint").unlink()
    result = _run(synced, _env(tmp_path, state, UVS1_PYTHON=shutil.which("false") or "/bin/false"))
    assert result.returncode != 0
    assert (state / "uv-environment.installing").is_file()
    assert not (synced / ".l9/uv-environment.installing").exists()


def test_relative_state_dir_is_refused(synced: Path, tmp_path: Path) -> None:
    result = _run(synced, _env(tmp_path, Path("relative/state")))
    assert result.returncode == 2
    assert "must be an absolute path" in result.stderr


# --- every reader resolves the writer's directory --------------------------------------------


def _shell_state_dir(root: Path, env: dict[str, str] | os._Environ) -> str:
    script = f'. "{SHELL_READER}"; _venv_ready_state_dir "{root}"'
    out = subprocess.run(["bash", "-c", script], env=dict(env), capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def _helper_state_dir(root: Path, env: dict[str, str] | os._Environ) -> str:
    out = subprocess.run(
        [sys.executable, str(LOCK_HELPER), "state-dir", "--root", str(root)],
        env=dict(env),
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def test_every_reader_resolves_the_directory_the_writer_used(
    synced: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = tmp_path / "state"
    env = _env(tmp_path, state)
    assert _run(synced, env).returncode == 0
    written = (state / "uv-environment.lock").parent
    monkeypatch.setenv(ENV, str(state))
    assert vr.state_dir(synced) == written
    assert vr.uv_lock_path(synced) == written / "uv-environment.lock"
    assert vr.uv_in_progress_path(synced) == written / "uv-environment.installing"
    assert heal.uv_env_lock(synced) == written / "uv-environment.lock"
    assert _shell_state_dir(synced, env) == str(written)
    assert _helper_state_dir(synced, env) == str(written)


def test_readers_see_a_marker_and_a_held_lock_in_the_state_dir(
    synced: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = tmp_path / "state"
    state.mkdir()
    env = _env(tmp_path, state)
    monkeypatch.setenv(ENV, str(state))
    (state / "uv-environment.installing").write_text("1 2026-12-06T00:00:00Z\n")
    with vr.venv_ready(synced, timeout=0) as readiness:
        assert readiness.ready is False and "interrupted" in readiness.reason
    shell = subprocess.run(
        ["bash", "-c", f'. "{SHELL_READER}"; venv_ready_wait "{synced}" 0'],
        env=env,
        capture_output=True,
        text=True,
    )
    assert shell.returncode == 2, shell.stderr
    (state / "uv-environment.installing").unlink()
    fd = os.open(state / "uv-environment.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        assert heal.install_in_progress(synced) is True
    finally:
        os.close(fd)
    assert heal.install_in_progress(synced) is False
