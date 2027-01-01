"""INBOX-READ: an inbox page costs at most three State calls and loses nothing.

``PublishedContractState`` (the in-process double in ``test_cto_state_backend.py``) validates
every request and answer against l9-state's published contract and records the calls.
"""

from __future__ import annotations

import importlib.util
import json
import shlex
from pathlib import Path
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location(
    "_cto_state_backend_double_inbox", Path(__file__).with_name("test_cto_state_backend.py")
)
assert _spec and _spec.loader
_double = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_double)
backend = _double.backend
_message = _double._message
SESSION = "session_a"
SCOPE = backend.inbox_scope(SESSION)


@pytest.fixture
def state() -> Any:
    return _double.PublishedContractState()


@pytest.fixture
def store(state: Any) -> Any:
    return backend.CtoStateStore(state)


def _ids(messages: list[dict[str, Any]]) -> list[str]:
    return [m["id"] for m in messages]


def _deliver(store: Any, *numbers: int) -> None:
    for n in numbers:
        store.deliver(SESSION, _message(f"M-{n}"))


def _deliver_together(store: Any, *numbers: int) -> None:
    """Append several messages in one revision."""
    found = store.read(SCOPE, "inbox")
    payload = dict(found["payload"])
    payload["messages"] = [*payload["messages"], *(_message(f"M-{n}") for n in numbers)]
    store.put(SCOPE, "inbox", "inbox", payload, label="send-record", current=found)


def _read_every_event(store: Any, limit: int) -> tuple[list[dict[str, Any]], Any, str]:
    """The reference: for each event, the messages its revision added to the one before it."""
    page = store._observe(
        "state.events",
        {
            "contract_version": "1.0",
            "scope_ref": SCOPE,
            "consumer_ref": store.principal,
            "limit": limit,
        },
    )
    fresh: dict[str, dict[str, Any]] = {}
    for event in page["events"]:
        prior = event["prior_revision"]
        old = store._at(SCOPE, "inbox", prior)["messages"] if prior is not None else []
        for message in store._at(SCOPE, "inbox", event["state_ref"]["revision"])["messages"]:
            if message["id"] not in _ids(old):
                fresh.setdefault(message["id"], message)
    return list(fresh.values()), page["next_cursor"], page["coverage"]


@pytest.mark.parametrize("unread", [1, 11, 50])
@pytest.mark.parametrize("acknowledged", [0, 2])
def test_a_page_costs_at_most_three_calls(
    store: Any, state: Any, unread: int, acknowledged: int
) -> None:
    _deliver(store, *range(acknowledged))
    if acknowledged:
        store.ack(SESSION, store.principal, store.read_inbox(SESSION, store.principal)[1])
    _deliver(store, *range(acknowledged, acknowledged + unread))
    before = len(state.calls)
    messages, _, coverage = store.read_inbox(SESSION, store.principal)
    assert _ids(messages) == [f"M-{n}" for n in range(acknowledged, acknowledged + unread)]
    assert coverage == "complete"
    assert len(state.calls) - before <= 3


def test_an_inbox_with_nothing_new_costs_one_call(store: Any, state: Any) -> None:
    _deliver(store, 1)
    store.ack(SESSION, store.principal, store.read_inbox(SESSION, store.principal)[1])
    before = len(state.calls)
    assert store.read_inbox(SESSION, store.principal)[0] == []
    assert len(state.calls) - before == 1


def _first_read(store: Any) -> None:
    _deliver(store, 1, 2, 3)


def _after_an_ack(store: Any) -> None:
    _deliver(store, 1, 2)
    store.ack(SESSION, store.principal, store.read_inbox(SESSION, store.principal)[1])
    _deliver(store, 3, 4)


def _several_in_one_revision(store: Any) -> None:
    _deliver(store, 1)
    _deliver_together(store, 2, 3, 4)
    _deliver(store, 5)


@pytest.mark.parametrize(
    ("arrange", "limit", "expected", "coverage"),
    [
        (_first_read, 200, ["M-1", "M-2", "M-3"], "complete"),
        (_after_an_ack, 200, ["M-3", "M-4"], "complete"),
        (_several_in_one_revision, 200, ["M-1", "M-2", "M-3", "M-4", "M-5"], "complete"),
        (_first_read, 2, ["M-1", "M-2"], "bounded"),
        (_after_an_ack, 1, ["M-3"], "bounded"),
        (_several_in_one_revision, 2, ["M-1", "M-2", "M-3", "M-4"], "bounded"),
    ],
)
def test_the_result_is_that_of_reading_every_event(
    store: Any, state: Any, arrange: Any, limit: int, expected: list[str], coverage: str
) -> None:
    arrange(store)
    checkpoints, acks = dict(state.checkpoints), [a for a, _ in state.calls].count("state.ack")
    result = store.read_inbox(SESSION, store.principal, limit=limit)
    assert result == _read_every_event(store, limit)
    assert (_ids(result[0]), result[2]) == (expected, coverage)
    # Reading acknowledged nothing.
    assert state.checkpoints == checkpoints
    assert [a for a, _ in state.calls].count("state.ack") == acks


