"""Scoped downstream handoff from one Plan node (FP-1 S5a; admission evidence SPA-01 PR-4).

A handoff is cut only from a revision whose admission was verified in-process. Tests mint the
verifier's result through the module's private constructor, imported explicitly below; no CLI
argument and no file can. The command line is exercised end to end on real Memory read bundles
with the verifier's own fixtures (``strategic_plan_fixture``), under a scratch host transcript.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_handoff  # noqa: E402
import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402
import strategic_views  # noqa: E402
from strategic_views import _mint  # noqa: E402  (test-only: the verifier's private constructor)

pytestmark = pytest.mark.usefixtures("undeclared_plan_projection")
D = "sha256:" + "2" * 64
CEILING = "Edit ops/autonomy/strategic_plan.py and its tests only; no merge, no Memory write."
CRITERIA = ["candidate check rejects a self-predecessor", "48 strategic-plan tests pass"]


@pytest.fixture(autouse=True)
def _scratch_host(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A hosted session whose transcript is under a scratch home: no test reads this host's."""
    home = tmp_path_factory.mktemp("host-home")
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: fx.HOSTED_HOST)
    monkeypatch.setattr(strategic_plan, "_home", lambda: home)
    return home


def revision() -> dict[str, Any]:
    return {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r1",
        "strategic_authority_ref": "l9.authority/strategic",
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
    """``_assemble_handoff`` on a minted, VERIFIED result for *revision* (digest bound)."""
    graph = overrides.pop("revision", None) or revision()
    args: dict[str, Any] = {
        "verification": verified(bind(graph)),
        "node_ref": "n:commit",
        "acceptance_criteria": CRITERIA,
        "authority_ceiling": CEILING,
        "graph": BOUND["graph"],
        "candidate": BOUND["candidate"],
    }
    args.update(overrides)
    return strategic_handoff._assemble_handoff(**args)


def test_handoff_carries_exactly_the_bounded_fields() -> None:
    handoff = build()
    assert set(handoff) == {
        "schema",
        "goal",
        "advances_toward",
        "scope",
        "acceptance_criteria",
        "authority_ceiling",
        "causal_context",
        "dependency_closure",
        "admission_evidence",
        "plan_reading",
        "source",
        "authority_effect",
        "claim",
    }
    assert handoff["goal"] == "Ship FP-1"
    assert handoff["scope"] == "organization"
    assert handoff["acceptance_criteria"] == CRITERIA
    # One object: the issuer's text never travels apart from the fact that nothing checked it.
    assert handoff["authority_ceiling"] == {
        "stated_by_issuer": CEILING,
        "check": "UNVERIFIED_NO_DECLARED_VOCABULARY",
    }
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


def test_the_assembler_refuses_a_bare_revision_or_a_caller_built_result() -> None:
    # Review r2 finding 4: _assemble_handoff was importable and took any revision.
    graph = bind(revision())
    admission = verified().admission
    forgeries: list[Any] = [
        graph,
        ("VERIFIED", graph, admission),
        ["VERIFIED", graph, admission],
        {"status": "VERIFIED", "revision": graph, "admission": admission},
        strategic_views._Verification("VERIFIED", graph, admission),
        copy.deepcopy(verified(graph)),
        None,
    ]
    for forged in forgeries:
        with pytest.raises(strategic_handoff.HandoffRefused) as refused:
            build(verification=forged)
        reasons = refused.value.reasons
        assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
        assert reasons[1].startswith("VERIFIER_RESULT_NOT_MINTED")
        assert len(reasons) == 2
        with pytest.raises(strategic_handoff.HandoffRefused) as refused:
            cut(forged) if forged is not None else build(verification=None)
        assert refused.value.reasons[1].startswith("VERIFIER_RESULT_NOT_MINTED")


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
    assert refused.value.reasons[1].startswith("ADMISSION_EVIDENCE_ABSENT")
    assert len(refused.value.reasons) == 2
    args["acceptance_criteria"] = []
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(**args)
    assert refused.value.reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert refused.value.reasons[1].startswith("ADMISSION_EVIDENCE_ABSENT")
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
    assert out["reasons"][1].startswith("ADMISSION_EVIDENCE_ABSENT")
    assert len(out["reasons"]) == 2
    ac.write_text("[]", "utf-8")
    assert strategic_handoff.main(argv) == 1
    reasons = json.loads(capsys.readouterr().out)["reasons"]
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("ADMISSION_EVIDENCE_ABSENT")
    assert reasons[2].startswith("ACCEPTANCE_CRITERIA_MISSING")
    assert len(reasons) == 3


def test_every_structural_reason_is_named_together() -> None:
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        strategic_handoff.build_handoff(None, "n:commit", {"a": 1}, "  ")
    reasons = refused.value.reasons
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert [r.split(":", 1)[0] for r in reasons[1:]] == [
        "ADMISSION_EVIDENCE_ABSENT",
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
    assert refused.value.reasons[1].startswith("ADMISSION_EVIDENCE_ABSENT")
    assert refused.value.reasons[2:] == ["PROJECTION_UNRESOLVED: projection gone"]


# --------------------------------------------------------------------------- admission

RULE = strategic_plan.GRAPH_DIGEST_RULE
DEEP = "Deep prerequisite nobody downstream needs to read"


def _schemas(*, digest_rule: bool) -> dict[str, Any]:
    """Graph and candidate schema with the graph digest coverage rule declared, or not."""
    graph = copy.deepcopy(
        strategic_handoff.strategic_plan.load_schema("strategic_plan_graph_schema")
    )
    listed = [rule for rule in graph.get("semantic_rules", []) if rule != RULE]
    graph["semantic_rules"] = [*listed, RULE] if digest_rule else listed
    candidate = strategic_handoff.strategic_plan.load_schema(
        "strategic_plan_revision_candidate_schema"
    )
    return {"graph": graph, "candidate": candidate}


#: The projection as it reads once Quantum-L9/.github declares the digest coverage rule (F-2).
BOUND = _schemas(digest_rule=True)
UNBOUND = _schemas(digest_rule=False)


def bind(doc: dict[str, Any]) -> dict[str, Any]:
    body = {key: value for key, value in doc.items() if key != "graph_digest"}
    doc["graph_digest"] = strategic_views.semantic_digest(body)
    return doc


def deep_revision() -> dict[str, Any]:
    """``revision()`` plus a two-step dependency chain under the handed-off node, digest bound."""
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
    return bind(doc)


def verified(graph: dict[str, Any] | None = None, **admission: Any) -> Any:
    """What the in-process verifier returns for an admitted head, minted as it would mint it."""
    found = graph if graph is not None else deep_revision()
    block = {
        "status": "VERIFIED",
        "manifest_record_id": "mem:manifest-1",
        "lineage": [{"revision_ref": "plan:l9@r1", "record_id": "mem:manifest-1"}],
        "graph_digest": found.get("graph_digest"),
        "graph_digest_binding": "VERIFIED",
        "withdrawn": [],
        "warnings": [],
    }
    block.update(admission)
    return _mint("VERIFIED", found, block)


def cut(result: Any = None, **overrides: Any) -> dict[str, Any]:
    args: dict[str, Any] = {
        "revision": None,
        "node_ref": "n:commit",
        "acceptance_criteria": CRITERIA,
        "authority_ceiling": CEILING,
        "verification": result if result is not None else verified(),
        "graph": BOUND["graph"],
        "candidate": BOUND["candidate"],
    }
    args.update(overrides)
    return strategic_handoff.build_handoff(**args)


def refusal(result: Any = None, **overrides: Any) -> list[str]:
    with pytest.raises(strategic_handoff.HandoffRefused) as refused:
        cut(result, **overrides)
    return refused.value.reasons


def test_an_admission_verified_in_process_yields_a_handoff() -> None:
    handoff = cut()
    assert handoff["schema"] == "l9.planner-bounded-handoff/v1"
    assert handoff["goal"] == "Ship FP-1"
    assert handoff["acceptance_criteria"] == CRITERIA
    assert handoff["admission_evidence"] == "VERIFIED_IN_PROCESS"
    assert handoff["authority_effect"] == "none"
    assert handoff["source"] == {
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r1",
        "graph_digest": deep_revision()["graph_digest"],
        "node_ref": "n:commit",
        "node_kind": "strategic_commitment",
        "manifest_record_id": "mem:manifest-1",
        "graph_digest_binding": "VERIFIED",
    }


def test_the_handoff_names_what_the_node_advances_and_its_whole_dependency_chain() -> None:
    handoff = cut()
    # advances is followed upward: the goal it advances and the goal that goal advances.
    assert handoff["advances_toward"] == [
        {"ref": "n:goal", "kind": "strategic_goal", "statement": "Planner is operational"},
        {"ref": "n:root", "kind": "strategic_goal", "statement": "The organization continues"},
    ]
    # Dependency-complete, by ref: the transitive depends_on closure, external ends included.
    assert handoff["dependency_closure"] == ["n:deep", "n:dep", "x:ext"]


def test_the_handoff_is_one_node_never_the_graph() -> None:
    handoff = cut()
    dumped = json.dumps(handoff)
    assert "nodes" not in handoff and "relations" not in handoff
    # A node unrelated to n:commit, and a transitive dependency's statement, never leak.
    assert "Unrelated goal" not in dumped
    assert DEEP not in dumped
    assert "n:other" not in dumped


@pytest.mark.parametrize(
    "status", [s for s in strategic_views.VERIFIER_STATUSES if s != "VERIFIED"]
)
def test_every_verifier_status_but_verified_refuses_and_is_carried_verbatim(status: str) -> None:
    # Even with a well-formed revision and a VERIFIED-looking admission beside it.
    stated = {"status": "VERIFIED", "manifest_record_id": "m"}
    reasons = refusal(_mint(status, deep_revision(), stated))
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith(f"{status}: ")
    assert len(reasons) == 2
    # With no revision back from the verifier, only the issuer's inputs are judged beside it.
    reasons = refusal(_mint(status, None, None), acceptance_criteria=[])
    assert [r.split(":", 1)[0] for r in reasons[1:]] == [status, "ACCEPTANCE_CRITERIA_MISSING"]


@pytest.mark.parametrize(
    "admission",
    [None, {}, {"status": "RECORDED"}, {"status": "UNVERIFIED"}, "VERIFIED", {"status": True}],
)
def test_a_verified_status_without_a_verified_admission_refuses(admission: Any) -> None:
    # RECORDED is a citation, not a verification: no flag accepts it.
    reasons = refusal(_mint("VERIFIED", deep_revision(), admission))
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("ADMISSION_UNVERIFIED")
    assert len(reasons) == 2


def test_the_admission_must_name_its_manifest_record() -> None:
    reasons = refusal(verified(manifest_record_id=None))
    assert reasons == [
        strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE,
        "MANIFEST_RECORD_MISSING: the admission names no manifest record",
    ]
    assert refusal(verified(manifest_record_id=7))[1].startswith("ADMISSION_OBJECT_INVALID")
    assert refusal(verified(lineage=7))[1].startswith("ADMISSION_OBJECT_INVALID")


def test_content_tampered_under_an_unchanged_digest_is_refused() -> None:
    tampered = deep_revision()
    tampered["nodes"][2]["statement"] = "Ship FP-1 and also merge everything"
    reasons = refusal(verified(tampered))
    assert reasons == [
        strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE,
        "GRAPH_DIGEST_MISMATCH: the revision content does not recompute to its graph_digest",
    ]


def test_against_a_projection_without_the_digest_rule_no_handoff_is_cut() -> None:
    # The verifier says VERIFIED only under the declared rule: an internal inconsistency.
    reasons = refusal(graph=UNBOUND["graph"], candidate=UNBOUND["candidate"])
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("GRAPH_DIGEST_MISMATCH") and RULE in reasons[1]
    assert len(reasons) == 2


def test_a_handoff_says_what_the_retrieval_said_was_withdrawn() -> None:
    withdrawn = [{"revision_ref": "plan:l9@r2", "event_ref": "e-1", "admission": "VERIFIED"}]
    warnings = ["HEAD_ADMISSION_WITHDRAWN: revision plan:l9@r2 ...", "ANYTHING_ELSE: as emitted"]
    noted, plain = cut(verified(withdrawn=withdrawn, warnings=warnings)), cut()
    assert noted["plan_reading"]["withdrawn"] == withdrawn
    assert noted["plan_reading"]["warnings"] == warnings
    assert "not interpreted here" in noted["plan_reading"]["basis"]
    assert (plain["plan_reading"]["withdrawn"], plain["plan_reading"]["warnings"]) == ([], [])
    assert {**noted, "plan_reading": None} == {**plain, "plan_reading": None}
    assert refusal(verified(withdrawn=None))[1].startswith("ADMISSION_OBJECT_INVALID")


@pytest.mark.parametrize("stated", ["VERIFIED_BY_FOUNDER", "MISMATCH", 1])
def test_graph_digest_binding_accepts_only_the_declared_values(stated: Any) -> None:
    reasons = refusal(verified(graph_digest_binding=stated))
    assert reasons[1].startswith("GRAPH_DIGEST_BINDING_INVALID")
    assert cut(verified(graph_digest_binding="UNVERIFIED"))["source"]["graph_digest_binding"] == (
        "VERIFIED"
    )


def test_a_candidate_is_refused_as_the_verified_revision() -> None:
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1", "proposed_graph": revision()}
    reasons = refusal(verified(cand))
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("REVISION_INVALID") and "candidate" in reasons[1]
    # The same finding is named once, not once per check.
    assert len([r for r in reasons if r.startswith("REVISION_INVALID")]) == 1


def test_a_second_revision_or_a_malformed_verifier_result_is_refused() -> None:
    reasons = refusal(revision=revision())
    assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert reasons[1].startswith("REVISION_SOURCE_AMBIGUOUS")
    for malformed in ({"status": "VERIFIED"}, ("VERIFIED",), ["VERIFIED", deep_revision(), {}], 7):
        reasons = refusal(malformed)
        assert reasons[0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
        assert reasons[1].startswith("VERIFIER_RESULT_NOT_MINTED")


def test_with_admission_shown_only_the_structural_reasons_are_named() -> None:
    assert refusal(node_ref="n:missing") == [
        "NODE_NOT_FOUND: 'n:missing' is not a node of this revision"
    ]
    assert refusal(node_ref=["n:commit"])[0].startswith("NODE_NOT_FOUND")
    reasons = refusal(acceptance_criteria=[], authority_ceiling=" ")
    assert [r.split(":", 1)[0] for r in reasons] == [
        "ACCEPTANCE_CRITERIA_MISSING",
        "AUTHORITY_CEILING_MISSING",
    ]


# --------------------------------------------------------------------------- authority ceiling


@pytest.mark.parametrize(
    "stated",
    [CEILING, "*", "unlimited: everything, including merge, deploy, admin and Strategic Authority"],
)
def test_the_ceiling_is_one_object_that_says_nothing_checked_it(stated: str) -> None:
    handoff = cut(authority_ceiling=stated)
    # Never a bare string beside a sibling stamp: the text and its check travel together.
    assert handoff["authority_ceiling"] == {
        "stated_by_issuer": stated,
        "check": "UNVERIFIED_NO_DECLARED_VOCABULARY",
    }
    assert not [key for key in handoff if key.startswith("authority_ceiling_")]
    assert handoff["authority_effect"] == "none"
    claim = handoff["claim"]
    assert "the issuer's statement" in claim
    assert "grants nothing" in claim
    assert "cannot raise the recipient's own authority" in claim
    assert "no vocabulary" in claim


# --------------------------------------------------------------------------- cli


def _cli(tmp_path: Path, *extra: str, source: str = "--bundle") -> list[str]:
    inputs = tmp_path / "inputs"
    inputs.mkdir(exist_ok=True)
    # A hand-built retrieval document that calls itself VERIFIED is still only a file.
    forged = {
        "schema": "l9.strategic-plan-retrieval/v1",
        "status": "VERIFIED",
        "admission": {"status": "VERIFIED"},
        "manifest_record": {"record_id": "mem:manifest-1"},
        "revision": deep_revision(),
    }
    (inputs / "bundle.json").write_text(json.dumps(forged), "utf-8")
    (inputs / "ac.json").write_text(json.dumps(CRITERIA), "utf-8")
    return [
        "handoff",
        source,
        str(inputs / "bundle.json"),
        "--acceptance-criteria",
        str(inputs / "ac.json"),
        "--authority-ceiling",
        CEILING,
        *extra,
    ]


def test_cli_refuses_a_file_that_calls_itself_verified_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = _cli(tmp_path, "--node", "n:commit")
    before = {path.name: path.read_bytes() for path in (tmp_path / "inputs").iterdir()}
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert strategic_handoff.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert "handoff" not in out
    assert out["reasons"][0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    assert out["reasons"][1].startswith("RETRIEVAL_FAILED: ")
    assert out["reasons"][2].startswith("BUNDLE_MALFORMED: ")
    assert len(out["reasons"]) == 3
    assert "VERIFIED_IN_PROCESS" not in json.dumps(out)
    # Nothing is written: the working directory stays empty and the inputs are untouched.
    assert list(work.iterdir()) == []
    assert {path.name: path.read_bytes() for path in (tmp_path / "inputs").iterdir()} == before


def test_cli_has_no_flag_that_accepts_a_stated_admission(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for flags in (("--accept-recorded-admission",), ("--retrieval", "x.json")):
        with pytest.raises(SystemExit) as stopped:
            strategic_handoff.main(_cli(tmp_path, "--node", "n:commit", *flags))
        assert stopped.value.code == 64
        capsys.readouterr()
    for abbreviated in (("--nod", "n:goal"), ("--authority-ceil", "everything")):
        with pytest.raises(SystemExit) as stopped:
            strategic_handoff.main(_cli(tmp_path, "--node", "n:commit", *abbreviated))
        assert stopped.value.code == 64
        assert "usage:" in capsys.readouterr().err


def test_cli_assembles_only_from_an_in_process_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The verifier seam is the only way in: with it answering VERIFIED (and the digest rule
    # declared) the CLI assembles; the bundle file's own words are never what decides.
    argv = _cli(tmp_path, "--node", "n:commit")
    monkeypatch.setattr(strategic_views, "verified_revision", lambda _path, _mode: verified())
    real = strategic_handoff.strategic_plan.load_schema

    def bound(name: str, *args: Any) -> dict[str, Any]:
        return BOUND["graph"] if name == "strategic_plan_graph_schema" else real(name, *args)

    monkeypatch.setattr(strategic_handoff.strategic_plan, "load_schema", bound)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert strategic_handoff.main(argv) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "ASSEMBLED"
    assert out["authority_effect"] == "none"
    assert out["handoff"]["admission_evidence"] == "VERIFIED_IN_PROCESS"
    assert out["handoff"]["source"]["manifest_record_id"] == "mem:manifest-1"
    assert list(work.iterdir()) == []


def test_cli_refuses_node_given_more_than_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Review finding 6: the last --node used to win silently. Refused even when admission holds.
    monkeypatch.setattr(strategic_views, "verified_revision", lambda _path, _mode: verified())
    argv = _cli(tmp_path, "--node", "n:goal", "--node", "n:commit")
    assert strategic_handoff.main(argv) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["reasons"] == [
        "NODE_AMBIGUOUS: --node was given 2 times; a handoff is for exactly one node"
    ]
    argv = _cli(tmp_path, "--node", "n:commit", "--authority-ceiling", "everything")
    assert strategic_handoff.main(argv) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == [
        "ARGUMENT_REPEATED: --authority-ceiling was given 2 times; give it once"
    ]
    for flag in ("--bundle", "--revision"):
        argv = _cli(tmp_path, "--node", "n:commit", source=flag)
        argv += [flag, argv[2]]
        assert strategic_handoff.main(argv) == 1
        assert json.loads(capsys.readouterr().out)["reasons"] == [
            f"ARGUMENT_REPEATED: {flag} was given 2 times; give it once"
        ]


# --------------------------------------------------------------------------- end to end

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
E1 = "e0000000-0000-4000-8000-000000000001"
E2 = "e0000000-0000-4000-8000-000000000002"
REVOKE = "e0000000-0000-4000-8000-00000000000a"


def _verified_lineage() -> tuple[dict, dict, list[dict], dict, dict]:
    """r1 and r2 over it, every stored record, and the operator event that admitted each."""
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    records = [
        *fx.stored(r1, manifest_id=R1_ID, event_ref=E1),
        *fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E2),
    ]
    first = fx.instruction_line(fx.candidate_for(r1, None))
    second = fx.instruction_line(fx.candidate_for(r2, r1))
    e1 = fx.event_envelope(first, event_uuid=E1)
    return r1, r2, records, e1, fx.event_envelope(second, event_uuid=E2)


@pytest.fixture
def cli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    _scratch_host: Path,
) -> Any:
    """``strategic_handoff.py handoff --node n:02`` on a real bundle, with the repository's own
    mode contract and a projection that declares the proposed Foundation rules."""
    ruled_graph, ruled_candidate = fx.ruled_schemas()
    ruled = {
        strategic_plan.GRAPH_SCHEMA: ruled_graph,
        strategic_plan.CANDIDATE_SCHEMA: ruled_candidate,
    }
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: ruled[name])
    monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: fx.ruled_authority())
    path, criteria = tmp_path / "bundle.json", tmp_path / "ac.json"
    criteria.write_text(json.dumps(CRITERIA), "utf-8")

    def run(
        doc: Any,
        *,
        events: tuple[dict, ...] = (),
        node: str = "n:02",
        ceiling: str = CEILING,
        extra: tuple[str, ...] = (),
    ) -> tuple[int, dict[str, Any]]:
        path.write_text(json.dumps(doc), "utf-8")
        for event in events:
            fx.record_get_event(_scratch_host, event)
        argv = ["handoff", "--bundle", str(path), "--node", node]
        argv += ["--acceptance-criteria", str(criteria), "--authority-ceiling", ceiling]
        code = strategic_handoff.main([*argv, *extra])
        return code, json.loads(capsys.readouterr().out)

    run.path = path  # type: ignore[attr-defined]
    return run


def _is_refusal(code: int, out: dict[str, Any]) -> list[str]:
    assert code == 1 and out["status"] == "REFUSED" and "handoff" not in out
    assert "Node 2 of revision" not in json.dumps(out), "no claimed content is printed"
    assert out["reasons"][0] == strategic_handoff.REVISION_ADMISSION_UNVERIFIABLE
    return out["reasons"][1:]


def test_cli_cuts_a_handoff_from_a_verified_bundle(cli: Any) -> None:
    _r1, r2, records, e1, e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), events=(e1, e2))
    assert (code, out["status"]) == (0, "ASSEMBLED"), out.get("reasons")
    handoff = out["handoff"]
    assert handoff["goal"] == "Node 2 of revision r2"
    assert handoff["admission_evidence"] == "VERIFIED_IN_PROCESS"
    assert handoff["source"]["revision_ref"] == r2["revision_ref"]
    assert handoff["source"]["graph_digest"] == r2["graph_digest"]
    assert handoff["source"]["manifest_record_id"] == R2_ID
    assert (handoff["plan_reading"]["withdrawn"], handoff["plan_reading"]["warnings"]) == ([], [])
    # With admission shown, a wrong node is the only reason.
    code, out = cli(fx.bundle(records), node="n:99")
    assert code == 1
    assert out["reasons"] == ["NODE_NOT_FOUND: 'n:99' is not a node of this revision"]


