"""``feed --reconcile`` against the real engine on a real graph (CG-FEED-WITHDRAWAL).

Real: Cognitive.Engine.Graphs' lowering, its ``sync`` and ``match`` handlers, its ``l9-ops`` pack
and Neo4j. Not real: Gate, and the packets, which are that repository's synthetic ones.

Skipped unless ``L9_CEG_CHECKOUT`` names a checkout with its own ``.venv``: the engine's locked
environment and a Neo4j Enterprise container are not part of this repository, and no pull-request
check here has them. Remove the skip once a runner holds both. To run it (about one minute)::

    (cd CEG && uv sync --frozen --all-groups)
    uv pip install --python CEG/.venv pytest==9.1.1  # Core supplies pytest there
    L9_CEG_CHECKOUT=CEG .venv/bin/python -m pytest tests/ops/autonomy/test_topology_ceg_on_neo4j.py

The pack is the checkout's own design pack. Put another revision in its place to prove that one:
on 0.8.0, which production runs, the three tests that read a fact's status or a row's age fail,
because that pack declares neither.

``test_topology_ceg_reconcile.py`` covers the same rules with a fake graph, in every run.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import planner_ceg  # noqa: E402
import topology_ceg  # noqa: E402

CHECKOUT = os.environ.get("L9_CEG_CHECKOUT", "")
pytestmark = [
    pytest.mark.skipif(not CHECKOUT, reason="L9_CEG_CHECKOUT names no CEG checkout"),
    pytest.mark.timeout(900),
]

ALPHA, BETA = "repo:synthetic-org/alpha", "repo:synthetic-org/beta"
CMD, ROUTE = "capability:command:" + "1" * 64, "capability:http-route:" + "2" * 64
EXPORT = "capability:library-export:" + "4" * 64


class Graph:
    """The engine in its own process. Also the port the feed speaks to."""

    def __init__(self, checkout: Path, log: Path) -> None:
        server = Path(__file__).with_name("ceg_graph_server.py")
        self.log = log.open("w")
        self.process = subprocess.Popen(
            [str(checkout / ".venv/bin/python"), str(server)],
            cwd=checkout,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
        )
        #: Calls left until the port fails once, as a lost connection would.
        self.fail_after: int | None = None
        self.calls = 0
        assert self._answer() == "ready"

    def _answer(self) -> Any:
        assert self.process.stdout is not None
        line = self.process.stdout.readline()
        assert line, f"the engine stopped: see {self.log.name}"
        answer = json.loads(line)
        if "error" in answer:
            raise planner_ceg.CegFailure(answer["error"], answer["message"])
        return answer["ok"]

    def do(self, what: str, *given: Any) -> Any:
        assert self.process.stdin is not None
        print(json.dumps({"do": what, "with": given}), file=self.process.stdin, flush=True)
        return self._answer()

    def call(self, action: str, payload: dict[str, Any]) -> Any:
        if self.fail_after is not None:
            if self.fail_after == 0:
                self.fail_after = None
                raise TimeoutError
            self.fail_after -= 1
        self.calls += 1
        return self.do("call", action, payload)

    def live(self) -> dict[str, Any]:
        """Evidence of the relations that no withdrawal has ended."""
        return {
            ref: edge
            for ref, edge in self.do("stored").items()
            if "evidence_ref" in edge and not edge.get("_withdrawn")
        }


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Graph]:
    graph = Graph(Path(CHECKOUT).resolve(), tmp_path_factory.mktemp("engine") / "log")
    yield graph
    assert graph.process.stdin is not None
    graph.process.stdin.close()
    graph.process.wait(timeout=60)


@pytest.fixture
def graph(engine: Graph) -> Graph:
    engine.fail_after = None
    engine.do("empty")
    engine.do("flags", True)
    return engine


Load = dict[str, dict[str, Any]]


def load(day: int, **alpha: Any) -> Load:
    """One publication. Alpha always provides the command and uses beta at line 3."""
    first = {"provides": [CMD], "refers_to_beta_at": [3], "seed": f"alpha-{day}", **alpha}
    return {ALPHA: first, BETA: {"provides": [CMD], "seed": f"beta-{day}"}}


class Feed:
    """``topology_ceg.feed`` with its own code throughout; only what it fetches is supplied."""

    def __init__(self, graph: Graph, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.graph, self.root, self.runs = graph, root, 0
        self.packets: tuple[int, Load] = (0, {})
        monkeypatch.setattr(topology_ceg, "write_index", self._index)
        monkeypatch.setattr(topology_ceg.topology_query, "_publishing_runs", list)
        for name in ("send", "send_reconciled", "verify"):
            monkeypatch.setattr(topology_ceg, name, self._through(getattr(topology_ceg, name)))

    def _through(self, whole: Any) -> Any:
        def through(*given: Any, **named: Any) -> Any:
            # ``feed`` passes its own port explicitly; the real graph stands in for it.
            given = given[:1] + given[2:] if len(given) > 1 and callable(given[1]) else given
            return whole(*given, lambda: self.graph, **named)

        return through

    def _index(self, out: Path) -> dict[str, Any]:
        rows = self.graph.do("packets", str(out.parent / "packets"), *self.packets)
        out.write_text("".join(json.dumps(row) + "\n" for row in rows), "utf-8")
        return {"units": len(rows), "bundle_root": str(out.parent / "packets")}

    def __call__(
        self, day: int, packets: Load, *, live: bool = True, **how: Any
    ) -> tuple[dict[str, Any], Path]:
        """One run in a work directory of its own; its document and its run directory."""
        self.runs += 1
        work = self.root / f"work-{self.runs}"
        self.packets = (day, packets)
        noon = datetime(2026, 12, day, 12, tzinfo=UTC)  # the packets are of that midnight
        reconcile = topology_ceg.Reconcile("staging", **how) if how else None
        document = topology_ceg.feed(
            Path(CHECKOUT), work, live=live, now=lambda: noon, reconcile=reconcile
        )
        return document, work / "run"

    def again(self, run: Path) -> dict[str, Any]:
        return dict(topology_ceg.send_reconciled(run, "staging", live=True))


@pytest.fixture
def feed(graph: Graph, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Feed:
    return Feed(graph, tmp_path, monkeypatch)


def lines(run: Path, name: str) -> list[dict[str, Any]]:
    text = (run / f"{name}.jsonl").read_text("utf-8")
    return [json.loads(line) for line in text.splitlines()[1:]]


def evidence(run: Path) -> set[str]:
    """What a run states: the evidence of each of its relations."""
    return {
        row["evidence_ref"]
        for payload in lines(run, "batches")
        if payload["entity_type"] in topology_ceg.RELATIONS
        for row in payload["batch"]
    }


def answers(graph: Graph) -> dict[str, Any]:
    """What a session reads, without the evidence each fact rests on."""
    out: dict[str, Any] = {}
    keys = ("repository_id", "score", "dimension_scores", "revision", "fact_status")
    for kind in ("command", "http-route", "library-export"):
        told = topology_ceg.ask(kind, lambda: graph)
        assert told["status"] == "OK"
        out[kind] = [{key: row[key] for key in keys} for row in told["providers"]]
    told = topology_ceg.dependents("synthetic-org/beta", lambda: graph, dict)
    assert told["status"] == "OK"
    out["dependents"] = {
        name: [(row["at"], row["kind"], row["fact_status"]) for row in rows]
        for name, rows in told["dependents"].items()
    }
    return out


def test_three_runs_end_the_older_sets_and_keep_every_answer(feed: Feed, graph: Graph) -> None:
    sizes, told = [], []
    how: dict[str, Any] = {"empty_graph": True}
    for day in (10, 11, 12):
        document, run = feed(day, load(day), **how)
        assert (document["status"], document["state"]) == ("OK", "complete"), document
        how = {"previous": run}
        sizes.append(len(graph.live()))
        told.append(answers(graph))
    assert sizes[0] == sizes[1] == sizes[2] > 0
    assert told[0] == told[1] == told[2]
    assert set(graph.live()) == evidence(run)  # every live relation names the newest packet

    # The same publication again, lowered after the finished run: nothing is new, nothing ends.
    settled = graph.do("stored")
    document, _ = feed(12, load(12), previous=run)
    assert (document["status"], document["created"], document["withdrawn"]) == ("OK", 0, 0)
    assert graph.do("stored") == settled
    # The run itself sent again.
    again = feed.again(run)
    assert (again["status"], again["withdrawn"]) == ("OK", 0)
    assert graph.do("stored") == settled


@pytest.mark.parametrize("flags", [False, True])
def test_a_plain_run_sent_again_is_whole_and_creates_nothing(
    feed: Feed, graph: Graph, flags: bool
) -> None:
    """Every row of both loads is accounted for by CEG's own counts, in both forms of its answer."""
    graph.do("flags", flags)
    first, run = feed(10, load(10))
    settled = graph.do("stored")
    again = topology_ceg.send(run, live=True)
    assert (first["status"], again["status"]) == ("OK", "OK"), (first, again)
    assert (first["created"], again["not_applied"]) == (len(graph.live()), {})
    assert first["accepted_rows"] == sum(first["rows"].values())
    for part in again["accepted"]:
        assert part["synced_count"] == part["rows"], part
        if part["entity_type"] in topology_ceg.RELATIONS:
            assert (part["created_count"], part["replayed_count"]) == (0, part["rows"]), part
        else:
            assert part.get("stale_count", 0) == 0, part
    assert graph.do("stored") == settled


