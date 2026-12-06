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


FOLLOWED = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)


def _handlers() -> dict:
    return {sig: signal.getsignal(sig) for sig in FOLLOWED}


def test_a_second_signal_during_teardown_is_held(monkeypatch) -> None:
    """SIGTERM then SIGTERM again (or Ctrl-C) while docker stop runs."""
    for second in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        before = _handlers()
        completed: list[list[str]] = []

        def fake_run(argv, second=second, **_kwargs):
            if argv[:2] == ["docker", "wait"]:
                os.kill(os.getpid(), signal.SIGTERM)
            if argv[:2] == ["docker", "stop"]:
                os.kill(os.getpid(), second)
            completed.append(list(argv))
            return pec.subprocess.CompletedProcess(argv, 0, "0\n", "")

        monkeypatch.setattr(pec.subprocess, "run", fake_run)
        monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
        assert pec._follow("cid123", 60) == ("interrupted", None), second
        assert ["docker", "stop", "cid123"] in completed, second
        assert _handlers() == before, second


def test_ctrl_c_stops_the_container_then_keeps_raising(monkeypatch) -> None:
    before = _handlers()
    completed: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        if argv[:2] == ["docker", "wait"]:
            os.kill(os.getpid(), signal.SIGINT)
        completed.append(list(argv))
        return pec.subprocess.CompletedProcess(argv, 0, "0\n", "")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
    try:
        pec._follow("cid123", 60)
    except KeyboardInterrupt:
        pass
    else:  # pragma: no cover - failure detail
        raise AssertionError("Ctrl-C must still raise KeyboardInterrupt")
    assert ["docker", "stop", "cid123"] in completed
    assert _handlers() == before


def test_ctrl_c_records_interrupted_and_does_not_exit_1(monkeypatch, tmp_path: Path) -> None:
    """main's external contract: KeyboardInterrupt propagates; no exit code is returned."""
    written: list[dict] = []

    def interrupted(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(pec, "_follow", interrupted)
    monkeypatch.setattr(pec, "_receipt", lambda _plan, **fields: fields)
    monkeypatch.setattr(pec, "write_receipt", lambda _ws, payload: written.append(payload))
    try:
        pec._follow_and_record(object(), "cid123", 60, workspace=tmp_path, started="t0", common={})
    except KeyboardInterrupt:
        pass
    else:  # pragma: no cover - failure detail
        raise AssertionError("KeyboardInterrupt must propagate, not become exit 1")
    assert [w["status"] for w in written] == ["interrupted"]
    assert written[0]["container_id"] == "cid123"
