"""The Planner's CEG projection and frontier reading (STRATEGIC-PLANNER-ACTIVATION-01).

A fake port stands in for Gate and keeps what CEG's sync and match contracts keep: one edge per
``evidence_ref``, a refused batch when an endpoint is missing, and the pack's plan_leverage over
the stored edges. The real engine is exercised by Cognitive.Engine.Graphs
``tests/integration/test_l9_ops_strategic_projection.py``; neither is a live qualification.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_state_backend as backend  # noqa: E402
import planner_ceg  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402
import strategic_views  # noqa: E402
import test_strategic_views as sv  # noqa: E402

NAMESPACE = "quantum-l9"
KNOWN, UNKNOWN_REPO = "repo:Quantum-L9/l9-state", "repo:Quantum-L9/not-published"


def key(ref: str, revision: Any = None) -> str:
    """The key the fixture's node ``ref`` has in CEG."""
    doc = revision or plan()
    (node,) = [n for n in doc["nodes"] if n["ref"] == ref]
    return planner_ceg.node_key(doc["revision_ref"], node)


@pytest.fixture(autouse=True)
def _ruled_projection(monkeypatch: pytest.MonkeyPatch) -> None:
    """The projection as Foundation v3.64.0 declares it, whatever this checkout has bound."""
    graph, candidate = fx.ruled_schemas()
    ruled = {strategic_plan.GRAPH_SCHEMA: graph, strategic_plan.CANDIDATE_SCHEMA: candidate}
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: ruled[name])


def plan(**overrides: Any) -> dict[str, Any]:
    """The seven-views fixture with two targets that depend on repositories."""
    doc = sv.graph()
    doc["relations"] += [
        sv.rel("r:60", "depends_on", "t:01", KNOWN),
        sv.rel("r:61", "depends_on", "t:02", UNKNOWN_REPO),
    ]
    doc.update(overrides)
    return sv.bind(doc)


class FakeCeg:
    """CEG's sync and match contracts over plain dicts."""

    def __init__(self, *repositories: str, fail: dict[str, Exception] | None = None) -> None:
        self.known = set(repositories)
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, tuple[str, dict[str, Any]]] = {}
        self.fail = fail or {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, copy.deepcopy(payload)))
        entity = payload.get("entity_type", action)
        if entity in self.fail:
            raise self.fail[entity]
        return self._match(payload) if action == "match" else self._sync(entity, payload["batch"])

    def _sync(self, entity: str, batch: list[dict[str, Any]]) -> dict[str, Any]:
        if entity == "strategic-plan-revisions":
            self.known |= {row["plan_revision_ref"] for row in batch}
            return {"status": "success"}
        if entity == "strategic-nodes":
            self.nodes.update({row["strategic_node_id"]: dict(row) for row in batch})
            return {"status": "success"}
        ends = {row[key] for row in batch for key in ("from_id", "to_id")}
        missing = sorted(ends - self.known - set(self.nodes))
        if missing:
            raise planner_ceg.CegFailure("ValidationError", f"unknown {missing}; nothing written")
        new = [row for row in batch if row["evidence_ref"] not in self.edges]
        self.edges.update({row["evidence_ref"]: (entity, row) for row in new})
        created = len(new)
        return {
            "status": "success",
            "created_count": created,
            "replayed_count": len(batch) - created,
        }

    def _leverage(self, node_id: str) -> float:
        reliant = set()
        for entity, row in self.edges.values():
            if entity == "plan-depends-on" and row["to_id"] == node_id:
                reliant.add(row["from_id"])
            if entity == "enables" and row["from_id"] == node_id:
                reliant.add(row["to_id"])
            if entity == "enables-under" and row["to_id"] == node_id:
                reliant.add(row["from_id"])
        return len(reliant) / (len(reliant) + 2)

    def _match(self, payload: dict[str, Any]) -> dict[str, Any]:
        wanted = payload["query"]["plan_revision_ref"]
        rows = [
            {
                "candidate": dict(row),
                "score": self._leverage(ref) / 2,
                "dimension_scores": {"plan_leverage": self._leverage(ref)},
            }
            for ref, row in self.nodes.items()
            if row["plan_revision_ref"] == wanted
        ]
        return {"candidates": rows, "query_id": "q-1"}


def project(ceg: FakeCeg, revision: Any = None, **kwargs: Any) -> dict[str, Any]:
    verification = sv.verified(revision or plan())
    return planner_ceg.project(verification, lambda: ceg, namespace=NAMESPACE, **kwargs)


