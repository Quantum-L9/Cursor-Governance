"""Auditor test (scu-2026-12, PEC-11 / PR #1552): a repeated stop signal cannot abort teardown.

A supervisor that stops a runner often signals more than once (SIGHUP on hangup
then SIGTERM, or a second SIGTERM before SIGKILL). The second signal must not
escape ``_follow`` from inside its own teardown: ``docker stop`` must still run
to completion for this run's container and the outcome must still be reported
as ``interrupted``, so a receipt is written and no credential-bound worker is
left running unwatched.
"""

from __future__ import annotations

import importlib.util
import os
import signal
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTAINER = REPO / "environment" / "program-execution" / "container"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_teardown_audit_under_test", CONTAINER / "pec_container.py")


class _Logs:
    def kill(self) -> None:
        pass

    def wait(self) -> int:
        return 0


def test_a_second_stop_signal_during_teardown_still_stops_the_container(monkeypatch) -> None:
    before = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGHUP)}
    calls: list[list[str]] = []
    completed: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        calls.append(list(argv))
        if argv[:2] == ["docker", "wait"]:
            os.kill(os.getpid(), signal.SIGHUP)
        if argv[:2] == ["docker", "stop"]:
            os.kill(os.getpid(), signal.SIGTERM)
        completed.append(list(argv))
        return pec.subprocess.CompletedProcess(argv, 0, "0\n", "")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
    try:
        result = pec._follow("cid123", 60)
    finally:
        after = {sig: signal.getsignal(sig) for sig in before}
    assert after == before, "the runner's handlers must be restored on every path"
    assert result == ("interrupted", None)
    assert ["docker", "stop", "cid123"] in completed, calls
