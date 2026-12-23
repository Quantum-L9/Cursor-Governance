"""State–Memory Integration M4 (CC-44): is the session's close on record in State?"""

from __future__ import annotations

import threading

import pytest

from ops.autonomy import cto_state_backend as backend
from ops.memory import state_session as ss

ON = {"L9_CTO_STATE_BACKEND": "1"}
END = "2026-12-21T22:00:00Z"
LOCATOR = "state:l9.session/sess|session@3#" + "a" * 64


def _read(ended: str | None, updated: str = END, revision: int = 3) -> dict:
    return {
        "state_ref": {
            "object_id": "session",
            "scope_ref": "l9.session/sess",
            "revision": revision,
            "state_digest": "a" * 64,
        },
        "payload_status": "present",
        "payload": {"kind": "l9.session", "ended_at": ended, "updated_at": updated},
    }


MISSING = {"status": "failed", "code": "OBJECT_NOT_FOUND"}


class _Port:
    """Answers each read with the next result; the last one repeats."""

    def __init__(self, *results: object) -> None:
        self.results, self.calls = list(results), []

    def call(self, action: str, request: dict) -> dict:
        self.calls.append((action, request))
        result = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(result, Exception):
            raise result
        return result  # type: ignore[return-value]


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ss, "POLL_SECONDS", 0.01)


def _close(port: _Port, wait: float = 0.05) -> ss.SessionClose:
    return ss.read_close("sess", wait=wait, env=ON, port_factory=lambda _t: port)


def test_an_ended_record_gives_its_exact_revision() -> None:
    port = _Port(_read(END))
    assert _close(port) == ss.SessionClose(ss.ENDED, LOCATOR)
    assert [action for action, _ in port.calls] == ["state.get"]
    assert port.calls[0][1]["scope_ref"] == "l9.session/sess"


def test_a_close_written_after_the_first_read_is_still_found() -> None:
    """The writer and the close run in parallel SessionEnd hooks."""
    port = _Port(MISSING, _read(None), _read(END))
    assert _close(port, wait=5.0).status == ss.ENDED
    assert len(port.calls) == 3


@pytest.mark.parametrize(
    ("result", "status"),
    [
        (_read(None), ss.NOT_ENDED),
        (_read(END, updated="2026-12-21T23:00:00Z"), ss.NOT_ENDED),  # touched after that close
        (MISSING, ss.UNRECORDED),
        (backend.StateUnavailable("gate down"), ss.UNAVAILABLE),
        ({"status": "failed", "code": "SCOPE_FORBIDDEN"}, ss.UNAVAILABLE),
    ],
)
def test_anything_else_is_not_a_close_and_names_no_record(result: object, status: str) -> None:
    close = _close(_Port(result))
    assert (close.status, close.locator) == (status, None)


def test_a_record_from_before_the_close_fields_is_not_ended() -> None:
    read = _read(None)
    del read["payload"]["ended_at"]
    assert ss.classify(read).status == ss.NOT_ENDED


def test_backend_off_is_unavailable_and_reads_nothing() -> None:
    port = _Port(_read(END))
    close = ss.read_close("sess", wait=0.05, env={}, port_factory=lambda _t: port)
    assert close.status == ss.UNAVAILABLE
    assert port.calls == []


def test_a_hanging_state_answers_unavailable() -> None:
    release = threading.Event()

    class _Hang:
        def call(self, _action: str, _request: dict) -> dict:
            release.wait(10)
            return MISSING

    try:
        close = ss.read_close("sess", wait=0.0, env=ON, port_factory=lambda _t: _Hang())
    finally:
        release.set()
    assert close.status == ss.UNAVAILABLE
    assert "did not answer" in close.detail
