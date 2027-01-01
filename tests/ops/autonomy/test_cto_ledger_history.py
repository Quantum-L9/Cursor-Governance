"""STATE-RECORD-SIZE: a campaign ledger that grows never reaches the size State refuses.

One State record travels in one Gate packet (256 KiB). On 2027-01-01 a live ledger stood at
183 KB and was growing by 44 KB a day or more. Settled content now moves to history records in
the same scope. These tests hold the two promises: nothing is lost and nothing is doubled, also
when a move stops half-way or two writers meet.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import ledger_history  # noqa: E402
import planner_state  # noqa: E402


def _load(name: str, alias: str) -> Any:
    spec = importlib.util.spec_from_file_location(alias, Path(__file__).with_name(name))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _load("test_cto_campaign.py", "_cto_campaign_fixtures_ledger_history")
_sb = _load("test_cto_state_backend.py", "_cto_state_backend_double_ledger_history")
ws = _fx.ws
gh = _fx.gh

SCOPE = backend.campaign_scope("c1")
LEDGER = (SCOPE, "ledger")
SCHEMA = json.loads((REPO_ROOT / backend.SCHEMAS["ledger"]).read_text(encoding="utf-8"))
GATE_PACKET_BYTES = 262_144


class SizedState(_sb.PublishedContractState):
    """State behind Gate: a packet over 256 KiB fails in transport and stores nothing."""

    def __init__(self) -> None:
        super().__init__()
        self.fail: dict[tuple[str, str], str] = {}

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if ledger_history.payload_bytes(request) + 1_500 > GATE_PACKET_BYTES:
            raise RuntimeError("Gate execute returned HTTP 500")
        kind = "history" if "history" in str(request.get("object_id")) else "ledger"
        when = self.fail.get((action, kind))
        if when == "before":
            raise RuntimeError("connection lost")
        answer = super().call(action, copy.deepcopy(request))
        if when == "after":
            self.fail[(action, kind)] = "before"
            raise RuntimeError("answer lost")
        return copy.deepcopy(answer)

    def _operation_inspect(self, request: dict[str, Any]) -> Any:
        raise RuntimeError("connection lost")

    def stored(self) -> dict[str, Any]:
        return self.objects[LEDGER][-1]["payload"]

    def history(self) -> dict[str, dict[str, Any]]:
        return {
            key[1]: records[-1]["payload"]
            for key, records in self.objects.items()
            if key[1].startswith(ledger_history.OBJECT_PREFIX)
        }


@pytest.fixture
def state(ws: Path, monkeypatch: pytest.MonkeyPatch) -> SizedState:
    import cto_mode

    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    cto_mode.request(ws, session_id="session_cto")
    _fx._init(ws)
    port = SizedState()
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _tenant: port)
    monkeypatch.setattr(cto_campaign, "_SIZE_NOTICES", set())
    return port


def _item(n: int, state: str, events: int, request: str = "") -> dict[str, Any]:
    item = cto_campaign._empty_item(
        f"L-{n}", kind="request", request=request or f"Auftrag {n}: prüfen", source_quote="„ja“"
    )
    item["state"] = state
    item["history"] = [
        {"at_utc": "2026-12-30T00:00:00Z", "event": "set", "n": i, "note": "x" * 150}
        for i in range(events)
    ]
    return item


def _seed(state: SizedState, items: list[dict[str, Any]], owner: str = "session_cto") -> dict:
    """A ledger as the writer before this change stored it: one record, whatever its size."""
    document = {
        "schema": cto_campaign.LEDGER_SCHEMA,
        "campaign": "c1",
        "owner_session": owner,
        "updated_at_utc": "2026-12-30T00:00:00Z",
        "next_id": len(items) + 1,
        "items": items,
    }
    payload = backend.ledger_aggregate(
        document, {i["id"]: ledger_history.item_markdown(i) for i in items}
    )
    digest = backend.schema_digest("ledger")
    state._commit(LEDGER, payload, backend.SCHEMAS["ledger"], digest, "created", None, "seed")
    return copy.deepcopy(payload)


def _live_shape() -> list[dict[str, Any]]:
    """Like the live ledger: most of the bytes belong to open items, little to closed ones."""
    return [
        _item(n, "done" if n % 5 == 0 else "dispatched", 9, request=f"Auftrag {n} " + "r" * 400)
        for n in range(1, 81)
    ]


def _read(state: SizedState) -> dict[str, Any]:
    found = backend.read_ledger(backend.CtoStateStore(state), "c1")
    assert found is not None
    return found["payload"]


def _by_id(payload: dict[str, Any]) -> dict[str, Any]:
    ids = [i["id"] for i in payload["ledger"]["items"]]
    assert len(ids) == len(set(ids)), "an item is doubled"
    assert ids == sorted(ids, key=lambda i: int(i[2:]))
    return {i["id"]: i for i in payload["ledger"]["items"]}


def _valid(state: SizedState) -> None:
    for payload in [state.stored(), *state.history().values()]:
        jsonschema.validate(payload, SCHEMA)
        assert ledger_history.payload_bytes(payload) <= ledger_history.LIMIT_BYTES


def test_the_first_change_to_a_large_ledger_moves_what_is_settled(
    ws: Path, state: SizedState
) -> None:
    before = _seed(state, _live_shape())
    assert ledger_history.payload_bytes(before) > ledger_history.WARN_BYTES
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")

    stored = state.stored()
    assert ledger_history.payload_bytes(stored) < ledger_history.MOVE_ABOVE_BYTES
    assert not [i for i in stored["ledger"]["items"] if i["state"] in ledger_history.CLOSED]
    _valid(state)
    # Every reader gets the whole ledger back, and only the new item is new.
    whole = _read(state)
    old, now = _by_id(before), _by_id(whole)
    assert now.pop("L-81")["request"] == "new"
    assert now == old
    assert {k: v for k, v in whole["items"].items() if k != "L-81"} == before["items"]
    assert cto_campaign.load_ledger(ws) == whole["ledger"]
    assert ledger_history.INDEX not in whole["ledger"]
    assert cto_campaign.ledger_show(ws, "L-5") == old["L-5"]
    assert len(cto_campaign.ledger_pending(ws)) == 65
    exported = cto_campaign.ledger_export(ws, ws / "export.json")
    assert exported["ledger"] == whole["ledger"] and exported["artifacts"] == whole["items"]
    # A launch while State is away relies on the whole ledger too.
    copy_, why = backend.load_ledger_copy(ws, "c1")
    assert copy_ is not None, why
    assert copy_["ledger"] == whole["ledger"]


def test_a_small_ledger_is_stored_as_before(ws: Path, state: SizedState) -> None:
    before = _seed(state, [_item(1, "done", 4), _item(2, "recorded", 4)])
    cto_campaign.ledger_set(ws, item_id="L-2", next_action="go")
    stored = state.stored()
    assert ledger_history.INDEX not in stored["ledger"] and not state.history()
    assert stored["ledger"]["items"][0] == before["ledger"]["items"][0]
    assert stored["items"] == before["items"]


def test_growth_over_many_days_keeps_every_event(ws: Path, state: SizedState) -> None:
    """Work that opens, moves and closes for a long time: bounded record, complete ledger."""
    _seed(state, [])
    expected: dict[str, list[str]] = {}
    for n in range(1, 91):
        item_id = cto_campaign.ledger_add(
            ws, kind="request", request=f"{n} " + "r" * 900, source_quote="q" * 600
        )["id"]
        expected[item_id] = ["add"]
        for step in range(4):
            cto_campaign.ledger_set(ws, item_id=item_id, next_action=f"{step} " + "s" * 300)
            expected[item_id].append("set")
        if n > 10:
            done = f"L-{n - 10}"
            cto_campaign.ledger_set(ws, item_id=done, state="done", evidence="e" * 300)
            expected[done].append("set")
        assert ledger_history.payload_bytes(state.stored()) <= ledger_history.WARN_BYTES
    _valid(state)
    now = _by_id(_read(state))
    assert {k: [e["event"] for e in v["history"]] for k, v in now.items()} == expected
    assert sum(i["state"] == "done" for i in now.values()) == 80
    total = sum(ledger_history.payload_bytes(p) for p in state.history().values())
    assert total > ledger_history.MOVE_ABOVE_BYTES  # it did outgrow one record
    assert len(state.history()) <= 8


@pytest.mark.parametrize(
    "where",
    [
        ("state.create", "history", "before"),
        ("state.create", "history", "after"),
        ("state.transition", "ledger", "before"),
    ],
)
def test_an_interrupted_move_loses_and_doubles_nothing(
    ws: Path, state: SizedState, where: tuple[str, str, str]
) -> None:
    before = _seed(state, _live_shape())
    state.fail[where[:2]] = where[2]
    with pytest.raises(cto_campaign.LedgerError):
        cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    assert state.stored() == before, "the ledger let go before its history was safe"
    assert _read(state) == before, "an unlisted history record was read"

    state.fail.clear()
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    now = _by_id(_read(state))
    assert now.pop("L-81")["request"] == "new"
    assert now == _by_id(before)
    assert len(state.history()) == 1, "the retry reuses the record the interrupted move wrote"


def test_history_that_does_not_read_back_stops_the_move(
    ws: Path, state: SizedState, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _seed(state, _live_shape())
    real = SizedState._get

    def damaged(self: SizedState, request: dict[str, Any]) -> Any:
        answer, schema = real(self, request)
        if "history" in request["object_id"] and "payload" in answer:
            answer = copy.deepcopy(answer)
            answer["payload"]["ledger"]["items"].pop()
        return answer, schema

    monkeypatch.setattr(SizedState, "_get", damaged)
    with pytest.raises(cto_campaign.LedgerError, match="does not read back"):
        cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    assert state.stored() == before


def test_two_writers_at_once_one_wins_and_the_other_sees_it(ws: Path, state: SizedState) -> None:
    before = _seed(state, _live_shape())
    store = backend.CtoStateStore(state)
    first, second = backend.read_ledger(store, "c1"), backend.read_ledger(store, "c1")
    assert first and second

    def write(found: dict[str, Any], item_id: str, text: str) -> Any:
        payload = copy.deepcopy(found["payload"])
        next(i for i in payload["ledger"]["items"] if i["id"] == item_id)["next_action"] = text
        return backend.write_ledger(
            store, payload["ledger"], payload["items"], current=found, label="ledger.test"
        )

    write(first, "L-1", "from A")
    with pytest.raises(ValueError, match="LEDGER_CONFLICT"):
        write(second, "L-2", "from B")
    again = backend.read_ledger(store, "c1")
    assert again
    write(again, "L-2", "from B")
    now = _by_id(_read(state))
    assert (now["L-1"]["next_action"], now["L-2"]["next_action"]) == ("from A", "from B")
    now["L-1"]["next_action"] = now["L-2"]["next_action"] = ""
    assert now == _by_id(before)


def _all_open(size: int) -> dict[str, Any]:
    """A whole ledger payload of exactly ``size`` bytes with nothing settled to move."""
    items = [_item(1, "recorded", 1)]
    document = {
        "schema": cto_campaign.LEDGER_SCHEMA,
        "campaign": "c1",
        "owner_session": "session_cto",
        "next_id": 2,
        "items": items,
    }
    payload = backend.ledger_aggregate(document, {})
    items[0]["acceptance"] = "a" * (size - ledger_history.payload_bytes(payload))
    return backend.ledger_aggregate(document, {})


def test_at_the_limit_it_is_stored_and_one_byte_more_is_refused_before_sending(
    state: SizedState,
) -> None:
    store = backend.CtoStateStore(state)
    fits = _all_open(ledger_history.LIMIT_BYTES)
    assert ledger_history.payload_bytes(fits) == ledger_history.LIMIT_BYTES
    backend.write_ledger(store, fits["ledger"], {}, current=None, label="ledger.test")
    found = backend.read_ledger(store, "c1")
    assert found and found["payload"] == fits

    over = _all_open(ledger_history.LIMIT_BYTES + 1)
    sent = len(state.calls)
    with pytest.raises(ValueError, match=r"LEDGER_TOO_LARGE: .* 256001 bytes.*256000"):
        backend.write_ledger(store, over["ledger"], {}, current=found, label="ledger.test")
    assert len(state.calls) == sent and state.stored() == fits


def test_the_warning_comes_early_and_carries_the_number(
    ws: Path, state: SizedState, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(state, [_item(n, "recorded", 1, request="r" * 1500) for n in range(1, 41)])
    cto_campaign.load_ledger(ws)
    assert "LEDGER_SIZE_WARNING" not in capsys.readouterr().err

    _seed(state, [_item(n, "recorded", 1, request="r" * 1500) for n in range(1, 61)])
    size = ledger_history.payload_bytes(state.stored())
    cto_campaign.load_ledger(ws)
    cto_campaign.load_ledger(ws)
    err = capsys.readouterr().err
    assert err.count("LEDGER_SIZE_WARNING") == 1, "once per command"
    assert f"is {size} bytes" in err and "60 open items" in err
    assert ledger_history.WARN_BYTES < 0.65 * ledger_history.LIMIT_BYTES


@pytest.mark.parametrize("damage", ["gone", "changed"])
def test_missing_or_changed_history_is_unreadable_never_a_shorter_ledger(
    ws: Path, state: SizedState, damage: str
) -> None:
    _seed(state, _live_shape())
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    (name,) = state.history()
    if damage == "gone":
        del state.objects[(SCOPE, name)]
    else:
        state.objects[(SCOPE, name)][-1]["payload"]["ledger"]["items"].pop()
    revision = state.objects[LEDGER][-1]["revision"]
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_UNREADABLE"):
        cto_campaign.load_ledger(ws)
    with pytest.raises(cto_campaign.LedgerError, match="LEDGER_UNREADABLE"):
        cto_campaign.ledger_add(ws, kind="request", request="more", source_quote="q")
    assert state.objects[LEDGER][-1]["revision"] == revision


def test_a_closed_item_that_changes_after_it_moved_stays_one_item(
    ws: Path, state: SizedState
) -> None:
    _seed(state, _live_shape())
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    cto_campaign.ledger_qualify(ws, item_id="L-5", lane="A", criteria=[("c", "run 1")])
    item = _by_id(_read(state))["L-5"]
    assert item["qualification"]["lane"] == "A"
    assert [e["event"] for e in item["history"]] == ["set"] * 9 + ["qualify"]
    assert cto_campaign.ledger_qualifications(ws)["A"]["qualified"]


def test_a_writer_from_before_this_change_keeps_the_history(ws: Path, state: SizedState) -> None:
    """Sessions on an older governance revision write the stored record back, field for field."""
    _seed(state, _live_shape())
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    whole = _by_id(_read(state))
    store = backend.CtoStateStore(state)
    raw = store.read(SCOPE, "ledger")
    assert raw
    payload = copy.deepcopy(raw["payload"])
    item = next(i for i in payload["ledger"]["items"] if i["id"] == "L-1")
    item["history"].append({"at_utc": "x", "event": "old-writer"})
    payload["items"]["L-1"] = ledger_history.item_markdown(item)
    assert store.put(SCOPE, "ledger", "ledger", payload, label="old", current=raw).committed
    now = _by_id(_read(state))
    assert now["L-1"]["history"] == [*whole["L-1"]["history"], item["history"][-1]]
    now["L-1"] = whole["L-1"]
    assert now == whole


def test_history_is_read_from_state_once_and_a_damaged_cache_is_not_believed(
    ws: Path, state: SizedState
) -> None:
    _seed(state, _live_shape())
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    whole = cto_campaign.load_ledger(ws)

    def reads() -> int:
        return sum("history" in r.get("object_id", "") for a, r in state.calls if a == "state.get")

    before = reads()
    assert cto_campaign.load_ledger(ws) == whole
    assert reads() == before
    (kept,) = cto_campaign._ledger_history_cache(ws).glob("*.json")
    kept.write_text(kept.read_text(encoding="utf-8").replace("Auftrag", "Anders"), encoding="utf-8")
    assert cto_campaign.load_ledger(ws) == whole
    assert reads() == before + 1


def test_an_import_larger_than_one_record_is_split_at_once(ws: Path, state: SizedState) -> None:
    items = [_item(n, "done", 3, request="r" * 3000) for n in range(1, 101)]
    document = {
        "schema": cto_campaign.LEDGER_SCHEMA,
        "campaign": "c1",
        "owner_session": "session_old",
        "next_id": 101,
        "items": items,
    }
    source = ws / "export.json"
    source.write_text(
        json.dumps({"ledger": document, "digest": cto_campaign._ledger_digest(document)}),
        encoding="utf-8",
    )
    assert ledger_history.payload_bytes(document) > ledger_history.LIMIT_BYTES
    cto_campaign.ledger_import(ws, source, from_session="session_old")
    _valid(state)
    assert len(state.history()) >= 2
    assert cto_campaign.load_ledger(ws)["items"] == items
    # The same import again is recognised as the ledger State already holds.
    assert cto_campaign.ledger_import(ws, source, from_session="session_old")["items"] == items


def test_the_planner_counts_closed_items_that_moved(ws: Path, state: SizedState) -> None:
    _seed(state, _live_shape())
    cto_campaign.ledger_add(ws, kind="request", request="new", source_quote="q")
    summary = planner_state._ledger_summary(state.stored())
    assert (summary["open_count"], summary["closed_count"]) == (65, 16)
    assert summary["truncated"]
    (name,) = state.history()
    assert planner_state.record_kind(SCOPE, name) == "ledger"
