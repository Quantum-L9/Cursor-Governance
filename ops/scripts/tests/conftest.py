"""Suite guard for ops/scripts/tests: a per-test child-process budget.

These tests drive real shell entry points through generated tool wrappers.
When a wrapper's tool resolved back into the fixture (2026-11-30: a host rm
stand-in that runs "the next rm on PATH", which was the wrapper again) the
chain recursed without bound and spawned over 2,000 processes. Every test file
here now resolves tools from system directories and marks its wrappers against
re-entry; this budget is the backstop for the whole class, whatever the cause.

`RLIMIT_NPROC` cannot carry it: it counts every process of the user and the
kernel does not enforce it for root, which is how hosted sessions run. The
watchdog instead counts this process's live descendants, freezes the whole tree
when the count passes the budget, kills it, and fails the test that caused it.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

#: Override for a test that legitimately needs a larger tree.
BUDGET_ENV = "L9_TEST_CHILD_PROCESS_BUDGET"
#: Measured peak for this suite is far below this; a runaway chain passes it
#: within a fraction of a second.
DEFAULT_BUDGET = 64
POLL_SECONDS = 0.02


def _parent_map() -> dict[int, int]:
    """pid -> ppid for every visible process (/proc, else ps)."""
    proc = Path("/proc")
    if (proc / "self" / "stat").exists():
        parents: dict[int, int] = {}
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                stat = (entry / "stat").read_text()
            except OSError:
                continue  # exited between listing and reading
            # comm (field 2) may contain spaces and parens; fields resume after the last ')'.
            fields = stat[stat.rindex(")") + 2 :].split()
            parents[int(entry.name)] = int(fields[1])
        return parents
    out = subprocess.run(
        ["ps", "-A", "-o", "pid=", "-o", "ppid="],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return {int(pid): int(ppid) for pid, ppid in (line.split() for line in out.splitlines())}


def descendants(root: int) -> set[int]:
    children: dict[int, list[int]] = {}
    for pid, ppid in _parent_map().items():
        children.setdefault(ppid, []).append(pid)
    found: set[int] = set()
    stack = [root]
    while stack:
        for child in children.get(stack.pop(), ()):
            if child not in found:
                found.add(child)
                stack.append(child)
    return found


def _signal_all(pids: set[int], sig: int) -> None:
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


class ChildProcessWatchdog:
    """Trip when ``root`` has more than ``budget`` live descendants at once."""

    def __init__(self, budget: int, root: int | None = None) -> None:
        if budget < 1:
            raise ValueError(f"budget must be >= 1, got {budget}")
        self.budget = budget
        self.root = os.getpid() if root is None else root
        self.peak = 0
        self.tripped: str | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, name="child-process-watchdog", daemon=True
        )

    def __enter__(self) -> ChildProcessWatchdog:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:
        while not self._stop.wait(POLL_SECONDS):
            live = descendants(self.root)
            self.peak = max(self.peak, len(live))
            if len(live) > self.budget:
                self._contain(live)
                return

    def _contain(self, first: set[int]) -> None:
        # Freeze before killing: a killed waiter lets its chain keep forking.
        frozen = set(first)
        _signal_all(frozen, signal.SIGSTOP)
        for _ in range(50):
            new = descendants(self.root) - frozen
            if not new:
                break
            _signal_all(new, signal.SIGSTOP)
            frozen |= new
        self.tripped = (
            f"child-process budget exceeded: {len(first)} live descendants of pid "
            f"{self.root} > budget {self.budget} ({BUDGET_ENV}); froze and killed "
            f"{len(frozen)}. A runaway process tree, e.g. a wrapper re-entering itself."
        )
        _signal_all(frozen, signal.SIGKILL)
        _signal_all(frozen, signal.SIGCONT)


def _budget() -> int:
    raw = os.environ.get(BUDGET_ENV, "")
    if not raw:
        return DEFAULT_BUDGET
    try:
        return int(raw)
    except ValueError:
        raise pytest.UsageError(f"{BUDGET_ENV}={raw!r} is not an integer") from None


@pytest.fixture(autouse=True)
def child_process_budget() -> Iterator[ChildProcessWatchdog]:
    with ChildProcessWatchdog(_budget()) as watchdog:
        yield watchdog
    if watchdog.tripped:
        pytest.fail(watchdog.tripped, pytrace=False)


@pytest.fixture
def child_process_watchdog() -> Callable[[int], ChildProcessWatchdog]:
    """Factory for a nested watchdog with its own budget (regression tests)."""
    return ChildProcessWatchdog
