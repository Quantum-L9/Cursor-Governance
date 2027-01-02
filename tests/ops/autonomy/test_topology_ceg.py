"""The Topology sender (L9-DOMAIN-OPERATIONALIZATION-01), against a fake CEG port.

The fake keeps the parts of CEG's contract this module relies on: an edge batch naming a missing
node is refused, one ``evidence_ref`` is stored once, and ``match`` answers from stored edges.
"""

from __future__ import annotations

import copy
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402
import planner_ceg  # noqa: E402
import topology_ceg  # noqa: E402

A, B = "repo:Quantum-L9/alpha", "repo:Quantum-L9/beta"
CMD, ROUTE = "capability:command:1", "capability:http-route:2"


def batches() -> list[dict[str, Any]]:
    return [
        {"entity_type": "repositories", "batch": [{"repository_id": A}, {"repository_id": B}]},
        {
            "entity_type": "capabilities",
            "batch": [
                {"capability_id": CMD, "capability_kind": "command"},
                {"capability_id": ROUTE, "capability_kind": "http-route"},
            ],
        },
        {
            "entity_type": "provides",
            "batch": [
                {"from_id": A, "to_id": CMD, "evidence_ref": "e1"},
                {"from_id": B, "to_id": CMD, "evidence_ref": "e2"},
                {"from_id": B, "to_id": ROUTE, "evidence_ref": "e3"},
            ],
        },
        {
            "entity_type": "depends-on",
            "batch": [{"from_id": A, "to_id": B, "evidence_ref": "e4"}],
        },
    ]


def write_run(directory: Path, payloads: list[dict[str, Any]] | None = None, **head: Any) -> Path:
    """A run directory as ``lower_topology_packets.py`` writes one."""
    payloads = batches() if payloads is None else payloads
    publication = {"run_id": "7", "published_at": "2026-12-29T07:21:45Z"}
    manifest = [
        {"_l9_meta": {}},
        {
            "schema": topology_ceg.RUN_SCHEMA,
            "tenant": "l9-ops",
            "inputs": [{"publication": publication}],
            **head,
        },
        *(
            {"batch": i, "entity_type": p["entity_type"], "sha256": topology_ceg._digest(p)}
            for i, p in enumerate(payloads)
        ),
        {"content": {}, "content_sha256": "sha256:0"},
    ]
    for name, rows in (("manifest", manifest), ("batches", [{"_l9_meta": {}}, *payloads])):
        text = "".join(json.dumps(row) + "\n" for row in rows)
        (directory / f"{name}.jsonl").write_text(text, "utf-8")
    return directory


class FakeCeg:
    def __init__(
        self,
        fail: dict[str, Exception] | None = None,
        *,
        coordinates: bool = True,
        fail_outcomes: bool = False,
    ) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, dict[str, Any]] = {}
        self.fail = fail or {}
        self.coordinates = coordinates
        self.fail_outcomes = fail_outcomes
        self.outcome_records: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, copy.deepcopy(payload)))
        if action == "outcomes":
            if self.fail_outcomes:
                raise planner_ceg.CegFailure("ExecutionError", "outcomes refused")
            prior = self.outcome_records.get(payload["outcome_id"])
            if prior is not None:
                assert prior["match_id"] == payload["match_id"], "replay changed match_id"
                return {"status": "recorded", "replayed": True}
            self.outcome_records[payload["outcome_id"]] = payload
            return {"status": "recorded"}
        if action == "match":
            kind = payload["query"]["capability_kind"]
            found = {
                edge["from_id"]
                for edge in self.edges.values()
                if self.nodes[edge["to_id"]].get("capability_kind") == kind
            }
            rows = [
                {
                    "candidate": {"repository_id": r},
                    "score": 0.5,
                    "dimension_scores": {"capability_breadth": 0.5, "observed_dependents": 0.25},
                }
                for r in sorted(found)
            ]
            answer: dict[str, Any] = {"candidates": rows}
            if self.coordinates:
                answer.update(
                    {
                        "match_id": f"q-{kind}",
                        "query_id": f"q-{kind}",
                        "evaluation": {
                            "evaluation_id": f"ev-{kind}",
                            "spec_digest": "sha256:spec",
                        },
                        "scoring_meta": {
                            "weights_used": {"capability_breadth": 0.5, "observed_dependents": 0.5}
                        },
                        "total_candidates": len(rows),
                    }
                )
            return answer
        entity, rows = payload["entity_type"], payload["batch"]
        if entity in self.fail:
            raise self.fail[entity]
        if entity in ("repositories", "capabilities"):
            for row in rows:
                self.nodes[row.get("repository_id") or row["capability_id"]] = row
            return {"status": "success", "synced_count": len(rows)}
        if any(row[end] not in self.nodes for row in rows for end in ("from_id", "to_id")):
            raise planner_ceg.CegFailure("ValidationError", "missing endpoint")
        new = [row for row in rows if row["evidence_ref"] not in self.edges]
        self.edges |= {row["evidence_ref"]: row for row in new}
        created, replayed = len(new), len(rows) - len(new)
        return {
            "status": "success",
            "synced_count": len(rows),
            "created_count": created,
            "replayed_count": replayed,
        }


class Answering(FakeCeg):
    """The fake with other fields in its answers for one entity type; None leaves a field out."""

    def __init__(self, entity: str, fields: dict[str, Any]) -> None:
        super().__init__()
        self.entity, self.fields = entity, fields

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        answer = super().call(action, payload)
        if action == "sync" and payload["entity_type"] == self.entity:
            answer |= self.fields
        return {key: value for key, value in answer.items() if value is not None}


def test_without_live_no_client_is_opened(tmp_path: Path) -> None:
    def never() -> Any:
        raise AssertionError("a client was opened")

    out = topology_ceg.send(write_run(tmp_path), never)
    assert out["status"] == "DRY_RUN"
    assert out["rows"] == {"repositories": 2, "capabilities": 2, "provides": 3, "depends-on": 1}


