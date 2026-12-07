"""Auditor test (scu-2026-12, PEC-11 / PR #1552 @0caa840a): teardown is bounded.

While the runner tears down, every follow signal is held at SIG_IGN, so a second
SIGTERM / SIGHUP / SIGINT cannot abort ``docker stop``. That makes ``docker stop``
the only thing between the runner and its exit: if the docker client hangs (an
unresponsive daemon), only SIGKILL could end the runner. ``docker stop`` must
therefore run under a finite subprocess timeout, and a timed-out stop must still
end the follow as ``interrupted`` with the caller's handlers restored.
"""

from __future__ import annotations

import importlib.util
import os
import signal
import subprocess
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


pec = _load("pec_container_teardown_bounded_audit_under_test", CONTAINER / "pec_container.py")


class _Logs:
    def kill(self) -> None:
        pass

    def wait(self) -> int:
        return 0


def test_a_hung_docker_stop_is_bounded_and_still_reports_interrupted(monkeypatch) -> None:
    before = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGHUP)}
    stop_kwargs: list[dict] = []

    def fake_run(argv, **kwargs):
        if argv[:2] == ["docker", "wait"]:
            os.kill(os.getpid(), signal.SIGTERM)
        if argv[:2] == ["docker", "stop"]:
            stop_kwargs.append(dict(kwargs))
            timeout = kwargs.get("timeout")
            assert timeout is not None, "docker stop runs with no timeout while signals are held"
            raise subprocess.TimeoutExpired(argv, timeout)
        return subprocess.CompletedProcess(argv, 0, "0\n", "")

    monkeypatch.setattr(pec.subprocess, "run", fake_run)
    monkeypatch.setattr(pec.subprocess, "Popen", lambda *_a, **_k: _Logs())
    try:
        result = pec._follow("cid123", 60)
    finally:
        after = {sig: signal.getsignal(sig) for sig in before}
    assert after == before, "the runner's handlers must be restored on every path"
    assert stop_kwargs, "docker stop was not run"
    timeout = stop_kwargs[0]["timeout"]
    assert 0 < timeout < float("inf")
    assert result == ("interrupted", None)
