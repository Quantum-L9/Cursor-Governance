"""OWN-NAME: a session signs its State requests with the name of its surface.

The switch is the committed constant ``cto_state_backend.OWN_NAME``, and it is off. Every test
runs on an in-process double or an in-process HTTP handler; no request leaves the process.
"""

from __future__ import annotations

import importlib.util
import json
import shlex
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location(
    "_cto_state_backend_double_own_name", Path(__file__).with_name("test_cto_state_backend.py")
)
assert _spec and _spec.loader
_double = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_double)
backend = _double.backend

BINDING = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))["gate_identity"]
NODE = BINDING["surfaces"]["claude-code"]["node"]
DIGEST = "a" * 64
_TARGET = {"contract_version": "1.0", "object_id": "o", "scope_ref": "s"}
_HELD = {**_TARGET, "claim_id": "c", "fencing_token": 1, "operation_id": "op-1"}
_READER = {"contract_version": "1.0", "scope_ref": "s", "consumer_ref": "r"}
_WRITE = {"payload": {"a": None}, "operation_id": "op-1"}
#: One request of every State action the port sends.
REQUESTS: dict[str, dict[str, Any]] = {
    "state.create": {
        **_TARGET,
        **_WRITE,
        "schema_ref": "f",
        "schema_digest": DIGEST,
        "retention_policy_ref": "p",
        "retention_policy_digest": DIGEST,
    },
    "state.get": {**_TARGET, "revision": 0},
    "state.transition": {
        **_TARGET,
        **_WRITE,
        "expected_revision": 0,
        "expected_state_digest": DIGEST,
        "expected_schema_ref": "f",
        "expected_schema_digest": DIGEST,
        "transition_label": "l",
    },
    "state.claim": {**_TARGET, "expected_revision": 0, "operation_id": "op-1", "ttl_seconds": 60},
    "state.renew": {**_HELD, "ttl_seconds": 60},
    "state.release": _HELD,
    "state.events": {**_READER, "limit": 5},
    "state.ack": {**_READER, "cursor": "c", "operation_id": "op-1"},
    "state.operation.inspect": {
        "contract_version": "1.0",
        "scope_ref": "s",
        "operation_id": "op-1",
    },
}
MUTATIONS = {"create", "transition", "claim", "renew", "release", "ack"}


