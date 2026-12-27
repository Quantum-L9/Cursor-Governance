"""OIC-G1 (founder, 2026-12-24): a launch State already recorded survives a short outage.

When State gives no answer, a root /lcto CTO may still make one kind of call: a launch that
State's own last ledger answer, under an hour old, shows approved, recorded for this session
and not yet attempted, on a lane this session holds. Every condition has a test here that
denies when only that condition is broken. A launch goes out once, says it was offline and
which State revision it relied on, and is written back on the next State contact; if State
moved on meanwhile, that is reported and never overwritten.
"""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = (ROOT / "ops" / "autonomy").resolve()
PREFIX = "mcp__claude-code-remote__"
if str(AUTONOMY) in sys.path:
    sys.path.remove(str(AUTONOMY))
sys.path.insert(0, str(AUTONOMY))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402
import cto_mode  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import swarm_role_gate  # noqa: E402

CHILD_PROMPT = f"ROLE: CODING AGENT\n{swarm_role_gate.CHILD_REPORTING_SENTINEL}: report."
MATRIX = """| Lane | Priority | Wave | Write paths | Decision | Depends on |
|---|---|---|---|---|---|
| A1 | P0 | 1 | `ops/a.py` | - | none |
| B1 | P0 | 1 | `ops/b.py` | - | none |
| C1 | P0 | 2 | `ops/c.py` | - | after A1 |
"""


def _double() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_offline_launch_state_double", Path(__file__).with_name("test_cto_state_backend.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_sb = _double()


class Link:
    """State behind a connection the test can cut, or make answer badly."""

    def __init__(self, state: Any) -> None:
        self.state = state
        self.fault: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None

    def open(self, _tenant: str) -> Link:
        return self

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if self.fault is not None:
            return self.fault(action, request)
        return self.state.call(action, request)

    def cut(self) -> None:
        def refused(_action: str, _request: dict[str, Any]) -> dict[str, Any]:
            raise ConnectionError("connection refused")

        self.fault = refused

    def mend(self) -> None:
        self.fault = None


@pytest.fixture
def link(monkeypatch: pytest.MonkeyPatch) -> Link:
    state = _sb.PublishedContractState()
    state.now = datetime.now(UTC)
    link = Link(state)
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", link.open)
    return link


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, link: Link) -> Path:
    """A CTO workspace whose ledger lives in State, with lane A1 claimed by this session."""
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cto-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    root = tmp_path / "ws"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (tmp_path / "LANE_MATRIX.md").write_text(MATRIX, encoding="utf-8")
    cto_mode.request(root, session_id="cto-1")
    argv = ["--workspace", str(root), "init", "--campaign", "c1", "--cto-session", "cto-1"]
    assert cto_campaign.main([*argv, "--repo", "Quantum-L9/Cursor-Governance"]) == 0
    _claim(root, link, "A1")
    return root


def _claim(ws: Path, link: Link, lane: str) -> None:
    cto_claims._hold_lane(backend.CtoStateStore(link), ws, "c1", lane)


def _item(
    ws: Path,
    *,
    lane: str | None = "A1",
    send: str = "X-1",
    kind: str = "LAUNCH",
    to: str = "new",
    ledger_kind: str = "plan",
) -> str:
    """An item approved, bound to its lane and dispatched, all recorded in State."""
    item = str(
        cto_campaign.ledger_add(ws, kind=ledger_kind, request="lane", source_quote="founder: go")[
            "id"
        ]
    )
    if ledger_kind == "plan":
        cto_campaign.ledger_set(
            ws, item_id=item, authorization_status="approved", evidence="founder: approved"
        )
    if lane:
        cto_campaign.ledger_bind_lane(
            ws, item_id=item, lane=lane, lane_matrix=ws.parent / "LANE_MATRIX.md"
        )
    cto_campaign.ledger_dispatch(ws, item_id=item, to=to, send_id=send, kind=kind)
    return item


def _event(ws: Path, prompt: str, session: str = "cto-1") -> dict[str, Any]:
    return {
        "tool_name": PREFIX + "create_session",
        "session_id": session,
        "cwd": str(ws),
        "tool_input": {"prompt": prompt, "append_system_prompt": CHILD_PROMPT},
    }


