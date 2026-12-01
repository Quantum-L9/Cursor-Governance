"""The repository's ``tools`` namespace package survives the Manus adapter tests (G31).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G31): the nightly full suite has failed
every night since 2026-11-24 with 48 failed and 2 errors, all
``ModuleNotFoundError: No module named 'tools.authority'``. The Manus adapter's test conftest
puts the adapter root at ``sys.path[0]`` and imports its regular package ``tools``
(``environment/agents/adapters/manus/tools/__init__.py``). That module is cached as
``sys.modules['tools']`` for the rest of the pytest session, so every later
``import tools.authority`` (the repository's namespace package ``tools/``, which has no
``__init__.py``) resolves inside the Manus package and fails.

Each test runs one pytest session in a subprocess, the way the nightly root suite runs
(cwd and ``PYTHONPATH`` at the repository root): Manus tests first, then a consumer of
``tools.authority``. It never runs ``ops/scripts/tests`` as a directory.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MANUS_TESTS = "environment/agents/adapters/manus/tests"
SHADOW = "No module named 'tools.authority'"


def _session(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(REPO), "TESTING": "true"}
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_XDIST_WORKER", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:xdist", *args],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def test_tools_authority_is_collectable_after_the_manus_tests() -> None:
    proc = _session("--collect-only", "-q", MANUS_TESTS, "tests/test_coding_projection.py")
    output = proc.stdout + proc.stderr
    assert SHADOW not in output, output[-4000:]
    assert proc.returncode == 0, output[-4000:]
    assert "tests/test_coding_projection.py::" in proc.stdout


def test_tools_authority_imports_in_a_test_run_after_a_manus_test() -> None:
    # A Manus test runs first in the same session; then a test that imports tools.authority
    # at call time (not only at collection) must still find the repository package.
    proc = _session(
        "-q",
        f"{MANUS_TESTS}/test_tools_binding.py",
        "tests/ops/scripts/test_ensure_authority_checkout.py",
    )
    output = proc.stdout + proc.stderr
    assert SHADOW not in output, output[-4000:]
    assert proc.returncode == 0, output[-4000:]


def test_the_repository_tools_package_is_a_namespace_package() -> None:
    # The shadow is possible only because the repository's tools/ has no __init__.py while
    # the Manus adapter's tools/ does. Pin the repository side so the fix stays in the adapter.
    assert (REPO / "tools" / "authority").is_dir()
    assert not (REPO / "tools" / "__init__.py").exists()
