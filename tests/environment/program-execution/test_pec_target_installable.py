"""PEC-TARGET: a target declared ``installable: false`` verifies without an editable install.

CI-LAT-6-SHADOW finished inside budget and ``pec verify`` refused it: exec_env ran an
editable install of Quantum-L9/l9-ci-core, which is not an installable package (tool
configuration plus a ``dev`` extra, tests under ``python -m unittest``), and the build
failed with ExecEnvError before any validation ran.

The fix is a declaration, never a fallback:

* ``installable: false`` on the container target exports ``L9_PE_TARGET_INSTALLABLE=false``
  and the target's ``pythonpath``; exec_env then uses the toolchain interpreter with those
  roots, resolved inside the task worktree, on PYTHONPATH;
* an installable target (unset or ``true``) is unchanged: editable install, no PYTHONPATH;
* an undeclared target whose editable install fails is still a named ExecEnvError;
* validation always runs, and a failing or empty run still fails.
"""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PE_ROOT = REPO / "environment" / "program-execution"
PEC_SCRIPTS = PE_ROOT / "core" / "program-execution-controller-template" / "scripts"
CONTAINER = PE_ROOT / "container"

# A build backend that refuses, as l9-ci-core's build did.
BROKEN_BACKEND = """def get_requires_for_build_editable(config_settings=None):
    raise RuntimeError("not an installable package")


def get_requires_for_build_wheel(config_settings=None):
    raise RuntimeError("not an installable package")
"""

PYPROJECT = """[build-system]
requires = []
build-backend = "pectarget_backend"
backend-path = ["."]

[project]
name = "pec-target-core"
version = "0.0.0"

[project.optional-dependencies]
dev = []
"""

TEST_OK = """import unittest

from tools.answer import VALUE


class T(unittest.TestCase):
    def test_value(self):
        self.assertEqual(VALUE, 42)
"""

TEST_FAIL = """import unittest

from tools.answer import VALUE


class T(unittest.TestCase):
    def test_value(self):
        self.assertEqual(VALUE, 41)
"""


@pytest.fixture
def exec_env(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(PEC_SCRIPTS))
    return importlib.import_module("pec.exec_env")


