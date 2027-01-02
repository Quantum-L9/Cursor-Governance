"""Every row the feed sends is accounted for by CEG's answer (FEED-ROW-COUNT).

CEG answers ``success`` for a batch of which it stored only a part, so each test changes what one
entity type's answer counts and keeps that status. The forms are those of Cognitive.Engine.Graphs
``docs/contracts/HANDLER_PAYLOADS.md``; ``test_topology_ceg_on_neo4j.py`` has the real ones.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
for _path in (str(REPO / "ops" / "autonomy"), str(Path(__file__).parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import planner_ceg  # noqa: E402
import topology_ceg  # noqa: E402
from test_topology_ceg import FakeCeg, batches, write_run  # noqa: E402
from test_topology_ceg_reconcile import Feed, first_then, state  # noqa: E402

NODES = topology_ceg.ENTITIES[:3]


class Counting(FakeCeg):
    """The fake graph with the count that CEG puts into every answer."""

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action != "sync":
            return super().call(action, payload)
        whole = {"status": "success", "synced_count": len(payload["batch"])}
        if payload["entity_type"] == "references":  # no relation of these runs names one
            self.calls.append((action, payload))
            return whole
        return whole | super().call(action, payload)


REFUSED_ROW = {"id": "a", "outcome": "refused", "reason": "unknown_writer", "stored_version": None}
STALE_ROW = {"id": "a", "outcome": "stale", "reason": "stale_sync_version", "stored_version": 9}
OLDER, UNACCOUNTED = "older than what is stored", "the answer's counts do not add up"


class Changed(Counting):
    """CEG with one entity type's answer changed. Its status stays ``success``, as CEG's does."""

    def __init__(self, entity: str, **answer: Any) -> None:
        super().__init__()
        self.entity, self.answer = entity, answer

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        answer = super().call(action, payload)
        if action == "sync" and payload["entity_type"] == self.entity:
            answer = {k: v for k, v in (answer | self.answer).items() if v is not None}
        return answer


@pytest.mark.parametrize("entity", NODES)
@pytest.mark.parametrize(
    ("answer", "reason", "count"),
    [
        ({"synced_count": 1, "rejected_count": 1}, "rejected by validation", 1),
        ({"status": "all_rejected", "synced_count": 0, "rejected_count": 2}, "rejected by", 2),
        # CEG counts the row it did not store as synced: the sum alone would look right.
        ({"synced_count": 2, "unmatched_count": 1}, "naming no stored node", 1),
        ({"synced_count": 1, "unmatched_count": 1}, "naming no stored node", 1),
        ({"synced_count": 1, "stale_count": 1}, OLDER, 1),
        ({"synced_count": 1}, UNACCOUNTED, 1),
        ({"synced_count": 1, "stale_count": 0}, UNACCOUNTED, 1),
        ({"synced_count": 3}, UNACCOUNTED, 1),
        ({"taxonomy_unlinked": {"PART_OF": 2}}, "without a taxonomy link", 2),
        ({"taxonomy_unlinked_unavailable": True}, "could not check their taxonomy links", 2),
        # The two-writer form: the refused row stands in ``rows`` only.
        ({"synced_count": 1, "stale_count": 0, "rows": [REFUSED_ROW]}, "answered with refused", 1),
        ({"synced_count": 1, "stale_count": 1, "rows": [STALE_ROW]}, OLDER, 1),
        ({"synced_count": 2, "stale_count": 0, "rows": [STALE_ROW]}, OLDER, 1),
    ],
)
def test_a_node_row_that_is_not_stored_is_named_and_the_rest_is_sent(
    tmp_path: Path, entity: str, answer: dict[str, Any], reason: str, count: int
) -> None:
    ceg = Changed(entity, **answer)
    out = topology_ceg.send(write_run(tmp_path, with_references()), lambda: ceg, live=True)
    assert out["status"] == "INCOMPLETE"
    assert out["detail"].startswith(f"{entity}: of 2 rows {count} ")
    (lost,) = out["not_stored"]
    assert (lost["entity_type"], lost["rows"]) == (entity, 2)
    assert [n for said, n in lost["reasons"].items() if reason in said] == [count]
    sent = [payload["entity_type"] for payload in with_references()]
    assert [part["entity_type"] for part in out["accepted"]] == [e for e in sent if e != entity]
    assert len(ceg.edges) == 4


def with_references() -> list[dict[str, Any]]:
    nodes, edges = batches()[:2], batches()[2:]
    rows = [{"reference_id": "r1"}, {"reference_id": "r2"}]
    return [*nodes, {"entity_type": "references", "batch": rows}, *edges]


@pytest.mark.parametrize("entity", [*NODES, "provides"])
@pytest.mark.parametrize("count", [None, "2", True, -1, 2.0])
def test_an_answer_without_a_usable_count_is_a_failure(
    tmp_path: Path, entity: str, count: Any
) -> None:
    ceg = Changed(entity, synced_count=count)
    out = topology_ceg.send(write_run(tmp_path, with_references()), lambda: ceg, live=True)
    assert out["status"] == "CEG_UNAVAILABLE"
    assert out["detail"] == f"{entity}: UNEXPECTED_ANSWER: an answer without a usable synced_count"


@pytest.mark.parametrize("rows", [[{}], ["refused"], 3, [{"outcome": "a sentence of CEG"}]])
def test_row_outcomes_that_cannot_be_read_are_a_failure(tmp_path: Path, rows: Any) -> None:
    ceg = Changed("repositories", stale_count=0, rows=rows)
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert (out["status"], out["accepted"]) == ("CEG_UNAVAILABLE", [])


@pytest.mark.parametrize(
    "answer",
    [
        {},  # the plain form
        {"stale_count": 0},  # with the stale-row guard on
        {"stale_count": 0, "rows": [], "rows_truncated": False, "ack_schema": "l9.ceg.sync-ack/v1"},
    ],
)
def test_every_form_of_a_whole_batch_is_accepted_with_its_counts(
    tmp_path: Path, answer: dict[str, Any]
) -> None:
    dropped = {"undeclared_properties": {"new_field": 2}}  # the rows are stored without it
    ceg = Changed("repositories", **answer, **dropped)
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert (out["status"], out["not_applied"]) == ("OK", {}) and "not_stored" not in out
    counts = {name: n for name, n in answer.items() if name == "stale_count"}
    whole = {"entity_type": "repositories", "rows": 2, "synced_count": 2, **counts, **dropped}
    assert out["accepted"][0] == whole
    provided = {"rows": 3, "synced_count": 3, "created_count": 3, "replayed_count": 0}
    assert out["accepted"][2] == {"entity_type": "provides", **provided}


@pytest.mark.parametrize(
    "answer",
    [{"synced_count": 2}, {"created_count": 2}, {"created_count": 3, "replayed_count": 1}],
)
def test_a_relation_that_is_not_accounted_for_makes_the_run_red(
    tmp_path: Path, answer: dict[str, Any]
) -> None:
    ceg = Changed("provides", **answer)
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    (lost,) = out["not_stored"]
    assert (out["status"], lost["entity_type"]) == ("INCOMPLETE", "provides")
    assert list(lost["reasons"].values()) == [1]


def test_a_run_that_fails_later_still_says_what_was_not_stored(tmp_path: Path) -> None:
    ceg = Changed("repositories", synced_count=1)
    ceg.fail = {"provides": planner_ceg.CegFailure("ValidationError", "missing endpoint")}
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert (out["status"], out["detail"][:9]) == ("REFUSED", "provides:")
    assert [lost["entity_type"] for lost in out["not_stored"]] == ["repositories"]


@pytest.mark.parametrize("name", ["created_count", "replayed_count"])
def test_a_relation_answer_without_its_counts_is_a_failure(tmp_path: Path, name: str) -> None:
    ceg = Changed("provides", **{name: None})
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert (out["status"], len(out["accepted"])) == ("CEG_UNAVAILABLE", 2)


def test_one_evidence_sent_twice_is_one_relation(tmp_path: Path) -> None:
    """CEG counts relations per evidence, and ``synced_count`` per row."""
    payloads = batches()
    payloads[2]["batch"].append(payloads[2]["batch"][0])
    ceg = Changed("provides", created_count=3, replayed_count=0)
    out = topology_ceg.send(write_run(tmp_path, payloads), lambda: ceg, live=True)
    assert (out["status"], out["accepted"][2]["synced_count"]) == ("OK", 4)


def test_a_plain_run_reads_the_row_outcomes_that_ceg_sends(tmp_path: Path) -> None:
    """With withdrawals on in CEG, a relation that stays ended is answered, not refused."""
    held = [{"outcome": "created"}, {"outcome": "replayed"}]
    ended = Changed("provides", relationship_rows=[*held, {"outcome": "assertion_not_newer"}])
    run = write_run(tmp_path)
    out = topology_ceg.send(run, lambda: ended, live=True)
    assert (out["status"], out["not_applied"]) == ("INCOMPLETE", {"assertion_not_newer": 1})
    assert len(out["accepted"]) == 4  # the other relations are still sent
    whole = Changed("provides", relationship_rows=[*held, {"outcome": "reinstated"}])
    assert topology_ceg.send(run, lambda: whole, live=True)["status"] == "OK"
    short = Changed("provides", relationship_rows=held)
    assert topology_ceg.send(run, lambda: short, live=True)["status"] == "CEG_UNAVAILABLE"


class Older(Counting):
    """CEG with some rows stored newer: it counts them, in every batch they are in."""

    def __init__(self, *names: str) -> None:
        super().__init__()
        self.names = names

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        answer = super().call(action, payload)
        if action == "sync" and payload["entity_type"] == "references":
            older = sum(row["reference_id"] in self.names for row in payload["batch"])
            answer |= {"synced_count": len(payload["batch"]) - older, "stale_count": older}
        return answer


def many_references(count: int) -> list[dict[str, Any]]:
    payloads = with_references()
    payloads[2]["batch"] = [
        {"reference_id": f"r{i}", "repository_id": "never", "sync_version": i} for i in range(count)
    ]
    return payloads


@pytest.mark.parametrize("names", [("r0",), ("r199",), ("r7", "r8", "r150"), ()])
def test_rows_older_than_what_is_stored_are_named_in_the_run_directory(
    tmp_path: Path, names: tuple[str, ...]
) -> None:
    names = names or tuple(f"r{i}" for i in range(200))
    run = write_run(tmp_path, many_references(200))
    out = topology_ceg.send(run, lambda: Older(*names), live=True)
    said = json.loads((run / topology_ceg.OLDER_FILE).read_text("utf-8"))
    assert said["count"] == len(names)
    assert {row["entity_type"] for row in said["rows"]} == {"references"}
    assert {row["id"] for row in said["rows"]} == set(names)
    assert all(row["id"] == f"r{row['sync_version']}" for row in said["rows"])
    assert out["detail"] == (
        f"references: of 200 rows {len(names)} {OLDER};"
        f" older.json in the run directory names {len(names)} of these {len(names)}"
    )
    assert topology_ceg.send(run, Counting, live=True)["status"] == "OK"
    assert not (run / topology_ceg.OLDER_FILE).exists()


def test_the_search_for_older_rows_is_bounded_and_hides_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = write_run(tmp_path, many_references(200))
    every_second = Older(*(f"r{i}" for i in range(0, 200, 2)))
    out = topology_ceg.send(run, lambda: every_second, live=True)
    asked = [p for _, p in every_second.calls if p["entity_type"] == "references"]
    assert len(asked) == 1 + topology_ceg.MAX_LOOKUPS
    said = json.loads((run / topology_ceg.OLDER_FILE).read_text("utf-8"))
    assert (said["count"], out["not_stored"][0]["reasons"]) == (100, {OLDER: 100})
    assert 0 < len(said["rows"]) < 100
    assert f"names {len(said['rows'])} of these 100" in out["detail"]

    lost = Older("r3")
    whole = lost.call

    def call(action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if payload["entity_type"] == "references" and len(payload["batch"]) < 200:
            raise TimeoutError
        return whole(action, payload)

    monkeypatch.setattr(lost, "call", call)
    out = topology_ceg.send(run, lambda: lost, live=True)
    assert (out["status"], out["not_stored"][0]["reasons"]) == ("INCOMPLETE", {OLDER: 1})
    assert "names 0 of these 1" in out["detail"]


def test_a_refresh_with_a_lost_row_is_red_and_says_which_kind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def lowered(_ceg: Path, work: Path, _root: str) -> Path:
        (work / "run").mkdir()
        return write_run(work / "run")

    index = {"units": 13, "bundle_root": "/packets"}
    ceg = Changed("capabilities", synced_count=1, stale_count=1)
    monkeypatch.setattr(topology_ceg, "write_index", lambda _out: index)
    monkeypatch.setattr(topology_ceg, "lower", lowered)
    monkeypatch.setattr(topology_ceg, "feed_port", lambda: ceg)
    send = topology_ceg.send
    monkeypatch.setattr(topology_ceg, "send", lambda run, **how: send(run, lambda: ceg, **how))
    noon = datetime(2026, 12, 30, 12, tzinfo=UTC)
    out = topology_ceg.feed(tmp_path, tmp_path / "work", live=True, now=lambda: noon)
    assert (out["status"], out["stopped_at"]) == ("INCOMPLETE", "send")
    assert topology_ceg._EXIT[out["status"]] == 3
    (lost,) = out["not_stored"]
    assert (lost["entity_type"], lost["reasons"]) == ("capabilities", {OLDER: 1})
    assert out["accepted_rows"] == 6  # all but the two of that batch
    named = (tmp_path / "work" / "run" / topology_ceg.OLDER_FILE).read_text("utf-8")
    assert "capability:" in named and "capability:" not in json.dumps(out)


# --------------------------------------------------------------------------- a reconciled run


@pytest.fixture
def reconciled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Feed:
    return Feed(tmp_path, monkeypatch)


def answer_with(feed: Feed, monkeypatch: pytest.MonkeyPatch, entity: str, **counts: Any) -> None:
    """``counts`` in every answer for one entity type; None leaves a count out."""
    whole = feed.ceg.call

    def call(action: str, payload: dict[str, Any]) -> dict[str, Any]:
        answer = whole(action, payload)
        if action == "sync" and payload["entity_type"] == entity:
            answer = {k: v for k, v in (answer | counts).items() if v is not None}
        return answer

    monkeypatch.setattr(feed.ceg, "call", call)


@pytest.mark.parametrize("entity", ["repositories", "capabilities"])
@pytest.mark.parametrize(
    ("counts", "reason", "then"),
    [
        ({"stale_count": 1}, topology_ceg.OLDER, topology_ceg.LOWER_AGAIN),
        ({"stale_count": 0}, topology_ceg.UNACCOUNTED, topology_ceg.SEND_AGAIN),
        ({"rejected_count": 1}, topology_ceg.REJECTED, topology_ceg.SEND_AGAIN),
    ],
)
def test_a_reconciled_run_sends_the_rest_and_stays_open(
    reconciled: Feed,
    monkeypatch: pytest.MonkeyPatch,
    entity: str,
    counts: dict[str, int],
    reason: str,
    then: str,
) -> None:
    previous = first_then(reconciled)
    sent = 2 if entity == "repositories" else 1
    with monkeypatch.context() as changed:
        answer_with(reconciled, changed, entity, synced_count=sent - 1, **counts)
        document, run = reconciled("two", previous=previous)
    assert (document["status"], document["stopped_at"]) == ("INCOMPLETE", "send")
    assert {lost["entity_type"] for lost in document["not_stored"]} == {entity}
    assert all(lost["reasons"] == {reason: 1} for lost in document["not_stored"])
    # The rest is sent all the same: what this run states holds, and what it ends has ended.
    assert (document["created"], document["withdrawn"]) == (2, 2)
    live = {ref.split(":", 1)[0] for ref, holds in reconciled.ceg.live.items() if holds}
    assert live == {"30"}
    assert (state(run), document["next"]) == ("sending", then)
    assert topology_ceg.send_reconciled(run, "staging", live=True)["state"] == "complete"


@pytest.mark.parametrize("entity", ["repositories", "capabilities", "provides"])
def test_a_reconciled_answer_without_its_count_is_no_acceptance(
    reconciled: Feed, monkeypatch: pytest.MonkeyPatch, entity: str
) -> None:
    answer_with(reconciled, monkeypatch, entity, synced_count=None)
    document, run = reconciled("one", empty_graph=True)
    assert (document["status"], state(run)) == ("CEG_UNAVAILABLE", "sending")
