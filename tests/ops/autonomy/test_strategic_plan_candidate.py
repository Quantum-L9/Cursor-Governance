"""Plan revision candidates and the refusing admission path (FP-1 S4a)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402

GRAPH = strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
CANDIDATE = strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
D = "sha256:" + "1" * 64


def proposed() -> dict[str, Any]:
    """A well-formed successor revision r2 of plan:l9, predecessor r1."""
    document = {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r2",
        "predecessor_revision_ref": "plan:l9@r1",
        "strategic_authority_ref": "l9.authority/strategic",
        "scope": "organization",
        "strategic_intent_refs": ["intent:promotion"],
        "objective_refs": ["objective:planner-operational"],
        "nodes": [
            {"ref": "n:goal", "kind": "strategic_goal", "statement": "Planner is operational"},
            {"ref": "n:commit", "kind": "strategic_commitment", "statement": "Ship FP-1"},
        ],
        "relations": [
            {"ref": "r:1", "relation": "advances", "source_ref": "n:commit", "target_ref": "n:goal"}
        ],
        "provenance": {"source": "fixture"},
    }
    return {**document, "graph_digest": fx.digest_without(document, "graph_digest")}


def resealed(document: dict[str, Any]) -> dict[str, Any]:
    """*document* with the digest its changed content has, so only the binding can fail."""
    return {**document, "graph_digest": fx.digest_without(document, "graph_digest")}


def candidate() -> dict[str, Any]:
    document = {
        "schema": "l9.strategic-plan-revision-candidate/v1",
        "candidate_ref": "cand:1",
        "plan_ref": "plan:l9",
        "predecessor": {"revision_ref": "plan:l9@r1", "graph_digest": D},
        "proposed_graph": {
            "ref": "plan:l9@r2",
            "schema_ref": "l9.schema/strategic-plan-graph@1",
            "digest": proposed()["graph_digest"],
        },
        "reasoning_episode": {"ref": "episode:1", "digest": D},
        "strategic_authority_ref": "l9.authority/strategic",
        "rationale_refs": ["pr:2145"],
        "provenance": {"source": "fixture"},
    }
    return {**document, "candidate_digest": fx.digest_without(document, "candidate_digest")}


def judge(doc: Any, graph: Any = strategic_plan.OMITTED) -> dict[str, Any]:
    return strategic_plan.check_candidate(doc, CANDIDATE, GRAPH, graph)


def test_a_well_formed_candidate_is_structure_valid_and_has_no_authority() -> None:
    verdict = judge(candidate(), proposed())
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]
    assert verdict["authority_effect"] == "none_until_admitted"
    assert verdict["digest_bindings"] == "VERIFIED"


@pytest.mark.parametrize("field", list(CANDIDATE["required"]))
def test_every_required_candidate_field_is_enforced(field: str) -> None:
    doc = candidate()
    del doc[field]
    assert f"missing required {field!r}" in " ".join(judge(doc)["findings"])


def test_nested_candidate_objects_are_checked_from_the_projection() -> None:
    doc = candidate()
    doc["proposed_graph"]["schema_ref"] = "l9.schema/something-else@1"
    assert judge(doc)["status"] == "REJECTED"
    doc = candidate()
    del doc["predecessor"]["graph_digest"]
    assert "missing required 'graph_digest'" in " ".join(judge(doc)["findings"])


def test_undeclared_candidate_field_is_refused() -> None:
    doc = candidate()
    doc["admitted"] = True
    assert "'admitted' is not a declared candidate field" in " ".join(judge(doc)["findings"])


def test_proposed_graph_must_conform_and_bind_plan_and_predecessor() -> None:
    bad = proposed()
    bad["priority"] = 1
    assert any(f.startswith("proposed_graph:") for f in judge(candidate(), bad)["findings"])
    other_plan = proposed()
    other_plan["plan_ref"] = "plan:other"
    assert "plan_ref differs" in " ".join(judge(candidate(), resealed(other_plan))["findings"])
    other_pred = proposed()
    other_pred["predecessor_revision_ref"] = "plan:l9@r0"
    assert "predecessor_revision_ref differs" in " ".join(
        judge(candidate(), resealed(other_pred))["findings"]
    )
    other_rev = proposed()
    other_rev["revision_ref"] = "plan:l9@r9"
    assert "revision_ref differs" in " ".join(judge(candidate(), resealed(other_rev))["findings"])


def test_proposed_graph_digest_must_equal_the_candidates_declared_digest() -> None:
    """F-fpplanner-03: two declared digests that disagree are refused, not left UNVERIFIED."""
    graph = proposed()
    graph["nodes"][1]["statement"] = "Ship something else"
    graph = resealed(graph)
    verdict = judge(candidate(), graph)
    assert verdict["status"] == "REJECTED"
    assert "graph_digest differs from proposed_graph.digest" in " ".join(verdict["findings"])


def test_a_revision_that_is_its_own_predecessor_is_refused() -> None:
    """F-fpplanner-03: a successor revision must not reuse its predecessor's revision_ref."""
    doc = candidate()
    doc["proposed_graph"]["ref"] = "plan:l9@r1"
    graph = proposed()
    graph["revision_ref"] = "plan:l9@r1"
    for verdict in (judge(doc, graph), judge(doc)):
        assert verdict["status"] == "REJECTED"
        assert "equals predecessor.revision_ref" in " ".join(verdict["findings"])