def test_a_live_send_arrives_verifies_and_replays_to_nothing(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg()
    first = topology_ceg.send(run, lambda: ceg, live=True)
    assert first["status"] == "OK"
    assert [a["entity_type"] for a in first["accepted"]] == [p["entity_type"] for p in batches()]
    assert sum(a.get("created_count", 0) for a in first["accepted"]) == 4
    checked = topology_ceg.verify(run, lambda: ceg)
    assert checked["status"] == "OK"
    assert {kind: row["present"] for kind, row in checked["kinds"].items()} == {
        "command": 2,
        "http-route": 1,
    }
    again = topology_ceg.send(run, lambda: ceg, live=True)
    assert sum(a.get("created_count", 0) for a in again["accepted"]) == 0


def test_verify_emits_outcomes_bound_to_the_match_coordinates(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg()
    topology_ceg.send(run, lambda: ceg, live=True)
    del ceg.edges["e1"]  # one provider of one kind now missing from the graph
    out = topology_ceg.verify(run, lambda: ceg, emit_outcomes=True)
    assert out["status"] == "INCOMPLETE"  # correctness is still verify's word
    emitted = ceg.outcome_records
    assert out["outcomes"]["emitted"] == len(emitted) >= 3
    assert out["outcomes"]["failed"] == 0
    # every verdict: the missing provider failed, the present ones succeeded
    by_repo = {row["candidate_id"]: row["outcome"] for row in emitted.values()}
    assert by_repo[A] == "failure"  # e1 was A's edge (see batches())
    assert by_repo[B] == "success"
    for row in emitted.values():
        assert row["match_id"].startswith("q-")
        assert row["evaluation_id"].startswith("ev-")
        assert row["fingerprint"]["match_direction"] == "capability_providers"
        if row["outcome"] == "success":
            assert row["fingerprint"]["dimension_scores"] == {
                "capability_breadth": 0.5,
                "observed_dependents": 0.25,
            }
            assert row["fingerprint"]["dimension_weights"]["capability_breadth"] == 0.5
        else:
            assert "dimension_scores" not in row["fingerprint"]
        assert "/" not in row["outcome_id"]  # producer key charset
    # a re-run of the same verification records nothing new
    topology_ceg.verify(run, lambda: ceg, emit_outcomes=True)
    assert len(ceg.outcome_records) == len(emitted)


def test_verify_without_coordinates_emits_nothing_and_says_so(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg(coordinates=False)
    topology_ceg.send(run, lambda: ceg, live=True)
    out = topology_ceg.verify(run, lambda: ceg, emit_outcomes=True)
    assert out["status"] == "OK"
    assert out["outcomes"] == {"emitted": 0, "failed": 0, "kinds_without_coordinates": 2}
    assert ceg.outcome_records == {}


def test_failed_emission_never_masks_a_correctness_verdict(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg(fail_outcomes=True)
    topology_ceg.send(run, lambda: ceg, live=True)
    out = topology_ceg.verify(run, lambda: ceg, emit_outcomes=True)
    assert out["status"] == "OK"
    assert out["outcomes"]["emitted"] == 0
    assert out["outcomes"]["failed"] >= 3


def test_verify_readonly_by_default_sends_no_outcomes(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg()
    topology_ceg.send(run, lambda: ceg, live=True)
    out = topology_ceg.verify(run, lambda: ceg)
    assert "outcomes" not in out
    assert ceg.outcome_records == {}


def test_large_batches_are_split_at_the_clients_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner_ceg, "MAX_BATCH", 2)
    ceg = FakeCeg()
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert [a["rows"] for a in out["accepted"]] == [2, 2, 2, 1, 1]
    assert len(ceg.edges) == 4


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (planner_ceg.CegFailure("ValidationError", "no"), "REFUSED"),
        (planner_ceg.CegFailure("TenantNotAllowedError", "no"), "FORBIDDEN"),
        (planner_ceg.CegFailure("ExecutionError", "no"), "CEG_UNAVAILABLE"),
    ],
)
def test_the_first_failed_batch_stops_the_run(
    tmp_path: Path, error: Exception, status: str
) -> None:
    ceg = FakeCeg(fail={"capabilities": error})
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert (out["status"], len(out["accepted"]), len(ceg.calls)) == (status, 1, 2)
    assert out["detail"].startswith("capabilities: ")


def test_an_answer_that_is_not_success_is_not_accepted(tmp_path: Path) -> None:
    class Odd:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            return {"status": "partial"}

    out = topology_ceg.send(write_run(tmp_path), Odd, live=True)
    assert (out["status"], out["accepted"]) == ("CEG_UNAVAILABLE", [])


#: What CEG's ``handle_sync`` can say under "success" although a row is not stored. The run sends
#: two repositories and three ``provides``.
NOT_ALL_STORED = {
    "older than the stored row": ("repositories", {"synced_count": 1, "stale_count": 1}),
    "no node, and counted as synced": ("repositories", {"unmatched_count": 1}),
    "no node, not counted as synced": ("repositories", {"synced_count": 1, "unmatched_count": 1}),
    "one refused for its writer": (
        "repositories",
        {"synced_count": 1, "stale_count": 0, "rows": [{"id": A, "outcome": "refused"}]},
    ),
    "all refused for their writer": ("repositories", {"synced_count": 0, "stale_count": 0}),
    "one rejected": ("repositories", {"synced_count": 1, "rejected_count": 1}),
    "no count": ("repositories", {"synced_count": None}),
    "a count that is no number": ("repositories", {"synced_count": "2"}),
    "a relation row that is not applied": (
        "provides",
        {
            "created_count": 2,
            "relationship_rows": [
                {"outcome": "created"},
                {"outcome": "created"},
                {"outcome": "stale_evidence_version"},
            ],
        },
    ),
}


@pytest.mark.parametrize("case", NOT_ALL_STORED)
def test_a_success_that_did_not_store_every_row_is_not_ok(tmp_path: Path, case: str) -> None:
    ceg = Answering(*NOT_ALL_STORED[case])
    out = topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    assert out["status"] not in (planner_ceg.OK, planner_ceg.DRY_RUN)


@pytest.mark.parametrize(
    ("entity", "fields"),
    [
        ("repositories", {"stale_count": 0, "unmatched_count": 0, "rows": []}),
        ("provides", {"relationship_rows": [{"outcome": "replayed"}] * 3}),
    ],
)
def test_a_repeated_load_is_ok_with_nothing_created(
    tmp_path: Path, entity: str, fields: dict[str, Any]
) -> None:
    run, ceg = write_run(tmp_path), Answering(entity, fields)
    topology_ceg.send(run, lambda: ceg, live=True)
    again = topology_ceg.send(run, lambda: ceg, live=True)
    assert again["status"] == planner_ceg.OK
    assert sum(a.get("created_count", 0) for a in again["accepted"]) == 0
    assert sum(a["rows"] for a in again["accepted"]) == 8


def test_no_identity_is_unavailable(tmp_path: Path) -> None:
    def closed() -> Any:
        raise backend.StateUnavailable("Gate identity not configured")

    run = write_run(tmp_path)
    assert topology_ceg.send(run, closed, live=True)["status"] == "CEG_UNAVAILABLE"
    assert topology_ceg.verify(run, closed)["status"] == "CEG_UNAVAILABLE"


def test_verify_names_what_is_missing_and_only_lists_what_is_extra(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg()
    topology_ceg.send(run, lambda: ceg, live=True)
    ceg.edges["old"] = {"from_id": A, "to_id": ROUTE, "evidence_ref": "old"}
    out = topology_ceg.verify(run, lambda: ceg)
    assert (out["status"], out["kinds"]["http-route"]["not_in_this_run"]) == ("OK", [A])
    del ceg.edges["e1"]
    out = topology_ceg.verify(run, lambda: ceg)
    assert (out["status"], out["kinds"]["command"]["missing"]) == ("INCOMPLETE", [A])


def test_ask_returns_the_providers_and_reports_what_is_no_answer(tmp_path: Path) -> None:
    ceg = FakeCeg()
    topology_ceg.send(write_run(tmp_path), lambda: ceg, live=True)
    out = topology_ceg.ask("command", lambda: ceg)
    assert out["status"] == "OK"
    assert {row["repository_id"] for row in out["providers"]} == {A, B}
    assert "stopped providing" in out["limits"]
    assert topology_ceg.ask("no-such-kind", lambda: ceg)["providers"] == []

    class Odd:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            return {"candidates": [{"candidate": {"node_key": "k1"}}]}

    odd = topology_ceg.ask("command", Odd)
    assert (odd["status"], odd["providers"]) == ("CEG_UNAVAILABLE", [])


def test_a_run_that_is_not_what_its_manifest_records_is_refused(tmp_path: Path) -> None:
    run = write_run(tmp_path)
    changed = (run / "batches.jsonl").read_text("utf-8").replace("alpha", "gamma")
    (run / "batches.jsonl").write_text(changed, "utf-8")
    with pytest.raises(topology_ceg.RunRefused, match="manifest records"):
        topology_ceg.send(run, FakeCeg, live=True)


def test_another_tenant_order_or_entity_is_refused(tmp_path: Path) -> None:
    with pytest.raises(topology_ceg.RunRefused, match="l9-ops"):
        topology_ceg.load_run(write_run(tmp_path, tenant="plasticos"))
    with pytest.raises(topology_ceg.RunRefused, match="in that order"):
        topology_ceg.load_run(write_run(tmp_path, batches()[::-1]))
    foreign = [{"entity_type": "strategic-nodes", "batch": [{}]}]
    with pytest.raises(topology_ceg.RunRefused, match="in that order"):
        topology_ceg.load_run(write_run(tmp_path, foreign))


def test_the_command_refuses_a_bad_run_with_exit_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert topology_ceg.main(["send", "--run", str(tmp_path)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"


def test_only_send_signs_as_the_feed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str | None] = []

    def overrides(env: Any = None, *, caller: str | None = None, bind: Any = None) -> Any:
        asked.append(caller)
        raise backend.StateUnavailable("stop here")

    monkeypatch.setattr(planner_ceg.backend, "gate_client_overrides", overrides)
    run = write_run(tmp_path)
    for out in (
        topology_ceg.send(run, live=True),
        topology_ceg.verify(run),
        topology_ceg.ask("command"),
    ):
        assert out["status"] == "CEG_UNAVAILABLE"
    topology_ceg.dependents("Quantum-L9/alpha", published=units)
    assert asked == ["l9-ops-topology", *["l9-ops-session"] * 3]


def test_a_misspelled_gate_is_refused_before_anything_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GATE_URL", raising=False)
    monkeypatch.setenv("L9_GATE_ENVIRONMENT", "stagin")
    monkeypatch.setattr(topology_ceg, "send", lambda *a, **k: pytest.fail("it was sent"))
    assert topology_ceg.main(["send", "--run", str(tmp_path), "--live"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"


def test_index_names_each_units_newest_verified_packet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tq = topology_ceg.topology_query
    published = tq.Published(
        unit="Quantum-L9/alpha",
        revision="1" * 40,
        packet_id="packet:1",
        manifest_digest="sha256:" + "2" * 64,
        oci_ref="registry.invalid/p@sha256:3",
        run_id=7,
        run_at="2026-12-29T07:21:45Z",
        packet_artifact=1,
    )
    monkeypatch.setattr(tq, "cache_root", lambda: tmp_path)
    monkeypatch.setattr(tq, "resolve", lambda: {published.unit: published})
    monkeypatch.setattr(tq, "fetch", tq._bundle_dir)
    out = tmp_path / "index.jsonl"
    assert topology_ceg.write_index(out)["bundle_root"] == str(tmp_path / "packets")
    assert json.loads(out.read_text("utf-8")) == {
        "bundle": "Quantum-L9--alpha/" + "2" * 64,
        "manifest_digest": published.manifest_digest,
        "publication": {
            "oci_ref": published.oci_ref,
            "published_at": published.run_at,
            "run_id": 7,
        },
        "unit": published.unit,
    }


# --------------------------------------------------------------------------- dependents


def dependency(name: str, kind: str = "package", line: int | None = 3, current: float = 1.0) -> Any:
    record = {
        "declaring_repository_id": f"repo:Quantum-L9/{name}",
        "repository_id": A,
        "reference_kind": kind,
        "source_path": "ci.yml",
        "revision": "git:1",
        "observed_at": "2026-12-30T00:00:00Z",
    } | ({} if line is None else {"source_line": line})
    return {"candidate": record, "dimension_scores": {"current_statement": current}}


class Answer:
    def __init__(self, *rows: Any) -> None:
        self.rows = list(rows)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, payload))
        return {"candidates": self.rows}


def units() -> dict[str, Any]:
    return {"Quantum-L9/alpha": None, "Quantum-L9/beta": None}


def test_a_bare_checkout_and_an_unconfirmed_reference_are_apart_from_dependents() -> None:
    ceg = Answer(
        dependency("beta", "executed_checkout", 9),
        dependency("beta", "package", 3),
        dependency("gone", current=0.0),
        dependency("beta", "action", None),
        dependency("beta", "checkout_only", 7),
        dependency("site", "checkout_only", 1),
        dependency("gone", "checkout_only", 2, current=0.0),
    )
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    assert out["status"] == "OK"
    assert [(d["at"], d["kind"]) for d in out["dependents"]["Quantum-L9/beta"]] == [
        ("ci.yml", "action"),
        ("ci.yml:3", "package"),
        ("ci.yml:9", "executed_checkout"),
    ]
    assert out["dependents"]["Quantum-L9/beta"][0]["revision"] == "git:1"
    assert list(out["dependents"]) == ["Quantum-L9/beta"]
    assert {name: [d["at"] for d in rows] for name, rows in out["checked_out"].items()} == {
        "Quantum-L9/beta": ["ci.yml:7"],
        "Quantum-L9/site": ["ci.yml:1"],
    }
    assert [d["at"] for d in out["unconfirmed"]["Quantum-L9/gone"]] == ["ci.yml:2", "ci.yml:3"]
    assert out["possibly_cut_off"] is False
    assert out["covers"]["repositories"] == ["Quantum-L9/alpha", "Quantum-L9/beta"]
    assert "not in this list may refer to it too" in out["covers"]["detail"]
    ((action, payload),) = ceg.calls
    assert action == "match"
    assert payload == {
        "query": {"repository_id": A},
        "match_direction": "repository_references",
        "top_n": topology_ceg.MAX_REFERENCES,
    }


def test_a_full_answer_says_it_may_be_cut_off() -> None:
    rows = [dependency(f"r{n}") for n in range(topology_ceg.MAX_REFERENCES)]
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Answer(*rows), units)
    assert out["possibly_cut_off"] is True


@pytest.mark.parametrize(
    ("repository", "status", "says"),
    [
        ("Quantum-L9/alpha", "NOT_OBSERVED", "not proof of none"),
        ("Quantum-L9/nope", "UNKNOWN_REPOSITORY", "no published packet"),
        ("quantum-l9/Alpha", "UNKNOWN_REPOSITORY", "try Quantum-L9/alpha"),
    ],
)
def test_an_empty_answer_is_never_no_dependents(repository: str, status: str, says: str) -> None:
    out = topology_ceg.dependents(repository, Answer, units)
    assert (out["status"], out["dependents"]) == (status, {})
    assert says in out["detail"]


def test_an_unreadable_unit_list_leaves_the_repository_undecided() -> None:
    def unreadable() -> Any:
        raise topology_ceg.topology_query.TopologyQueryError("offline")

    out = topology_ceg.dependents("Quantum-L9/alpha", Answer, unreadable)
    assert out["status"] == "NOT_OBSERVED"
    assert "unknown" in out["detail"]
    named = topology_ceg.dependents(
        "Quantum-L9/alpha", lambda: Answer(dependency("beta")), unreadable
    )
    assert (named["status"], list(named["dependents"])) == ("OK", ["Quantum-L9/beta"])
    assert named["covers"]["repositories"] is None


# The live publication record has this shape: one packet, filed under one unit, that describes two
# repositories. The names are synthetic. EMPTY has the keys CEG's match handler writes.
RECORD = {
    "unit": "Quantum-L9/alpha",
    "inputs": [
        {"subject": "Quantum-L9/alpha", "source_revision": "git:" + "a" * 40},
        {"subject": "Quantum-L9/inner", "source_revision": "git:" + "b" * 40},
    ],
    "topology_packet": {
        "packet_id": "topology:packet:1",
        "bundle_manifest_digest": "sha256:" + "1" * 64,
        "oci_ref": "ghcr.io/x@sha256:" + "2" * 64,
    },
}
EMPTY = {
    "status": "success",
    "candidates": [],
    "query_id": "q_0123456789ab",
    "match_direction": "repository_references",
    "direction": "repository_references",
    "total_candidates": 0,
    "execution_time_ms": 4.2,
    "scoring_meta": {
        "weights_used": {},
        "normalization_applied": False,
        "raw_max": 0.0,
        "raw_min": 0.0,
    },
}


def recorded_units() -> dict[str, Any]:
    run = {"id": 7, "created_at": "2026-12-31T00:00:00Z"}
    return {"Quantum-L9/alpha": topology_ceg.topology_query._published(RECORD, run, 1)}


class Graph:
    """Nothing refers to the name; ``providers`` answers who provides a kind."""

    def __init__(self, providers: Any = None, **references: Any) -> None:
        self.providers, self.references = providers or {}, references
        self.kinds: list[str] = []

    def call(self, _: str, payload: dict[str, Any]) -> dict[str, Any]:
        if payload["match_direction"] == "repository_references":
            return {**EMPTY, **self.references}
        self.kinds.append(payload["query"]["capability_kind"])
        if isinstance(self.providers, Exception):
            raise self.providers
        return {**EMPTY, **self.providers}


def test_a_repository_inside_another_ones_packet_is_not_unknown() -> None:
    ceg = Graph()
    out = topology_ceg.dependents("Quantum-L9/inner", lambda: ceg, recorded_units)
    assert (out["status"], ceg.kinds) == ("NOT_OBSERVED", [])
    assert "not proof of none" in out["detail"]
    assert out["covers"]["repositories"] == ["Quantum-L9/alpha", "Quantum-L9/inner"]


@pytest.mark.parametrize(
    "providers",
    [
        {"candidates": [{"candidate": {"repository_id": "repo:Quantum-L9/old"}}]},
        {"fact_status_gaps": ["repo:Quantum-L9/old"]},
        "retired",
    ],
)
def test_a_repository_that_only_the_graph_still_holds_is_not_unknown(providers: Any) -> None:
    if providers == "retired":
        rows = [retired_row("repo:Quantum-L9/old")]
        providers = {"retired_candidates": {"rows": rows, "truncated": False}}
    out = topology_ceg.dependents("Quantum-L9/old", lambda: Graph(providers), recorded_units)
    assert (out["status"], out["dependents"]) == ("NOT_OBSERVED", {})
    assert "names this repository as a provider" in out["detail"]


def test_unknown_says_what_was_asked() -> None:
    ceg = Graph({"candidates": [{"candidate": {"repository_id": B}}]})
    out = topology_ceg.dependents("Quantum-L9/nope", lambda: ceg, recorded_units)
    assert out["status"] == "UNKNOWN_REPOSITORY"
    assert ceg.kinds == ["command", "http-route", "library-export"]
    assert all(kind in out["detail"] for kind in ("what refers to it", *ceg.kinds))


@pytest.mark.parametrize(
    "providers",
    [
        {"retired_candidates": {"rows": [], "truncated": True}},
        {"fact_status_gaps": ["retired_candidates"]},
        {"candidates": [{"candidate": {"repository_id": f"repo:x/{n}"}} for n in range(999)]},
    ],
)
def test_a_cut_list_of_providers_does_not_make_a_repository_unknown(providers: Any) -> None:
    out = topology_ceg.dependents("Quantum-L9/nope", lambda: Graph(providers), recorded_units)
    assert (out["status"], "is cut" in out["detail"]) == ("NOT_OBSERVED", True)


@pytest.mark.parametrize("gap", ["reference:9", "retired_candidates"])
def test_a_reference_that_ceg_could_not_read_does_not_make_a_repository_unknown(gap: str) -> None:
    ceg = Graph(fact_status_gaps=[gap])
    out = topology_ceg.dependents("Quantum-L9/nope", lambda: ceg, recorded_units)
    assert (out["status"], "ask again" in out["detail"]) == ("NOT_OBSERVED", True)


@pytest.mark.parametrize(
    "failure", [backend.StateUnavailable("closed"), planner_ceg.CegFailure("ExecutionError", "x")]
)
def test_a_graph_that_stops_answering_never_makes_a_repository_unknown(failure: Any) -> None:
    out = topology_ceg.dependents("Quantum-L9/nope", lambda: Graph(failure), recorded_units)
    assert out["status"] == "CEG_UNAVAILABLE"
    assert "was not answered" in out["detail"] and "dependents" not in out


def test_a_failed_or_malformed_answer_lists_nobody() -> None:
    def closed() -> Any:
        raise backend.StateUnavailable("no Gate identity")

    malformed = Answer({"candidate": {"repository_id": A}})
    for port in (closed, lambda: malformed):
        out = topology_ceg.dependents("Quantum-L9/alpha", port, units)
        assert out["status"] == "CEG_UNAVAILABLE"
        assert "dependents" not in out


def test_a_run_with_dependency_records_is_sent_in_the_lowerings_order(tmp_path: Path) -> None:
    payloads = [{"entity_type": e, "batch": [{"n": 1}]} for e in topology_ceg.ENTITIES]
    assert topology_ceg.send(write_run(tmp_path, payloads))["status"] == "DRY_RUN"
    payloads[2], payloads[3] = payloads[3], payloads[2]
    with pytest.raises(topology_ceg.RunRefused, match="in that order"):
        topology_ceg.send(write_run(tmp_path, payloads))


# --------------------------------------------------------------------------- fact status
#
# Two answer shapes: l9-ops 0.8.0, which sends no status, and currentness contract v1.

REFERENCE = "reference:1"


def fact(status: str, target: str = CMD, kind: str = "PROVIDES", **more: Any) -> dict[str, Any]:
    label = "Capability" if kind == "PROVIDES" else "Repository"
    return {
        "type": kind,
        "object": {"label": label, "id": target},
        "status": status,
        "evidence_ref": f"topology:packet:1/{target}",
        **more,
    }


WITHDRAWN = {"version": 2, "reason": "topology:packet:2/absence", "at": "2026-12-31T01:00:00Z"}


def stated(*facts: dict[str, Any], truncated: bool = False) -> dict[str, Any]:
    ranked = [
        s for s in ("confirmed", "unconfirmed", "retired") if s in {f["status"] for f in facts}
    ]
    return {"status": ranked[0], "facts": list(facts), "truncated": truncated}


def provider(name: str, status: dict[str, Any] | None = None, **more: Any) -> dict[str, Any]:
    row = {
        "candidate": {"repository_id": name, "revision": "git:1", "observed_at": "2026-12-30"},
        "score": 0.5,
        "dimension_scores": {"capability_breadth": 0.33, "observed_dependents": 0.0},
        "dimension_known": {"capability_breadth": True, "observed_dependents": False},
        **more,
    }
    return row if status is None else {**row, "fact_status": status}


class Stated(Answer):
    """An answer of contract v1: with the list of retired candidates."""

    def __init__(self, *rows: Any, retired: list[Any] | None = None, cut: bool = False) -> None:
        super().__init__(*rows)
        self.retired = {"rows": retired or [], "truncated": cut}

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {**super().call(action, payload), "retired_candidates": self.retired}


def retired_row(name: str, key: str = "repository_id", *facts: dict[str, Any]) -> dict[str, Any]:
    facts = facts or (fact("retired", withdrawn=WITHDRAWN),)
    return {"candidate": {key: name}, "fact_status": stated(*facts)}


def test_ask_shows_each_status_and_lists_the_retired_apart_with_the_evidence() -> None:
    ceg = Stated(
        provider(A, stated(fact("confirmed"), fact("unconfirmed", ROUTE), truncated=True)),
        provider(B, stated(fact("unconfirmed"))),
        retired=[retired_row("repo:Quantum-L9/old")],
        cut=True,
    )
    out = topology_ceg.ask("command", lambda: ceg)
    assert [(r["repository_id"], r["fact_status"]) for r in out["providers"]] == [
        (A, "confirmed"),
        (B, "unconfirmed"),
    ]
    assert [r["facts_truncated"] for r in out["providers"]] == [True, False]
    assert out["providers"][0]["facts"][1]["object"]["id"] == ROUTE
    (old,) = out["retired"]
    assert (old["repository_id"], old["fact_status"]) == ("repo:Quantum-L9/old", "retired")
    assert old["facts"][0]["withdrawn"] == WITHDRAWN
    assert out["retired_possibly_cut_off"] is True
    assert set(out["status_means"]) == {"confirmed", "unconfirmed", "retired"}
    assert out["limits"] == topology_ceg.STATUS_LIMIT


def test_ask_of_an_answer_without_a_status_says_it_is_not_known() -> None:
    out = topology_ceg.ask("command", lambda: Answer(provider(A), provider(B)))
    assert {r["fact_status"] for r in out["providers"]} == {"not_known"}
    assert list(out["status_means"]) == ["not_known"]
    assert out["status_means"]["not_known"].startswith("status not known")
    assert (out["retired"], out["retired_possibly_cut_off"]) == (None, None)
    assert out["limits"] == topology_ceg.PROVIDERS_LIMIT
    first = out["providers"][0]
    assert (first["revision"], first["observed_at"], first["score"]) == ("git:1", "2026-12-30", 0.5)
    # 0.0 with dimension_known false is "not known", never a measured zero.
    assert first["dimension_scores"] == {"capability_breadth": 0.33, "observed_dependents": None}


def test_no_text_says_that_an_unconfirmed_fact_ended() -> None:
    ceg = Stated(provider(B, stated(fact("unconfirmed"))))
    asked = topology_ceg.ask("command", lambda: ceg)
    named = topology_ceg.dependents(
        "Quantum-L9/alpha", lambda: Answer(dependency("gone", current=0.0)), units
    )
    for out in (asked, named):
        assert "does not show that it ended" in out["status_means"].pop("unconfirmed")
        text = json.dumps(out).lower()
        assert not [w for w in ("ended", "removed", "no longer", "no_longer") if w in text]


@pytest.mark.parametrize(
    "answer",
    [
        Stated(provider(A, {"status": "current", "facts": [], "truncated": False})),
        Stated(provider(A, {"status": "confirmed", "facts": []})),
        Stated(provider(A, {"status": "confirmed", "facts": [{}], "truncated": False})),
        Stated(provider(A, stated(fact("confirmed"))), retired=[retired_row(A)]),
        Stated(retired=[{"candidate": {"repository_id": B}}]),
        Stated(retired=[retired_row(B), retired_row(B)]),
        Stated(retired=[retired_row(B, "repository_id", fact("retired"))]),
        Stated(
            retired=[{**retired_row(B), "fact_status": stated(fact("retired")) | {"facts": []}}]
        ),
        Stated(cut=None),  # type: ignore[arg-type]
    ],
)
def test_a_status_outside_the_contract_is_no_answer(answer: Any) -> None:
    out = topology_ceg.ask("command", lambda: answer)
    assert (out["status"], out["providers"]) == ("CEG_UNAVAILABLE", [])
    assert "malformed answer" in out["detail"]


def test_a_retired_row_among_the_candidates_is_never_offered(tmp_path: Path) -> None:
    ceg = Answer(provider(A, stated(fact("retired", withdrawn=WITHDRAWN))), provider(B))
    out = topology_ceg.ask("command", lambda: ceg)
    assert [r["repository_id"] for r in out["providers"]] == [B]
    assert [r["repository_id"] for r in out["retired"]] == [A]


def test_dependents_show_each_status_and_the_retired_apart() -> None:
    def reference(name: str, status: str, number: int, **more: Any) -> Any:
        row = dependency(name, line=number, **more)
        row["candidate"]["reference_id"] = f"reference:{number}"
        return {**row, "fact_status": stated(fact(status, A, "REFERS_TO"))}

    gone = (
        fact("retired", "repo:Quantum-L9/old", "DECLARED_IN", withdrawn=WITHDRAWN),
        fact("retired", A, "REFERS_TO", withdrawn=WITHDRAWN),
    )
    ceg = Stated(
        reference("beta", "confirmed", 3),
        reference("beta", "unconfirmed", 4, current=0.0),
        retired=[retired_row(REFERENCE, "reference_id", *gone)],
    )
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    (kept,), (left,) = (out[g]["Quantum-L9/beta"] for g in ("dependents", "unconfirmed"))
    assert (kept["at"], kept["fact_status"]) == ("ci.yml:3", "confirmed")
    assert (left["at"], left["fact_status"]) == ("ci.yml:4", "unconfirmed")
    (old,) = out["retired"]
    assert (old["reference_id"], old["declared_in"]) == (REFERENCE, "repo:Quantum-L9/old")
    assert old["facts"][0]["withdrawn"] == WITHDRAWN
    assert out["retired_possibly_cut_off"] is False


def test_dependents_without_a_status_are_not_known_unless_the_score_says_unconfirmed() -> None:
    unknown = dependency("site", current=0.0) | {"dimension_known": {"current_statement": False}}
    ceg = Answer(dependency("beta"), dependency("gone", current=0.0), unknown)
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    assert {n: [r["fact_status"] for r in rows] for n, rows in out["dependents"].items()} == {
        "Quantum-L9/beta": ["not_known"],
        "Quantum-L9/site": ["not_known"],
    }
    assert out["unconfirmed"]["Quantum-L9/gone"][0]["fact_status"] == "unconfirmed"
    assert out["retired"] is None


SECRET = "somebody's own words"


def test_a_row_hands_out_named_fields_only() -> None:
    more: dict[str, Any] = {"facts": [SECRET], "facts_truncated": SECRET, "explanation": SECRET}
    row = provider(A, **more)
    row["candidate"]["statement"] = SECRET
    out = topology_ceg.ask("command", lambda: Answer(row))
    assert (out["status"], SECRET in json.dumps(out)) == ("OK", False)
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Answer(dependency("b") | more), units)
    assert (out["status"], SECRET in json.dumps(out)) == ("OK", False)


@pytest.mark.parametrize("value", [SECRET, {"statement": SECRET}, [SECRET]])
@pytest.mark.parametrize(
    "field",
    ["repository_id", "declaring_repository_id", "reference_kind", "source_line", "revision"]
    + ["observed_at"],
)
def test_every_field_of_a_row_is_checked(field: str, value: Any) -> None:
    row = dependency("beta")
    row["candidate"][field] = value
    outs = [topology_ceg.dependents("Quantum-L9/alpha", lambda: Answer(row), units)]
    if field in ("repository_id", "revision", "observed_at"):
        held = provider(A)
        held["candidate"][field] = value
        outs.append(topology_ceg.ask("command", lambda: Answer(held)))
    assert {out["status"] for out in outs} == {"CEG_UNAVAILABLE"}
    assert SECRET not in json.dumps(outs)


@pytest.mark.parametrize(
    "bad",
    [
        {"score": SECRET},
        {"dimension_scores": {"current_statement": SECRET}},
        {"dimension_scores": {"current_statement": 1.0, SECRET: 1.0}},
        {"dimension_known": {"current_statement": SECRET}},
        {"eligible": False},
        {"fact_status": stated(fact("confirmed", SECRET))},
    ],
)
def test_every_score_and_fact_is_checked_and_an_excluded_row_is_refused(bad: Any) -> None:
    outs = [
        topology_ceg.dependents("Quantum-L9/alpha", lambda: Answer(dependency("b") | bad), units),
        topology_ceg.ask("command", lambda: Answer(provider(A) | bad)),
    ]
    assert {out["status"] for out in outs} == {"CEG_UNAVAILABLE"}
    assert SECRET not in json.dumps(outs)


def _with_status(status: str, scores: Any) -> Any:
    facts = [fact(status, B, "DECLARED_IN")]
    row = dependency("beta") | {
        "fact_status": {"status": status, "facts": facts, "truncated": False}
    }
    del row["dimension_scores"]
    return row | scores


@pytest.mark.parametrize("status", ["confirmed", "unconfirmed"])
@pytest.mark.parametrize("scores", [{}, {"dimension_scores": {}}])
def test_a_status_without_the_score_is_read_alone(status: str, scores: Any) -> None:
    ceg = Answer(_with_status(status, scores))
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    group = "dependents" if status == "confirmed" else "unconfirmed"
    assert [r["fact_status"] for r in out[group]["Quantum-L9/beta"]] == [status]


@pytest.mark.parametrize(
    ("status", "current", "shown"),
    [
        ("confirmed", 1.0, "confirmed"),
        ("unconfirmed", 0.0, "unconfirmed"),
        ("confirmed", 0.0, "unconfirmed"),
        ("unconfirmed", 1.0, "unconfirmed"),
    ],
)
def test_of_a_status_and_a_score_the_weaker_is_shown(
    status: str, current: float, shown: str
) -> None:
    ceg = Answer(_with_status(status, {"dimension_scores": {"current_statement": current}}))
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    rows = [r for g in ("dependents", "unconfirmed") for found in out[g].values() for r in found]
    assert [r["fact_status"] for r in rows] == [shown]


class Gapped(Answer):
    gaps: tuple[str, ...] = ()

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {**super().call(action, payload), "fact_status_gaps": list(self.gaps)}


@pytest.mark.parametrize("scores", [{}, {"dimension_scores": {}}])
def test_without_a_status_and_a_score_the_row_is_not_known(scores: Any) -> None:
    """And the other rows stay. A row that CEG could not read says so itself."""
    row = dependency("beta")
    del row["dimension_scores"]
    row |= scores
    row["candidate"]["reference_id"] = REFERENCE
    ceg = Gapped(row, dependency("gone", current=0.0))
    ceg.gaps = (REFERENCE,)
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: ceg, units)
    (kept,), (left,) = out["dependents"]["Quantum-L9/beta"], out["unconfirmed"]["Quantum-L9/gone"]
    assert (kept["fact_status"], left["fact_status"]) == ("not_known", "unconfirmed")
    assert "ask again" in kept["status_gap"] and "status_gap" not in left


def test_a_provider_that_ceg_could_not_read_says_so() -> None:
    ceg = Gapped(provider(A), provider(B))
    ceg.gaps = (B,)
    read, unread = topology_ceg.ask("command", lambda: ceg)["providers"]
    assert "status_gap" not in read
    assert (unread["fact_status"], "ask again" in unread["status_gap"]) == ("not_known", True)


@pytest.mark.parametrize(
    ("status", "declared", "refers", "answered"),
    [
        ("confirmed", "confirmed", "unconfirmed", "OK"),
        ("unconfirmed", "unconfirmed", "confirmed", "OK"),
        ("confirmed", "unconfirmed", "confirmed", "CEG_UNAVAILABLE"),
        ("confirmed", "confirmed", "retired", "CEG_UNAVAILABLE"),
    ],
)
def test_where_a_reference_is_declared_decides_its_status(
    status: str, declared: str, refers: str, answered: str
) -> None:
    """And a reference is retired as a whole or not at all."""
    facts = [
        fact(declared, B, "DECLARED_IN"),
        fact(refers, A, "REFERS_TO", withdrawn=WITHDRAWN),
    ]
    row = dependency("beta", current=float(status == "confirmed"))
    row["fact_status"] = {"status": status, "facts": facts, "truncated": False}
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Answer(row), units)
    assert out["status"] == answered