def test_a_node_row_that_ceg_does_not_store_makes_the_run_red(feed: Feed, graph: Graph) -> None:
    """CEG says ``success`` both times; only its counts tell."""
    _, first = feed(10, load(10), empty_graph=True)
    _, second = feed(11, load(11), previous=first)
    settled = graph.do("stored")
    older = feed.again(first)
    assert (older["status"], older["next"]) == ("INCOMPLETE", topology_ceg.LOWER_AGAIN)
    nodes = [p for p in lines(first, "batches") if p["entity_type"] not in topology_ceg.RELATIONS]
    assert [(lost["entity_type"], lost["reasons"]) for lost in older["not_stored"]] == [
        (payload["entity_type"], {topology_ceg.OLDER: len(payload["batch"])}) for payload in nodes
    ]
    said = json.loads((first / topology_ceg.OLDER_FILE).read_text("utf-8"))
    ids = topology_ceg.NODE_IDS
    assert {row["id"] for row in said["rows"]} == {
        row[ids[payload["entity_type"]]] for payload in nodes for row in payload["batch"]
    }
    assert graph.do("stored") == settled
    assert feed.again(second)["status"] == "OK"


def test_a_shared_capability_that_the_newer_packet_drops_is_named(feed: Feed, graph: Graph) -> None:
    """The known false alarm: the newest evidence of all, and still one row older than stored.

    Both provide the command. Alpha publishes again without it, so its row takes beta's time."""
    beta = {"provides": [CMD], "day": 10, "seed": "beta"}
    for seed in range(20):  # the row takes the time of the first packet by digest: make it alpha's
        both = {ALPHA: {"provides": [CMD, ROUTE], "seed": f"alpha-{seed}"}, BETA: beta}
        _, run = feed(11, both, live=False, empty_graph=True)
        if (
            command_row(run)["sync_version"]
            > command_row(run, "provides", BETA)["evidence_version"]
        ):
            break
    assert feed.again(run)["status"] == "OK"
    without = {ALPHA: {"provides": [ROUTE], "seed": "alpha"}, BETA: beta}
    document, later = feed(12, without, previous=run)
    assert (document["status"], document["stopped_at"]) == ("INCOMPLETE", "send"), document
    assert [lost["reasons"] for lost in document["not_stored"]] == [{topology_ceg.OLDER: 1}]
    # The relations are right all the same: alpha's is ended, and every one of this run holds.
    assert set(graph.live()) == evidence(later)
    told = topology_ceg.ask("command", lambda: graph)
    assert [(r["repository_id"], r["fact_status"]) for r in told["providers"]] == [
        (BETA, "confirmed")
    ]
    assert [row["repository_id"] for row in told["retired"]] == [ALPHA]
    said = json.loads((later / topology_ceg.OLDER_FILE).read_text("utf-8"))
    assert [row["id"] for row in said["rows"]] == [CMD]
    assert CMD not in json.dumps(document)


