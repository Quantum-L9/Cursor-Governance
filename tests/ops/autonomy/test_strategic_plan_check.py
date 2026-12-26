"""Strategic Plan revision check against the bound projection (FP-1 S3a)."""

from __future__ import annotations

import copy
import hashlib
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
DIGEST = "sha256:" + "0" * 64


def bound(doc: dict[str, Any], field: str) -> dict[str, Any]:
    """*doc* with *field* set to the digest of the document without that field."""
    body = {key: value for key, value in doc.items() if key != field}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {**doc, field: "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()}


def revision() -> dict[str, Any]:
    document = {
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
        ],
        "provenance": {"source": "fixture"},
    }
    return bound(document, "graph_digest")


def judge(doc: Any) -> dict[str, Any]:
    return strategic_plan.check_graph(doc, GRAPH, CANDIDATE)


def test_the_bound_projection_is_the_strategic_plan_graph_schema() -> None:
    assert GRAPH["properties"]["schema"]["const"] == "l9.strategic-plan-graph/v1"
    assert CANDIDATE["properties"]["schema"]["const"] == "l9.strategic-plan-revision-candidate/v1"


def test_a_well_formed_revision_is_structure_valid_never_pass() -> None:
    verdict = judge(revision())
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]
    assert verdict["graph_digest_binding"] == "VERIFIED"
    assert "confers no Strategic Authority" in verdict["claim"]


def test_a_revision_candidate_is_never_the_plan() -> None:
    doc = {"schema": "l9.strategic-plan-revision-candidate/v1", "proposed_graph": revision()}
    verdict = judge(doc)
    assert verdict["status"] == "REJECTED"
    assert "revision candidate" in verdict["findings"][0]


@pytest.mark.parametrize("field", list(GRAPH["required"]))
def test_every_required_field_is_enforced(field: str) -> None:
    doc = revision()
    del doc[field]
    assert f"missing required {field!r}" in " ".join(judge(doc)["findings"])


@pytest.mark.parametrize(
    "field", ["priority", "confidence", "budget", "schedule", "execution_state"]
)
def test_fields_the_schema_does_not_admit_are_refused(field: str) -> None:
    doc = revision()
    doc[field] = 1
    assert f"{field!r} is not an admitted Plan graph field" in " ".join(judge(doc)["findings"])


def test_node_kind_and_relation_kind_come_from_the_projection() -> None:
    bad_node = revision()
    bad_node["nodes"][0]["kind"] = "task"
    assert judge(bad_node)["status"] == "REJECTED"
    bad_relation = revision()
    bad_relation["relations"][0]["relation"] = "blocks"
    assert judge(bad_relation)["status"] == "REJECTED"


def test_undeclared_node_field_is_refused() -> None:
    doc = revision()
    doc["nodes"][0]["priority"] = 1
    assert "'priority' is not a declared field" in " ".join(judge(doc)["findings"])


def test_empty_intent_or_nodes_fail_min_items() -> None:
    for field in ("strategic_intent_refs", "nodes"):
        doc = revision()
        doc[field] = []
        assert "needs at least 1" in " ".join(judge(doc)["findings"])


def test_graph_digest_must_be_a_semantic_digest() -> None:
    doc = revision()
    doc["graph_digest"] = "sha256:short"
    assert "sha256:<64 hex>" in " ".join(judge(doc)["findings"])


def test_relation_must_touch_a_local_node() -> None:
    doc = revision()
    doc["relations"][0]["source_ref"] = "external:a"
    doc["relations"][0]["target_ref"] = "external:b"
    assert "neither endpoint" in " ".join(judge(doc)["findings"])


def test_enables_requires_a_local_hypothesis() -> None:
    missing = revision()
    del missing["relations"][1]["hypothesis_ref"]
    assert "requires hypothesis_ref" in " ".join(judge(missing)["findings"])
    wrong = revision()
    wrong["relations"][1]["hypothesis_ref"] = "n:goal"
    assert "local strategic_hypothesis" in " ".join(judge(wrong)["findings"])


def test_supersedes_source_local_and_same_kind() -> None:
    doc = revision()
    doc["relations"].append(
        {"ref": "r:3", "relation": "supersedes", "source_ref": "n:goal", "target_ref": "n:commit"}
    )
    assert "target must be the source's kind" in " ".join(judge(doc)["findings"])
    external = revision()
    external["relations"].append(
        {"ref": "r:4", "relation": "supersedes", "source_ref": "x:old", "target_ref": "n:goal"}
    )
    assert "source must be a node of this revision" in " ".join(judge(external)["findings"])


def test_duplicate_node_refs_are_refused() -> None:
    doc = revision()
    doc["nodes"].append(copy.deepcopy(doc["nodes"][0]))
    assert "duplicate ref" in " ".join(judge(doc)["findings"])