@pytest.mark.parametrize("cut", [False, True])
def test_a_reference_to_another_repository_is_no_answer(cut: bool) -> None:
    ended = [fact("retired", t, k, withdrawn=WITHDRAWN) for t, k in ((B, "DECLARED_IN"),)]
    row = {"candidate": {"reference_id": REFERENCE}, "fact_status": stated(*ended, truncated=cut)}
    other = {**row, "candidate": {"reference_id": REFERENCE, "repository_id": B}}
    live = dependency("beta")
    named = [fact("confirmed", B, "DECLARED_IN"), fact("confirmed", B, "REFERS_TO")]
    declared = [fact("confirmed", A, "DECLARED_IN"), fact("confirmed", A, "REFERS_TO")]
    for answer, status in (
        (Stated(retired=[row]), "OK"),
        (Stated(retired=[other]), "CEG_UNAVAILABLE"),
        (Stated({**live, "fact_status": stated(*named)}), "CEG_UNAVAILABLE"),
        (Stated({**live, "fact_status": stated(*declared)}), "CEG_UNAVAILABLE"),
    ):
        out = topology_ceg.dependents("Quantum-L9/alpha", lambda answer=answer: answer, units)
        assert out["status"] == status


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("evidence_ref", {"note": "x"}),
        ("evidence_ref", None),
        ("version", {"note": "x"}),
        ("version", True),
        ("reason", ["x"]),
        ("at", 1),
    ],
)
def test_a_fact_carries_plain_values_only(field: str, value: Any) -> None:
    ended = fact("retired", withdrawn=dict(WITHDRAWN))
    (ended if field == "evidence_ref" else ended["withdrawn"])[field] = value
    out = topology_ceg.ask(
        "command", lambda: Stated(retired=[retired_row(B, "repository_id", ended)])
    )
    assert (out["status"], out["providers"]) == ("CEG_UNAVAILABLE", [])
    named = topology_ceg.ask(
        "command", lambda: Stated(provider(A, stated(fact("confirmed", note=1))))
    )
    assert "note" not in named["providers"][0]["facts"][0]


