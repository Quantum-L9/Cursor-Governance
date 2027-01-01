"""The campaign ledger's history records: what the ledger no longer needs at hand.

One State record travels in one Gate packet, and Gate refuses a packet over 256 KiB. The
ledger record (object ``ledger``) therefore keeps the open work, and what is settled moves to
history records in the same campaign scope: every closed item, and the older events of open
items. Nothing is dropped: a reader of the ledger gets the whole document back.

A history record is a ``cto.ledger`` aggregate under the schema State already admits for the
ledger. It is written once and never changed, its object id is the digest of its content, and
the ledger lists it (``history_records``) with that digest. That gives the two guarantees:

* nothing is lost: the history record is written and read back before the ledger lets go;
* nothing is doubled: only listed records are read, and an item in the ledger itself stands
  over its history. A move that stopped half-way leaves a record no ledger lists.

Pure functions over documents: no State call, no file. ``cto_state_backend`` does the reads and
writes.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

#: Refuse a record over this many payload bytes before sending it. Measured 2027-01-01 against
#: Gate 1.6.1 with its default packet limit (262,144 bytes): a ledger payload of 259,500 bytes
#: is written and read, 260,000 is refused. The rest is room for longer names in the envelope.
LIMIT_BYTES = 256_000
#: Say so well before that.
WARN_BYTES = 160 * 1024
#: Above this the ledger lets settled content go ...
MOVE_ABOVE_BYTES = 96 * 1024
#: ... once there is enough of it to be worth a record (any worthwhile amount above WARN_BYTES).
MOVE_AT_LEAST_BYTES = 32 * 1024
MOVE_AT_LEAST_BYTES_WHEN_LARGE = 4 * 1024
#: The size of one history record, unless a single item is larger.
RECORD_BYTES = 160 * 1024
#: The newest events of an open item stay with it.
EVENTS_KEPT = 2

CLOSED = frozenset({"done", "canceled", "superseded"})
OBJECT_PREFIX = "ledger.history."
INDEX = "history_records"
EVENTS_MOVED = "history_moved"
PART = "part"
EVENTS_PART = "history"


class LedgerHistoryError(ValueError):
    """The ledger names history that cannot be used, or is too large to write."""


def payload_bytes(payload: Any) -> int:
    """The bytes Gate counts: compact JSON in UTF-8."""
    return len(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def digest(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def item_markdown(item: Mapping[str, Any]) -> str:
    return (
        f"# {item['id']}\n\n"
        f"- kind: {item['kind']}\n"
        f"- state: {item['state']}\n"
        f"- request: {item['request']}\n"
        f"- source_quote: {item['source_quote']}\n"
    )


def _derived(item: Mapping[str, Any]) -> str | None:
    try:
        return item_markdown(item)
    except KeyError:
        return None


def index_of(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The history records a ledger payload (as State stores it) lists, oldest first."""
    ledger = record.get("ledger")
    listed = ledger.get(INDEX) if isinstance(ledger, Mapping) else None
    if listed is None:
        return []
    if not isinstance(listed, list) or not all(
        isinstance(e, dict) and str(e.get("object", "")).startswith(OBJECT_PREFIX) for e in listed
    ):
        raise LedgerHistoryError("LEDGER_UNREADABLE: the ledger's list of history records")
    return [dict(e) for e in listed]


def verified(entry: Mapping[str, Any], payload: Any) -> dict[str, Any]:
    """``payload`` when it is exactly the history record ``entry`` names."""
    if not isinstance(payload, dict) or digest(payload) != entry.get("digest"):
        raise LedgerHistoryError(
            f"LEDGER_UNREADABLE: history record {entry.get('object')} is missing or is not the "
            "content the ledger lists"
        )
    return payload


def _number(item: Mapping[str, Any]) -> int:
    tail = str(item.get("id") or "").rpartition("-")[2]
    return int(tail) if tail.isdigit() else 0


def _settled(
    parts: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, tuple[dict[str, Any], str | None]], dict[str, list[Any]]]:
    """(closed items with their artifact, older events of open items), by item id."""
    closed: dict[str, tuple[dict[str, Any], str | None]] = {}
    events: dict[str, list[Any]] = defaultdict(list)
    for part in parts:
        artifacts = part.get("items") or {}
        for item in part["ledger"]["items"]:
            if item.get(PART) == EVENTS_PART:
                events[item["id"]] += item["history"]
            else:  # the newest copy of an item that changed after it was closed stands
                closed[item["id"]] = (item, artifacts.get(item["id"]))
    return closed, events


