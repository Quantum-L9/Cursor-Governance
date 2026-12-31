"""A Program Execution test runs when a pull request selects it without its neighbours.

Core hands ``make test-fast`` the affected files in an ``@argsfile`` that ignores and
deselects every other test (l9-ci-core ``tools/pr_test_scope.py`` ``write_argsfile``).
``conformance/test_failure_mapping.py`` imports ``peer_execution``, which only the
registry suites put on ``PYTHONPATH``; in ``test-fast`` it was importable only if a
``scripts/tests`` module that appends the path was collected first. Selected without
one, it was an import error and its three tests did not run (Core run 52575551521).

``tests/environment/program_execution/test_manifest_contract.py`` was selected and silently
not collected (Core run 52609457924): pytest 9 drops a path under another path it is
given, and the root ``conftest.py`` ``collect_ignore``s that folder below
``tests/environment``. ``tests/environment/conftest.py`` lifts that.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.optional_consumer

ROOT = Path(__file__).resolve().parents[3]
PE = "environment/program-execution"
SELECTED = (
    f"{PE}/conformance/test_failure_mapping.py",
    "tests/environment/program_execution/test_manifest_contract.py",
)


def _env(**extra: str) -> dict[str, str]:
    """The caller's environment without what an outer pytest or make put there."""
    outer = ("PYTEST_", "COV_CORE_", "MAKE", "MFLAGS", "PYTHONPATH")
    kept = {key: value for key, value in os.environ.items() if not key.startswith(outer)}
    return {**kept, **extra}


def _fast_paths() -> list[str]:
    """``REPO_TEST_FAST_PATHS`` as make expands it."""
    database = subprocess.run(
        ["make", "--no-print-directory", "-f", "Repo.mk", "-pnq", "."],
        cwd=ROOT,
        env=_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    ).stdout
    found = re.search(r"(?m)^REPO_TEST_FAST_PATHS\s*:?=\s*(.*)$", database)
    assert found is not None
    return found[1].split()


def _argsfile(target: Path, report: Path) -> Path:
    """Core's argsfile for a change that affects ``SELECTED`` alone."""
    lines = [str(ROOT / path) for path in SELECTED]
    for path in _fast_paths():
        if any(selected.startswith(f"{path}/") for selected in SELECTED):
            others = (ROOT / path).rglob("test_*.py")
            siblings = {p.relative_to(ROOT).as_posix() for p in others} - set(SELECTED)
            for sibling in sorted(siblings):
                lines += [f"--ignore={ROOT / sibling}", f"--deselect={sibling}"]
        elif path.endswith(".py"):
            lines += [f"--ignore={ROOT / path}", f"--deselect={path}"]
        else:
            lines.append(f"--ignore-glob={ROOT / path}/*")
    lines += ["--no-cov", f"--junitxml={report}"]
    target.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return target


def _declared(path: str) -> set[str]:
    """The names of the test functions and methods ``path`` defines."""
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    }


def test_test_fast_runs_the_files_core_selected_alone(tmp_path: Path) -> None:
    report = tmp_path / "report.xml"
    quick = tmp_path / "test_quick_stub.py"
    quick.write_text("def test_quick():\n    pass\n", encoding="utf-8")
    argsfile = _argsfile(tmp_path / "l9-pr-test-scope.args", report)
    done = subprocess.run(
        [
            "make",
            "--no-print-directory",
            *("-o", "venv"),
            "repo-test-fast",
            f"PYTHON={sys.executable}",
            f"REPO_TEST_QUICK_PATHS={quick}",
        ],
        cwd=ROOT,
        # -rA: pytest names every test and its outcome in the short summary.
        env=_env(PYTEST_ADDOPTS=f"@{argsfile} -rA", PYTEST_XDIST_AUTO_NUM_WORKERS="2"),
        capture_output=True,
        text=True,
        check=False,
        timeout=240,
    )
    assert done.returncode == 0, (done.stdout + done.stderr)[-3000:]

    outcomes = re.findall(r"(?m)^([A-Z]+) (\S+?\.py)::(\S+)", done.stdout)
    for path in SELECTED:
        passed = {
            name.rsplit("::", 1)[-1].split("[", 1)[0]
            for outcome, module, name in outcomes
            if outcome == "PASSED" and module == path
        }
        assert len(passed) >= 3
        assert passed == _declared(path), path
    assert not [o for o in outcomes if o[0] != "PASSED"], "failed, errored or skipped"


@pytest.mark.parametrize(
    "path",
    [
        "conformance/test_identity_binding.py",
        "scripts/tests/test_probe_lock_binding.py",
        "tests/test_routing.py",
    ],
)
def test_a_file_of_each_fast_root_collects_alone(path: str) -> None:
    """Each of these imports ``adapters`` or ``peer_execution`` and appends no path itself."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "--co", "-q", "-p", "no:cacheprovider", f"{PE}/{path}"],
        cwd=ROOT,
        env=_env(PYTHONPATH=str(ROOT)),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, (done.stdout + done.stderr)[-3000:]