def frontier(ceg: FakeCeg, revision: Any = None) -> dict[str, Any]:
    verification = sv.verified(revision or plan())
    return planner_ceg.frontier(verification, lambda: ceg, namespace=NAMESPACE)


# --------------------------------------------------------------------------- admission


@pytest.mark.parametrize("run", [planner_ceg.project, planner_ceg.frontier])
@pytest.mark.parametrize("subject", [None, plan(), {"status": "VERIFIED", "revision": plan()}])
def test_nothing_but_an_in_process_verification_opens_a_port(run: Any, subject: Any) -> None:
    def never() -> Any:
        raise AssertionError("a port was opened for an unverified revision")

    with pytest.raises(strategic_views.ViewsRefused):
        run(subject, never, namespace=NAMESPACE)


def test_an_admission_that_names_no_record_is_refused() -> None:
    subject = sv.verified(plan(), manifest_record_id=None)
    with pytest.raises(strategic_views.ViewsRefused, match="MANIFEST_RECORD"):
        planner_ceg.project(subject, FakeCeg, namespace=NAMESPACE)


def test_the_cli_refuses_a_bundle_with_no_admitted_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: fx.ruled_authority())
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(fx.bundle([])), "utf-8")
    for command in ("project", "frontier"):
        assert planner_ceg.main([command, "--bundle", str(path)]) == 1
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "REFUSED" and "PROVEN_ABSENT" in out["reasons"][0]


# --------------------------------------------------------------------------- projection


def test_a_projection_replays_to_nothing_and_names_the_repository_ceg_does_not_hold() -> None:
    ceg = FakeCeg(KNOWN)
    first = project(ceg)
    assert first["status"] == "PARTIAL"
    assert [row["ref"] for row in first["unresolved_refs"]] == [UNKNOWN_REPO]
    assert first["created"] == len(ceg.edges) > 0 and first["replayed"] == 0
    before = copy.deepcopy((ceg.nodes, ceg.edges))
    second = project(ceg)
    assert (second["created"], second["replayed"]) == (0, first["created"])
    assert (ceg.nodes, ceg.edges) == before
    assert second["projection_digest"] == first["projection_digest"]


def test_every_row_says_where_it_came_from_and_what_kind_of_claim_it_is() -> None:
    ceg = FakeCeg(KNOWN, UNKNOWN_REPO)
    receipt = project(ceg)
    assert receipt["status"] == "OK"
    classes = {row["node_key"]: row["epistemic_class"] for row in ceg.nodes.values()}
    assert classes[key("h:1")] == "hypothesis" and classes[key("t:01")] == "strategic_intent"
    assert set(classes.values()) == {"hypothesis", "strategic_intent"}
    for _entity, row in ceg.edges.values():
        assert row["assertion_status"] == "reported", "a Plan relation is never an observation"
        assert row["source_ref"].startswith("memory:quantum-l9/mem:m2#")
        assert row["evidence_ref"].startswith("plan:l9@r2/")
    assert receipt["source"]["graph_digest"] == plan()["graph_digest"]
    # An external object the pack has no edge for is listed, never dropped.
    assert {row["ref"] for row in receipt["not_projected"]} == {"r:22", "r:52"}


def test_a_long_relation_ref_is_bounded_without_a_collision() -> None:
    revision = plan()
    revision["relations"] += [
        sv.rel("r:" + "x" * 300 + tail, "depends_on", "t:04", "t:01") for tail in "ab"
    ]
    ceg = FakeCeg(KNOWN, UNKNOWN_REPO)
    assert project(ceg, sv.bind(revision))["status"] == "OK"
    assert max(map(len, ceg.edges)) <= planner_ceg.MAX_EVIDENCE_REF
    assert len(ceg.edges) == sum(
        len(p["batch"]) for a, p in ceg.calls if "from_id" in p["batch"][0]
    )


def test_a_later_revision_leaves_the_earlier_one_addressable() -> None:
    ceg = FakeCeg(KNOWN, UNKNOWN_REPO)
    earlier = plan(revision_ref="plan:l9@r1", predecessor_revision_ref=None)
    del earlier["predecessor_revision_ref"]
    # The prior commitment that r2's r:52 supersedes is a node of r1.
    earlier["nodes"].append(sv.node("x:prior-commitment", sv.C, "An earlier commitment"))
    lineage = [{"revision_ref": "plan:l9@r1", "record_id": "mem:m1"}]
    old = sv.verified(sv.bind(earlier), manifest_record_id="mem:m1", lineage=lineage)
    planner_ceg.project(old, lambda: ceg, namespace=NAMESPACE)
    kept = copy.deepcopy(ceg.nodes)
    assert project(ceg)["status"] == "OK"
    assert {ref: ceg.nodes[ref] for ref in kept} == kept
    # r:52 supersedes a node of r1. Its key needs r1's statement, so it is listed and not sent.
    assert not [
        r
        for _e, r in ceg.edges.values()
        if r["to_id"].startswith("plan:l9@r1#") and r["from_id"].startswith("plan:l9@r2#")
    ]
    assert frontier(ceg)["status"] == "OK"