@pytest.mark.parametrize("hosted", [False, True])
def test_admit_refuses_on_the_bound_projection_and_emits_no_write_arguments(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    hosted: bool,
) -> None:
    """ADR-0064 replaced the unconditional refusal with a grant check. On the bound
    projection, with no operator instruction and planner mode off, every condition that is
    not met is named, and nothing that could be written is emitted. The host and the agent
    are fixed here so the verdict does not depend on where the suite runs."""
    host = strategic_plan.Host(
        session="11111111-2222-3333-4444-555555555555",
        hosted=hosted,
        remote_session="session_01PlannerActsHere00000000" if hosted else "",
    )
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: host)
    monkeypatch.setattr(strategic_plan._plan_write(), "resolve_agent_id", lambda: "claude-code")
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps(candidate()), "utf-8")
    graph = tmp_path / "graph.json"
    graph.write_text(json.dumps(proposed()), "utf-8")
    argv = ["admit", "--file", str(path), "--proposed-graph", str(graph)]
    assert strategic_plan.main([*argv, "--workspace", str(tmp_path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["authority_effect"] == "none"
    named = {reason.split(":", 1)[0] for reason in out["reasons"]}
    expected = {
        "MODE_NOT_ACTIVE",
        "PREDECESSOR_NOT_CURRENT",
        "NO_OPERATOR_INSTRUCTION",
        "RETRIEVAL_KEY_UNDECLARED",
    } - ({"RETRIEVAL_KEY_UNDECLARED"} if _key_is_declared() else set())
    if hosted:
        expected.add("INSTRUCTION_EVENT_REQUIRED")
    assert named == expected
    assert not {"parts", "phase_lock", "write_governed"} & set(out)


def _key_is_declared() -> bool:
    """Whether the planner mode contract already declares ``plan_access.retrieval_key``."""
    key = strategic_plan._retrieval_key(None)
    return not isinstance(key, Exception)


def test_the_superseded_unconditional_refusal_is_kept_and_no_longer_the_answer() -> None:
    """Nothing is deleted: the old seam stays importable, marked superseded."""
    old = strategic_plan.admit_refusal()
    assert old["status"] == "REFUSED" and old["reason"].startswith("GRANT_UNRESOLVED")
    assert "Superseded" in (strategic_plan.admit_refusal.__doc__ or "")


def test_admit_without_a_proposed_graph_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps(candidate()), "utf-8")
    assert strategic_plan.main(["admit", "--file", str(path), "--workspace", str(tmp_path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert any(r.startswith("PROPOSED_GRAPH_NOT_SUPPLIED") for r in out["reasons"])


def test_digest_bindings_stay_unverified_until_the_projection_declares_the_rules() -> None:
    verdict = strategic_plan.check_candidate(
        candidate(), fx.UNRULED_CANDIDATE, fx.UNRULED_GRAPH, proposed()
    )
    assert verdict["digest_bindings"] == "UNVERIFIED"
    assert verdict["digest_binding_detail"] == {
        "candidate_digest": "UNVERIFIED",
        "proposed_graph.digest": "UNVERIFIED",
    }


def test_candidate_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cand = tmp_path / "c.json"
    cand.write_text(json.dumps(candidate()), "utf-8")
    graph = tmp_path / "g.json"
    graph.write_text(json.dumps(proposed()), "utf-8")
    assert (
        strategic_plan.main(["candidate", "--file", str(cand), "--proposed-graph", str(graph)]) == 0
    )
    graph.write_text("{not json", "utf-8")
    assert (
        strategic_plan.main(["candidate", "--file", str(cand), "--proposed-graph", str(graph)]) == 1
    )
    capsys.readouterr()


def test_a_supplied_null_proposed_graph_is_judged_not_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Codex #2148: JSON null as --proposed-graph is a malformed graph, never 'no graph'."""
    assert judge(candidate(), None)["status"] == "REJECTED"
    cand = tmp_path / "c.json"
    cand.write_text(json.dumps(candidate()), "utf-8")
    graph = tmp_path / "null.json"
    graph.write_text("null", "utf-8")
    argv = ["candidate", "--file", str(cand), "--proposed-graph", str(graph)]
    assert strategic_plan.main(argv) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REJECTED"


def test_an_omitted_proposed_graph_checks_the_candidate_alone() -> None:
    assert judge(candidate())["status"] == "STRUCTURE_VALID"