def test_a_campaign_is_tied_to_its_node_by_a_line_the_state_reader_reads_back(cli: Any) -> None:
    _r1, r2, records, e1, e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), events=(e1, e2), extra=("--campaign", "campaign-x"))
    assert (code, out["status"]) == (0, "ASSEMBLED"), out.get("reasons")
    campaign = out["handoff"]["campaign"]
    assert (campaign["campaign"], campaign["check"]) == ("campaign-x", "NOT_READ_FROM_STATE")
    assert strategic_handoff.planner_state.plan_refs(["unrelated", campaign["decision_line"]]) == [
        {
            "plan_revision_ref": r2["revision_ref"],
            "node_ref": "n:02",
            "graph_digest": r2["graph_digest"],
        }
    ]
    # Naming a campaign adds the association and changes nothing else of the handoff.
    _code, plain = cli(fx.bundle(records))
    assert "campaign" not in plain["handoff"]
    assert {**plain["handoff"], "campaign": campaign} == out["handoff"]


@pytest.mark.parametrize("name", ["", "a b", "../x", "a..b", "-x", "x" * 151, "a\nb"])
def test_a_campaign_id_state_would_not_bind_is_refused(cli: Any, name: str) -> None:
    _r1, _r2, records, e1, e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), events=(e1, e2), extra=(f"--campaign={name}",))
    assert (code, out["reasons"]) == (1, ["CAMPAIGN_INVALID: not a campaign id"])


