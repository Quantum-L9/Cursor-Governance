"""Scoped downstream handoff from one Plan node (FP-1 S5a)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import strategic_handoff  # noqa: E402

D = "sha256:" + "2" * 64
CEILING = "Edit ops/autonomy/strategic_plan.py and its tests only; no merge, no Memory write."
CRITERIA = ["candidate check rejects a self-predecessor", "48 strategic-plan tests pass"]


def revision() -> dict[str, Any]:
    return {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r1",
        "strategic_authority_ref": "grant:founder-strategic",
        "scope": "organization",
        "strategic_intent_refs": ["intent:promotion"],
        "objective_refs": ["objective:planner-operational"],
        "nodes": [
            {"ref": "n:goal", "kind": "strategic_goal", "statement": "Planner is operational"},
            {"ref": "n:hyp", "kind": "strategic_hypothesis", "statement": "Receipts prove reads"},
            {"ref": "n:commit", "kind": "strategic_commitment", "statement": "Ship FP-1"},
            {"ref": "n:other", "kind": "strategic_goal", "statement": "Unrelated goal"},
        ],
        "relations": [
            {
                "ref": "r:1",
                "relation": "advances",
                "source_ref": "n:commit",
                "target_ref": "n:goal",
            },
            {
                "ref": "r:2",
                "relation": "enables",
                "source_ref": "n:commit",
                "target_ref": "n:goal",
                "hypothesis_ref": "n:hyp",
            },
            {
                "ref": "r:3",
                "relation": "depends_on",
                "source_ref": "n:commit",
                "target_ref": "x:ext",
            },
            {"ref": "r:4", "relation": "advances", "source_ref": "n:other", "target_ref": "n:goal"},
        ],
        "provenance": {"source": "fixture"},
        "graph_digest": D,
    }


def build(**overrides: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "revision": revision(),
        "node_ref": "n:commit",
        "acceptance_criteria": CRITERIA,
        "authority_ceiling": CEILING,
    }
    args.update(overrides)
    return strategic_handoff._assemble_handoff(**args)


def test_handoff_carries_exactly_the_bounded_fields() -> None:
    handoff = build()
    assert set(handoff) == {
        "schema",
        "goal",
        "scope",
        "acceptance_criteria",
        "authority_ceiling",
        "causal_context",
        "source",
        "authority_effect",
        "claim",
    }
    assert handoff["goal"] == "Ship FP-1"
    assert handoff["scope"] == "organization"
    assert handoff["acceptance_criteria"] == CRITERIA
    assert handoff["authority_ceiling"] == CEILING
    assert handoff["authority_effect"] == "none"
    assert handoff["source"]["revision_ref"] == "plan:l9@r1"
    assert handoff["source"]["node_kind"] == "strategic_commitment"


def test_causal_context_is_only_the_node_relations_with_local_statements() -> None:
    context = build()["causal_context"]
    assert [item["relation"] for item in context] == ["advances", "enables", "depends_on"]
    assert context[0]["statements"] == {"n:goal": "Planner is operational"}
    assert context[1]["statements"] == {
        "n:goal": "Planner is operational",
        "n:hyp": "Receipts prove reads",
    }
    # An external end stays a reference: no statement is invented for it.
    assert context[2]["statements"] == {}
    assert context[2]["target_ref"] == "x:ext"


def test_no_other_node_leaks_into_the_handoff() -> None:
    assert "Unrelated goal" not in json.dumps(build())


def test_a_hypothesis_node_sees_the_relation_it_justifies() -> None:
    context = build(node_ref="n:hyp")["causal_context"]
    assert [item["relation"] for item in context] == ["enables"]


@pytest.mark.parametrize("criteria", [None, [], [""], ["ok", "  "], "a string", [1]])
def test_acceptance_criteria_must_be_supplied_never_inferred(criteria: Any) -> None:
    with pytest.raises(strategic_handoff.HandoffRefused, match="ACCEPTANCE_CRITERIA_MISSING"):
        build(acceptance_criteria=criteria)


@pytest.mark.parametrize("ceiling", [None, "", "   ", 3])
def test_authority_ceiling_must_be_supplied(ceiling: Any) -> None:
    with pytest.raises(strategic_handoff.HandoffRefused, match="AUTHORITY_CEILING_MISSING"):
        build(authority_ceiling=ceiling)


def test_unknown_node_is_refused() -> None:
    with pytest.raises(strategic_handoff.HandoffRefused, match="NODE_NOT_FOUND"):
        build(node_ref="n:missing")


def test_invalid_revision_or_candidate_is_refused() -> None:
    bad = revision()
    bad["priority"] = 1
    with pytest.raises(strategic_handoff.HandoffRefused, match="REVISION_INVALID"):
        build(revision=bad)
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1"}
    with pytest.raises(strategic_handoff.HandoffRefused, match="REVISION_INVALID"):
        build(revision=cand)


def test_public_build_handoff_refuses_an_unadmitted_revision() -> None:
    args: dict[str, Any] = {
        "revision": revision(),
        "node_ref": "n:commit",
        "acceptance_criteria": CRITERIA,
        "authority_ceiling": CEILING,
    }
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(**args)
    assert refused.value.reasons == [strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE]
    args["acceptance_criteria"] = []
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(**args)
    assert refused.value.reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert refused.value.reasons[1].startswith("ACCEPTANCE_CRITERIA_MISSING")
    assert len(refused.value.reasons) == 2


def test_cli_names_deeply_nested_json_unreadable_inside_the_envelope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rev = tmp_path / "r.json"
    rev.write_text("[" * 200000, "utf-8")
    ac = tmp_path / "ac.json"
    ac.write_text(json.dumps(CRITERIA), "utf-8")
    argv = [
        "handoff",
        "--revision",
        str(rev),
        "--node",
        "n:commit",
        "--acceptance-criteria",
        str(ac),
        "--authority-ceiling",
        CEILING,
    ]
    assert strategic_handoff.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["reasons"] == [
        strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE,
        "UNREADABLE: RecursionError",
    ]


def test_cli_always_refuses_today_and_names_admission(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rev = tmp_path / "r.json"
    rev.write_text(json.dumps(revision()), "utf-8")
    ac = tmp_path / "ac.json"
    ac.write_text(json.dumps(CRITERIA), "utf-8")
    argv = [
        "handoff",
        "--revision",
        str(rev),
        "--node",
        "n:commit",
        "--acceptance-criteria",
        str(ac),
        "--authority-ceiling",
        CEILING,
    ]
    assert strategic_handoff.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["reasons"] == [strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE]
    ac.write_text("[]", "utf-8")
    assert strategic_handoff.main(argv) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("ACCEPTANCE_CRITERIA_MISSING")
    assert len(reasons) == 2


def test_every_structural_reason_is_named_together() -> None:
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(None, "n:commit", {"a": 1}, "  ")
    reasons = refused.value.reasons
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert [r.split(":", 1)[0] for r in reasons[1:]] == [
        "REVISION_INVALID",
        "ACCEPTANCE_CRITERIA_MISSING",
        "AUTHORITY_CEILING_MISSING",
    ]
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        build(node_ref="n:missing", acceptance_criteria=[], authority_ceiling=None)
    assert [r.split(":", 1)[0] for r in refused.value.reasons] == [
        "ACCEPTANCE_CRITERIA_MISSING",
        "AUTHORITY_CEILING_MISSING",
        "NODE_NOT_FOUND",
    ]


def test_build_handoff_converts_an_unreadable_projection_into_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreadable(_path: Any) -> Any:
        raise strategic_handoff.strategic_plan.ProjectionUnreadable("projection gone")

    monkeypatch.setattr(strategic_handoff.strategic_plan, "load_schema", unreadable)
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(revision(), "n:commit", CRITERIA, CEILING)
    assert refused.value.reasons == [
        strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE,
        "PROJECTION_UNRESOLVED: projection gone",
    ]