def test_what_ceg_could_not_read_is_named() -> None:
    class Gaps(Answer):
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            return {"candidates": [], "fact_status_gaps": self.rows}

    gaps = ["retired_candidates", B]
    assert topology_ceg.ask("command", lambda: Gaps(*gaps))["fact_status_gaps"] == gaps
    assert topology_ceg.ask("command", Answer)["fact_status_gaps"] == []
    gaps = ["retired_candidates", REFERENCE]
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Gaps(*gaps), units)
    assert out["fact_status_gaps"] == gaps
    for other in ("words", {"note": 1}):
        out = topology_ceg.ask("command", lambda other=other: Gaps(other))
        assert out["status"] == "CEG_UNAVAILABLE"


def test_a_cut_list_of_facts_is_not_judged() -> None:
    """The fact that decides may be the one that was left out."""
    row = provider(A, stated(fact("unconfirmed"), truncated=True) | {"status": "confirmed"})
    (kept,) = topology_ceg.ask("command", lambda: Stated(row))["providers"]
    assert (kept["fact_status"], kept["facts_truncated"]) == ("confirmed", True)


def test_only_retired_references_are_not_nothing_observed() -> None:
    ended = fact("retired", A, "REFERS_TO", withdrawn=WITHDRAWN)
    row = retired_row(REFERENCE, "reference_id", ended)
    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Stated(retired=[row]), units)
    assert (out["status"], out["dependents"], out["possibly_cut_off"]) == ("OK", {}, False)
    assert (len(out["retired"]), out["retired"][0]["declared_in"]) == (1, None)


