"""Every generated-data test file is run by the wave3 runner (L-2).

Root pytest ignores environment/agents/generated-data/tests, and the
subagent-generated-data-wave3 suite runs only what run_wave3_tests.SUITES names.
A file it does not name runs nowhere, and Core's nightly receipt then counts its
tests as undeclared missing (run 51031810112: 38 such tests), which keeps the
receipt incomplete and the release from reusing it.
"""

from __future__ import annotations

import fnmatch
import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[3]
TESTS = REPOSITORY / "environment" / "agents" / "generated-data" / "tests"


def _suites() -> list[tuple[Path, str]]:
    spec = importlib.util.spec_from_file_location(
        "run_wave3_tests_under_test", TESTS / "run_wave3_tests.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.SUITES)


def _covered(path: Path, suites: list[tuple[Path, str]]) -> bool:
    for directory, pattern in suites:
        if not fnmatch.fnmatch(path.name, pattern):
            continue
        if path.parent == directory:
            return True
        # unittest discover descends only through packages.
        if directory in path.parents and all(
            (parent / "__init__.py").is_file()
            for parent in path.parents
            if directory in parent.parents
        ):
            return True
    return False


def test_every_generated_data_test_file_is_run_by_the_wave3_runner() -> None:
    suites = _suites()
    files = sorted(TESTS.rglob("test_*.py"))
    assert files, "no generated-data test files found"
    uncovered = [str(path.relative_to(REPOSITORY)) for path in files if not _covered(path, suites)]
    assert uncovered == [], f"run nowhere: {uncovered}"


def test_the_runner_names_each_file_once() -> None:
    suites = _suites()
    for path in sorted(TESTS.rglob("test_*.py")):
        runs = sum(_covered(path, [suite]) for suite in suites)
        assert runs <= 1, f"{path.relative_to(REPOSITORY)} runs {runs} times"
