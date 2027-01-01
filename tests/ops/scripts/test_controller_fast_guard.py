"""The fast controller guard calls the existing validator and does not rewrite digests."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = (
    ROOT / "environment" / "program-execution" / "core" / "program-execution-controller-template"
)
VALIDATOR = TEMPLATE / "scripts" / "validate_controller.py"
LINT = ROOT / ".github" / "workflows" / "l9-lint-test.yml"


def _validator():
    spec = importlib.util.spec_from_file_location("validate_controller_fast_guard", VALIDATOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.optional_consumer
def test_consistent_template_passes_without_running_the_suite() -> None:
    errors = _validator().validate(TEMPLATE, "template")
    assert errors == []


@pytest.mark.optional_consumer
def test_digest_mismatch_fails_with_the_path(tmp_path: Path) -> None:
    destination = tmp_path / "template"
    shutil.copytree(
        TEMPLATE,
        destination,
        ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".pytest_cache", ".mypy_cache", ".ruff_cache"
        ),
    )
    readme = destination / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    errors = _validator().validate(destination, "template")
    assert "manifest digest mismatch: README.md" in errors


def test_lint_job_calls_the_validator_and_does_not_regenerate_the_digest() -> None:
    text = LINT.read_text(encoding="utf-8")
    lint = text.split("name: Lint and Type Check", 1)[1].split("name: Test Suite", 1)[0]
    assert "scripts/validate_controller.py" in lint
    assert "--mode template" in lint
    assert "generate_manifest" not in text
    assert "MANIFEST.yaml" not in lint


def _guard_step(cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run the workflow step's own script text in ``cwd``, as GitHub's bash does."""
    steps = yaml.safe_load(LINT.read_text(encoding="utf-8"))["jobs"]["lint"]["steps"]
    (script,) = [step["run"] for step in steps if step.get("name") == "Controller manifest guard"]
    interpreter = cwd / ".venv" / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.symlink_to(sys.executable)
    return subprocess.run(
        ["bash", "-e", "-c", script], cwd=cwd, capture_output=True, text=True, check=False
    )


def test_the_guard_step_passes_and_says_so_when_program_execution_is_absent(tmp_path: Path) -> None:
    done = _guard_step(tmp_path)
    assert done.returncode == 0, done.stderr
    assert "Program Execution is not installed" in done.stdout


@pytest.mark.parametrize("exit_code", [0, 3])
def test_the_guard_step_returns_the_validators_verdict_when_present(
    tmp_path: Path, exit_code: int
) -> None:
    template = tmp_path / TEMPLATE.relative_to(ROOT)
    (template / "scripts").mkdir(parents=True)
    (template / "scripts" / "validate_controller.py").write_text(
        f"import sys\nprint('ARGS', *sys.argv[1:])\nsys.exit({exit_code})\n", encoding="utf-8"
    )
    done = _guard_step(tmp_path)
    assert done.returncode == exit_code
    assert f"ARGS {TEMPLATE.relative_to(ROOT)} --mode template" in done.stdout
    assert "not installed" not in done.stdout


def test_the_guard_step_fails_when_the_folder_lacks_the_validator(tmp_path: Path) -> None:
    (tmp_path / "environment" / "program-execution").mkdir(parents=True)
    done = _guard_step(tmp_path)
    assert done.returncode != 0
    assert "not installed" not in done.stdout
