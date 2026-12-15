"""Strategic Plan revision check against the bound projection (FP-1 S3a)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import strategic_plan  # noqa: E402

GRAPH = strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
CANDIDATE = strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
DIGEST = "sha256:" + "0" * 64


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
        "graph_digest": DIGEST,
    }


def judge(doc: Any) -> dict[str, Any]:
    return strategic_plan.check_graph(doc, GRAPH, CANDIDATE)


def test_the_bound_projection_is_the_strategic_plan_graph_schema() -> None:
    assert GRAPH["properties"]["schema"]["const"] == "l9.strategic-plan-graph/v1"
    assert CANDIDATE["properties"]["schema"]["const"] == "l9.strategic-plan-revision-candidate/v1"


def test_a_well_formed_revision_is_structure_valid_never_pass() -> None:
    verdict = judge(revision())
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]
    assert verdict["graph_digest_binding"] == "UNVERIFIED"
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