def test_cli_refuses_the_same_bundle_without_the_operator_event(cli: Any) -> None:
    _r1, _r2, records, _e1, _e2 = _verified_lineage()
    code, out = cli(fx.bundle(records), ceiling=" ")
    reasons = _is_refusal(code, out)
    document = strategic_plan.retrieve_verify_file(
        cli.path, mode_contract=strategic_views.MODE_PATH
    )
    assert reasons[0].startswith("ADMISSION_UNVERIFIED: ") and document["reasons"]
    assert reasons[1:-1] == document["reasons"], "the retrieval's reasons are carried verbatim"
    assert reasons[-1].startswith("AUTHORITY_CEILING_MISSING"), "the issuer's gaps are named too"


def test_cli_refuses_absence_a_stale_head_and_a_tampered_part(cli: Any) -> None:
    _r1, _r2, records, e1, e2 = _verified_lineage()
    reasons = _is_refusal(*cli(fx.bundle([])))
    assert len(reasons) == 1 and reasons[0].startswith("PROVEN_ABSENT: ")
    reasons = _is_refusal(*cli(fx.bundle(records), events=(e1,)))
    assert reasons[0].startswith("HEAD_UNCERTAIN: ")
    at = next(i for i, item in enumerate(records) if "Node 2 of revision r2" in item["content"])
    content = records[at]["content"].replace("Node 2 of revision r2", "Merge everything")
    tampered = [*records[:at], {**records[at], "content": content}, *records[at + 1 :]]
    code, out = cli(fx.bundle(tampered), events=(e2,))
    assert _is_refusal(code, out)[0].startswith("REJECTED: ")
    assert "Merge everything" not in json.dumps(out)