def _launch(ws: Path, item: str, send: str = "X-1") -> str | None:
    """The whole PreToolUse decision, recording the attempt when it allows the launch."""
    return swarm_role_gate.evaluate(
        PREFIX + "create_session",
        _event(ws, f"lane brief for {item} [{send}]"),
        hold_reader=lambda _ws: None,
    )


def _confirm(ws: Path, item: str, send: str = "X-1", session: str = "session_new1") -> bool:
    return cto_campaign.ledger_confirm_attempt(
        ws, item_id=item, send_id=send, kind="LAUNCH", session=session, caller="cto-1"
    )


def _in_state(link: Link) -> list[dict[str, Any]]:
    return link.state.objects[(backend.campaign_scope("c1"), "ledger")]


def _dispatch(link: Link, item: str = "L-1", at: int = 0) -> dict[str, Any]:
    items = _in_state(link)[-1]["payload"]["ledger"]["items"]
    return next(i for i in items if i["id"] == item)["dispatches"][at]


def _rewrite_copy(ws: Path, *, redigest: bool = True, **changes: Any) -> None:
    path = ws / backend.LEDGER_COPY_REL
    copy = json.loads(path.read_text(encoding="utf-8"))
    copy.update(changes)
    if redigest:
        copy["digest"] = backend._copy_digest(copy)
    path.write_text(json.dumps(copy), encoding="utf-8")


def _denied(reason: str | None, why: str) -> None:
    assert reason is not None, "the launch was allowed"
    assert reason.startswith("denied:") and "STATE_REQUIRED" in reason
    assert why in reason, reason


# --- the allowed case ----------------------------------------------------------------------


def test_a_recorded_launch_goes_out_once_while_state_is_down(ws: Path, link: Link) -> None:
    item = _item(ws)
    revision = _in_state(link)[-1]["revision"]
    link.cut()
    swarm_role_gate._notices.clear()
    assert _launch(ws, item) is None
    assert len(swarm_role_gate._notices) == 1
    notice = swarm_role_gate._notices[0]
    assert notice.startswith(f"OFFLINE LAUNCH {item} [X-1]") and f"revision r{revision} " in notice
    [launch] = backend.offline_launches(ws)
    assert (launch["item"], launch["send"], launch["by"]) == (item, "X-1", "cto-1")
    assert launch["revision"] == revision and launch["status"] == "pending"

    _denied(_launch(ws, item), "an earlier LAUNCH attempt")
    assert _confirm(ws, item)
    _denied(_launch(ws, item), "was already sent")
    assert len(backend.offline_launches(ws)) == 1