def _port(monkeypatch: pytest.MonkeyPatch, overrides: dict[str, Any]) -> tuple[Any, list[Any]]:
    """A live port over the real Gate SDK, and the bodies it posts; no answer ever comes."""
    import constellation_node_sdk
    import httpx

    posted: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        posted.append(json.loads(request.content))
        return httpx.Response(400, json={})

    real = constellation_node_sdk.GateClient
    monkeypatch.setattr(
        constellation_node_sdk,
        "GateClient",
        lambda config: real(config, transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(backend, "gate_client_overrides", lambda: overrides)
    return backend.GateStatePort("quantum-l9"), posted


UNSIGNED = {"gate_url": "https://gate.invalid", "local_node": NODE, "require_signature": False}


def _post(port: Any, posted: list[Any], action: str) -> dict[str, Any]:
    from constellation_node_sdk.gate.errors import GateHTTPError

    with pytest.raises(GateHTTPError):
        port.call(action, REQUESTS[action])
    return dict(posted[-1])


def test_the_switch_is_off() -> None:
    assert backend.OWN_NAME is False


def test_every_action_of_the_port_has_a_request_here() -> None:
    assert set(REQUESTS) == set(backend._CLIENT_ACTIONS)


@pytest.mark.parametrize("action", list(REQUESTS))
def test_off_the_packet_arguments_are_those_of_before(
    monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    gate = _double._Gate(answer=RuntimeError("stop"))
    port = _double._live_port(monkeypatch, gate)
    with pytest.raises(RuntimeError, match="stop"):
        port.call(action, REQUESTS[action])
    mutation = action.removeprefix("state.") in MUTATIONS
    assert gate.sent == [
        {
            "action": action,
            "payload": REQUESTS[action],
            "tenant": "quantum-l9",
            "idempotency_key": "op-1" if mutation else None,
        }
    ]
    assert port.principal == "quantum-l9"


@pytest.mark.parametrize("own_name", [False, True])
@pytest.mark.parametrize("action", list(REQUESTS))
def test_the_packet_names_the_organization_and_the_caller(
    monkeypatch: pytest.MonkeyPatch, action: str, own_name: bool
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", own_name)
    port, posted = _port(monkeypatch, UNSIGNED)
    tenant = _post(port, posted, action)["tenant"]
    caller = NODE if own_name else "quantum-l9"
    assert {k: v for k, v in tenant.items() if v is not None} == {
        "org_id": "quantum-l9",
        "actor": caller,
        "on_behalf_of": caller,
        "originator": caller,
    }
    assert port.principal == backend.CtoStateStore(port).principal == caller


def test_on_the_name_is_the_one_the_binding_gives_the_signing_surface(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    signed = backend.gate_client_overrides(_double._CLAUDE_ENV, bind=_double._BOUND.get)
    assert signed["signing_key_id"] == BINDING["surfaces"]["claude-code"]["key_id"]
    port, _ = _port(monkeypatch, {**UNSIGNED, "local_node": signed["local_node"]})
    assert port.principal == NODE


def test_on_a_surface_without_a_node_name_stops_before_any_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    binding = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))
    del binding["gate_identity"]["surfaces"]["claude-code"]["node"]
    path = tmp_path / "state-binding.json"
    path.write_text(json.dumps(binding), encoding="utf-8")
    monkeypatch.setattr(backend, "STATE_BINDING", path)
    bound: list[str] = []
    with pytest.raises(backend.StateUnavailable, match="no node name"):
        backend.gate_client_overrides(_double._CLAUDE_ENV, bind=bound.append)
    assert bound == []


def test_on_a_caller_outside_the_binding_stops_before_any_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    with pytest.raises(backend.StateUnavailable, match="no node name"):
        _port(monkeypatch, {})


# ------------------------------------------------------------------ the first inbox read

SESSION = "session_a"
SCOPE = backend.inbox_scope(SESSION)
NOW = datetime.now(tz=UTC)
READ = ("inbox", "read", "--session", SESSION)


@pytest.fixture
def state() -> Any:
    double = _double.PublishedContractState(principal=NODE)
    double.now = NOW
    return double


@pytest.fixture
def store(state: Any) -> Any:
    return backend.CtoStateStore(state)


@pytest.fixture
def cli(
    state: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Any:
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)

    def run(*args: str) -> str:
        capsys.readouterr()
        code = cto_campaign.main(["--workspace", str(tmp_path), *args])
        done = capsys.readouterr()
        assert code == 0, done.err
        return str(done.out)

    return run


def _deliver(store: Any, old: int, new: int) -> None:
    for n in range(old + new):
        sent = NOW - (timedelta(days=3) if n < old else timedelta(hours=1))
        store.deliver(SESSION, {**_double._message(f"M-{n:03}"), "sent_at": sent.isoformat()})


def _shown(out: str) -> list[str]:
    return [line.split()[1] for line in out.splitlines() if not line.startswith("INBOX")]


def _ack(out: str) -> tuple[str, list[str]]:
    (line,) = [x for x in out.splitlines() if " inbox ack " in x]
    text, _, command = line.partition(": ")
    return text, shlex.split(command)[2:]


def test_on_a_first_read_shows_the_last_day_and_names_the_older_ones(
    cli: Any, store: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    _deliver(store, old=45, new=5)
    before = len(state.calls)
    out = cli(*READ)
    assert len(state.calls) - before <= 3
    assert _shown(out) == [f"M-{n:03}" for n in range(45, 50)]
    (older,) = [line for line in out.splitlines() if line.startswith("INBOX 45 older")]
    assert state.checkpoints == {}
    # The line says how to read them, and the ack line says that it covers them too.
    again = shlex.split(older.partition("`")[2].partition("`")[0])[1:]
    assert _shown(cli(*again)) == [f"M-{n:03}" for n in range(50)]
    text, command = _ack(out)
    assert "also acknowledges the 45 older ones not shown" in text
    cli(*command)
    assert cli(*READ) == ""


def test_on_a_first_read_with_only_older_messages_still_names_them(
    cli: Any, store: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    _deliver(store, old=3, new=0)
    out = cli(*READ)
    assert _shown(out) == [] and "INBOX 3 older messages" in out
    assert json.loads(cli(*READ, "--json"))["older_not_shown"] == 3


def test_on_a_later_read_shows_every_message_whatever_its_age(
    cli: Any, store: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    _deliver(store, old=1, new=0)
    cli(*_ack(cli(*READ))[1])
    _deliver(store, old=4, new=0)
    out = cli(*READ)
    assert _shown(out) == ["M-001", "M-002", "M-003"] and "older" not in out


def test_on_a_message_without_a_readable_time_is_shown(
    cli: Any, store: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    store.deliver(SESSION, {**_double._message("M-1"), "sent_at": "yesterday"})
    assert _shown(cli(*READ)) == ["M-1"]


def test_on_a_long_first_read_takes_a_second_page_in_three_calls(
    cli: Any, store: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    _deliver(store, old=5, new=3)
    before = len(state.calls)
    out = cli(*READ, "--limit", "4")
    assert len(state.calls) - before == 3
    assert _shown(out) == ["M-005", "M-006", "M-007"]
    assert "INBOX 5 older" in out and "not complete" not in out
    # Beyond two pages it says so, and the rest follows after the ack.
    short = cli(*READ, "--limit", "3")
    assert _shown(short) == ["M-005"] and "INBOX not complete" in short
    cli(*_ack(short)[1])
    assert _shown(cli(*READ)) == ["M-006", "M-007"]


@pytest.fixture
def resync(state: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    answer = state._events

    def events(request: dict[str, Any]) -> tuple[dict[str, Any], str]:
        page, schema = answer(request)
        del page["next_cursor"]
        page.update(events=[], coverage="resync_required", retained_from_seq=2)
        return page, schema

    monkeypatch.setattr(state, "_events", events)


def test_on_a_resync_has_the_same_view_and_no_ack_command(
    cli: Any, store: Any, resync: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    _deliver(store, old=4, new=2)
    out = cli(*READ)
    assert _shown(out) == ["M-004", "M-005"] and "INBOX 4 older" in out
    assert "coverage=resync" in out and "whole inbox is shown" not in out
    assert " inbox ack " not in out


def test_off_the_inbox_shows_every_message_page_by_page(cli: Any, store: Any, state: Any) -> None:
    _deliver(store, old=4, new=2)
    before = len(state.calls)
    out = cli(*READ, "--limit", "5")
    assert len(state.calls) - before == 2
    assert _shown(out) == [f"M-{n:03}" for n in range(5)]
    assert "INBOX not complete" in out and "older" not in out
    assert out == cli(*READ, "--limit", "5", "--all")
    assert "older_not_shown" not in json.loads(cli(*READ, "--json"))


def test_off_a_resync_shows_the_whole_inbox(cli: Any, store: Any, resync: None) -> None:
    _deliver(store, old=4, new=2)
    out = cli(*READ)
    assert len(_shown(out)) == 6 and "the whole inbox is shown" in out and "older" not in out


# ------------------------------------------------------------------ who writes

SINCE = NOW  # the double's clock starts here


def _two_names(store: Any, state: Any) -> None:
    """One inbox written three times as the organization and twice as the surface."""
    for n, name in enumerate(["quantum-l9"] * 3 + [NODE] * 2):
        state.principal = name
        store.deliver(SESSION, _double._message(f"M-{n}"))


def test_the_count_names_both_callers_of_one_record(store: Any, state: Any) -> None:
    _two_names(store, state)
    acks = [action for action, _ in state.calls if action not in ("state.get", "state.events")]
    found = store.writes_since(SCOPE, SINCE)
    assert (found.writers, found.gap) == ({"quantum-l9": 3, NODE: 2}, None)
    later = [e for e in state.journal[SCOPE] if e["principal_ref"] == NODE][0]["committed_at"]
    since = datetime.fromisoformat(later.replace("Z", "+00:00"))
    assert store.writes_since(SCOPE, since).writers == {NODE: 2}
    after = [action for action, _ in state.calls if action not in ("state.get", "state.events")]
    assert after == acks and state.checkpoints == {}


def test_the_count_follows_the_pages_and_says_when_they_do_not_end(
    store: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _two_names(store, state)
    answer = state._events
    monkeypatch.setattr(state, "_events", lambda request: answer({**request, "limit": 2}))
    assert store.writes_since(SCOPE, SINCE).writers == {"quantum-l9": 3, NODE: 2}
    cut = store.writes_since(SCOPE, SINCE, pages=2)
    assert cut.writers == {"quantum-l9": 3, NODE: 1}
    assert "more than 2 pages" in cut.gap


def test_the_count_says_when_state_no_longer_shows_the_beginning(
    store: Any, state: Any, resync: None
) -> None:
    _two_names(store, state)
    found = store.writes_since(SCOPE, SINCE)
    assert found.writers == {} and "only from number 2" in found.gap


def test_the_count_says_when_the_caller_acknowledged_earlier_events(store: Any, state: Any) -> None:
    _two_names(store, state)
    state.checkpoints[(SCOPE, NODE)] = 4
    assert "only from number 5" in store.writes_since(SCOPE, SINCE).gap
    state.checkpoints[(SCOPE, NODE)] = 5
    assert "acknowledged every event" in store.writes_since(SCOPE, SINCE).gap
    # What is hidden is older than the time asked for: nothing is missing.
    state.checkpoints[(SCOPE, NODE)] = 2
    last = datetime.fromisoformat(state.journal[SCOPE][-1]["committed_at"].replace("Z", "+00:00"))
    assert store.writes_since(SCOPE, last).gap is None


def test_the_command_counts_indexed_sessions_campaigns_and_their_inboxes(
    cli: Any, store: Any, state: Any
) -> None:
    import session_state
    import session_succession

    record = {**_double.CAMPAIGN, "pool": [{"agent": "a", "session": SESSION, "lane": "L1"}]}
    aggregate = backend.campaign_aggregate(record, _double._ledger())
    store.put(backend.campaign_scope("c1"), "campaign", "campaign", aggregate, label="one")
    store.put(session_succession.index_scope(SINCE), "s-1", "session", {"a": 1}, label="one")
    store.put(session_state.scope("s-1"), "session", "session", {"a": 1}, label="one")
    _two_names(store, state)
    asked = ("state-writers", "--since", SINCE.isoformat(), "--campaign", "c1")
    count = json.loads(cli(*asked, "--json"))
    assert count["writers"] == {NODE: 5, "quantum-l9": 3}
    assert count["not_complete"] == {}
    assert {scope for scope, by in count["records"].items() if by} == {
        backend.campaign_scope("c1"),
        session_succession.index_scope(SINCE),
        session_state.scope("s-1"),
        SCOPE,
    }
    text = cli(*asked)
    assert "counts writes only. Reads are not counted." in text
    assert f"started before {SINCE.date()} (UTC) are not covered" in text
    assert f"  {SCOPE}: {NODE} 2, quantum-l9 3" in text
    assert "Every covered record was complete." in text
    missing = cli("state-writers", "--since", SINCE.isoformat(), "--campaign", "gone")
    assert "inboxes of campaign gone: not read" in missing


def test_a_record_seen_in_part_is_marked_in_the_list(cli: Any, store: Any, state: Any) -> None:
    import session_succession

    scope = session_succession.index_scope(SINCE)
    for n in range(2):
        store.put(scope, f"s-{n}", "session", {"a": 1}, label="one")
    state.checkpoints[(scope, NODE)] = 1
    text = cli("state-writers", "--since", SINCE.isoformat())
    assert f"  {scope}: {NODE} 1 (not complete)" in text
    # Nothing of it is shown any more: it is a gap, not a record without writes.
    state.checkpoints[(scope, NODE)] = 2
    count = json.loads(cli("state-writers", "--since", SINCE.isoformat(), "--json"))
    assert scope in count["not_complete"] and scope not in count["records"]


def test_a_time_in_the_future_is_refused_in_one_line(
    cli: Any, state: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import cto_campaign

    later = (datetime.now(tz=UTC) + timedelta(hours=1)).isoformat()
    args = ["--workspace", str(tmp_path), "state-writers", "--since", later]
    assert cto_campaign.main(args) == 1
    done = capsys.readouterr()
    assert done.out == "" and done.err == f"cto_campaign: --since {later} is in the future\n"
    assert state.calls == []


def test_the_command_reports_an_answer_that_state_cuts_off(
    cli: Any, store: Any, resync: None
) -> None:
    text = cli("state-writers", "--since", SINCE.isoformat())
    assert "Not complete" in text and "only from number 2" in text and "none seen" in text