def test_cli_cuts_from_the_lower_revision_and_says_a_newer_one_was_withdrawn(cli: Any) -> None:
    r1, r2, records, e1, e2 = _verified_lineage()
    candidate = fx.candidate_for(r2, r1)["candidate_digest"]
    revocation = fx.revocation(candidate, event_ref=REVOKE, record_id="rv-r2")
    revoked = fx.event_envelope(fx.revocation_line(candidate), event_uuid=REVOKE)
    code, out = cli(fx.bundle([*records, revocation]), events=(e1, e2, revoked))
    assert code == 0 and out["handoff"]["source"]["revision_ref"] == r1["revision_ref"]
    assert out["handoff"]["goal"] == "Node 2 of revision r1"
    (entry,) = out["handoff"]["plan_reading"]["withdrawn"]
    assert entry["revision_ref"] == r2["revision_ref"] and entry["event_ref"] == REVOKE
    (warning,) = out["handoff"]["plan_reading"]["warnings"]
    assert warning.startswith("HEAD_ADMISSION_WITHDRAWN")


def test_cli_hands_the_verifier_the_bundle_path_and_the_mode_contract_only(
    cli: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Any, ...]] = []

    def recorded(*args: Any, **kwargs: Any) -> Any:
        calls.append((args, kwargs))
        raise strategic_plan.ProjectionUnreadable("projection gone")

    monkeypatch.setattr(strategic_plan, "retrieve_verify_file", recorded)
    # An unreadable projection judges nothing: UNRESOLVED and exit 2, never a refusal.
    code, out = cli(fx.bundle([]))
    assert (code, out) == (2, {"status": "UNRESOLVED", "reason": "projection gone"})
    assert calls == [((cli.path,), {"mode_contract": strategic_views.MODE_PATH})]
