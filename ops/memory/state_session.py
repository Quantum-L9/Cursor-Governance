"""Did State record this session's close? (State–Memory Integration M4, CTO ANSWER CC-44)

The session record in l9-state (``ops/autonomy/session_state.py``, scope
``l9.session/<session id>``) carries ``ended_at``: SessionEnd sets it and
SessionStart clears it. ``close_session`` asks here before it reports
``state_owned``, so it never claims a close State did not record.

**Ordering.** Claude Code runs the hook that writes the close and the hook that
runs ``close_session`` in parallel, so the first read can come too early. The
record is re-read until ``ended_at`` appears or the wait runs out. Then the
answer is "not ended", never an assumption.

**A stale close is not a close.** The writer stamps ``ended_at`` and
``updated_at`` with one value at SessionEnd; any later hook moves
``updated_at`` on. A record whose two stamps differ was touched after that close.

Reads only, through the existing ``cto_state_backend`` path. State that cannot be
read is reported ``unavailable``; nothing falls back to Memory.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from ops.memory.state_ref import StateRefError, StateRevision

#: The State writer has 10 s per hook run (``session_state.BUDGET_SECONDS``).
WAIT_SECONDS = 11.0
POLL_SECONDS = 0.5

ENDED = "ended"
NOT_ENDED = "not_ended"
UNRECORDED = "unrecorded"
UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class SessionClose:
    """What State holds about the close. ``locator`` is set only when ``ENDED``."""

    status: str
    locator: str | None = None
    detail: str = ""


def classify(read: Mapping[str, Any] | None) -> SessionClose:
    """One read of the session record, judged."""

    if read is None:
        return SessionClose(UNRECORDED)
    payload = read.get("payload")
    if not isinstance(payload, Mapping):
        return SessionClose(UNAVAILABLE, detail="session record has no payload")
    ended = payload.get("ended_at")
    if not ended:
        return SessionClose(NOT_ENDED)
    if ended != payload.get("updated_at"):
        return SessionClose(NOT_ENDED, detail="record was updated after its last close")
    try:
        return SessionClose(ENDED, StateRevision.from_state_ref(read["state_ref"]).locator())
    except (KeyError, TypeError, StateRefError) as exc:
        return SessionClose(UNAVAILABLE, detail=f"unusable state_ref: {exc}")


def _poll(
    session_id: str,
    deadline: float,
    env: Mapping[str, str] | None,
    port_factory: Callable[[str], Any] | None,
    latest: list[SessionClose],
) -> None:
    try:
        from ops.autonomy import cto_state_backend as backend  # noqa: PLC0415 - optional
        from ops.autonomy import session_state  # noqa: PLC0415 - optional

        store = backend.resolve_backend(env, port_factory).require()
        if store is None:
            latest.append(SessionClose(UNAVAILABLE, detail="State backend is off"))
            return
        while True:
            result = classify(store.read(session_state.scope(session_id), session_state.OBJECT_ID))
            latest.append(result)
            if result.status not in {NOT_ENDED, UNRECORDED}:
                return
            if time.monotonic() + POLL_SECONDS >= deadline:
                return
            time.sleep(POLL_SECONDS)
    except Exception as exc:  # noqa: BLE001 - unreadable State is an answer, not a crash
        text = " ".join(str(exc).split())[:200]
        latest.append(SessionClose(UNAVAILABLE, detail=f"{type(exc).__name__}: {text}"))


def read_close(
    session_id: str,
    *,
    wait: float = WAIT_SECONDS,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], Any] | None = None,
) -> SessionClose:
    """Wait up to ``wait`` seconds for State to show this session closed. Never raises."""

    wait = max(0.0, min(wait, WAIT_SECONDS))
    latest: list[SessionClose] = []
    worker = threading.Thread(
        target=_poll,
        args=(session_id, time.monotonic() + wait, env, port_factory, latest),
        name="l9-state-session-close",
        daemon=True,
    )
    worker.start()
    # One read may still be in flight at the deadline: a small grace, then answer.
    worker.join(wait + 1.0)
    if latest:
        return latest[-1]
    return SessionClose(UNAVAILABLE, detail=f"State did not answer within {wait:g}s")
