"""Worker process identity on hosts with and without ``/proc``.

``worker_process`` reads a worker's start time and parent from ``/proc`` on
Linux and from ``ps`` where ``/proc`` is absent (macOS). These tests pin both
paths: a live process is identified, a missing or unreadable one yields None
(so ``record_worker_process`` refuses rather than recording a guess), and a
host with ``/proc`` never mixes in ``ps`` output.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

PE_ROOT = Path(__file__).resolve().parents[2]
WORKER_PROCESS = PE_ROOT / "integrations" / "autonomy-control-plane" / "worker_process.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("pec_worker_process_identity", WORKER_PROCESS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _dead_pid() -> int:
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    return child.pid


class NoProcFallbackTests(unittest.TestCase):
    """The ``ps`` path, exercised by pointing ``/proc`` at a missing directory."""

    def setUp(self) -> None:
        self.mod = _load()
        patcher = unittest.mock.patch.object(self.mod, "_PROC", Path("/nonexistent-l9-proc"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_live_process_has_start_time_and_parent(self) -> None:
        start = self.mod.process_start(os.getpid())
        self.assertIsInstance(start, str)
        self.assertTrue(start)
        self.assertEqual(self.mod.parent_pid(os.getpid()), os.getppid())

    def test_start_time_is_stable_for_one_process(self) -> None:
        self.assertEqual(self.mod.process_start(os.getpid()), self.mod.process_start(os.getpid()))

    def test_exited_process_has_no_identity(self) -> None:
        pid = _dead_pid()
        self.assertIsNone(self.mod.process_start(pid))
        self.assertIsNone(self.mod.parent_pid(pid))

    def test_unavailable_ps_fails_closed(self) -> None:
        with unittest.mock.patch.object(
            self.mod.subprocess, "check_output", side_effect=OSError("no ps")
        ):
            self.assertIsNone(self.mod.process_start(os.getpid()))
            self.assertIsNone(self.mod.parent_pid(os.getpid()))

    def test_non_numeric_parent_is_rejected(self) -> None:
        with unittest.mock.patch.object(self.mod, "_ps_field", return_value="not-a-pid"):
            self.assertIsNone(self.mod.parent_pid(os.getpid()))

    def test_unidentifiable_worker_is_not_recorded(self) -> None:
        authority = {"workspace": "/unused", "task_id": "T", "attempt_number": 1}
        with unittest.mock.patch.object(self.mod, "_ps_field", return_value=None):
            with self.assertRaisesRegex(OSError, "WORKER_PROCESS_UNREADABLE"):
                self.mod.record_worker_process(authority, os.getpid())


@unittest.skipUnless(Path("/proc/self/stat").is_file(), "host has no /proc")
class ProcHostTests(unittest.TestCase):
    """Where ``/proc`` exists it is the only source; ``ps`` is never consulted."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_proc_identity_matches_kernel(self) -> None:
        with unittest.mock.patch.object(
            self.mod, "_ps_field", side_effect=AssertionError("ps consulted")
        ):
            self.assertEqual(self.mod.parent_pid(os.getpid()), os.getppid())
            self.assertTrue(self.mod.process_start(os.getpid()).isdigit())

    def test_exited_process_does_not_fall_back_to_ps(self) -> None:
        pid = _dead_pid()
        with unittest.mock.patch.object(
            self.mod, "_ps_field", side_effect=AssertionError("ps consulted")
        ):
            self.assertIsNone(self.mod.process_start(pid))
            self.assertIsNone(self.mod.parent_pid(pid))


if __name__ == "__main__":
    unittest.main()