def test_a_dry_run_opens_nothing() -> None:
    def never() -> Any:
        raise AssertionError("a dry run opened a port")

    out = planner_ceg.project(sv.verified(plan()), never, namespace=NAMESPACE, dry_run=True)
    assert out["status"] == "DRY_RUN" and out["rows"]["strategic-nodes"] == len(plan()["nodes"])


@pytest.mark.parametrize(
    ("failure", "status"),
    [
        (planner_ceg.CegFailure("TenantNotAllowedError", "l9-ops"), "FORBIDDEN"),
        (planner_ceg.CegFailure("CapabilityNotGrantedError", "sync:write"), "FORBIDDEN"),
        (planner_ceg.CegFailure("ValidationError", "bad row"), "REFUSED"),
        (planner_ceg.CegFailure("ExecutionError", "neo4j down"), "CEG_UNAVAILABLE"),
        (backend.StateUnavailable("Gate identity not configured"), "CEG_UNAVAILABLE"),
        (TimeoutError("host gate-internal-name"), "CEG_UNAVAILABLE"),
    ],
)
def test_a_core_failure_stops_the_projection_and_keeps_its_meaning(
    failure: Exception, status: str
) -> None:
    ceg = FakeCeg(KNOWN, fail={"strategic-nodes": failure})
    out = project(ceg)
    assert out["status"] == status and out["detail"].startswith("strategic-nodes: ")
    assert [p["entity_type"] for _a, p in ceg.calls] == [
        "strategic-plan-revisions",
        "strategic-nodes",
    ]
    assert "gate-internal-name" not in json.dumps(out)


def test_an_outage_midway_through_the_repositories_is_not_reported_as_an_unknown_one() -> None:
    out = project(FakeCeg(KNOWN, fail={"relies-on": TimeoutError()}))
    assert (out["status"], out["unresolved_refs"]) == ("CEG_UNAVAILABLE", [])


# --------------------------------------------------------------------------- frontier


def test_the_frontier_is_current_only_against_the_verified_plan() -> None:
    ceg = FakeCeg(KNOWN)
    project(ceg)
    out = frontier(ceg)
    assert (out["status"], out["projection"]["status"]) == ("OK", "CURRENT")
    leverage = {row["node_ref"]: row["dimensions"]["plan_leverage"] for row in out["nodes"]}
    assert leverage["t:01"] == 0.5, "t:02 and t:03 depend on it"
    assert leverage["t:11"] is None, "none recorded is not zero"
    assert "The organization runs continuously" not in json.dumps(out), "Memory holds the text"
    assert frontier(ceg)["frontier_digest"] == out["frontier_digest"]


def test_nothing_the_plan_says_leaves_for_the_graph() -> None:
    """match returns nodes to every caller: no statement, ref or relation name is ever sent."""
    revision = plan()
    ceg = FakeCeg(KNOWN, UNKNOWN_REPO)
    assert project(ceg, revision)["status"] == "OK"
    out = frontier(ceg, revision)
    sent = json.dumps(ceg.calls)
    spoken = [node["statement"] for node in revision["nodes"]]
    spoken += [node["ref"] for node in revision["nodes"]]
    spoken += [rel["ref"] for rel in revision["relations"]]
    assert spoken
    assert not [text for text in spoken if text in sent]
    # The Planner's own reading still names the nodes: it maps the keys back from the verified Plan.
    assert {row["node_ref"] for row in out["nodes"]} == {n["ref"] for n in revision["nodes"]}


def test_a_guessed_name_confirms_nothing_without_the_exact_statement() -> None:
    ceg = FakeCeg(KNOWN, UNKNOWN_REPO)
    project(ceg)
    sent = json.dumps(ceg.calls)
    for node in plan()["nodes"]:
        for guess in (node["ref"], node["statement"], [plan()["revision_ref"], node["ref"]]):
            assert planner_ceg.semantic_digest(guess) not in sent
        reworded = {**node, "statement": node["statement"] + "."}
        assert planner_ceg.node_key("plan:l9@r2", reworded) not in sent
    for rel in plan()["relations"]:
        assert planner_ceg.semantic_digest(rel["ref"]) not in sent