@pytest.fixture
def core(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """A non-installable consumer task worktree, laid out like l9-ci-core, and a toolchain."""
    home = tmp_path / "home"
    worktree = home / ".l9" / "programs" / "pectarget" / "worktrees" / "TASK-T1"
    (worktree / "tools").mkdir(parents=True)
    (worktree / "tests").mkdir()
    (worktree / "tools" / "__init__.py").write_text("", encoding="utf-8")
    (worktree / "tools" / "answer.py").write_text("VALUE = 42\n", encoding="utf-8")
    (worktree / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (worktree / "tests" / "test_answer.py").write_text(TEST_OK, encoding="utf-8")
    (worktree / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (worktree / "pectarget_backend.py").write_text(BROKEN_BACKEND, encoding="utf-8")
    toolchain = tmp_path / "toolchain"
    subprocess.run([sys.executable, "-m", "venv", str(toolchain)], check=True, timeout=300)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("L9_PE_PYTHON", str(toolchain / "bin" / "python"))
    monkeypatch.setenv("PIP_NO_INDEX", "1")
    for name in (
        "PYTHONPATH",
        "VIRTUAL_ENV",
        "UV_PROJECT_ENVIRONMENT",
        "L9_PE_TARGET_INSTALLABLE",
        "L9_PE_TARGET_PYTHONPATH",
    ):
        monkeypatch.delenv(name, raising=False)
    return {"worktree": worktree, "toolchain": toolchain}


def _declare(monkeypatch: pytest.MonkeyPatch, *, pythonpath: str = ".") -> None:
    monkeypatch.setenv("L9_PE_TARGET_INSTALLABLE", "false")
    monkeypatch.setenv("L9_PE_TARGET_PYTHONPATH", pythonpath)


UNITTEST = "python -m unittest discover -s tests -t ."


# --- a non-installable target verifies with the lane's declared validations ---------------


def test_declared_target_verifies_with_its_validation_and_no_install(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declare(monkeypatch)
    worktree = core["worktree"]
    resolved = exec_env.resolve_exec_env(worktree)
    assert resolved.python == core["toolchain"] / "bin" / "python"
    assert resolved.env["PYTHONPATH"] == str(worktree.resolve())
    assert "UV_PROJECT_ENVIRONMENT" not in resolved.env
    result = exec_env.run_validation_command(UNITTEST, worktree, exec_env=resolved)
    assert result["status"] == "PASS", result
    assert "Ran 1 test" in result["stderr"]
    # No editable install was attempted: the task venv it would install into was never made.
    assert not (exec_env.exec_env_root(worktree) / ".venv").exists()


def test_declared_roots_resolve_inside_each_task_worktree(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declare(monkeypatch, pythonpath=".:tools")
    worktree = core["worktree"]
    roots = exec_env.resolve_exec_env(worktree).env["PYTHONPATH"].split(":")
    assert roots == [str(worktree.resolve()), str((worktree / "tools").resolve())]


def test_the_worker_receives_the_same_declared_pythonpath(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Worker and controller resolve one environment (provider.worker_exec_environment)."""
    _declare(monkeypatch)
    monkeypatch.syspath_prepend(str(PE_ROOT))
    spec = importlib.util.spec_from_file_location(
        "pectarget_provider", PE_ROOT / "adapters" / "claude-code" / "provider.py"
    )
    assert spec is not None and spec.loader is not None
    provider = importlib.util.module_from_spec(spec)
    sys.modules["pectarget_provider"] = provider
    spec.loader.exec_module(provider)
    overrides = provider.worker_exec_environment(core["worktree"])
    assert overrides["PYTHONPATH"] == str(core["worktree"].resolve())


# --- verification is never skipped ---------------------------------------------------------


def test_a_failing_validation_still_fails(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declare(monkeypatch)
    worktree = core["worktree"]
    (worktree / "tests" / "test_answer.py").write_text(TEST_FAIL, encoding="utf-8")
    result = exec_env.run_validation_command(UNITTEST, worktree)
    assert result["status"] == "FAIL"
    assert result["exit_code"] != 0


def test_an_empty_validation_run_still_fails(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declare(monkeypatch)
    worktree = core["worktree"]
    (worktree / "tests" / "test_answer.py").unlink()
    result = exec_env.run_validation_command(UNITTEST, worktree)
    assert result["status"] == "FAIL"
    assert "collected zero tests" in result["stderr"]


def test_declared_target_without_a_toolchain_is_a_named_failure(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declare(monkeypatch)
    monkeypatch.delenv("L9_PE_PYTHON")
    with pytest.raises(exec_env.ExecEnvError, match="L9_PE_TARGET_INSTALLABLE=false"):
        exec_env.resolve_exec_env(core["worktree"])


@pytest.mark.parametrize("value", ["maybe", "no", "2"])
def test_an_unreadable_declaration_is_refused(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("L9_PE_TARGET_INSTALLABLE", value)
    with pytest.raises(exec_env.ExecEnvError, match="neither true nor false"):
        exec_env.resolve_exec_env(core["worktree"])


@pytest.mark.parametrize("entry", ["../outside", "/abs/path"])
def test_a_pythonpath_root_outside_the_worktree_is_refused(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch, entry: str
) -> None:
    _declare(monkeypatch, pythonpath=entry)
    with pytest.raises(exec_env.ExecEnvError, match="not a root inside the worktree"):
        exec_env.resolve_exec_env(core["worktree"])


# --- an undeclared, uninstallable target stays a named failure ----------------------------


@pytest.mark.parametrize("declared", [None, "true"])
def test_an_undeclared_uninstallable_target_is_a_named_failure(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch, declared: str | None
) -> None:
    if declared is not None:
        monkeypatch.setenv("L9_PE_TARGET_INSTALLABLE", declared)
    with pytest.raises(exec_env.ExecEnvError, match="editable install of target 'pec-target-core'"):
        exec_env.resolve_exec_env(core["worktree"])


# --- an installable target is unchanged ----------------------------------------------------

WORKING_BACKEND = """import base64, hashlib, pathlib, zipfile

NAME, VERSION = "pec_target_pkg", "0.0.0"
ROOT = pathlib.Path(__file__).resolve().parent


def _wheel(directory, files):
    path = pathlib.Path(directory) / f"{NAME}-{VERSION}-py3-none-any.whl"
    info = f"{NAME}-{VERSION}.dist-info"
    metadata = f"Metadata-Version: 2.1\\nName: pec-target-pkg\\nVersion: {VERSION}\\n"
    wheel = "Wheel-Version: 1.0\\nGenerator: t\\nRoot-Is-Purelib: true\\n"
    files = {**files, f"{info}/METADATA": metadata,
             f"{info}/WHEEL": wheel + "Tag: py3-none-any\\n"}
    record = []
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in files.items():
            data = text.encode()
            archive.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            record.append(f"{name},sha256={digest},{len(data)}")
        record.append(f"{info}/RECORD,,")
        archive.writestr(f"{info}/RECORD", "\\n".join(record) + "\\n")
    return path.name


def get_requires_for_build_editable(config_settings=None):
    return []


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    return _wheel(wheel_directory, {f"_{NAME}.pth": str(ROOT / "src") + "\\n"})
"""


@pytest.mark.parametrize("declared", [None, "true"])
def test_an_installable_target_is_unchanged(
    exec_env: Any, core: dict, monkeypatch: pytest.MonkeyPatch, declared: str | None
) -> None:
    worktree = core["worktree"]
    (worktree / "src" / "pec_target_pkg").mkdir(parents=True)
    (worktree / "src" / "pec_target_pkg" / "__init__.py").write_text("V = 7\n", encoding="utf-8")
    (worktree / "pectarget_backend.py").write_text(WORKING_BACKEND, encoding="utf-8")
    (worktree / "pyproject.toml").write_text(
        PYPROJECT.replace("pec-target-core", "pec-target-pkg"), encoding="utf-8"
    )
    if declared is not None:
        monkeypatch.setenv("L9_PE_TARGET_INSTALLABLE", declared)
    # A pythonpath declared for an installable target is not applied (#1399).
    monkeypatch.setenv("L9_PE_TARGET_PYTHONPATH", "src")
    resolved = exec_env.resolve_exec_env(worktree)
    venv = exec_env.exec_env_root(worktree) / ".venv"
    assert Path(resolved.env["VIRTUAL_ENV"]) == venv
    assert resolved.env["UV_PROJECT_ENVIRONMENT"] == str(venv)
    assert "PYTHONPATH" not in resolved.env
    result = exec_env.run_validation_command(
        "python -c 'import pec_target_pkg; print(pec_target_pkg.V)'", worktree, exec_env=resolved
    )
    assert result["status"] == "PASS", result
    assert result["stdout"].strip() == "7"


# --- the container declaration ------------------------------------------------------------


def test_l9_ci_core_is_declared_not_installable_with_its_root_on_pythonpath() -> None:
    import jsonschema  # noqa: PLC0415

    config = yaml.safe_load((CONTAINER / "pec-container.yaml").read_text(encoding="utf-8"))
    schema = json.loads((CONTAINER / "pec-container.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(config, schema)
    target = config["targets"]["Quantum-L9/l9-ci-core"]
    assert target["installable"] is False
    assert target["pythonpath"] == ["."]
    # The toolchain is the repository's own setup (Repo.mk `repo-setup`), read from
    # its own requirements files at run time: no copy of its pins lives here.
    assert target["requirements_files"] == ["requirements-ci.txt", "requirements-repo-runtime.txt"]
    assert target["python_packages"] == []
    # No other target changed its install mode.
    others = {k: v for k, v in config["targets"].items() if k != "Quantum-L9/l9-ci-core"}
    assert all(v.get("installable", True) is True for v in others.values())


def test_the_container_exports_the_declaration_exec_env_reads(exec_env: Any) -> None:
    source = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    assert (
        f'"{exec_env.TARGET_INSTALLABLE_ENV}": "true" if target.get("installable", True)' in source
    )
    assert f'"{exec_env.TARGET_PYTHONPATH_ENV}": ":".join(target.get("pythonpath", []))' in source
