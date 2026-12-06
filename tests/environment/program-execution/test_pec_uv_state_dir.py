"""PEC-4 (scu-2026-12 lane M): the governance installer's state stays out of a read-only clone.

A PEC container mounts its governance clone read-only (HX3, design C6) because
<governance>/.l9 holds release and gate state no worker may write. The shared
bootstrap runs ops/scripts/ensure_uv_environment.sh, which took its lock at
<governance>/.l9/uv-environment.lock, so every container bootstrap failed with
"Read-only file system" and never built the locked interpreter.

The installer now reads its state directory from L9_UV_ENV_STATE_DIR (unset:
exactly the old <governance>/.l9), and the container points it into the run's
own writable home.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"
INSTALLER = REPO / "ops" / "scripts" / "ensure_uv_environment.sh"
STATE_ENV = "L9_UV_ENV_STATE_DIR"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_uv_state_under_test", CONTAINER / "pec_container.py")


def test_the_container_points_installer_state_into_the_writable_run_home() -> None:
    config = pec.load_config(pec.DEFAULT_CONFIG)
    home = config["runtime"]["home"]
    assert pec.UV_STATE_ENV == STATE_ENV
    state = f"{home}/{pec.RUN_UV_STATE}"
    governance = f"{home}/{pec.RUN_GOVERNANCE}"
    # Inside the run home (a writable mount), never inside the governance clone.
    assert state.startswith(f"{home}/")
    assert not state.startswith(f"{governance}/") and state != governance


@pytest.fixture
def governance(tmp_path: Path) -> Path:
    """A minimal governance root the installer can synchronize offline."""
    uv = shutil.which("uv")
    assert uv, "uv is required by ensure_uv_environment.sh and by this repository's CI"
    root = tmp_path / "gov"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname = "pec-uv-probe"\nversion = "0"\nrequires-python = ">=3.11"\n'
        "dependencies = []\n\n[project.optional-dependencies]\ndev = []\n",
        encoding="utf-8",
    )
    subprocess.run(
        [uv, "lock", "--offline", "--quiet", "--project", str(root)],
        cwd=root,
        env=_clean_env(),
        check=True,
        capture_output=True,
    )
    assert (root / "uv.lock").is_file()
    return root


#: uv settings a caller may export that would redirect this probe: the PR gate
#: sets UV_LOCKED and UV_PROJECT_ENVIRONMENT, and an inherited
#: UV_PROJECT_ENVIRONMENT would make the installer under test sync the caller's
#: own venv. Only trust settings survive.
_UV_KEEP = {"UV_NATIVE_TLS"}


def _clean_env() -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {STATE_ENV, "_L9_UV_ENV_LOCKED", "VIRTUAL_ENV"}
        and not (key.startswith("UV_") and key not in _UV_KEEP)
    }
    env["UV_OFFLINE"] = "1"
    return env


def _install(governance: Path, extra: dict[str, str]) -> subprocess.CompletedProcess[str]:
    env = {**_clean_env(), **extra}
    return subprocess.run(
        ["bash", str(INSTALLER), str(governance), "apply"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )


def test_unset_state_directory_keeps_the_governance_path(governance: Path) -> None:
    proc = _install(governance, {})
    assert proc.returncode == 0, proc.stderr
    assert (governance / ".l9" / "uv-environment.lock").exists()
    assert not (governance / ".l9" / "uv-environment.installing").exists()


def test_a_state_directory_keeps_every_installer_write_out_of_governance(
    governance: Path, tmp_path: Path
) -> None:
    state = tmp_path / "run-home" / ".pec-uv-state"
    proc = _install(governance, {STATE_ENV: str(state)})
    assert proc.returncode == 0, proc.stderr
    assert not (governance / ".l9").exists(), sorted(
        str(p.relative_to(governance)) for p in (governance / ".l9").rglob("*")
    )
    assert (state / "uv-environment.lock").exists()
    assert not (state / "uv-environment.installing").exists()
