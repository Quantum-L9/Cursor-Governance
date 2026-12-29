"""A launch can be accepted, and a session archived over open work is reported.

L9-CTO-OPERATIONAL-CONVERGENCE-01. A LAUNCH is not a send kind, so it was never in the sends
ledger, the only place acknowledgements were read from: its item stayed ``dispatched``, was
reported LEDGER-UNACCEPTED at every check-in and kept its session from standing down.
"""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location(
    "_accepted_dispatch_fixtures", Path(__file__).with_name("test_cto_dispatch_gate.py")
)
assert _spec and _spec.loader
_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gate)
ws = _gate.ws
cto_campaign = _gate.cto_campaign
LATER = datetime.now(UTC) + timedelta(hours=9)
CHILD = "session_child"


def _launched(ws: Path, send: str = "X-1") -> str:
    """An item handed to a new session the way a CTO does it: gate, host result, observer."""
    item = cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x")["id"]
    cto_campaign.ledger_dispatch(ws, item_id=item, to="new", send_id=send, kind="LAUNCH")
    prompt = f"brief {item} [{send}]"
    assert _gate._launch(ws, prompt) is None
    event = {
        **_gate._launch_event(ws, prompt),
        "tool_name": _gate.PREFIX + "create_session",
        "tool_response": {"session_id": CHILD},
    }
    assert _gate._posttool().confirm_ledger_dispatch(event) == f"confirmed {item}"
    return str(item)


def _assigned(ws: Path) -> str:
    item = cto_campaign.ledger_add(ws, kind="request", request="y", source_quote="y")["id"]
    cto_campaign.ledger_dispatch(ws, item_id=item, to=CHILD, send_id="M-1", kind="ASSIGN")
    cto_campaign.ledger_sent(ws, item_id=item, send_id="M-1")
    return str(item)


def _tick(ws: Path, *said: str, session: str = CHILD) -> list[str]:
    events = [
        {
            "created_at": LATER.isoformat(),
            "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
        }
        for text in said
    ]
    result = cto_campaign.tick(ws, events={session: {"data": events}}, now=LATER)
    return list(result["sweep_lines"])


def test_a_launched_sessions_own_status_line_accepts_its_launch(ws: Path) -> None:
    item = _launched(ws)
    assert f"LEDGER-UNACCEPTED {item} X-1" in _tick(ws, "still reading the brief")
    lines = _tick(ws, "CTO-STATUS: building")
    assert not [line for line in lines if line.startswith("LEDGER-UNACCEPTED")]
    held = cto_campaign.ledger_show(ws, item)
    assert held["state"] == "accepted"
    assert held["dispatches"][0]["acked_at_utc"]


def test_another_sessions_line_does_not_accept_a_launch(ws: Path) -> None:
    item = _launched(ws)
    _tick(ws, "CTO-STATUS: X-1 building", session="session_other")
    assert cto_campaign.ledger_show(ws, item)["state"] == "dispatched"


def test_an_assign_still_needs_its_own_id_echoed(ws: Path) -> None:
    item = _assigned(ws)
    _tick(ws, "CTO-STATUS: busy with something else")
    assert cto_campaign.ledger_show(ws, item)["state"] == "dispatched"
    _tick(ws, "CTO-STATUS: M-1 accepted")
    assert cto_campaign.ledger_show(ws, item)["state"] == "accepted"


def test_a_launch_can_be_acknowledged_by_hand(ws: Path) -> None:
    item = _launched(ws)
    argv = ["--workspace", str(ws), "send", "ack", "--id"]
    assert cto_campaign.main([*argv, "X-1"]) == 0
    assert cto_campaign.ledger_show(ws, item)["state"] == "accepted"
    assert cto_campaign.main([*argv, "X-1"]) == 1, "nothing is left to acknowledge"
    assert cto_campaign.main([*argv, "X-9"]) == 1


@pytest.mark.parametrize("bucket", ["", "SESSION_STATUS_BUCKET_COMPLETED"])
@pytest.mark.parametrize("state", sorted(cto_campaign.OPEN_WORK_STATES))
def test_a_session_archived_over_open_work_is_reported(state: str, bucket: str) -> None:
    dump = [{"id": CHILD, "status": "SESSION_STATUS_ARCHIVED", "status_bucket": bucket}]
    pool: list[dict[str, Any]] = [{"session": CHILD, "lane": "E", "state": state}]
    (line,) = cto_campaign.stalled_children(dump, pool, now=LATER)
    assert line.startswith(f"STALLED {CHILD} archived with open work (lane E, state {state})")
    assert "wake it" not in line


@pytest.mark.parametrize("state", ["merged", "stood-down"])
def test_a_session_archived_after_its_work_is_not(state: str) -> None:
    dump = [{"id": CHILD, "status": "SESSION_STATUS_ARCHIVED"}]
    assert not cto_campaign.stalled_children(dump, [{"session": CHILD, "state": state}], now=LATER)
