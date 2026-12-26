"""The check-in sweep reconciles each obligation on its own record.

L9-CTO-OPERATIONAL-CONVERGENCE-01. Before this, ``finding_unacted_lines`` compared one
campaign-wide token (ledger git head, every send, the whole pool): any unrelated action hid
every repeated finding, and a ledger the sweep could not read looked like a ledger with
nothing in it. Each case here is a negative control for one of those two failures.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_cto_campaign_fixtures_sweep_reconciliation")
_sb = _load("test_cto_state_backend.py", "_cto_state_backend_double_sweep_reconciliation")
ws = _fx.ws
gh = _fx.gh

UNDISPATCHED_1 = "LEDGER-UNDISPATCHED L-1"
UNACTED_1 = f"FINDING-UNACTED {UNDISPATCHED_1}"


def _later(hours: int) -> datetime:
    return datetime.now(UTC) + timedelta(hours=hours)


def _approved_item(ws: Path, request: str) -> str:
    item = cto_campaign.ledger_add(ws, kind="plan", request=request, source_quote=request)
    cto_campaign.ledger_set(
        ws, item_id=item["id"], authorization_status="approved", evidence="founder: yes"
    )
    return str(item["id"])


def _sweep(ws: Path, hours: int) -> list[str]:
    return list(cto_campaign.tick(ws, now=_later(hours))["sweep_lines"])


def _state_on(monkeypatch: pytest.MonkeyPatch, port: Any) -> None:
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: port)


def _down(_tenant: str) -> Any:
    raise backend.StateUnavailable("Gate client not configured: GATE_URL")


def _state_campaign(ws: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A root CTO whose ledger starts in State: no git ledger ever exists."""
    import cto_mode

    state = _sb.PublishedContractState()
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    cto_mode.request(ws, session_id="session_cto")
    _fx._init(ws)
    _state_on(monkeypatch, state)
    return state


# ---------------------------------------------------------------- one obligation, one record


def test_an_unrelated_action_does_not_hide_an_undispatched_obligation(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fx._root_cto(ws, monkeypatch)
    assert _approved_item(ws, "ship A") == "L-1"
    first = _sweep(ws, 2)
    assert UNDISPATCHED_1 in first
    assert UNACTED_1 not in first

    # The CTO acts, on everything except L-1: another item is opened and dispatched (the
    # ledger head moves), a send is recorded, and the pool changes.
    other = _approved_item(ws, "ship B")
    cto_campaign.ledger_dispatch(ws, item_id=other, to="session_b", send_id="M-2", kind="ASSIGN")
    cto_campaign.record_send(ws, send_id="D-9", to="session_z", kind="DIRECTIVE")
    assert _fx._cli(ws, "pool", "set", "--agent", "z", "--session", "session_z") == 0

    second = _sweep(ws, 4)
    assert UNDISPATCHED_1 in second
    assert UNACTED_1 in second


def test_an_action_on_the_obligation_itself_counts_once(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fx._root_cto(ws, monkeypatch)
    _approved_item(ws, "ship A")
    assert UNDISPATCHED_1 in _sweep(ws, 2)

    cto_campaign.ledger_reconcile(ws, item_id="L-1", evidence="looked; no session free yet")
    acted = _sweep(ws, 4)
    assert UNDISPATCHED_1 in acted  # still open
    assert UNACTED_1 not in acted  # and acted on since the last sweep

    assert UNACTED_1 in _sweep(ws, 6)  # nothing since: reported again, every sweep
    assert UNACTED_1 in _sweep(ws, 8)


def test_the_state_ledger_is_the_record_compared_not_a_git_head(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _state_campaign(ws, monkeypatch)
    _approved_item(ws, "ship A")
    assert not (ws / "cto-ledger" / ".git").exists()
    assert UNDISPATCHED_1 in _sweep(ws, 2)

    other = _approved_item(ws, "ship B")
    cto_campaign.ledger_dispatch(ws, item_id=other, to="session_b", send_id="M-2", kind="ASSIGN")
    assert UNACTED_1 in _sweep(ws, 4)

    cto_campaign.ledger_reconcile(ws, item_id="L-1", evidence="checked")
    assert UNACTED_1 not in _sweep(ws, 6)
    assert not (ws / "cto-ledger" / ".git").exists()


LEDGER_KINDS = (
    "LEDGER-UNDISPATCHED",
    "LEDGER-UNACCEPTED",
    "LEDGER-STALE",
    "LEDGER-DISPATCH-UNCONFIRMED",
)
SESSION_KINDS = ("STAND-DOWN-CANDIDATE", "ARCHIVE-DUE")


def _ledger_doc(note_a: str = "", note_b: str = "") -> dict[str, Any]:
    return {
        "items": [
            {"id": "L-1", "state": "recorded", "dispatches": [], "note": note_a},
            {"id": "L-2", "state": "recorded", "dispatches": [], "note": note_b},
        ]
    }


@pytest.mark.parametrize("kind", LEDGER_KINDS)
def test_each_ledger_finding_is_keyed_to_its_own_item(ws: Path, kind: str) -> None:
    _fx._init(ws)
    sweep = [f"{kind} L-1 M-1", f"{kind} L-2 M-2"]
    campaign: dict[str, Any] = {"pool": []}
    then = cto_campaign.sweep_obligation_tokens(ws, campaign, sweep, ledger_doc=_ledger_doc())
    other = cto_campaign.sweep_obligation_tokens(
        ws, campaign, sweep, ledger_doc=_ledger_doc(note_b="acted")
    )
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, tokens=other, previous_tokens=then
    ) == [f"FINDING-UNACTED {kind} L-1"]
    own = cto_campaign.sweep_obligation_tokens(
        ws, campaign, sweep, ledger_doc=_ledger_doc(note_a="acted")
    )
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, tokens=own, previous_tokens=then
    ) == [f"FINDING-UNACTED {kind} L-2"]


@pytest.mark.parametrize("kind", SESSION_KINDS)
def test_each_session_finding_is_keyed_to_its_own_session(ws: Path, kind: str) -> None:
    _fx._init(ws)
    sweep = [f"{kind} session_a", f"{kind} session_b"]
    pool = [{"session": "session_a", "state": "idle"}, {"session": "session_b", "state": "idle"}]
    then = cto_campaign.sweep_obligation_tokens(ws, {"pool": pool}, sweep)

    cto_campaign.record_send(ws, send_id="D-1", to="session_b", kind="DIRECTIVE")
    after_send = cto_campaign.sweep_obligation_tokens(ws, {"pool": pool}, sweep)
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, tokens=after_send, previous_tokens=then
    ) == [f"FINDING-UNACTED {kind} session_a"]

    moved = [{"session": "session_a", "state": "stood-down"}, pool[1]]
    after_pool = cto_campaign.sweep_obligation_tokens(ws, {"pool": moved}, sweep)
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, tokens=after_pool, previous_tokens=after_send
    ) == [f"FINDING-UNACTED {kind} session_b"]