def test_pages_cut_off_by_state_add_up_to_the_whole_inbox(store: Any) -> None:
    _deliver(store, *range(7))
    seen: list[str] = []
    coverage = "bounded"
    while coverage == "bounded":
        messages, cursor, coverage = store.read_inbox(SESSION, store.principal, limit=3)
        seen += _ids(messages)
        store.ack(SESSION, store.principal, cursor)
    assert seen == [f"M-{n}" for n in range(7)]


def test_an_inbox_that_lost_a_message_is_refused(store: Any) -> None:
    _deliver(store, 1, 2)
    store.ack(SESSION, store.principal, store.read_inbox(SESSION, store.principal)[1])
    found = store.read(SCOPE, "inbox")
    payload = {**found["payload"], "messages": [_message("M-2"), _message("M-3")]}
    store.put(SCOPE, "inbox", "inbox", payload, label="send-record", current=found)
    with pytest.raises(backend.StateUnavailable, match="no longer holds every message"):
        store.read_inbox(SESSION, store.principal)


# ------------------------------------------------------------------ the command's output


@pytest.fixture
def cli(
    state: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Any:
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)

    def run(*args: str) -> tuple[int, str]:
        capsys.readouterr()
        code = cto_campaign.main(["--workspace", str(tmp_path), *args])
        return code, capsys.readouterr().out

    return run


READ = ("inbox", "read", "--session", SESSION)


def _shown_ack(out: str) -> list[str]:
    """The arguments of the one ``inbox ack`` command that ``out`` shows, after the program."""
    (line,) = [x for x in out.splitlines() if " inbox ack " in x]
    command = shlex.split(line.partition(": ")[2])
    assert command[1].endswith("ops/autonomy/cto_campaign.py")
    return command[2:]


def test_the_shown_ack_command_acknowledges_what_was_shown(cli: Any, store: Any) -> None:
    _deliver(store, 1, 2)
    code, out = cli(*READ)
    assert code == 0 and "M-1" in out and "M-2" in out and "not complete" not in out
    assert cli(*_shown_ack(out))[0] == 0
    assert cli(*READ) == (0, "")


def test_the_shown_ack_command_names_the_consumer_it_was_read_with(cli: Any, store: Any) -> None:
    _deliver(store, 1)
    _, out = cli(*READ, "--consumer", store.principal)
    shown = _shown_ack(out)
    assert shown[shown.index("--consumer") + 1] == store.principal
    assert cli(*shown)[0] == 0


def test_a_page_that_is_not_complete_says_so(cli: Any, store: Any) -> None:
    _deliver(store, 1, 2, 3)
    _, out = cli(*READ, "--limit", "2")
    assert "M-3" not in out and "INBOX not complete" in out
    cli(*_shown_ack(out))
    _, rest = cli(*READ)
    assert "M-3" in rest and "M-1" not in rest and "INBOX not complete" not in rest


def test_a_resync_shows_the_whole_inbox_and_no_ack_command(
    cli: Any, store: Any, state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _deliver(store, 1, 2)
    answer = state._events

    def resync(request: dict[str, Any]) -> tuple[dict[str, Any], str]:
        page, schema = answer(request)
        del page["next_cursor"]
        page.update(events=[], coverage="resync_required", retained_from_seq=2)
        return page, schema

    monkeypatch.setattr(state, "_events", resync)
    _, out = cli(*READ)
    assert "M-1" in out and "M-2" in out and "coverage=resync" in out
    assert " inbox ack " not in out


def test_json_keeps_its_fields(cli: Any, store: Any) -> None:
    _deliver(store, 1)
    code, out = cli(*READ, "--json")
    page = json.loads(out)
    assert code == 0
    fields = {"session", "consumer", "messages", "next_cursor", "coverage"}
    assert set(page) == fields | {"grants_permission"}
    assert _ids(page["messages"]) == ["M-1"] and page["coverage"] == "complete"
