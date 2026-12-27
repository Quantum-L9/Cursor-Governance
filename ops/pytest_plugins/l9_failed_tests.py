"""Record the failed, errored and unfinished tests of one pytest suite.

``ops/scripts/run_python_test_suites.py`` loads this plugin into every pytest
suite it runs (``-p l9_failed_tests --l9-failed-tests=<file>``) and prints the
recorded node ids at the end of stderr, where Core's release builder reads.

Each event is appended to the file as it happens, not at the end of the session
as ``--junitxml`` does: pytest-timeout's thread method ends the process with
``os._exit``, and the runner's own suite timeout kills it, so a report written
at the end would be missing exactly when a test hung. A test that started and
never finished in a session that never ended is the one that hung.

The module is alone in this directory because the runner puts the directory on
the suite's import path: a suite that binds its own ``autonomy`` package
(claude-code-autonomy) must not see the repository root's.
"""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import pytest

#: The command-line option the runner passes with ``-p l9_failed_tests``.
OPTION = "--l9-failed-tests"


def _restore_pythonpath() -> None:
    """Drop this directory from ``PYTHONPATH`` once the plugin is imported.

    The tests' own subprocesses then see exactly the environment the registry
    declares. ``sys.path`` keeps the entry, and xdist hands it to its workers.
    """

    here = Path(__file__).resolve().parent
    entries = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    kept = [entry for entry in entries if not entry or Path(entry).resolve() != here]
    if len(kept) == len(entries):
        return
    if kept:
        os.environ["PYTHONPATH"] = os.pathsep.join(kept)
    else:
        del os.environ["PYTHONPATH"]


_restore_pythonpath()


class Recorder:
    """Appends one JSON line per event: ``["<event>", "<node id>"]``."""

    def __init__(self, path: str) -> None:
        # Line-buffered: os._exit flushes nothing.
        self._stream = open(path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115

    def _write(self, event: str, nodeid: str = "") -> None:
        # Recording must never change a suite's result.
        with contextlib.suppress(OSError):
            self._stream.write(json.dumps([event, nodeid]) + "\n")

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self._write("ERROR", report.nodeid)

    def pytest_runtest_logstart(self, nodeid: str) -> None:
        self._write("START", nodeid)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.failed:
            self._write(
                "ERROR" if report.when in ("setup", "teardown") else "FAILED", report.nodeid
            )

    def pytest_runtest_logfinish(self, nodeid: str) -> None:
        self._write("FINISH", nodeid)

    def pytest_sessionfinish(self) -> None:
        self._write("END")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        OPTION,
        dest="l9_failed_tests",
        default=None,
        metavar="FILE",
        help="append failed test events to FILE (ops/pytest_plugins/l9_failed_tests.py)",
    )


def pytest_configure(config: pytest.Config) -> None:
    path = config.getoption("l9_failed_tests")
    # An xdist worker forwards every report to the controller, which records it.
    if path is None or hasattr(config, "workerinput"):
        return
    config.pluginmanager.register(Recorder(path), "l9-failed-tests-recorder")