def test_an_unknown_action_is_not_an_action(ws: Path) -> None:
    """A snapshot from before per-obligation tokens, or the old token alone, suppresses nothing."""
    sweep = [UNDISPATCHED_1]
    assert cto_campaign.finding_unacted_lines(ws, sweep, sweep) == [UNACTED_1]
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, action_token="new", previous_token="old"
    ) == [UNACTED_1]
    assert cto_campaign.finding_unacted_lines(
        ws, sweep, sweep, tokens={UNDISPATCHED_1: "x"}, previous_tokens={}
    ) == [UNACTED_1]
    assert cto_campaign.finding_unacted_lines(ws, sweep, []) == []  # first sighting


# ---------------------------------------------------------------- unavailable is not empty


def test_an_unreadable_ledger_is_reported_and_its_findings_survive(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = _state_campaign(ws, monkeypatch)
    _approved_item(ws, "ship A")
    assert UNDISPATCHED_1 in _sweep(ws, 2)

    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    dark = _sweep(ws, 4)
    assert any(line.startswith("LEDGER-UNAVAILABLE STATE_REQUIRED") for line in dark)
    assert not any(line.startswith("LEDGER L-1") for line in dark)
    assert UNDISPATCHED_1 not in dark  # nothing is claimed about the item while it is unread
    assert UNACTED_1 not in dark
    kept = json.loads(cto_campaign.snapshot_path(ws).read_text(encoding="utf-8"))
    assert UNDISPATCHED_1 in kept["sweep_findings"]
    assert UNDISPATCHED_1 in kept["sweep_obligation_tokens"]

    _state_on(monkeypatch, state)
    back = _sweep(ws, 6)
    assert not any(line.startswith("LEDGER-UNAVAILABLE") for line in back)
    assert UNACTED_1 in back  # the outage did not reset the obligation


def test_no_ledger_yet_is_not_an_unavailable_ledger(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _state_campaign(ws, monkeypatch)
    assert cto_campaign._sweep_ledger(ws) == (None, None)
    assert not any(line.startswith("LEDGER-UNAVAILABLE") for line in _sweep(ws, 2))

    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    doc, why = cto_campaign._sweep_ledger(ws)
    assert doc is None and why and why.startswith("STATE_REQUIRED")


def test_a_git_ledger_sweep_is_unchanged(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fx._root_cto(ws, monkeypatch)
    _approved_item(ws, "ship A")
    lines = _sweep(ws, 2)
    assert "LEDGER L-1 recorded plan" in lines
    assert not any(line.startswith("LEDGER-UNAVAILABLE") for line in lines)
