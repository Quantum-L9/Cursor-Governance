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


# --- #1906: the applied-state proof holds the venv to the memory pin -------------------------

PIN_STUB_UV = """#!/usr/bin/env bash
echo "uv $*" >> "$PIN_UV_CALLS"
case "$1" in
  --version) echo "uv 0.0.0-pin-test" ;;
  *) exit 0 ;;
esac
"""


def _write_binding(gov: Path, pinned: str) -> None:
    binding = gov / "ops/config/memory-binding.json"
    binding.parent.mkdir(parents=True, exist_ok=True)
    binding.write_text(
        f'{{"distribution": "l9-graphite-memory", "expected_package_version": "{pinned}"}}\n'
    )


def _pinned_gov(tmp_path: Path, installed: str | None, pinned: str) -> tuple[Path, dict[str, str]]:
    """A governance root whose lock carries the memory distribution, a binding that
    pins ``pinned``, and a real venv holding ``installed`` (None: no distribution
    metadata recorded)."""
    gov = tmp_path / "gov"
    gov.mkdir()
    (gov / "pyproject.toml").write_text('[project]\nname = "fixture"\nversion = "0"\n')
    (gov / "uv.lock").write_text(
        f'version = 1\n[[package]]\nname = "l9-graphite-memory"\nversion = "{pinned}"\n'
    )
    _write_binding(gov, pinned)
    base = shutil.which("python3") or sys.executable
    subprocess.run([base, "-m", "venv", "--without-pip", str(gov / ".venv")], check=True)
    # The module always imports, so the writer's own import probe passes and only
    # the distribution's recorded version decides the proof.
    (site,) = (gov / ".venv").glob("lib/python*/site-packages")
    (site / "l9_graphite_memory").mkdir()
    (site / "l9_graphite_memory/__init__.py").write_text("")
    if installed is not None:
        info = site / f"l9_graphite_memory-{installed}.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: l9-graphite-memory\nVersion: {installed}\n"
        )
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "uv").write_text(PIN_STUB_UV)
    (bindir / "uv").chmod(0o755)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in (ENV, "GITHUB_ACTIONS", "CI", "_L9_UV_ENV_LOCKED")
    }
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    env["PIN_UV_CALLS"] = str(tmp_path / "uv-calls.log")
    env["L9_UV_ENV_LOCK_WAIT_S"] = "30"
    return gov, env


def _syncs(env: dict[str, str]) -> list[str]:
    calls = Path(env["PIN_UV_CALLS"])
    lines = calls.read_text().splitlines() if calls.exists() else []
    return [line for line in lines if line.startswith("uv sync") and "--help" not in line]


def test_check_proves_a_venv_holding_the_pinned_memory_release(tmp_path: Path) -> None:
    """Control: the pinned release installed under a current fingerprint is proven."""
    gov, env = _pinned_gov(tmp_path, installed="3.4.7", pinned="3.4.7")
    applied = _run(gov, env)
    assert applied.returncode == 0, applied.stderr
    check = _run(gov, env, mode="check")
    assert check.returncode == 0, check.stderr


def test_a_pin_moved_in_the_binding_alone_is_not_proven(tmp_path: Path) -> None:
    """#1906: the fingerprint covers pyproject.toml and uv.lock only. A pin moved in
    ops/config/memory-binding.json kept the cached fingerprint, so `check` proved a
    venv whose installed memory release runtime_binding then reported UNBOUND."""
    gov, env = _pinned_gov(tmp_path, installed="3.4.5", pinned="3.4.5")
    assert _run(gov, env).returncode == 0
    assert _run(gov, env, mode="check").returncode == 0
    _write_binding(gov, "3.4.7")
    check = _run(gov, env, mode="check")
    assert check.returncode == 1, check.stderr
    assert "memory pin not applied" in check.stderr, check.stderr
    assert "l9-graphite-memory 3.4.5 installed, binding pins 3.4.7" in check.stderr


