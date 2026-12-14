"""ops/scripts/run_python_test_suites.py: the per-suite subprocess backstop.

The backstop fires only when a whole suite outlives it; per-test ``--timeout`` is the
normal bound. It must sit above the slowest measured repo-root run under a merge-group
queue (1521 s, run 49137276990) and below what the enclosing Core "Analyze (central
Core)" job leaves for it (timeout-minutes: 45, minus about 500 s of setup and later
suites), so a hung suite fails with this runner's exit 124 instead of a job cancel.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RUNNER = REPO / "ops" / "scripts" / "run_python_test_suites.py"

CORE_ANALYZE_JOB_SECONDS = 45 * 60
MEASURED_JOB_OVERHEAD_SECONDS = 500
SLOWEST_MEASURED_REPO_ROOT_SECONDS = 1521


def _runner():
    spec = importlib.util.spec_from_file_location("run_python_test_suites_under_test", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backstop_clears_the_slowest_measured_suite_and_fits_the_core_job() -> None:
    backstop = _runner().SUITE_TIMEOUT_SECONDS
    assert backstop > SLOWEST_MEASURED_REPO_ROOT_SECONDS * 1.3
    assert backstop <= CORE_ANALYZE_JOB_SECONDS - MEASURED_JOB_OVERHEAD_SECONDS - 60


def test_a_suite_that_outlives_the_backstop_fails_with_exit_124(monkeypatch, capsys) -> None:
    runner = _runner()
    monkeypatch.setattr(runner, "SUITE_TIMEOUT_SECONDS", 1)
    code = runner._run_subprocess(
        [sys.executable, "-c", "import time; time.sleep(30)"], REPO, {"PATH": "/usr/bin:/bin"}
    )
    assert code == 124
    assert "timed out after 1s" in capsys.readouterr().err


def test_a_suite_failure_inside_the_backstop_propagates_unchanged() -> None:
    code = _runner()._run_subprocess(
        [sys.executable, "-c", "raise SystemExit(3)"], REPO, {"PATH": "/usr/bin:/bin"}
    )
    assert code == 3