@pytest.mark.parametrize("status", ["unconfirmed", "retired"])
def test_verify_reports_a_provider_of_this_run_that_is_not_confirmed(
    tmp_path: Path, status: str
) -> None:
    class Kinds:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            good = provider(B, stated(fact("confirmed")))
            if payload["query"]["capability_kind"] != "command":
                return Stated(good).call(action, payload)
            if status == "retired":
                return Stated(good, retired=[retired_row(A)]).call(action, payload)
            return Stated(good, provider(A, stated(fact(status)))).call(action, payload)

    out = topology_ceg.verify(write_run(tmp_path), Kinds)
    assert out["status"] == "INCOMPLETE"
    command = out["kinds"]["command"]
    assert (command["present"], command[status], command["missing"]) == (1, [A], [])
    assert out["kinds"]["http-route"] == {
        "present": 1,
        "missing": [],
        "unconfirmed": [],
        "retired": [],
        "status_not_known": 0,
        "not_in_this_run": [],
    }


def test_verify_counts_a_provider_without_a_status_and_does_not_fail_it(tmp_path: Path) -> None:
    run, ceg = write_run(tmp_path), FakeCeg()
    topology_ceg.send(run, lambda: ceg, live=True)
    out = topology_ceg.verify(run, lambda: ceg)
    assert (out["status"], out["kinds"]["command"]["status_not_known"]) == ("OK", 2)