def test_apply_resynchronizes_a_venv_that_drifted_off_the_pin(tmp_path: Path) -> None:
    """The heal runtime_binding runs is `apply`. A drifted venv under an unchanged
    fingerprint must re-synchronize, not be reported cached and left unbound."""
    gov, env = _pinned_gov(tmp_path, installed="3.4.5", pinned="3.4.7")
    assert _run(gov, env).returncode == 0
    before = len(_syncs(env))
    again = _run(gov, env)
    assert again.returncode == 0, again.stderr
    assert "cached locked environment" not in again.stderr, again.stderr
    assert len(_syncs(env)) == before + 1, _syncs(env)


def test_an_absent_memory_distribution_is_not_proven(tmp_path: Path) -> None:
    """Fail closed: a lock that carries memory with nothing installed is unproven."""
    gov, env = _pinned_gov(tmp_path, installed=None, pinned="3.4.7")
    assert _run(gov, env).returncode == 0
    check = _run(gov, env, mode="check")
    assert check.returncode == 1, check.stderr
    assert "absent installed, binding pins 3.4.7" in check.stderr, check.stderr


@pytest.mark.parametrize("found", [None, "1.4.0"], ids=["absent", "another-version"])
def test_a_venv_without_the_pinned_gate_sdk_is_synchronized_again(
    tmp_path: Path, found: str | None
) -> None:
    """`make venv` is the advice for a missing State client, so the cached path must see it."""
    gov, env = _pinned_gov(tmp_path, installed="3.4.7", pinned="3.4.7")
    (gov / "pyproject.toml").write_text(
        '[project]\nname = "fixture"\nversion = "0"\n'
        'dependencies = [\n    "constellation-node-sdk==1.4.1",\n]\n'
    )
    (site,) = (gov / ".venv").glob("lib/python*/site-packages")
    info = site / "constellation_node_sdk-1.4.1.dist-info"
    info.mkdir()
    metadata = "Metadata-Version: 2.1\nName: constellation-node-sdk\nVersion: {}\n"
    (info / "METADATA").write_text(metadata.format("1.4.1"))
    assert _run(gov, env).returncode == 0
    assert _run(gov, env, mode="check").returncode == 0, "control: the pinned SDK is proven"
    before = len(_syncs(env))
    if found is None:
        shutil.rmtree(info)
    else:
        (info / "METADATA").write_text(metadata.format(found))
    check = _run(gov, env, mode="check")
    assert check.returncode == 1, check.stderr
    assert f"constellation-node-sdk {found or 'absent'} installed" in check.stderr
    again = _run(gov, env)
    assert "cached locked environment" not in again.stderr, again.stderr
    assert len(_syncs(env)) == before + 1, _syncs(env)


# --- STATE-ACTIVATION-01: the State client step runs after every applied sync -----------------

STATE_CLIENT_STUB = """import sys
from pathlib import Path
marker = Path(__file__).resolve().parents[2] / "state-client-runs.txt"
with marker.open("a", encoding="utf-8") as out:
    out.write(" ".join(sys.argv[1:]) + "\\n")
"""


def test_the_state_client_step_runs_on_the_synced_and_the_cached_path_only_in_apply(
    tmp_path: Path,
) -> None:
    # A fresh session gets the private l9-state wheel only because ensure_uv_environment.sh
    # calls ops/scripts/install_state_client.py after the sync and on the cached path.
    gov = _gov(tmp_path)
    (gov / "ops" / "scripts").mkdir(parents=True)
    (gov / "ops" / "scripts" / "install_state_client.py").write_text(STATE_CLIENT_STUB)
    env = _env(tmp_path)
    runs = gov / "state-client-runs.txt"

    synced = _run(gov, env)  # fresh venv: the sync path
    assert synced.returncode == 0, synced.stderr
    assert runs.read_text(encoding="utf-8").count("--interpreter") == 1

    cached = _run(gov, env)  # unchanged fingerprint: the cached path
    assert cached.returncode == 0, cached.stderr
    assert "cached locked environment" in cached.stderr
    assert runs.read_text(encoding="utf-8").count("--interpreter") == 2

    checked = _run(gov, env, mode="check")  # a proof never installs
    assert checked.returncode == 0, checked.stderr
    assert runs.read_text(encoding="utf-8").count("--interpreter") == 2
