"""conftest._no_inherited_core_test_scope: a nested pytest never inherits Core's scope.

Core's scoped test phase sets PYTEST_ADDOPTS (the selection argsfile), PYTEST_PLUGINS
(its l9_analyze_report plugin) and L9_ANALYZE_REPORT. A test that spawned
``python -m pytest <file>`` inherited them, so the nested run re-ran the parent's whole
selection and timed out (Core run 49135325579). This runs a real pytest under exactly
that environment, with the root conftest loaded, and checks what a test then sees.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

PROBE = """
import os

def test_probe():
    assert "PYTEST_ADDOPTS" not in os.environ, os.environ["PYTEST_ADDOPTS"]
    assert "L9_ANALYZE_REPORT" not in os.environ
    assert os.environ.get("PYTEST_PLUGINS") == "keep_plugin"
"""


def test_a_test_does_not_see_cores_scope_or_report(tmp_path: Path) -> None:
    (tmp_path / "test_probe.py").write_text(PROBE, encoding="utf-8")
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    (plugins / "l9_analyze_report.py").write_text("", encoding="utf-8")
    (plugins / "keep_plugin.py").write_text("", encoding="utf-8")
    args = tmp_path / "scope.args"
    args.write_text("-q\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "L9_ANALYZE"))}
    env.update(
        PYTEST_ADDOPTS=f"@{args}",
        PYTEST_PLUGINS="l9_analyze_report,keep_plugin",
        L9_ANALYZE_REPORT=str(tmp_path / "report.json"),
        PYTHONPATH=os.pathsep.join([str(REPO), str(plugins)]),
    )
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "conftest",
            "-p",
            "no:cacheprovider",
            "--rootdir",
            str(tmp_path),
            str(tmp_path / "test_probe.py"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    assert "1 passed" in run.stdout, run.stdout


def test_without_the_fixture_the_probe_would_see_the_scope(tmp_path: Path) -> None:
    """Discriminates: the same run without the root conftest fails the probe."""
    (tmp_path / "test_probe.py").write_text(PROBE, encoding="utf-8")
    args = tmp_path / "scope.args"
    args.write_text("-q\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "L9_ANALYZE"))}
    env["PYTEST_ADDOPTS"] = f"@{args}"
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "--rootdir",
            str(tmp_path),
            str(tmp_path / "test_probe.py"),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert run.returncode == 1, run.stdout + run.stderr