def command_row(run: Path, entity: str = "capabilities", source: str | None = None) -> Any:
    """The row of the command capability in a run, or the relation by which ``source`` has it."""
    return next(
        row
        for payload in lines(run, "batches")
        if payload["entity_type"] == entity
        for row in payload["batch"]
        if CMD in (row.get("capability_id"), row.get("to_id")) and row.get("from_id") == source
    )


def test_an_interrupted_run_is_repaired_by_sending_it_again(feed: Feed, graph: Graph) -> None:
    """Stopped before every one of its requests, and the next run is refused until it is whole."""
    _, first = feed(10, load(10, provides=[CMD, ROUTE]), empty_graph=True)
    document, second = feed(11, load(11), previous=first)
    assert document["facts"]["retired"] == 1  # the route: a complete newer reading lacks it
    assert document["status"] == "OK"
    settled = graph.do("stored")
    requests = len(lines(second, "batches")) + len(lines(second, "withdrawals"))

    for stop in range(requests):
        graph.do("empty")
        assert feed.again(first)["status"] == "OK"
        graph.fail_after = stop
        document, run = feed(11, load(11), previous=first)
        assert (document["status"], document["stopped_at"]) == ("CEG_UNAVAILABLE", "send"), stop
        assert document["state"] == "sending", stop
        held = graph.do("stored")
        refused, _ = feed(12, load(12), previous=run)
        assert (refused["status"], refused["stopped_at"]) == ("REFUSED", "earlier run")
        assert "send that run again" in refused["detail"]
        assert graph.do("stored") == held  # refused before anything was sent
        assert feed.again(run)["state"] == "complete"
        assert graph.do("stored") == settled, stop
    document, _ = feed(12, load(12), previous=run)
    assert document["status"] == "OK"