def _drop(ceg: FakeCeg, ref: str) -> None:
    del ceg.nodes[f"plan:l9@r2#{key(ref)}"]


def _reword(ceg: FakeCeg, ref: str) -> None:
    ceg.nodes[f"plan:l9@r2#{key(ref)}"]["node_kind"] = "changed in the graph"


def _unlink(ceg: FakeCeg, _ref: str) -> None:
    doc = plan()
    (rel,) = [r for r in doc["relations"] if r["ref"] == "r:20"]
    ends = [f"plan:l9@r2#{key(rel[end])}" for end in ("source_ref", "target_ref")]
    (gone,) = [
        ref
        for ref, (entity, row) in ceg.edges.items()
        if entity == "plan-depends-on" and [row["from_id"], row["to_id"]] == ends
    ]
    del ceg.edges[gone]


def _add(ceg: FakeCeg, _ref: str) -> None:
    ceg.nodes["extra"] = {"node_key": "t:99", "plan_revision_ref": "plan:l9@r2"}


@pytest.mark.parametrize(
    ("change", "status", "field", "refs"),
    [
        (_drop, "INCOMPLETE", "missing", ["t:11"]),
        (_reword, "DRIFTED", "content_differs", ["t:11"]),
        (_unlink, "DRIFTED", "relations_differ", ["t:01"]),
        (_add, "DRIFTED", "unexpected", ["t:99"]),
    ],
)
def test_a_graph_that_differs_from_the_plan_is_never_current(
    change: Any, status: str, field: str, refs: list[str]
) -> None:
    ceg = FakeCeg(KNOWN)
    project(ceg)
    change(ceg, "t:11")
    out = frontier(ceg)
    assert (out["status"], out["projection"]["status"]) == ("PARTIAL", status)
    assert out["projection"][field] == refs


def test_an_unprojected_plan_reads_not_projected() -> None:
    assert frontier(FakeCeg())["projection"]["status"] == "NOT_PROJECTED"


@pytest.mark.parametrize("answer", [{}, {"candidates": [{}]}, {"candidates": None}])
def test_a_malformed_answer_is_unavailable_never_an_empty_graph(answer: dict[str, Any]) -> None:
    port = SimpleNamespace(call=lambda _action, _payload: answer)
    out = planner_ceg.frontier(sv.verified(plan()), lambda: port, namespace=NAMESPACE)
    assert (out["status"], out["projection"]) == ("CEG_UNAVAILABLE", None)


def test_no_identity_is_unavailable_and_the_plan_is_still_named() -> None:
    def closed() -> Any:
        raise backend.StateUnavailable("Gate identity not configured")

    for run in (planner_ceg.project, planner_ceg.frontier):
        out = run(sv.verified(plan()), closed, namespace=NAMESPACE)
        assert out["status"] == "CEG_UNAVAILABLE"
        assert out["source"]["plan_revision_ref"] == "plan:l9@r2"


# --------------------------------------------------------------------------- the live port


@pytest.mark.parametrize("action", ["admin", "outcomes", "resolve", "subgraph", "state.get"])
def test_the_live_port_sends_match_and_sync_only(action: str) -> None:
    port = object.__new__(planner_ceg.GateCegPort)  # no identity: a send would fail otherwise
    with pytest.raises(planner_ceg.CegActionRefused, match="PLANNER_CEG_BOUNDED"):
        port.call(action, {})


def test_the_live_port_names_the_tenant_and_raises_a_failure_packet() -> None:
    sent: list[dict[str, Any]] = []

    async def execute(**kwargs: Any) -> Any:
        sent.append(kwargs)
        header = SimpleNamespace(packet_type="failure")
        return SimpleNamespace(
            header=header, payload={"error": "TenantNotAllowedError", "message": "no"}
        )

    port = object.__new__(planner_ceg.GateCegPort)
    port._client = SimpleNamespace(execute=execute)
    port._tenant = {"org_id": planner_ceg.TENANT}
    with pytest.raises(planner_ceg.CegFailure) as caught:
        port.call("match", {"query": {}})
    assert planner_ceg.classify(caught.value)[0] == "FORBIDDEN"
    assert sent == [{"action": "match", "payload": {"query": {}}, "tenant": {"org_id": "l9-ops"}}]
