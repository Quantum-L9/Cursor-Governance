"""Scoped downstream handoff from one Plan node (FP-1 S5a; admission evidence SPA-01 PR-4)."""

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
    # A bare revision, however well formed, carries no admission evidence.
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(**args)
    assert refused.value.reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert refused.value.reasons[1].startswith("RETRIEVAL_EVIDENCE_ABSENT")
    assert len(refused.value.reasons) == 2
    args["acceptance_criteria"] = []
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(**args)
    assert refused.value.reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert refused.value.reasons[1].startswith("RETRIEVAL_EVIDENCE_ABSENT")
    assert refused.value.reasons[2].startswith("ACCEPTANCE_CRITERIA_MISSING")
    assert len(refused.value.reasons) == 3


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


def test_cli_refuses_a_bare_revision_and_names_admission(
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
    assert out["reasons"][0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert out["reasons"][1].startswith("RETRIEVAL_EVIDENCE_ABSENT")
    assert len(out["reasons"]) == 2
    ac.write_text("[]", "utf-8")
    assert strategic_handoff.main(argv) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("RETRIEVAL_EVIDENCE_ABSENT")
    assert reasons[2].startswith("ACCEPTANCE_CRITERIA_MISSING")
    assert len(reasons) == 3


def test_every_structural_reason_is_named_together() -> None:
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(None, "n:commit", {"a": 1}, "  ")
    reasons = refused.value.reasons
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert [r.split(":", 1)[0] for r in reasons[1:]] == [
        "RETRIEVAL_EVIDENCE_ABSENT",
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
    assert refused.value.reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert refused.value.reasons[1].startswith("RETRIEVAL_EVIDENCE_ABSENT")
    assert refused.value.reasons[2:] == ["PROJECTION_UNRESOLVED: projection gone"]


# --------------------------------------------------------------------------- admission evidence

DEEP = "Deep prerequisite nobody downstream needs to read"


def deep_revision() -> dict[str, Any]:
    """``revision()`` plus a two-step dependency chain under the handed-off node."""
    doc = revision()
    doc["nodes"] += [
        {"ref": "n:dep", "kind": "strategic_target", "statement": "Direct prerequisite"},
        {"ref": "n:deep", "kind": "strategic_target", "statement": DEEP},
        {"ref": "n:root", "kind": "strategic_goal", "statement": "The organization continues"},
    ]
    doc["relations"] += [
        {"ref": "r:5", "relation": "depends_on", "source_ref": "n:commit", "target_ref": "n:dep"},
        {"ref": "r:6", "relation": "depends_on", "source_ref": "n:dep", "target_ref": "n:deep"},
        {"ref": "r:7", "relation": "advances", "source_ref": "n:goal", "target_ref": "n:root"},
    ]
    return doc


def retrieval(**overrides: Any) -> dict[str, Any]:
    """A ``strategic_plan.py retrieve-verify`` document with a verified admission."""
    graph = deep_revision()
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-retrieval/v1",
        "status": "VERIFIED",
        "reasons": [],
        "plan_ref": graph["plan_ref"],
        "revision_ref": graph["revision_ref"],
        "graph_digest": graph["graph_digest"],
        "graph_digest_binding": "UNVERIFIED",
        "manifest_record": {
            "record_id": "mem:manifest-1",
            "original_digest": "sha256:" + "3" * 64,
            "idempotency_key": "strategic-plan:plan:l9:plan:l9@r1",
        },
        "admission": {"status": "VERIFIED", "candidate_ref": "candidate:1"},
        "lineage": [{"revision_ref": graph["revision_ref"], "record_id": "mem:manifest-1"}],
        "revision": graph,
        "authority_effect": "none",
    }
    doc.update(overrides)
    return doc


def cut(document: Any, **overrides: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "revision": None,
        "node_ref": "n:commit",
        "acceptance_criteria": CRITERIA,
        "authority_ceiling": CEILING,
        "retrieval": document,
        "ceiling_vocabulary": None,
    }
    args.update(overrides)
    return strategic_handoff.build_handoff(**args)


def refusal(document: Any, **overrides: Any) -> list[str]:
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        cut(document, **overrides)
    return refused.value.reasons


def test_a_verified_retrieval_with_a_verified_admission_yields_a_handoff() -> None:
    handoff = cut(retrieval())
    assert handoff["schema"] == "l9.planner-bounded-handoff/v1"
    assert handoff["goal"] == "Ship FP-1"
    assert handoff["acceptance_criteria"] == CRITERIA
    assert handoff["authority_ceiling"] == CEILING
    assert handoff["admission_evidence"] == "VERIFIED"
    assert handoff["authority_effect"] == "none"
    assert "can only be narrower" in handoff["receiver_authority"]
    assert handoff["source"] == {
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r1",
        "graph_digest": D,
        "node_ref": "n:commit",
        "node_kind": "strategic_commitment",
        "manifest_record_id": "mem:manifest-1",
        "graph_digest_binding": "UNVERIFIED",
    }


def test_the_handoff_names_what_the_node_advances_and_its_whole_dependency_chain() -> None:
    handoff = cut(retrieval())
    # advances is followed upward: the goal it advances and the goal that goal advances.
    assert handoff["advances_toward"] == [
        {"ref": "n:goal", "kind": "strategic_goal", "statement": "Planner is operational"},
        {"ref": "n:root", "kind": "strategic_goal", "statement": "The organization continues"},
    ]
    # Dependency-complete, by ref: the transitive depends_on closure, external ends included.
    assert handoff["dependency_closure"] == ["n:deep", "n:dep", "x:ext"]


def test_the_handoff_is_one_node_never_the_graph() -> None:
    handoff = cut(retrieval())
    dumped = json.dumps(handoff)
    assert "nodes" not in handoff and "relations" not in handoff
    # A node unrelated to n:commit, and a transitive dependency's statement, never leak.
    assert "Unrelated goal" not in dumped
    assert DEEP not in dumped
    assert "n:other" not in dumped


def test_a_recorded_admission_needs_an_explicit_acceptance_and_is_stamped() -> None:
    recorded = retrieval(admission={"status": "RECORDED"})
    reasons = refusal(recorded)
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("ADMISSION_RECORDED_NOT_REVERIFIED")
    assert len(reasons) == 2
    handoff = cut(recorded, accept_recorded_admission=True)
    assert handoff["admission_evidence"] == "RECORDED_NOT_REVERIFIED"
    # The acceptance flag opens nothing but RECORDED.
    for status in (None, "UNVERIFIED", "REFUSED", "recorded"):
        reasons = refusal(retrieval(admission={"status": status}), accept_recorded_admission=True)
        assert reasons[1].startswith("ADMISSION_NOT_VERIFIED")
    assert refusal(retrieval(admission=None))[1].startswith("ADMISSION_NOT_VERIFIED")


@pytest.mark.parametrize(
    "status",
    [
        "PROVEN_ABSENT",
        "RETRIEVAL_FAILED",
        "PERMISSION_DENIED",
        "SERVICE_UNAVAILABLE",
        "PLAN_HEAD_AMBIGUOUS",
        "REJECTED",
        None,
    ],
)
def test_only_a_verified_retrieval_cuts_a_handoff(status: Any) -> None:
    reasons = refusal(retrieval(status=status), accept_recorded_admission=True)
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("RETRIEVAL_NOT_VERIFIED")


def test_a_candidate_is_refused_as_retrieval_and_inside_one() -> None:
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1", "proposed_graph": revision()}
    reasons = refusal(cand)
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("RETRIEVAL_DOCUMENT_INVALID")
    # A bare revision presented as retrieval evidence is refused the same way.
    assert refusal(deep_revision())[1].startswith("RETRIEVAL_DOCUMENT_INVALID")
    reasons = refusal(retrieval(revision=cand))
    assert any(r.startswith("REVISION_INVALID") and "candidate" in r for r in reasons)


def test_the_retrieval_must_name_its_manifest_and_agree_with_its_revision() -> None:
    reasons = refusal(retrieval(manifest_record=None))
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("MANIFEST_RECORD_MISSING")
    reasons = refusal(retrieval(graph_digest="sha256:" + "9" * 64, revision_ref="plan:l9@r2"))
    assert reasons[1] == (
        "RETRIEVAL_IDENTITY_MISMATCH: the document and its revision disagree on "
        "revision_ref, graph_digest"
    )


def test_a_second_revision_beside_retrieval_evidence_is_refused() -> None:
    reasons = refusal(retrieval(), revision=revision())
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("REVISION_SOURCE_AMBIGUOUS")


def test_with_admission_shown_only_the_structural_reasons_are_named() -> None:
    assert refusal(retrieval(), node_ref="n:missing") == [
        "NODE_NOT_FOUND: 'n:missing' is not a node of this revision"
    ]
    reasons = refusal(retrieval(), acceptance_criteria=[], authority_ceiling=" ")
    assert [r.split(":", 1)[0] for r in reasons] == [
        "ACCEPTANCE_CRITERIA_MISSING",
        "AUTHORITY_CEILING_MISSING",
    ]


# --------------------------------------------------------------------------- authority ceiling

VOCABULARY = {
    "vocabulary_ref": "fixture/action-ceiling.v1",
    "actions": ["inspect", "local_write", "commit", "push"],
}


def test_without_a_declared_vocabulary_the_ceiling_is_carried_unverified() -> None:
    handoff = cut(retrieval(), ceiling_vocabulary=None)
    assert handoff["authority_ceiling"] == CEILING
    assert handoff["authority_ceiling_check"] == "UNVERIFIED_NO_DECLARED_VOCABULARY"
    assert handoff["authority_ceiling_vocabulary"] is None


def test_a_declared_vocabulary_checks_the_ceiling() -> None:
    stated = {"push": False, "commit": True, "local_write": True, "inspect": True}
    handoff = cut(retrieval(), authority_ceiling=json.dumps(stated), ceiling_vocabulary=VOCABULARY)
    assert handoff["authority_ceiling"] == stated
    assert list(handoff["authority_ceiling"]) == VOCABULARY["actions"]
    assert handoff["authority_ceiling_check"] == "CHECKED_AGAINST_DECLARED_VOCABULARY"
    assert handoff["authority_ceiling_vocabulary"] == "fixture/action-ceiling.v1"
    assert handoff["authority_effect"] == "none"


@pytest.mark.parametrize(
    "ceiling",
    [
        CEILING,
        json.dumps({"inspect": True}),
        json.dumps({"inspect": True, "local_write": True, "commit": True, "push": "no"}),
        json.dumps(
            {"inspect": True, "local_write": True, "commit": True, "push": False, "merge": True}
        ),
        json.dumps(["inspect"]),
    ],
)
def test_a_ceiling_outside_the_declared_vocabulary_is_refused(ceiling: str) -> None:
    reasons = refusal(retrieval(), authority_ceiling=ceiling, ceiling_vocabulary=VOCABULARY)
    assert len(reasons) == 1
    assert reasons[0].startswith("AUTHORITY_CEILING_NOT_IN_VOCABULARY: fixture/action-ceiling.v1")


def test_the_vocabulary_is_read_from_the_mode_contract_and_never_guessed(tmp_path: Path) -> None:
    mode = tmp_path / "MODE.yaml"
    mode.write_text("plan_access:\n  coding_agents: bounded handoff only\n", "utf-8")
    assert strategic_handoff.declared_ceiling_vocabulary(mode) is None
    mode.write_text(
        "plan_access:\n  handoff_authority_ceiling:\n"
        "    vocabulary_ref: fixture/action-ceiling.v1\n"
        "    actions: [inspect, local_write, commit, push]\n",
        "utf-8",
    )
    assert strategic_handoff.declared_ceiling_vocabulary(mode) == VOCABULARY
    # Declared but malformed, or unreadable, refuses: it never degrades to an unchecked ceiling.
    for body in (
        "plan_access:\n  handoff_authority_ceiling: anything\n",
        "plan_access:\n  handoff_authority_ceiling:\n    vocabulary_ref: x\n    actions: []\n",
        "plan_access:\n  handoff_authority_ceiling:\n    actions: [a, a]\n",
    ):
        mode.write_text(body, "utf-8")
        with pytest.raises(strategic_handoff.HandoffRefused, match="VOCABULARY_UNREADABLE"):
            strategic_handoff.declared_ceiling_vocabulary(mode)
    with pytest.raises(strategic_handoff.HandoffRefused, match="MODE_CONTRACT_UNREADABLE"):
        strategic_handoff.declared_ceiling_vocabulary(tmp_path / "absent.yaml")


def test_an_unreadable_vocabulary_declaration_refuses_the_handoff(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    mode = tmp_path / "MODE.yaml"
    mode.write_text("plan_access:\n  handoff_authority_ceiling: anything\n", "utf-8")
    monkeypatch.setattr(strategic_handoff, "MODE_PATH", mode)
    reasons = refusal(retrieval(), ceiling_vocabulary=strategic_handoff.FROM_MODE)
    assert len(reasons) == 1
    assert reasons[0].startswith("AUTHORITY_CEILING_VOCABULARY_UNREADABLE")


# --------------------------------------------------------------------------- cli


def _cli(tmp_path: Path, document: Any, *extra: str) -> list[str]:
    inputs = tmp_path / "inputs"
    inputs.mkdir(exist_ok=True)
    (inputs / "retrieval.json").write_text(json.dumps(document), "utf-8")
    (inputs / "ac.json").write_text(json.dumps(CRITERIA), "utf-8")
    return [
        "handoff",
        "--retrieval",
        str(inputs / "retrieval.json"),
        "--node",
        "n:commit",
        "--acceptance-criteria",
        str(inputs / "ac.json"),
        "--authority-ceiling",
        CEILING,
        *extra,
    ]


def test_cli_assembles_a_handoff_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _cli(tmp_path, retrieval())
    before = {path.name: path.read_bytes() for path in (tmp_path / "inputs").iterdir()}
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert strategic_handoff.main(argv) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ASSEMBLED"
    assert out["authority_effect"] == "none"
    assert out["handoff"]["source"]["manifest_record_id"] == "mem:manifest-1"
    assert out["handoff"]["admission_evidence"] == "VERIFIED"
    # Nothing is written: the working directory stays empty and the inputs are untouched.
    assert list(work.iterdir()) == []
    assert {path.name: path.read_bytes() for path in (tmp_path / "inputs").iterdir()} == before


def test_cli_recorded_admission_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    recorded = retrieval(admission={"status": "RECORDED"})
    assert strategic_handoff.main(_cli(tmp_path, recorded)) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["reasons"][0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert out["reasons"][1].startswith("ADMISSION_RECORDED_NOT_REVERIFIED")
    assert strategic_handoff.main(_cli(tmp_path, recorded, "--accept-recorded-admission")) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["handoff"]["admission_evidence"] == "RECORDED_NOT_REVERIFIED"


def test_cli_refuses_an_absent_plan_and_a_candidate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    absent = retrieval(status="PROVEN_ABSENT", revision=None, admission=None, manifest_record=None)
    assert strategic_handoff.main(_cli(tmp_path, absent)) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("RETRIEVAL_NOT_VERIFIED")
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1"}
    assert strategic_handoff.main(_cli(tmp_path, cand)) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[1].startswith("RETRIEVAL_DOCUMENT_INVALID")