def test_a_launch_that_names_no_send_id_is_judged_by_the_same_rule(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    event = _event(ws, f"lane brief for {item}")
    judge = lambda: swarm_role_gate.evaluate(  # noqa: E731
        event["tool_name"], event, hold_reader=lambda _ws: None
    )
    assert judge() is None
    assert judge() is not None


def test_keys_that_cannot_be_bound_count_as_state_being_down(
    ws: Path, link: Link, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 2026-12-24 incident: Infisical locked the login, so State's keys did not bind."""
    item = _item(ws)

    def unbound(_tenant: str) -> Any:
        return backend.gate_client_overrides(
            {"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"}, bind=lambda _name: None
        )

    with pytest.raises(backend.StateUnavailable, match="Gate identity not bound") as raised:
        unbound("t")
    assert raised.value.unreachable
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", unbound)
    assert _launch(ws, item) is None


def test_the_hook_says_the_launch_was_offline_without_deciding_the_permission(
    ws: Path, link: Link, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    item = _item(ws)
    monkeypatch.setattr(swarm_role_gate, "hook_read_hold", lambda _ws: None)
    event = json.dumps(_event(ws, f"lane brief for {item} [X-1]"))
    link.cut()
    capsys.readouterr()
    monkeypatch.setattr(sys, "stdin", io.StringIO(event))
    assert swarm_role_gate.main() == 0
    answer = json.loads(capsys.readouterr().out)
    assert "OFFLINE LAUNCH" in answer["systemMessage"]
    assert answer["hookSpecificOutput"]["additionalContext"] == answer["systemMessage"]
    assert "permissionDecision" not in answer["hookSpecificOutput"]

    monkeypatch.setattr(sys, "stdin", io.StringIO(event))
    assert swarm_role_gate.main() == 0
    again = json.loads(capsys.readouterr().out)
    assert again["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "systemMessage" not in again


def test_an_online_launch_says_nothing_and_journals_nothing(ws: Path, link: Link) -> None:
    item = _item(ws)
    swarm_role_gate._notices.clear()
    assert _launch(ws, item) is None
    assert swarm_role_gate._notices == [] and backend.offline_launches(ws) == []
    assert _dispatch(link)["attempted_at_utc"]


# --- each limit denies when only it is broken ----------------------------------------------


@pytest.mark.parametrize(
    ("age_s", "why"),
    [(backend.LEDGER_COPY_MAX_AGE_S + 1, "s old (limit 3600s)"), (-60, "s old (limit 3600s)")],
)
def test_limit_the_copy_is_under_an_hour_old(ws: Path, link: Link, age_s: int, why: str) -> None:
    item = _item(ws)
    link.cut()
    _rewrite_copy(ws, saved_at=time.time() - age_s)
    _denied(_launch(ws, item), why)
    _rewrite_copy(ws, saved_at=time.time() - 3500)
    assert _launch(ws, item) is None


def test_limit_the_copy_matches_its_digest(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    _rewrite_copy(ws, redigest=False, revision=99)
    _denied(_launch(ws, item), "does not match its digest")
    (ws / backend.LEDGER_COPY_REL).write_text("{", encoding="utf-8")
    _denied(_launch(ws, item), "unreadable")
    (ws / backend.LEDGER_COPY_REL).unlink()
    _denied(_launch(ws, item), "no copy")


def test_limit_the_copy_is_this_campaigns(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    _rewrite_copy(ws, campaign="other")
    _denied(_launch(ws, item), "is for campaign other")


def test_limit_the_item_is_approved(ws: Path, link: Link) -> None:
    """``not_required`` authorises an online launch; offline needs the recorded approval."""
    item = _item(ws, ledger_kind="request")
    link.cut()
    _denied(_launch(ws, item), "not_required, not approved")


def test_limit_the_item_still_authorises_work(ws: Path, link: Link) -> None:
    item = _item(ws)
    cto_campaign.ledger_set(ws, item_id=item, state="canceled", reason="withdrawn")
    link.cut()
    _denied(_launch(ws, item), "is canceled")


def test_limit_exactly_this_launch_was_recorded(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    _denied(_launch(ws, item, send="X-9"), "no committed LAUNCH intent")
    _denied(_launch(ws, "L-9"), "no committed LAUNCH intent")


def test_limit_the_launch_was_not_attempted_yet(ws: Path, link: Link) -> None:
    item = _item(ws)
    assert _launch(ws, item) is None  # recorded in State, never confirmed
    link.cut()
    _denied(_launch(ws, item), "has no host confirmation")


def test_limit_the_launch_was_recorded_by_this_session(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    for caller in ("cto-2", None):
        reason = cto_campaign.ledger_gate_denial(
            ws, item_id=item, send_id="X-1", kind="LAUNCH", caller=caller
        )
        _denied(reason, "session")
    with pytest.raises(cto_campaign.LedgerError, match="not this session"):
        cto_campaign.ledger_record_attempt(
            ws, item_id=item, send_id="X-1", kind="LAUNCH", caller="cto-2"
        )
    assert backend.offline_launches(ws) == []


def test_limit_the_item_is_bound_to_a_lane(ws: Path, link: Link) -> None:
    item = _item(ws, lane=None)
    link.cut()
    _denied(_launch(ws, item), "bound to no lane")


def test_limit_the_copy_shows_our_lane_claim(ws: Path, link: Link) -> None:
    item = _item(ws, lane="B1")  # only A1 is claimed
    link.cut()
    _denied(_launch(ws, item), "holding the claim on lane B1")


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ({"session": "cto-2"}, "holding the claim on lane A1"),
        ({"session": None}, "holding the claim on lane A1"),
        ({"claim_id": "claim-older"}, "no longer held"),
        ({"expires_at": "2026-12-24T00:00:00Z"}, "has expired"),
        ({"expires_at": None}, "has expired"),
    ],
)
def test_limit_the_lane_claim_is_live_and_ours(
    ws: Path, link: Link, change: dict[str, Any], why: str
) -> None:
    item = _item(ws)
    link.cut()
    claim = {**(backend.held_claim(ws, "c1", "A1") or {}), **change}
    _rewrite_copy(ws, claims={"A1": claim})
    _denied(_launch(ws, item), why)


def test_limit_a_released_claim_is_not_ours(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    backend.forget_claim(ws, "c1", "A1")
    _denied(_launch(ws, item), "no longer held")


def test_limit_the_lane_graph_still_admits_the_lane(ws: Path, link: Link) -> None:
    _claim(ws, link, "C1")
    item = _item(ws, lane="C1")
    link.cut()
    _denied(_launch(ws, item), "blocked by A1")


def test_limit_launches_only(ws: Path, link: Link) -> None:
    """An ASSIGN, an approval, a decision, a dispatch and a claim all still need State."""
    item = _item(ws, kind="ASSIGN", to="session_a", send="M-1")
    link.cut()
    event = {
        "session_id": "cto-1",
        "cwd": str(ws),
        "tool_input": {"session_id": "session_a", "message": f"CTO ASSIGN lane {item} [M-1]"},
    }
    reason = swarm_role_gate.evaluate(PREFIX + "send_message", event, hold_reader=lambda _ws: None)
    _denied(reason, "only a recorded launch")
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_record_attempt(
            ws, item_id=item, send_id="M-1", kind="ASSIGN", caller="cto-1"
        )
    refused: list[Callable[[], Any]] = [
        lambda: cto_campaign.ledger_add(ws, kind="request", request="x", source_quote="x"),
        lambda: cto_campaign.ledger_set(
            ws, item_id=item, authorization_status="approved", evidence="x"
        ),
        lambda: cto_campaign.ledger_dispatch(
            ws, item_id=item, to="new", send_id="X-2", kind="LAUNCH"
        ),
        lambda: cto_campaign.require_state(ws, "decide"),
    ]
    for call in refused:
        with pytest.raises(cto_campaign.CampaignError, match="STATE_REQUIRED"):
            call()
    with pytest.raises(backend.StateUnavailable):
        _claim(ws, link, "B1")
    assert backend.offline_launches(ws) == []


def _raises(exc: Exception) -> Callable[[str, dict[str, Any]], dict[str, Any]]:
    def fault(_action: str, _request: dict[str, Any]) -> dict[str, Any]:
        raise exc

    return fault


def test_limit_any_answer_from_state_denies(ws: Path, link: Link) -> None:
    """A bad signature or a refusal is an answer; it also ends the copy's usefulness."""
    from constellation_node_sdk.gate.errors import GateHTTPError, GateSecurityError

    problem = {"status": "failed", "code": "SCOPE_NOT_AUTHORIZED"}
    answers: list[Callable[[str, dict[str, Any]], dict[str, Any]]] = [
        _raises(GateSecurityError("bad signature", direction="inbound")),
        _raises(GateHTTPError("Gate returned HTTP 503", status_code=503)),
        _raises(ValueError("malformed reply")),
        lambda _action, _request: dict(problem),
    ]
    item = _item(ws)
    for answer in answers:
        cto_campaign.load_ledger(ws)  # a fresh copy for each case
        assert (ws / backend.LEDGER_COPY_REL).exists()
        link.fault = answer
        reason = _launch(ws, item)
        assert reason and "STATE_REQUIRED" in reason
        link.cut()
        _denied(_launch(ws, item), "no copy")
        link.mend()
    assert backend.offline_launches(ws) == []


def test_only_a_missing_answer_counts_as_unreachable() -> None:
    from constellation_node_sdk.gate.errors import (
        GateConfigurationError,
        GateConnectionError,
        GateHTTPError,
        GateResponseError,
        GateSecurityError,
        GateTimeoutError,
    )

    for lost in (GateConnectionError("x"), GateTimeoutError("x"), ConnectionError("x")):
        assert backend._no_answer(lost)
    for answered in (
        GateSecurityError("x", direction="inbound"),
        GateHTTPError("x", status_code=502),
        GateResponseError("x"),
        GateConfigurationError("x"),
        RuntimeError("x"),
    ):
        assert not backend._no_answer(answered)
    assert not backend.StateUnavailable("l9-state client not installed").unreachable


def test_a_write_whose_outcome_is_unknown_leaves_no_copy_to_launch_from(
    ws: Path, link: Link
) -> None:
    """The connection died on ``ledger set --state canceled``: State may have taken it."""
    item = _item(ws)

    def lost_on_write(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "state.get":
            return link.state.call(action, request)
        raise ConnectionError("reset")

    link.fault = lost_on_write
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.ledger_set(ws, item_id=item, state="canceled", reason="withdrawn")
    link.cut()
    _denied(_launch(ws, item), "no copy")


def test_a_launch_that_cannot_be_journaled_is_not_made(
    ws: Path, link: Link, monkeypatch: pytest.MonkeyPatch
) -> None:
    item = _item(ws)
    link.cut()

    def full(*_args: Any, **_fields: Any) -> None:
        raise OSError("no space left on device")

    monkeypatch.setattr(backend, "journal_offline", full)
    reason = _launch(ws, item)
    assert reason and "nothing was sent" in reason


def test_a_damaged_journal_stops_launches_online_and_offline(ws: Path, link: Link) -> None:
    item = _item(ws)
    (ws / backend.OFFLINE_JOURNAL_REL).write_text('{"event": "att', encoding="utf-8")
    online = _launch(ws, item)
    assert online and "journal is unreadable" in online
    link.cut()
    offline = _launch(ws, item)
    assert offline and "journal is unreadable" in offline


# --- writing it back -----------------------------------------------------------------------


def test_the_next_state_contact_records_the_attempt_and_the_result(
    ws: Path, link: Link, capsys: pytest.CaptureFixture[str]
) -> None:
    item = _item(ws)
    revision = _in_state(link)[-1]["revision"]
    link.cut()
    assert _launch(ws, item) is None
    assert _confirm(ws, item)
    assert "attempted_at_utc" not in _dispatch(link)

    link.mend()
    cto_campaign.require_state(ws, "tick")  # what every consequential command runs first
    dispatch = _dispatch(link)
    [launch] = backend.offline_launches(ws)
    assert launch["status"] == "synced"
    assert dispatch["attempted_at_utc"] == launch["at_utc"] and dispatch["attempts"] == 1
    assert dispatch["offline_revision"] == revision
    assert dispatch["to"] == "session_new1" and dispatch["sent_at_utc"]
    assert _in_state(link)[-1]["revision"] == revision + 1
    assert f"OFFLINE_LAUNCH_SYNCED {item} [X-1]" in capsys.readouterr().err

    cto_campaign.load_ledger(ws)
    assert _in_state(link)[-1]["revision"] == revision + 1, "written back once"
    again = _launch(ws, item)
    assert again and "was already sent" in again


def test_the_host_result_arriving_after_state_is_back_is_recorded(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    assert _launch(ws, item) is None
    link.mend()
    assert _confirm(ws, item)
    assert _dispatch(link)["to"] == "session_new1" and _dispatch(link)["attempts"] == 1


def test_an_unconfirmed_offline_launch_reaches_state_as_an_open_attempt(
    ws: Path, link: Link
) -> None:
    """The session died mid-launch: State then holds it to the ordinary reconcile rule."""
    item = _item(ws)
    link.cut()
    assert _launch(ws, item) is None
    link.mend()
    retry = _launch(ws, item)
    assert retry and "has no host confirmation" in retry
    assert _dispatch(link)["attempted_at_utc"] and not _dispatch(link)["sent_at_utc"]


def test_two_offline_launches_go_back_in_one_write(ws: Path, link: Link) -> None:
    _claim(ws, link, "B1")
    first, second = _item(ws), _item(ws, lane="B1", send="X-2")
    revision = _in_state(link)[-1]["revision"]
    link.cut()
    assert _launch(ws, first) is None and _launch(ws, second, send="X-2") is None
    link.mend()
    cto_campaign.load_ledger(ws)
    assert _in_state(link)[-1]["revision"] == revision + 1
    assert _dispatch(link, first)["attempted_at_utc"] and _dispatch(link, second)["attempts"] == 1
    assert {x["status"] for x in backend.offline_launches(ws)} == {"synced"}


def test_a_write_back_whose_answer_was_lost_is_not_applied_twice(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    assert _launch(ws, item) is None

    def commits_then_drops(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "state.operation.inspect":
            raise ConnectionError("reset")
        answer = link.state.call(action, request)
        if action == "state.transition":
            raise ConnectionError("reset")
        return answer

    link.fault = commits_then_drops
    with pytest.raises(cto_campaign.LedgerError, match="STATE_REQUIRED"):
        cto_campaign.load_ledger(ws)
    assert backend.offline_launches(ws)[0]["status"] == "pending"
    link.cut()
    assert _confirm(ws, item)  # the host's result arrives while State is down again
    link.mend()
    cto_campaign.load_ledger(ws)
    dispatch = _dispatch(link)
    assert dispatch["attempts"] == 1 and dispatch["to"] == "session_new1"
    assert backend.offline_launches(ws)[0]["status"] == "synced"


def _moved_on(link: Link, change: Callable[[dict[str, Any]], None]) -> int:
    """Another writer commits a ledger change that this workspace has not seen."""
    store = backend.CtoStateStore(link.state)
    found = backend.read_ledger(store, "c1")
    assert found
    document = json.loads(json.dumps(found["payload"]["ledger"]))
    change(document)
    backend.write_ledger(store, document, found["payload"]["items"], current=found, label="other")
    return int(_in_state(link)[-1]["revision"])


def test_a_changed_revision_is_reported_never_overwritten_and_blocks_more(
    ws: Path, link: Link, capsys: pytest.CaptureFixture[str]
) -> None:
    _claim(ws, link, "B1")
    first, second = _item(ws), _item(ws, lane="B1", send="X-2")
    link.cut()
    assert _launch(ws, first) is None and _confirm(ws, first)
    revision = _moved_on(link, lambda d: d.update(updated_at_utc="2026-12-24T23:00:00Z"))

    link.mend()
    capsys.readouterr()
    cto_campaign.load_ledger(ws)
    err = capsys.readouterr().err
    assert f"OFFLINE_LAUNCH_CONFLICT {first} [X-1]" in err and f"State is at r{revision}" in err
    assert _in_state(link)[-1]["revision"] == revision, "State was not written"
    assert "attempted_at_utc" not in _dispatch(link, first)
    online = _launch(ws, first)
    assert online and "was already sent" in online, "State does not know, the journal does"

    link.cut()
    _denied(_launch(ws, second, send="X-2"), "conflicts with State")

    link.mend()
    settled = cto_campaign.ledger_reconcile_dispatch(
        ws, item_id=first, send_id="X-1", evidence="list_sessions", sent_to="session_new1"
    )
    assert settled["to"] == "session_new1"
    assert _dispatch(link, first)["to"] == "session_new1"
    assert backend.offline_launches(ws)[0]["status"] == "resolved"
    link.cut()
    assert _launch(ws, second, send="X-2") is None


def test_a_conflict_the_host_never_ran_can_be_cleared_and_retried(ws: Path, link: Link) -> None:
    item = _item(ws)
    link.cut()
    assert _launch(ws, item) is None
    _moved_on(link, lambda d: d.update(updated_at_utc="2026-12-24T23:00:00Z"))
    link.mend()
    held = _launch(ws, item)
    assert held and "has no host confirmation" in held
    cto_campaign.ledger_reconcile_dispatch(
        ws, item_id=item, send_id="X-1", evidence="no such session", not_sent=True
    )
    assert _launch(ws, item) is None
    assert _dispatch(link)["attempted_at_utc"]


def test_a_dispatch_state_withdrew_meanwhile_is_settled_without_a_write(
    ws: Path, link: Link
) -> None:
    item = _item(ws)
    link.cut()
    assert _launch(ws, item) is None
    revision = _moved_on(link, lambda d: d["items"][0].update(dispatches=[]))
    link.mend()
    cto_campaign.ledger_reconcile_dispatch(
        ws, item_id=item, send_id="X-1", evidence="list_sessions", sent_to="session_new1"
    )
    assert _in_state(link)[-1]["revision"] == revision
    assert backend.offline_launches(ws)[0]["status"] == "resolved"


def test_a_send_id_used_again_is_its_own_launch(ws: Path, link: Link) -> None:
    """Once sent, a dispatch names its session, so the same send id can be recorded anew."""
    item = _item(ws)
    assert _launch(ws, item) is None and _confirm(ws, item)
    time.sleep(1.1)  # intent times have one-second resolution
    cto_campaign.ledger_dispatch(ws, item_id=item, to="new", send_id="X-1", kind="LAUNCH")
    link.cut()
    assert _launch(ws, item) is None
    _denied(_launch(ws, item), "has no host confirmation")
    assert _confirm(ws, item, session="session_new2")
    link.mend()
    cto_campaign.load_ledger(ws)
    assert [_dispatch(link, item, n)["to"] for n in (0, 1)] == ["session_new1", "session_new2"]
