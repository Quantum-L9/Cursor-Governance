"""A stopped runner stops its container.

The container runs ``--detach``. When the runner was signalled (a stopped
background task), Python died before any cleanup and the container kept
running a credential-bound worker unwatched (scu-2026-12 lane M).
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


pec = _load("pec_container_teardown_under_test", CONTAINER / "pec_container.py")


class _Logs:
    def kill(self) -> None:
        pass

    def wait(self) -> int:
        return 0


def _follow_with(monkeypatch, sig: int) -> tuple[tuple[str, int | None], list[list[str]]]:
    calls: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        calls.append(list(argv))
        if argv[:2] == ["docker", "wait"]:
            os.kill(os.getpid(), sig)
        return pec.subprocess.CompletedProcess(argv, 0, "0\n", "")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
    return pec._follow("cid123", 60), calls


def test_sigterm_stops_the_container_and_reports_interrupted(monkeypatch) -> None:
    before = signal.getsignal(signal.SIGTERM)
    result, calls = _follow_with(monkeypatch, signal.SIGTERM)
    assert result == ("interrupted", None)
    assert ["docker", "stop", "cid123"] in calls
    assert signal.getsignal(signal.SIGTERM) is before, "the runner's handler must be restored"


def test_sighup_stops_the_container(monkeypatch) -> None:
    result, calls = _follow_with(monkeypatch, signal.SIGHUP)
    assert result == ("interrupted", None)
    assert ["docker", "stop", "cid123"] in calls


def test_a_normal_exit_does_not_stop_the_container(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        calls.append(list(argv))
        return pec.subprocess.CompletedProcess(argv, 0, "0\n", "")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
    assert pec._follow("cid123", 60) == ("succeeded", 0)
    assert ["docker", "stop", "cid123"] not in calls