def test_non_object_input_is_rejected_not_raised() -> None:
    assert judge(["not", "a", "plan"])["status"] == "REJECTED"


def test_cli_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good = tmp_path / "good.json"
    good.write_text(json.dumps(revision()), "utf-8")
    assert strategic_plan.main(["check", "--file", str(good)]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", "utf-8")
    assert strategic_plan.main(["check", "--file", str(bad)]) == 1
    capsys.readouterr()


@pytest.mark.parametrize("item_type", ["mystery", None])
def test_unsupported_array_item_schema_fails_closed(item_type: str | None) -> None:
    """Codex #2147: an array item type the checker does not understand never passes."""
    schema = copy.deepcopy(GRAPH)
    schema["properties"]["nodes"]["items"]["type"] = item_type
    verdict = strategic_plan.check_graph(revision(), schema, CANDIDATE)
    assert verdict["status"] == "REJECTED"
    assert "item schema" in " ".join(verdict["findings"])


def test_unreadable_projection_is_unresolved_not_valid(tmp_path: Path) -> None:
    with pytest.raises(strategic_plan.ProjectionUnreadable):
        strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA, root=tmp_path)


# --- field types the planning-episode schema uses, and rule-driven digests (ADR-0064) -------

EPISODE = strategic_plan.load_schema(strategic_plan.EPISODE_SCHEMA)
GRAPH_DIGEST_RULE = (
    "graph_digest_is_semantic_digest_of_this_document_without_its_graph_digest_field"
)
EPISODE_DIGEST_RULE = (
    "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
)


def episode() -> dict[str, Any]:
    document = {
        "schema": "l9.strategic-planning-episode/v1",
        "episode_ref": "episode:1",
        "plan_ref": "plan:l9",
        "plan_revision_ref": "plan:l9@r1",
        "plan_graph_digest": DIGEST,
        "strategic_authority_ref": "l9.authority/strategic",
        "strategic_intent_refs": ["intent:promotion"],
        "objective_refs": ["objective:planner-operational"],
        "current_meta_view": {"ref": "l9.compose/strategic-planning-context@2", "digest": DIGEST},
        "trigger_sources": [{"ref": "pr:2338", "digest": DIGEST}],
        "workspace": {
            "decision_question": "Does the merged change move a target?",
            "observations": [{"ref": "o:1", "statement": "It merged", "source_refs": ["pr:2338"]}],
            "assumptions": [],
            "candidate_paths": [],
            "evaluations": [],
            "material_unknowns": ["Whether it is deployed", {"ref": "u:2", "statement": "Usage"}],
        },
        "recommendation": {
            "outcome": "retain_current_plan",
            "authority_effect": "none",
            "candidate_path_ref": None,
        },
        "provenance": {"source": "fixture"},
    }
    return bound(document, "episode_digest")


def test_the_episode_schema_uses_the_two_types_and_a_valid_episode_passes() -> None:
    recommendation = EPISODE["properties"]["recommendation"]["fields"]
    workspace = EPISODE["properties"]["workspace"]["fields"]
    assert recommendation["candidate_path_ref"]["type"] == "semantic_ref_or_null"
    assert workspace["material_unknowns"]["type"] == "unknown_list"
    verdict = strategic_plan.check_episode(episode(), EPISODE)
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]
    assert verdict["authority_effect"] == "none"
    assert verdict["episode_digest_binding"] == "VERIFIED"


@pytest.mark.parametrize("value", [None, "path:1"])
def test_semantic_ref_or_null_accepts_null_or_a_reference(value: Any) -> None:
    doc = episode()
    doc["recommendation"]["candidate_path_ref"] = value
    doc = bound(doc, "episode_digest")
    assert strategic_plan.check_episode(doc, EPISODE)["status"] == "STRUCTURE_VALID"


@pytest.mark.parametrize("value", ["", "   ", 3, ["path:1"], {"ref": "path:1"}, False])
def test_semantic_ref_or_null_refuses_anything_else(value: Any) -> None:
    doc = episode()
    doc["recommendation"]["candidate_path_ref"] = value
    verdict = strategic_plan.check_episode(doc, EPISODE)
    assert "must be null or a non-empty semantic reference" in " ".join(verdict["findings"])


@pytest.mark.parametrize("value", [[], ["one unknown"], [{"ref": "u:1"}], ["a", {"b": 1}]])
def test_unknown_list_accepts_recorded_unknowns_including_none(value: Any) -> None:
    doc = episode()
    doc["workspace"]["material_unknowns"] = value
    doc = bound(doc, "episode_digest")
    assert strategic_plan.check_episode(doc, EPISODE)["status"] == "STRUCTURE_VALID"