# --------------------------------------------------------------------------- feed

NOON = datetime(2026, 12, 30, 12, tzinfo=UTC)


@pytest.fixture
def refresh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """``feed`` over a run the lowering would have written, against one fake CEG."""
    ceg = FakeCeg()

    def lowered(_ceg: Path, work: Path, _root: str) -> Path:
        (work / "run").mkdir(exist_ok=True)
        return write_run(work / "run")

    index = {"units": 13, "bundle_root": "/packets"}
    monkeypatch.setattr(topology_ceg, "write_index", lambda _out: index)
    monkeypatch.setattr(topology_ceg, "lower", lowered)
    for name in ("send", "verify"):
        whole = getattr(topology_ceg, name)

        def wrapped(run: Any, port: Any = None, whole: Any = whole, **k: Any) -> Any:
            # ``feed`` passes its own port explicitly (the feed key); the fake stands in for it.
            return whole(run, lambda: ceg, **k)

        monkeypatch.setattr(topology_ceg, name, wrapped)

    def run(live: bool = True, at: datetime = NOON) -> dict[str, Any]:
        return topology_ceg.feed(tmp_path, tmp_path / "work", live=live, now=lambda: at)

    run.ceg = ceg  # type: ignore[attr-defined]
    return run


def test_a_refresh_reports_counts_and_a_repeat_creates_nothing(refresh: Any) -> None:
    first, again = refresh(), refresh()
    assert (first["status"], first["created"], first["accepted_rows"]) == ("OK", 4, 8)
    assert (first["verified"], first["missing"], first["units"]) == (3, 0, 13)
    assert (first["not_confirmed"], first["status_not_known"]) == (0, 3)
    assert (first["newest_publication"], first["age_hours"]) == ("2026-12-29T07:21:45+00:00", 28.6)
    assert (again["status"], again["created"]) == ("OK", 0)


