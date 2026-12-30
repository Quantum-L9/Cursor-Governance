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
    def __init__(self, fail: dict[str, Exception] | None = None) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, dict[str, Any]] = {}
        self.fail = fail or {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, copy.deepcopy(payload)))
        if action == "match":
            kind = payload["query"]["capability_kind"]
            found = {
                edge["from_id"]
                for edge in self.edges.values()
                if self.nodes[edge["to_id"]].get("capability_kind") == kind
            }
            return {"candidates": [{"candidate": {"repository_id": r}} for r in sorted(found)]}
        entity, rows = payload["entity_type"], payload["batch"]
        if entity in self.fail:
            raise self.fail[entity]
        if entity in ("repositories", "capabilities"):
            for row in rows:
                self.nodes[row.get("repository_id") or row["capability_id"]] = row
            return {"status": "success"}
        if any(row[end] not in self.nodes for row in rows for end in ("from_id", "to_id")):
            raise planner_ceg.CegFailure("ValidationError", "missing endpoint")
        new = [row for row in rows if row["evidence_ref"] not in self.edges]
        self.edges |= {row["evidence_ref"]: row for row in new}
        created, replayed = len(new), len(rows) - len(new)
        return {"status": "success", "created_count": created, "replayed_count": replayed}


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


def test_a_bare_checkout_and_an_ended_reference_are_apart_from_dependents() -> None:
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
    assert [d["at"] for d in out["no_longer_stated"]["Quantum-L9/gone"]] == ["ci.yml:2", "ci.yml:3"]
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
        monkeypatch.setattr(
            topology_ceg, name, lambda run, whole=whole, **k: whole(run, lambda: ceg, **k)
        )

    def run(live: bool = True, at: datetime = NOON) -> dict[str, Any]:
        return topology_ceg.feed(tmp_path, tmp_path / "work", live=live, now=lambda: at)

    run.ceg = ceg  # type: ignore[attr-defined]
    return run


def test_a_refresh_reports_counts_and_a_repeat_creates_nothing(refresh: Any) -> None:
    first, again = refresh(), refresh()
    assert (first["status"], first["created"], first["accepted_rows"]) == ("OK", 4, 8)
    assert (first["verified"], first["missing"], first["units"]) == (3, 0, 13)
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