def merge(record: Mapping[str, Any], parts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The whole ledger payload: the stored ``record`` with its history put back."""
    whole: dict[str, Any] = copy.deepcopy(dict(record))
    ledger = whole["ledger"]
    if ledger.pop(INDEX, None) is None:
        return whole
    closed, events = _settled(parts)
    artifacts = whole.setdefault("items", {})
    for item in ledger["items"]:
        moved = item.pop(EVENTS_MOVED, 0)
        if moved:
            older = events.get(item["id"], [])
            if len(older) < moved:
                raise LedgerHistoryError(
                    f"LEDGER_UNREADABLE: {item['id']} has {moved} moved events, "
                    f"its history records hold {len(older)}"
                )
            item["history"] = copy.deepcopy(older[:moved]) + item["history"]
        if item["id"] not in artifacts:
            text = _derived(item)
            if text is not None:
                artifacts[item["id"]] = text
    present = {item["id"] for item in ledger["items"]}
    for item_id, (item, text) in closed.items():
        if item_id not in present:
            ledger["items"].append(copy.deepcopy(item))
            if text is not None:
                artifacts[item_id] = text
    ledger["items"].sort(key=_number)
    return whole


def _without_settled(
    whole: Mapping[str, Any], parts: Sequence[Mapping[str, Any]], index: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """The ledger payload to store when ``parts`` (listed by ``index``) hold the rest."""
    closed, events = _settled(parts)
    artifacts = dict(whole.get("items") or {})
    kept = []
    for item in whole["ledger"]["items"]:
        item_id = item["id"]
        text = artifacts.get(item_id)
        if closed.get(item_id) == (item, text):
            artifacts.pop(item_id, None)
            continue
        stored = dict(item)
        older = events.get(item_id)
        if older and item["history"][: len(older)] == older:
            stored["history"] = item["history"][len(older) :]
            stored[EVENTS_MOVED] = len(older)
        if text is not None and text == _derived(item):
            artifacts.pop(item_id)
        kept.append(stored)
    ledger = {**whole["ledger"], "items": kept, INDEX: [dict(e) for e in index]}
    return {**whole, "ledger": ledger, "items": artifacts}


def _movable(
    whole: Mapping[str, Any], stored: Mapping[str, Any]
) -> list[tuple[dict[str, Any], str | None]]:
    """What ``stored`` still holds and could let go: (history entry, artifact) per item."""
    full = {item["id"]: item for item in whole["ledger"]["items"]}
    artifacts = whole.get("items") or {}
    out: list[tuple[dict[str, Any], str | None]] = []
    for item in stored["ledger"]["items"]:
        if item.get("state") in CLOSED:
            out.append((full[item["id"]], artifacts.get(item["id"])))
        elif len(item["history"]) > EVENTS_KEPT:
            out.append(
                (
                    {
                        "id": item["id"],
                        "kind": item["kind"],
                        "state": item["state"],
                        "authorization": {"status": item["authorization"]["status"]},
                        "dispatches": [],
                        "history": item["history"][:-EVENTS_KEPT],
                        PART: EVENTS_PART,
                    },
                    None,
                )
            )
    return out


def _record(
    whole: Mapping[str, Any], entries: Sequence[tuple[dict[str, Any], str | None]]
) -> dict[str, Any]:
    ledger = whole["ledger"]
    return {
        "kind": whole["kind"],
        "grants_permission": False,
        "campaign": whole["campaign"],
        "ledger": {
            "schema": ledger["schema"],
            "campaign": ledger["campaign"],
            "owner_session": ledger["owner_session"],
            "next_id": max(_number(item) for item, _text in entries) + 1,
            "items": copy.deepcopy([item for item, _text in entries]),
        },
        "items": {item["id"]: text for item, text in entries if text is not None},
    }


def split(
    whole: Mapping[str, Any],
    index: Sequence[Mapping[str, Any]] = (),
    parts: Sequence[Mapping[str, Any]] = (),
) -> tuple[dict[str, Any], list[tuple[str, dict[str, Any]]]]:
    """(the ledger payload to store, the new history records to write first).

    ``index`` and ``parts`` are the history records the ledger already lists and their content.
    A ledger that never grew past ``MOVE_ABOVE_BYTES`` is stored exactly as it was.
    """
    if not index and payload_bytes(whole) <= MOVE_ABOVE_BYTES:
        return dict(whole), []
    stored = _without_settled(whole, parts, index)
    size = payload_bytes(stored)
    movable = _movable(whole, stored)
    enough = MOVE_AT_LEAST_BYTES_WHEN_LARGE if size > WARN_BYTES else MOVE_AT_LEAST_BYTES
    if size <= MOVE_ABOVE_BYTES or payload_bytes(movable) < enough:
        return (stored if index else dict(whole)), []
    groups: list[list[tuple[dict[str, Any], str | None]]] = [[]]
    filled = 0
    for entry in movable:
        weight = payload_bytes(entry)
        if groups[-1] and filled + weight > RECORD_BYTES:
            groups.append([])
            filled = 0
        groups[-1].append(entry)
        filled += weight
    new = []
    listed = [dict(e) for e in index]
    for group in groups:
        record = _record(whole, group)
        content = digest(record)
        new.append((OBJECT_PREFIX + content[:32], record))
        listed.append(
            {
                "object": OBJECT_PREFIX + content[:32],
                "digest": content,
                "closed": [i["id"] for i, _text in group if i.get(PART) != EVENTS_PART],
            }
        )
    return _without_settled(whole, [*parts, *(r for _object, r in new)], listed), new


def require_writable(payload: Mapping[str, Any], what: str) -> None:
    """Refuse, before anything is sent, a payload Gate would refuse."""
    size = payload_bytes(payload)
    if size > LIMIT_BYTES:
        raise LedgerHistoryError(
            f"LEDGER_TOO_LARGE: {what} would be {size} bytes, over the limit of {LIMIT_BYTES}; "
            "nothing was written. Close, cancel or shorten open items"
        )


def size_notice(payload: Mapping[str, Any]) -> str | None:
    """One line when the stored ledger payload is getting near the limit, else None."""
    size = payload_bytes(payload)
    if size <= WARN_BYTES:
        return None
    items = payload["ledger"]["items"]
    still_open = sum(1 for i in items if i.get("state") not in CLOSED)
    return (
        f"LEDGER_SIZE_WARNING: the ledger of {payload.get('campaign')} is {size} bytes, "
        f"{size * 100 // LIMIT_BYTES}% of the {LIMIT_BYTES} State can store, with {still_open} "
        "open items. Settled items move to history with the next ledger change; if this line "
        "stays, close or cancel open items"
    )