def test_a_refresh_names_the_oldest_publication_too(
    refresh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One busy repository must not hide a silent one behind the newest time."""
    times = ["9 2026-12-30T03:00:00Z", "10 2026-12-01T00:00:00Z"]
    whole = topology_ceg.load_run
    monkeypatch.setattr(
        topology_ceg, "load_run", lambda run: ({**whole(run)[0], "publications": times}, [])
    )
    out = refresh(live=False)
    assert out["oldest_publication"] == "2026-12-01T00:00:00+00:00"
    assert out["newest_publication"] == "2026-12-30T03:00:00+00:00"


def test_a_dry_refresh_sends_nothing(refresh: Any) -> None:
    out = refresh(live=False)
    assert (out["status"], out["accepted_rows"], refresh.ceg.calls) == ("DRY_RUN", 0, [])


def test_an_old_publication_is_sent_and_is_stale(refresh: Any) -> None:
    out = refresh(at=datetime(2027, 1, 2, tzinfo=UTC))
    assert (out["status"], out["accepted_rows"]) == ("STALE", 8)
    assert topology_ceg._EXIT["STALE"] == 3


def test_a_refresh_never_prints_a_name_a_file_or_an_error_text(refresh: Any) -> None:
    documents = [refresh()]
    refresh.ceg.fail = {"provides": planner_ceg.CegFailure("ValidationError", f"bad row {A} x.py")}
    documents.append(refresh())
    assert (documents[1]["status"], documents[1]["stopped_at"]) == ("REFUSED", "send")
    text = json.dumps(documents)
    assert not [word for word in ("Quantum-L9", "alpha", "x.py", "bad row") if word in text]


def test_a_refused_lowering_stops_before_anything_is_sent(
    refresh: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: Any) -> Path:
        raise topology_ceg.RunRefused("bundle of Quantum-L9/alpha")

    monkeypatch.setattr(topology_ceg, "lower", refuse)
    out = refresh()
    assert (out["status"], out["stopped_at"], refresh.ceg.calls) == ("REFUSED", "lower", [])
    assert "alpha" not in json.dumps(out)


# --------------------------------------------------------------------------- audit of #2502


@pytest.mark.parametrize(
    ("claimed", "facts"),
    [
        ("confirmed", [fact("retired", withdrawn=WITHDRAWN)]),
        ("confirmed", [fact("unconfirmed")]),
        ("unconfirmed", [fact("retired", withdrawn=WITHDRAWN)]),
        ("retired", [fact("retired", withdrawn=WITHDRAWN), fact("confirmed", ROUTE)]),
    ],
)
def test_a_status_that_its_own_whole_list_of_facts_contradicts_is_no_answer(
    claimed: str, facts: list[dict[str, Any]]
) -> None:
    """F-2502-1. A row has its best fact's status. Where the list is whole and says otherwise, a
    retired fact would be offered as confirmed, or a confirmed one be listed as retired."""
    row = provider(A, {"status": claimed, "facts": facts, "truncated": False})
    ceg = Stated(retired=[row]) if claimed == "retired" else Stated(row)
    out = topology_ceg.ask("command", lambda: ceg)
    assert (out["status"], out["providers"]) == ("CEG_UNAVAILABLE", [])
    assert "malformed answer" in out["detail"]


def test_every_status_that_a_row_or_one_of_its_facts_shows_is_explained() -> None:
    """F-2502-2. A confirmed row may hold unconfirmed and retired facts; their words need the
    explanation too, above all that ``unconfirmed`` does not show an end."""
    old = fact("retired", "capability:command:3", withdrawn=WITHDRAWN)
    row = provider(A, stated(fact("confirmed"), fact("unconfirmed", ROUTE), old))
    out = topology_ceg.ask("command", lambda: Stated(row))
    shown = {f["status"] for r in out["providers"] for f in r["facts"]}
    assert shown == {"confirmed", "unconfirmed", "retired"}
    assert shown <= set(out["status_means"])


@pytest.mark.parametrize("gaps", [["reference:9"], None])
def test_a_reference_with_neither_status_nor_score_is_not_known(gaps: Any) -> None:
    """F-2502-4. Pack 0.10.0 sends no score, and no status for a reference that ended while CEG read
    it (named in ``fact_status_gaps``) or while CEG's setting is off. The rest is still answered."""
    known, unread = dependency("beta", line=3), dependency("beta", line=9)
    for row, name in ((known, "reference:3"), (unread, "reference:9")):
        row["candidate"]["reference_id"] = name
        row["dimension_scores"] = {"states_dependency": 1.0}
    if gaps:
        known["fact_status"] = stated(fact("confirmed", B, "DECLARED_IN"))

    class Gaps(Answer):
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            return {**super().call(action, payload), "fact_status_gaps": gaps}

    out = topology_ceg.dependents("Quantum-L9/alpha", lambda: Gaps(known, unread), units)
    assert out["status"] == "OK", out.get("detail")
    shown = [r["fact_status"] for r in out["dependents"]["Quantum-L9/beta"]]
    assert shown == (["confirmed", "not_known"] if gaps else ["not_known", "not_known"])
