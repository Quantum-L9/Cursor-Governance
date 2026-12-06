"""The memory PEC target carries the linter its CI gate runs.

l9-graphiti-memory's `make validate` runs `ruff check .` (Repo.mk repo-check).
The container toolchain had no ruff, so worker code with a C408 lint error
passed PEC verification and failed repository CI (l9-graphiti-memory#274).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_lint_under_test", CONTAINER / "pec_container.py")


def test_the_memory_target_pins_the_linter_its_ci_runs() -> None:
    shipped = pec.load_config(pec.DEFAULT_CONFIG)
    packages = shipped["targets"]["Quantum-L9/l9-graphiti-memory"]["python_packages"]
    ruff = [p for p in packages if p.split("==")[0].lower() == "ruff"]
    assert ruff == ["ruff==0.16.1"], "ruff must be pinned exactly, to the repository's uv.lock"


EXEC_ENV = (
    REPO
    / "environment/program-execution/core/program-execution-controller-template"
    / "scripts/pec/exec_env.py"
)


def test_a_ruff_validation_fails_a_worker_task_on_bad_lint(tmp_path: Path) -> None:
    """Regression for #274: the validation a task declares must fail on the C408 shape."""
    import os
    import shutil

    exec_env = _load("pec_exec_env_lint_under_test", EXEC_ENV)
    ruff = shutil.which(
        "ruff", path=f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"
    )
    assert ruff, "ruff is a governance dev dependency and must be on PATH for this check"
    env = {**os.environ, "PATH": f"{Path(ruff).parent}{os.pathsep}{os.environ['PATH']}"}
    resolved = exec_env.ExecEnv(python=Path(sys.executable), env=env)
    command = "ruff check --no-cache --isolated --select C408 probe.py"

    (tmp_path / "probe.py").write_text("base = dict(a=1, b=2)\n", encoding="utf-8")
    bad = exec_env.run_validation_command(command, tmp_path, exec_env=resolved)
    assert bad["status"] == "FAIL", bad

    (tmp_path / "probe.py").write_text('base = {"a": 1, "b": 2}\n', encoding="utf-8")
    good = exec_env.run_validation_command(command, tmp_path, exec_env=resolved)
    assert good["status"] == "PASS", good
