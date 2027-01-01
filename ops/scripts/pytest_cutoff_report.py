"""pytest plugin: a run cut off before its end says what it did not prove.

``make test-fast`` loads it by name (``-p ops.scripts.pytest_cutoff_report``, Repo.mk).
Core interrupts that phase at its 120 s ceiling (l9-ci-core run-repository-verification
``_run_within``: SIGINT, then SIGKILL after 15 s) and reports the seconds. On
Cursor-Governance#2471 that read as "the runner was slow": one selected test had already
failed, pytest never reached its own summary, and the failure's only trace was an ``F``
in the progress dots (job 163491945681).

After an interrupt this prints, last of all: how many selected tests did not finish and
in which files, that a failure may be hidden among them, every test that had already
failed, and what to do instead of a re-run. A run that ends by itself prints nothing.
It reads pytest's reports and changes no outcome, selection, order or exit status.
"""

from __future__ import annotations

import atexit
import os
import sys
from collections.abc import Generator, Iterable
from typing import Any

import pytest

NAME = "l9-cutoff-report"
MAX_FILES = 8
MAX_FAILED = 20


def _files(nodeids: Iterable[str]) -> list[str]:
    return sorted({nodeid.split("::", 1)[0] for nodeid in nodeids})


def summary(selected: set[str], finished: set[str], failed: Iterable[str]) -> list[str]:
    """The lines a cut-off run ends with; ``selected`` is empty when it never collected."""
    failed = list(dict.fromkeys(failed))
    unfinished = selected - finished
    if not selected:
        first = "CUT OFF during collection: NO selected test was run."
    else:
        first = (
            f"CUT OFF: {len(unfinished)} of {len(selected)} selected test(s) did not finish; "
            f"{len(failed)} had already FAILED."
        )
    lines = [first]
    if failed:
        lines.append("This is not only time. Fix the failed test(s) first:")
        lines += [f"  FAILED {nodeid}" for nodeid in failed[:MAX_FAILED]]
        if len(failed) > MAX_FAILED:
            lines.append(f"  ... and {len(failed) - MAX_FAILED} more")
    if unfinished:
        files = _files(unfinished)
        more = f" (first {MAX_FILES} of {len(files)})" if len(files) > MAX_FILES else ""
        lines.append(f"A failure may be hidden in the test(s) NOT RUN, in these files{more}:")
        lines += [f"  {path}" for path in files[:MAX_FILES]]
    if unfinished or not selected:
        lines.append(
            "Do not re-run this check to find out. Run those files locally "
            "(python -m pytest <files>), or dispatch the full suite on this branch "
            "(workflow 'L9 Lint and Test', workflow_dispatch)."
        )
    return lines


class CutoffReport:
    """What the controlling process selected, finished and failed, and whether it was cut."""

    def __init__(self) -> None:
        self.selected: set[str] = set()
        self.finished: set[str] = set()
        self.failed: list[str] = []
        self.cut = False
        self.pid = os.getpid()

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.selected.update(item.nodeid for item in session.items)

    @pytest.hookimpl(optionalhook=True)
    def pytest_xdist_node_collection_finished(self, node: Any, ids: Iterable[str]) -> None:
        self.selected.update(ids)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.failed:
            self.failed.append(report.nodeid)
        if report.when == "teardown":
            self.finished.add(report.nodeid)

    def pytest_keyboard_interrupt(self) -> None:
        self.cut = True

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_sessionfinish(self) -> Generator[None, object, object]:
        # An interrupt while xdist waits for its workers leaves pytest here, past
        # pytest_keyboard_interrupt and before any failure is printed.
        try:
            return (yield)
        except KeyboardInterrupt:
            self.cut = True
            raise

    def at_exit(self) -> None:
        # At exit, so that it follows the traceback an interrupted session prints: Core
        # repeats only the last 40 lines of a failed phase.
        if not self.cut or os.getpid() != self.pid:
            return
        lines = summary(self.selected, self.finished, self.failed)
        print("\n" + "\n".join(lines), flush=True)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            # Core defers a stop with no failure to the nightly and keeps the check green.
            level = "error" if self.failed else "warning"
            sample = f" First: {self.failed[0]}." if self.failed else ""
            print(f"::{level} title=make test-fast::{lines[0]}{sample}", flush=True)
        sys.stdout.flush()


def pytest_configure(config: pytest.Config) -> None:
    if hasattr(config, "workerinput") or config.pluginmanager.hasplugin(NAME):
        return  # an xdist worker: the controller receives every report
    report = CutoffReport()
    config.pluginmanager.register(report, NAME)
    atexit.register(report.at_exit)