@pytest.mark.parametrize("value", [None, "unknown", [""], [3], [None], [["nested"]], {"a": 1}])
def test_unknown_list_refuses_what_is_not_a_list_of_recorded_unknowns(value: Any) -> None:
    doc = episode()
    doc["workspace"]["material_unknowns"] = value
    verdict = strategic_plan.check_episode(doc, EPISODE)
    assert "must be a list of recorded unknowns" in " ".join(verdict["findings"])


def test_episode_structure_is_enforced_from_the_projection() -> None:
    doc = episode()
    del doc["current_meta_view"]
    doc["confidence"] = 0.9
    doc["recommendation"]["authority_effect"] = "admit"
    findings = " ".join(strategic_plan.check_episode(doc, EPISODE)["findings"])
    assert "missing required 'current_meta_view'" in findings
    assert "'confidence' is not a declared episode field" in findings
    assert "recommendation.authority_effect: must be 'none'" in findings
    assert strategic_plan.check_episode(["not", "an", "object"], EPISODE)["status"] == "REJECTED"


def test_a_type_the_code_does_not_understand_still_fails_closed() -> None:
    schema = copy.deepcopy(EPISODE)
    schema["properties"]["plan_ref"] = {"type": "semantic_ref_or_wildcard"}
    findings = strategic_plan.check_episode(episode(), schema)["findings"]
    assert any("is not understood; cannot judge it" in finding for finding in findings)


def test_a_rule_is_declared_only_where_and_how_the_projection_declares_it() -> None:
    assert strategic_plan.rule_listed(GRAPH, GRAPH_DIGEST_RULE)
    assert not strategic_plan.rule_listed(fx.UNRULED_GRAPH, GRAPH_DIGEST_RULE)
    assert strategic_plan.rule_listed({"semantic_rules": [GRAPH_DIGEST_RULE]}, GRAPH_DIGEST_RULE)
    assert not strategic_plan.rule_listed({"semantic_rules": GRAPH_DIGEST_RULE}, "graph")
    assert not strategic_plan.rule_listed(
        {"revision_rules": {GRAPH_DIGEST_RULE: True}}, GRAPH_DIGEST_RULE
    )
    enabled = strategic_plan.rule_enabled
    assert enabled({"candidate_rules": {"a_rule": True}}, "candidate_rules", "a_rule")
    for value in (False, "true", 1, None, {"enabled": True}):
        assert not enabled({"candidate_rules": {"a_rule": value}}, "candidate_rules", "a_rule")
    assert not enabled({"revision_rules": {"a_rule": True}}, "candidate_rules", "a_rule")
    assert not enabled({"candidate_rules": ["a_rule"]}, "candidate_rules", "a_rule")


def test_a_digest_is_computed_only_under_its_declared_rule() -> None:
    ruled, _ = fx.ruled_schemas()
    good = revision()
    undeclared = strategic_plan.check_graph(good, fx.UNRULED_GRAPH, CANDIDATE)
    assert undeclared["graph_digest_binding"] == "UNVERIFIED", "no declared rule: not computed"
    verdict = strategic_plan.check_graph(good, ruled, CANDIDATE)
    assert verdict["status"] == "STRUCTURE_VALID"
    assert verdict["graph_digest_binding"] == "VERIFIED"
    assert GRAPH_DIGEST_RULE in verdict["claim"]
    assert "confers no Strategic Authority" in verdict["claim"]
    wrong = strategic_plan.check_graph({**good, "graph_digest": DIGEST}, ruled, CANDIDATE)
    assert wrong["status"] == "REJECTED"
    assert wrong["graph_digest_binding"] == "UNVERIFIED"
    assert "graph_digest: does not bind the revision content" in " ".join(wrong["findings"])
    # The episode rule does not verify a graph, and a rule for another field verifies nothing.
    other = copy.deepcopy(fx.UNRULED_GRAPH)
    other["semantic_rules"].append(EPISODE_DIGEST_RULE)
    assert (
        strategic_plan.check_graph(good, other, CANDIDATE)["graph_digest_binding"] == "UNVERIFIED"
    )
    assert strategic_plan.digest_binding(good, ruled, "not_a_digest_field") == "UNVERIFIED"


def test_the_episode_digest_is_rule_driven_too() -> None:
    unruled = copy.deepcopy(EPISODE)
    unruled["semantic_rules"] = [r for r in unruled["semantic_rules"] if r != EPISODE_DIGEST_RULE]
    ruled = copy.deepcopy(unruled)
    ruled["semantic_rules"].append(EPISODE_DIGEST_RULE)
    good = episode()
    assert strategic_plan.check_episode(good, unruled)["episode_digest_binding"] == "UNVERIFIED"
    assert strategic_plan.check_episode(good, ruled)["episode_digest_binding"] == "VERIFIED"
    wrong = strategic_plan.check_episode({**good, "episode_digest": DIGEST}, ruled)
    assert wrong["status"] == "REJECTED"
    assert "episode_digest: does not bind" in " ".join(wrong["findings"])