def test_all_sets_of_plain_runs_are_ended_at_the_first_use(feed: Feed, graph: Graph) -> None:
    graph.do("flags", False)  # as every environment stands today
    sent = []
    for day, more in ((10, {"provides": [CMD, ROUTE]}), (11, {"provides": [CMD, EXPORT]})):
        document, run = feed(day, load(day, **more))
        assert document["status"] == "OK"
        sent.append(run)
    both = evidence(sent[0]) | evidence(sent[1])
    assert len(both) == len(evidence(sent[0])) + len(evidence(sent[1]))  # two whole sets
    assert set(graph.live()) == both
    graph.do("flags", True)
    told = answers(graph)

    document, run = feed(12, load(12, provides=[CMD, EXPORT]), sent=tuple(sent))
    assert (document["status"], document["state"]) == ("OK", "complete"), document
    live = graph.live()
    # Both sets are ended. The route, which only the first one states, stays and is not confirmed:
    # a plain run recorded no coverage, so its absence is no evidence that it ended.
    (left,) = set(live) - evidence(run)
    assert live[left]["type"] == "PROVIDES" and live[left]["_object_ref"] == ROUTE
    assert document["facts"]["retired"] == 0
    after = answers(graph)
    assert after == told
    assert [row["fact_status"] for row in after["http-route"]] == ["unconfirmed"]


def test_a_set_that_is_not_named_stays_live(feed: Feed, graph: Graph) -> None:
    """Why ``--sent`` must name all of them: only the newest named leaves the older one behind."""
    graph.do("flags", False)
    (_, first), (_, second) = feed(10, load(10)), feed(11, load(11))
    graph.do("flags", True)
    _, run = feed(12, load(12), sent=(second,))
    assert set(graph.live()) == evidence(first) | evidence(run)
    # Named afterwards, with the run already sent, it ends.
    document, newest = feed(13, load(13), sent=(first, run))
    assert document["status"] == "OK"
    assert set(graph.live()) == evidence(newest)


def test_a_run_that_the_graph_never_received_is_not_ended_silently(
    feed: Feed, graph: Graph
) -> None:
    _, never = feed(10, load(10), live=False, empty_graph=True)
    document, run = feed(11, load(11), sent=(never,))
    assert (document["status"], document["state"]) == ("INCOMPLETE", "sending")
    assert set(document["not_applied"]) == {"withdrawal_evidence_not_found"}
    document, _ = feed(12, load(12), sent=(run,))
    assert document["status"] == "OK"


def test_ceg_with_the_flags_off_refuses_and_nothing_is_marked(feed: Feed, graph: Graph) -> None:
    graph.do("flags", False)
    document, _ = feed(10, load(10), empty_graph=True)
    assert (document["status"], document["state"]) == ("REFUSED", "sending")
