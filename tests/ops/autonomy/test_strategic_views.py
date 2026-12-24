"""The seven Planner views and the Meta-Planner episode continuity record (SPA-01 PR-4)."""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import strategic_plan  # noqa: E402
import strategic_views  # noqa: E402

SCHEMAS = strategic_views.load_schemas()
MODE = {"views": list(strategic_views.VIEW_NAMES)}


def digest(char: str) -> str:
    return "sha256:" + char * 64


GRAPH_DIGEST = digest("a")
T, G, H, C = "strategic_target", "strategic_goal", "strategic_hypothesis", "strategic_commitment"


def node(ref: str, kind: str, statement: str, *evidence: str) -> dict[str, Any]:
    found: dict[str, Any] = {"ref": ref, "kind": kind, "statement": statement}
    if evidence:
        found["evidence_refs"] = list(evidence)
    return found


def rel(ref: str, relation: str, source: str, target: str, hypothesis: str = "") -> dict[str, Any]:
    found = {"ref": ref, "relation": relation, "source_ref": source, "target_ref": target}
    if hypothesis:
        found["hypothesis_ref"] = hypothesis
    return found


def graph() -> dict[str, Any]:
    """Three goals, eleven targets, three hypotheses, four commitments, all five relations."""
    return {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r2",
        "predecessor_revision_ref": "plan:l9@r1",
        "strategic_authority_ref": "grant:founder-strategic",
        "scope": "organization",
        "strategic_intent_refs": ["intent:continuous-organization"],
        "objective_refs": ["objective:planner-operational"],
        "nodes": [
            node("g:mission", G, "The organization runs continuously"),
            node("g:continuity", G, "Execution continues across sessions"),
            node("g:workforce", G, "Work is done by an on-demand workforce"),
            node("t:01", T, "State is live", "e:1"),
            node("t:02", T, "The Plan persists in Memory", "e:missing"),
            node("t:03", T, "A master CTO resumes from State"),
            node("t:04", T, "One thin domain exists"),
            node("t:05", T, "A workforce pool serves the domain"),
            node("t:06", T, "Lanes are scheduled by a broker"),
            node("t:07", T, "Lanes are scheduled by each CTO"),
            node("t:08", T, "Continuity through a session bridge"),
            node("t:09", T, "Continuity through native integrations"),
            node("t:10", T, "A second host resumes the same work"),
            node("t:11", T, "An unplaced experiment"),
            node("h:1", H, "Native integrations make a second host cheap"),
            node("h:old", H, "A broker removes scheduling conflicts"),
            node("h:new", H, "CTO-local scheduling removes scheduling conflicts"),
            node("c:1", C, "Finish the continuity witness first"),
            node("c:2", C, "Keep one Plan and one Plan Keeper"),
            node("c:3", C, "No new runtime for planning"),
            node("c:4", C, "Reuse the existing workforce tooling"),
        ],
        "relations": [
            rel("r:01", "advances", "g:continuity", "g:mission"),
            rel("r:02", "advances", "g:workforce", "g:mission"),
            rel("r:03", "advances", "t:01", "g:continuity"),
            rel("r:04", "advances", "t:02", "g:continuity"),
            rel("r:05", "advances", "t:03", "g:continuity"),
            rel("r:06", "advances", "t:04", "g:workforce"),
            rel("r:07", "advances", "t:05", "g:workforce"),
            rel("r:08", "advances", "t:06", "g:workforce"),
            rel("r:09", "advances", "t:07", "g:workforce"),
            rel("r:10", "advances", "t:08", "g:continuity"),
            rel("r:11", "advances", "t:09", "g:continuity"),
            rel("r:12", "advances", "t:10", "g:mission"),
            rel("r:13", "advances", "c:1", "g:continuity"),
            rel("r:14", "advances", "c:2", "g:mission"),
            rel("r:20", "depends_on", "t:02", "t:01"),
            rel("r:21", "depends_on", "t:03", "t:01"),
            rel("r:22", "depends_on", "t:03", "x:gate"),
            rel("r:23", "depends_on", "t:05", "t:04"),
            rel("r:30", "enables", "t:09", "t:10", "h:1"),
            rel("r:31", "enables", "c:4", "t:11", "h:old"),
            rel("r:40", "conflicts_with", "t:06", "t:07"),
            rel("r:50", "supersedes", "t:09", "t:08"),
            rel("r:51", "supersedes", "h:new", "h:old"),
            rel("r:52", "supersedes", "c:1", "x:prior-commitment"),
        ],
        "provenance": {"source": "fixture"},
        "graph_digest": GRAPH_DIGEST,
    }


def retrieval(revision: dict[str, Any] | None = None, **overrides: Any) -> dict[str, Any]:
    revision = revision or graph()
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-retrieval/v1",
        "status": "VERIFIED",
        "reasons": [],
        "plan_ref": revision["plan_ref"],
        "revision_ref": revision["revision_ref"],
        "graph_digest": revision["graph_digest"],
        "graph_digest_binding": "UNVERIFIED",
        "manifest_record": {"record_id": "mem:m2", "original_digest": digest("b")},
        "admission": {"status": "VERIFIED"},
        "lineage": [
            {"revision_ref": "plan:l9@r1", "record_id": "mem:m1"},
            {"revision_ref": "plan:l9@r2", "record_id": "mem:m2"},
        ],
        "revision": revision,
        "authority_effect": "none",
    }
    doc.update(overrides)
    return doc


def item(
    ref: str,
    subjects: list[str],
    rung: str,
    claim: str = "observed",
    locator: str = "",
    char: str = "1",
) -> dict[str, Any]:
    return {
        "ref": ref,
        "digest": digest(char),
        "source": {"kind": "state" if locator else "merged_pr", "locator": locator or f"pr:{ref}"},
        "subject_refs": subjects,
        "rung": rung,
        "claim_status": claim,
        "statement": f"evidence {ref}",
    }


def evidence() -> dict[str, Any]:
    return {
        "schema": "l9.planner-evidence/v1",
        "items": [
            item("e:1", ["t:01"], "deployed"),
            item("e:2", ["t:01"], "implemented"),
            item("e:3", ["t:04"], "operational", claim="hypothesized"),
            item("e:4", ["t:09"], "qualified"),
            item("e:5", ["t:09"], "qualified", claim="contradicted"),
            item("e:6", ["x:gate"], "operational"),
            item("e:7", ["t:06"], "UNKNOWN"),
            item("e:8", ["t:05"], "implemented", locator="state:campaign-x/lane-1@3"),
        ],
        "unavailable_sources": [{"kind": "command_center", "reason": "HTTP 503"}],
        "authority_effect": "none",
    }


def state() -> dict[str, Any]:
    return {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "reasons": [],
        "scopes": [
            {
                "state_ref": "state:campaign-x/lane-1@3",
                "scope": "campaign-x",
                "object": "lane-1",
                "revision": 3,
                "digest": digest("c"),
                "summary": {
                    "state": "blocked",
                    "blocker": {"what": "pool not provisioned", "owner": "ops-team"},
                    "payload_like_detail": "must never be copied into a view",
                },
            },
            {
                "state_ref": "state:campaign-x/campaign@7",
                "scope": "campaign-x",
                "object": "campaign",
                "revision": 7,
                "digest": digest("d"),
                "summary": {"status": "open"},
            },
        ],
        "changed_since": [
            {
                "state_ref_before": "state:campaign-x/lane-1@2",
                "state_ref_now": "state:campaign-x/lane-1@3",
            }
        ],
        "authority_effect": "none",
    }


def render(*args: Any, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("schemas", SCHEMAS)
    kwargs.setdefault("mode", MODE)
    return strategic_views.render(*args, **kwargs)


def full() -> dict[str, Any]:
    return render(retrieval(), evidence(), state())


def refused(*args: Any, **kwargs: Any) -> list[str]:
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        render(*args, **kwargs)
    return caught.value.reasons


def unknown_reasons(doc: dict[str, Any], view: str) -> list[tuple[str, str]]:
    return [(u["subject"], u["reason"]) for u in doc["unknowns"] if u["view"] == view]


# --------------------------------------------------------------------------- the document


def test_the_fixture_is_a_structure_valid_revision() -> None:
    verdict = strategic_plan.check_graph(graph(), SCHEMAS["graph"], SCHEMAS["candidate"])
    assert verdict["status"] == "STRUCTURE_VALID", verdict["findings"]


def test_the_document_cites_the_one_revision_it_was_derived_from() -> None:
    doc = full()
    assert doc["schema"] == "l9.planner-views/v1"
    assert doc["status"] == "RENDERED"
    assert (doc["plan_ref"], doc["revision_ref"]) == ("plan:l9", "plan:l9@r2")
    assert doc["graph_digest"] == GRAPH_DIGEST
    assert doc["graph_digest_binding"] == "UNVERIFIED"
    assert doc["authority_effect"] == "none"
    assert list(doc["views"]) == list(strategic_views.VIEW_NAMES)
    basis = doc["basis"]
    assert basis["revision_status"] == "VERIFIED"
    assert (basis["evidence"], basis["state"]) == ("present", "present")
    assert doc["refreshed_from"] is None
    bare = render(retrieval())
    assert (bare["basis"]["evidence"], bare["basis"]["state"]) == ("absent", "absent")
    assert bare["basis"]["evidence_digest"] is None


def test_the_same_inputs_give_byte_identical_output_in_any_input_order() -> None:
    first = json.dumps(full(), sort_keys=True)
    shuffled_graph, shuffled_evidence, shuffled_state = graph(), evidence(), state()
    rng = random.Random(7)
    rng.shuffle(shuffled_graph["nodes"])
    rng.shuffle(shuffled_graph["relations"])
    rng.shuffle(shuffled_evidence["items"])
    rng.shuffle(shuffled_state["scopes"])
    for found in shuffled_evidence["items"]:
        rng.shuffle(found["subject_refs"])
    second = render(retrieval(shuffled_graph), shuffled_evidence, shuffled_state)
    # The evidence and State digests identify the documents as supplied, so only the derived
    # content is compared.
    for doc in (second, comparable := json.loads(first)):
        doc["basis"].pop("evidence_digest")
        doc["basis"].pop("state_digest")
    assert json.dumps(second, sort_keys=True) == json.dumps(comparable, sort_keys=True)
    assert json.dumps(full(), sort_keys=True) == first


def test_rendering_mutates_none_of_its_inputs() -> None:
    inputs = (retrieval(), evidence(), state())
    before = copy.deepcopy(inputs)
    render(*inputs)
    assert inputs == before


def test_views_carry_no_number_readiness_and_priority_are_never_numeric() -> None:
    def walk(value: Any, path: str) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                if key == "count" or key.endswith("_count"):
                    continue
                walk(inner, f"{path}.{key}")
        elif isinstance(value, list):
            for index, inner in enumerate(value):
                walk(inner, f"{path}[{index}]")
        else:
            assert type(value) not in (int, float), f"{path} is numeric: {value!r}"

    for doc in (full(), render(retrieval()), render(retrieval(), evidence(), state(), full())):
        walk(doc["views"], "views")
        walk(doc["unknowns"], "unknowns")


def test_view_selection_and_unknown_view() -> None:
    doc = render(retrieval(), evidence(), views=["parallel_lanes", "executive_focus"])
    assert list(doc["views"]) == ["executive_focus", "parallel_lanes"]
    assert {u["view"] for u in doc["unknowns"]} <= {"executive_focus", "parallel_lanes"}
    assert refused(retrieval(), views=["roadmap"]) == ["VIEW_UNKNOWN: roadmap"]


# --------------------------------------------------------------------------- refusals


@pytest.mark.parametrize(
    "status",
    [
        "RETRIEVAL_FAILED",
        "PERMISSION_DENIED",
        "SERVICE_UNAVAILABLE",
        "PLAN_HEAD_AMBIGUOUS",
        "REJECTED",
        None,
    ],
)
def test_a_retrieval_that_is_not_verified_produces_no_views(status: Any) -> None:
    reasons = refused(retrieval(status=status))
    assert len(reasons) == 1
    assert reasons[0].startswith("REVISION_NOT_VERIFIED")


def test_proven_absence_says_there_is_no_plan_never_an_empty_one() -> None:
    absent = retrieval(status="PROVEN_ABSENT", plan_ref=None, revision_ref=None, graph_digest=None)
    absent["revision"] = None
    reasons = refused(absent)
    assert len(reasons) == 1
    assert reasons[0].startswith("NO_AUTHORITATIVE_PLAN")
    assert "There is no authoritative Plan" in reasons[0]
    assert "not an empty Plan" in reasons[0]


def test_a_candidate_or_a_bare_revision_is_not_retrieval_evidence() -> None:
    assert refused(graph())[0].startswith("RETRIEVAL_DOCUMENT_INVALID")
    cand = {"schema": "l9.strategic-plan-revision-candidate/v1", "proposed_graph": graph()}
    assert refused(cand)[0].startswith("RETRIEVAL_DOCUMENT_INVALID")
    holding_a_candidate = retrieval()
    holding_a_candidate["revision"] = cand
    inner = refused(holding_a_candidate)
    assert inner[0].startswith("REVISION_INVALID") and "candidate" in inner[0]


def test_an_invalid_revision_or_a_mismatched_identity_is_refused() -> None:
    bad = graph()
    bad["priority"] = "high"
    assert refused(retrieval(bad))[0].startswith("REVISION_INVALID")
    reasons = refused(retrieval(graph_digest=digest("f")))
    assert reasons == [
        "RETRIEVAL_IDENTITY_MISMATCH: the document and its revision disagree on graph_digest"
    ]


def test_the_mode_view_list_must_be_exactly_the_seven() -> None:
    six = {"views": list(strategic_views.VIEW_NAMES)[:-1]}
    assert refused(retrieval(), mode=six)[0].startswith("MODE_VIEWS_DRIFT")
    renamed = {"views": [*strategic_views.VIEW_NAMES[:-1], "roadmap"]}
    assert refused(retrieval(), mode=renamed)[0].startswith("MODE_VIEWS_DRIFT")
    eight = {"views": [*strategic_views.VIEW_NAMES, "roadmap"]}
    assert refused(retrieval(), mode=eight)[0].startswith("MODE_VIEWS_DRIFT")
    assert refused(retrieval(), mode={})[0].startswith("MODE_VIEWS_DRIFT")


def test_the_repository_mode_contract_declares_the_seven_views() -> None:
    assert sorted(strategic_views.mode_views(strategic_views.load_mode())) == sorted(
        strategic_views.VIEW_NAMES
    )


def test_a_graph_vocabulary_that_drifts_is_refused() -> None:
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["properties"]["relations"]["items"]["fields"]["relation"]["enum"].append(
        "blocks"
    )
    assert refused(retrieval(), schemas=schemas)[0].startswith("GRAPH_VOCABULARY_DRIFT")
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["properties"]["nodes"]["items"]["fields"]["kind"]["enum"].append(
        "strategic_initiative"
    )
    assert refused(retrieval(), schemas=schemas)[0].startswith("GRAPH_VOCABULARY_DRIFT")


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda doc: doc.update(schema="other"), "EVIDENCE_INVALID: not a"),
        (lambda doc: doc["items"][0].update(rung="done"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(rung=5), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].update(claim_status="certain"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"].append(doc["items"][0]), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0].pop("subject_refs"), "EVIDENCE_INVALID"),
        (lambda doc: doc["items"][0]["source"].pop("locator"), "EVIDENCE_INVALID"),
    ],
)
def test_a_malformed_evidence_bundle_is_refused_not_repaired(mutate: Any, expected: str) -> None:
    doc = evidence()
    mutate(doc)
    assert refused(retrieval(), doc)[0].startswith(expected)


def test_a_malformed_state_snapshot_or_previous_document_is_refused() -> None:
    assert refused(retrieval(), None, {"schema": "x"})[0].startswith("STATE_SNAPSHOT_INVALID")
    broken = state()
    broken["status"] = "FINE"
    assert refused(retrieval(), None, broken)[0].startswith("STATE_SNAPSHOT_INVALID")
    unnamed = state()
    unnamed["changed_since"] = [{"state_ref_before": "state:campaign-x/lane-1@2"}]
    assert refused(retrieval(), None, unnamed)[0].startswith("STATE_SNAPSHOT_INVALID")
    assert refused(retrieval(), None, None, {"schema": "x"})[0].startswith("PREVIOUS_VIEWS_INVALID")
    other = full()
    other["plan_ref"] = "plan:other"
    assert refused(retrieval(), None, None, other)[0].startswith("PREVIOUS_VIEWS_OTHER_PLAN")


# --------------------------------------------------------------------------- mission_and_goals


def test_mission_and_goals_lists_each_goal_with_the_targets_that_advance_it() -> None:
    view = full()["views"]["mission_and_goals"]
    assert view["mission_root"]["ref"] == "g:mission"
    assert view["mission_root"]["statement"] == "The organization runs continuously"
    assert view["top_level_goals"] == ["g:mission"]
    assert view["strategic_intent_refs"] == ["intent:continuous-organization"]
    goals = {goal["ref"]: goal for goal in view["goals"]}
    assert list(goals) == ["g:continuity", "g:mission", "g:workforce"]
    assert [t["ref"] for t in goals["g:continuity"]["targets"]] == [
        "t:01",
        "t:02",
        "t:03",
        "t:08",
        "t:09",
    ]
    assert goals["g:continuity"]["targets"][0]["statement"] == "State is live"
    assert [t["ref"] for t in goals["g:workforce"]["targets"]] == ["t:04", "t:05", "t:06", "t:07"]
    assert [t["ref"] for t in goals["g:mission"]["targets"]] == ["t:10"]
    assert goals["g:continuity"]["advances"] == ["g:mission"]
    assert goals["g:mission"]["also_advanced_by"] == [
        {"ref": "c:2", "kind": C},
        {"ref": "g:continuity", "kind": G},
        {"ref": "g:workforce", "kind": G},
    ]
    assert view["targets_advancing_nothing"] == ["t:11"]


def test_no_root_is_invented_when_the_graph_has_several_top_level_goals() -> None:
    doc = graph()
    doc["relations"] = [r for r in doc["relations"] if r["ref"] != "r:02"]
    view = render(retrieval(doc))["views"]["mission_and_goals"]
    assert view["mission_root"] is None
    assert view["top_level_goals"] == ["g:mission", "g:workforce"]
    assert "no single root" in view["root_note"]


# --------------------------------------------------------------------------- executive_focus


def test_executive_focus_shows_at_most_three_and_reports_the_tie() -> None:
    view = full()["views"]["executive_focus"]
    assert [i["ref"] for i in view["items"]] == ["c:1", "c:2", "c:3"]
    assert all(i["rule_class"] == "commitment" and i["tie_broken_by_ref"] for i in view["items"])
    assert view["items"][0]["reason"].endswith("advances g:continuity")
    assert view["ties"] == [
        {
            "rule_class": "commitment",
            "shown": ["c:1", "c:2", "c:3"],
            "not_shown": ["c:4"],
            "tie_broken_by_ref": True,
        }
    ]
    assert {"ref": "c:4", "rule_class": "commitment"} in view["not_shown"]
    assert "No number ranks" in view["rule"]


def two_commitments() -> dict[str, Any]:
    doc = graph()
    doc["nodes"] = [n for n in doc["nodes"] if n["ref"] not in ("c:3", "c:4")]
    doc["relations"] = [r for r in doc["relations"] if r["ref"] != "r:31"]
    return doc


def test_executive_focus_orders_by_structural_class_then_ref() -> None:
    # With evidence: t:01 is already satisfied, so the one unblocking prerequisite is t:04.
    view = render(retrieval(two_commitments()), evidence())["views"]["executive_focus"]
    assert [(i["ref"], i["rule_class"]) for i in view["items"]] == [
        ("c:1", "commitment"),
        ("c:2", "commitment"),
        ("t:04", "unblocking_prerequisite"),
    ]
    assert view["items"][2]["reason"].startswith("t:05 depend on it")
    assert not any(i["tie_broken_by_ref"] for i in view["items"])
    assert view["ties"] == []
    # What did not fit is named with its class, never dropped silently.
    assert {i["rule_class"] for i in view["not_shown"]} == {"changed_evidence"}
    # Without evidence nothing is satisfied: t:01 and t:04 tie for the third place.
    view = render(retrieval(two_commitments()))["views"]["executive_focus"]
    assert [i["ref"] for i in view["items"]] == ["c:1", "c:2", "t:01"]
    assert [i["tie_broken_by_ref"] for i in view["items"]] == [False, False, True]
    assert view["ties"] == [
        {
            "rule_class": "unblocking_prerequisite",
            "shown": ["t:01"],
            "not_shown": ["t:04"],
            "tie_broken_by_ref": True,
        }
    ]


def test_a_superseded_node_is_never_a_focus_item() -> None:
    doc = two_commitments()
    doc["nodes"].append(node("c:0", C, "An earlier commitment"))
    doc["relations"].append(rel("r:53", "supersedes", "c:1", "c:0"))
    view = render(retrieval(doc))["views"]["executive_focus"]
    assert "c:0" not in [i["ref"] for i in view["items"]]
    assert "c:0" not in [i["ref"] for i in view["not_shown"]]


# --------------------------------------------------------------------------- dependencies


def test_dependencies_are_satisfied_only_by_observed_evidence() -> None:
    view = full()["views"]["dependencies_and_unlocks"]
    nodes = {n["ref"]: n for n in view["nodes"]}
    assert nodes["t:02"]["depends_on"] == [
        {
            "relation_ref": "r:20",
            "target_ref": "t:01",
            "local": True,
            "state": "satisfied_by_evidence",
            "readiness": "deployed",
        }
    ]
    # An external dependency is judged only by evidence about it.
    assert [(d["target_ref"], d["state"]) for d in nodes["t:03"]["depends_on"]] == [
        ("t:01", "satisfied_by_evidence"),
        ("x:gate", "satisfied_by_evidence"),
    ]
    # Hypothesized evidence proves nothing: t:05 stays blocked on t:04.
    assert nodes["t:05"]["depends_on"][0]["state"] == "unsatisfied"
    assert nodes["t:05"]["status"] == "blocked"
    assert nodes["t:01"]["required_by"] == ["t:02", "t:03"]
    assert nodes["t:09"]["enables"] == [
        {"relation_ref": "r:30", "target_ref": "t:10", "hypothesis_ref": "h:1"}
    ]


def test_blocked_items_carry_owner_and_wake_trigger_only_where_provided() -> None:
    view = full()["views"]["dependencies_and_unlocks"]
    assert [b["ref"] for b in view["blocked"]] == ["t:05"]
    blocked = view["blocked"][0]
    assert blocked["unmet_dependencies"] == ["t:04"]
    # The State scope cited by evidence about t:05 names its blocker's owner.
    assert blocked["owner"] == "ops-team"
    assert blocked["owner_source"] == "state:campaign-x/lane-1@3"
    assert blocked["wake_trigger"]["kind"] == "dependency_evidence"
    assert blocked["wake_trigger"]["refs"] == ["t:04"]
    assert view["waiting"] == []
    # Without State nobody is invented as owner.
    doc = render(retrieval(), evidence())
    blocked = doc["views"]["dependencies_and_unlocks"]["blocked"][0]
    assert (blocked["owner"], blocked["owner_source"]) == ("UNKNOWN", "UNKNOWN")
    assert any(
        subject == "t:05" and reason.startswith("owner UNKNOWN")
        for subject, reason in unknown_reasons(doc, "dependencies_and_unlocks")
    )


def test_without_evidence_dependencies_are_unknown_and_their_nodes_wait() -> None:
    doc = render(retrieval())
    view = doc["views"]["dependencies_and_unlocks"]
    assert view["blocked"] == []
    assert [w["ref"] for w in view["waiting"]] == ["t:02", "t:03", "t:05"]
    waiting = {w["ref"]: w for w in view["waiting"]}
    assert waiting["t:03"]["unknown_dependencies"] == ["t:01", "x:gate"]
    assert waiting["t:03"]["owner"] == "UNKNOWN"
    assert (
        "t:03",
        "dependency x:gate has no evidence to judge it by",
    ) in unknown_reasons(doc, "dependencies_and_unlocks")


def test_an_external_dependency_without_evidence_stays_unknown() -> None:
    bundle = evidence()
    bundle["items"] = [i for i in bundle["items"] if i["ref"] != "e:6"]
    view = render(retrieval(), bundle)["views"]["dependencies_and_unlocks"]
    nodes = {n["ref"]: n for n in view["nodes"]}
    assert [(d["target_ref"], d["state"]) for d in nodes["t:03"]["depends_on"]] == [
        ("t:01", "satisfied_by_evidence"),
        ("x:gate", "UNKNOWN"),
    ]
    assert [w["ref"] for w in view["waiting"]] == ["t:03"]


def test_contradicted_evidence_makes_a_dependency_contested() -> None:
    doc = graph()
    doc["relations"].append(rel("r:24", "depends_on", "t:10", "t:09"))
    view = render(retrieval(doc), evidence())["views"]["dependencies_and_unlocks"]
    nodes = {n["ref"]: n for n in view["nodes"]}
    assert nodes["t:10"]["depends_on"][0]["state"] == "contested"
    assert "t:10" in [b["ref"] for b in view["blocked"]]


def test_an_enables_under_a_superseded_hypothesis_is_flagged_untraced() -> None:
    doc = full()
    untraced = doc["views"]["dependencies_and_unlocks"]["untraced_enables"]
    assert untraced == [
        {
            "relation_ref": "r:31",
            "hypothesis_ref": "h:old",
            "reason": "hypothesis h:old is superseded by h:new",
        }
    ]
    assert (
        "r:31",
        "untraced enables: hypothesis h:old is superseded by h:new",
    ) in unknown_reasons(doc, "dependencies_and_unlocks")


def test_an_enables_with_no_hypothesis_node_is_flagged_by_the_plan_model_rule() -> None:
    # The graph schema refuses such a revision today; were that constraint dropped upstream,
    # the Plan model rule alone still makes the view flag it.
    schemas = copy.deepcopy(SCHEMAS)
    schemas["graph"]["relation_constraints"].pop("enables")
    doc = graph()
    doc["relations"] += [
        {"ref": "r:32", "relation": "enables", "source_ref": "t:04", "target_ref": "t:05"},
        rel("r:33", "enables", "t:01", "t:02", "c:2"),
    ]
    view = render(retrieval(doc), schemas=schemas)["views"]["dependencies_and_unlocks"]
    flagged = {u["relation_ref"]: u["reason"] for u in view["untraced_enables"]}
    assert flagged["r:32"] == "no hypothesis_ref"
    assert (
        flagged["r:33"] == "hypothesis_ref c:2 is not a Strategic Hypothesis node of this revision"
    )
    # The rule is read from the projected Plan model, never assumed.
    schemas["model"]["relation_rules"].pop(strategic_views.ENABLES_RULE)
    view = render(retrieval(doc), schemas=schemas)["views"]["dependencies_and_unlocks"]
    assert view["untraced_enables"] == []


# --------------------------------------------------------------------------- readiness


def test_readiness_is_the_highest_rung_observed_evidence_proves() -> None:
    view = full()["views"]["evidence_and_readiness"]
    assert view["ladder"] == list(strategic_views.RUNGS)
    assert view["revision_ref"] == "plan:l9@r2"
    targets = {t["ref"]: t for t in view["targets"]}
    assert len(targets) == 11
    assert targets["t:01"]["readiness"] == "deployed"
    assert targets["t:01"]["evidence_refs"] == ["e:1"]
    assert targets["t:01"]["rungs_evidenced"] == {"implemented": ["e:2"], "deployed": ["e:1"]}
    # Hypothesized evidence proves no rung.
    assert targets["t:04"]["readiness"] == "UNKNOWN"
    assert targets["t:04"]["hypothesized_refs"] == ["e:3"]
    # Contradicting evidence is shown beside what was observed.
    assert targets["t:09"]["readiness"] == "qualified"
    assert targets["t:09"]["contradicted_by"] == ["e:5"]
    # An observed item whose own rung is UNKNOWN proves no rung.
    assert targets["t:06"]["readiness"] == "UNKNOWN"
    assert targets["t:02"]["unresolved_evidence_refs"] == ["e:missing"]
    assert view["external_subject_refs"] == ["x:gate"]
    assert view["evidence_about_no_plan_node"] == ["e:6"]
    assert view["unavailable_sources"] == [{"kind": "command_center", "reason": "HTTP 503"}]


def test_readiness_unknowns_are_collected_never_defaulted() -> None:
    doc = full()
    reasons = unknown_reasons(doc, "evidence_and_readiness")
    assert ("t:02", "cited evidence e:missing is not in the supplied evidence") in reasons
    assert ("t:04", "no observed evidence proves a rung for it") in reasons
    assert ("command_center", "evidence source unavailable: HTTP 503") in reasons
    bare = render(retrieval())
    assert {t["readiness"] for t in bare["views"]["evidence_and_readiness"]["targets"]} == {
        "UNKNOWN"
    }
    assert (
        "evidence",
        "no evidence bundle supplied: every readiness is UNKNOWN",
    ) in unknown_reasons(bare, "evidence_and_readiness")


# --------------------------------------------------------------------------- parallel_lanes


def test_parallel_lanes_are_dependency_components_of_eligible_targets() -> None:
    view = full()["views"]["parallel_lanes"]
    lanes = {lane["lane"]: lane for lane in view["lanes"]}
    assert {name: lane["targets"] for name, lane in lanes.items()} == {
        "t:01": ["t:01", "t:02", "t:03"],
        "t:04": ["t:04"],
        "t:06": ["t:06"],
        "t:07": ["t:07"],
        "t:09": ["t:09", "t:10"],
        "t:11": ["t:11"],
    }
    assert lanes["t:01"]["goals"] == ["g:continuity"]
    assert lanes["t:09"]["goals"] == ["g:continuity", "g:mission"]
    assert view["not_in_lanes"] == [
        {"ref": "t:05", "status": "blocked"},
        {"ref": "t:08", "status": "superseded"},
    ]


def test_conflicting_lanes_are_alternatives_never_parallel() -> None:
    view = full()["views"]["parallel_lanes"]
    assert view["parallel_now"] == ["t:01", "t:04", "t:09", "t:11"]
    assert view["alternatives"] == [
        {
            "relation_ref": "r:40",
            "source_ref": "t:06",
            "target_ref": "t:07",
            "lanes": ["t:06", "t:07"],
        }
    ]
    lanes = {lane["lane"]: lane for lane in view["lanes"]}
    assert lanes["t:06"]["conflicts_with_lanes"] == ["t:07"]
    assert lanes["t:07"]["conflicts_with_lanes"] == ["t:06"]
    for conflict in view["alternatives"]:
        assert not set(conflict["lanes"]) & set(view["parallel_now"])
    assert any(subject == "resources" for subject, _ in unknown_reasons(full(), "parallel_lanes"))


def test_a_dependency_path_through_another_node_joins_two_lanes() -> None:
    doc = graph()
    # t:11 depends on commitment c:4, which depends on t:04: a path, though not a direct edge.
    doc["relations"] += [
        rel("r:25", "depends_on", "t:11", "c:4"),
        rel("r:26", "depends_on", "c:4", "t:04"),
    ]
    bundle = evidence()
    bundle["items"] += [item("e:9", ["c:4"], "implemented"), item("e:10", ["t:04"], "implemented")]
    view = render(retrieval(doc), bundle)["views"]["parallel_lanes"]
    lanes = {lane["lane"]: lane["targets"] for lane in view["lanes"]}
    assert lanes["t:04"] == ["t:04", "t:05", "t:11"]
    assert "t:11" not in lanes


# --------------------------------------------------------------------------- continuity


def test_portfolio_continuity_without_a_previous_document() -> None:
    doc = full()
    view = doc["views"]["portfolio_continuity"]
    assert view["revision"] == {
        "revision_ref": "plan:l9@r2",
        "predecessor_revision_ref": "plan:l9@r1",
        "lineage": ["plan:l9@r1", "plan:l9@r2"],
    }
    assert view["blocked"] == ["t:05"]
    assert view["waiting"] == []
    assert "t:01" in view["active"] and "c:1" in view["active"]
    assert "t:05" not in view["active"] and "t:08" not in view["active"]
    assert view["superseded"] == [
        {"ref": "h:old", "superseded_by": "h:new", "relation_ref": "r:51"},
        {"ref": "t:08", "superseded_by": "t:09", "relation_ref": "r:50"},
    ]
    assert view["supersedes_outside_this_revision"] == [
        {"ref": "c:1", "supersedes": "x:prior-commitment", "relation_ref": "r:52"}
    ]
    assert view["parked"] == "UNKNOWN"
    assert view["since_previous"] == "UNKNOWN"
    reasons = unknown_reasons(doc, "portfolio_continuity")
    assert ("previous", "no previous views supplied: carry-over is UNKNOWN") in reasons
    assert any(subject == "parked" for subject, _ in reasons)


def test_state_is_cited_by_locator_and_its_payload_is_never_copied() -> None:
    view = full()["views"]["portfolio_continuity"]
    assert view["execution_state"] == [
        {
            "state_ref": "state:campaign-x/campaign@7",
            "scope": "campaign-x",
            "object": "campaign",
            "digest": digest("d"),
            "status": "open",
            "plan_refs": [],
        },
        {
            "state_ref": "state:campaign-x/lane-1@3",
            "scope": "campaign-x",
            "object": "lane-1",
            "digest": digest("c"),
            "status": "blocked",
            "plan_refs": ["t:05"],
        },
    ]
    dumped = json.dumps(full())
    assert "must never be copied into a view" not in dumped
    assert "pool not provisioned" not in dumped


def test_unavailable_state_is_not_reported_as_nothing_there() -> None:
    doc = render(retrieval(), evidence())
    assert doc["views"]["portfolio_continuity"]["execution_state"] == "UNKNOWN"
    down = state()
    down.update(status="STATE_UNAVAILABLE", scopes=[], changed_since=[])
    doc = render(retrieval(), evidence(), down)
    assert doc["basis"]["state"] == "STATE_UNAVAILABLE"
    assert doc["views"]["portfolio_continuity"]["execution_state"] == "STATE_UNAVAILABLE"
    assert any(
        "not 'nothing there'" in reason
        for _, reason in unknown_reasons(doc, "portfolio_continuity")
    )
    partial = state()
    partial.update(status="PARTIAL", reasons=["STATE_REF_UNCITABLE: campaign-x|lane-2"])
    doc = render(retrieval(), evidence(), partial)
    assert (
        "state",
        "State snapshot is PARTIAL: STATE_REF_UNCITABLE: campaign-x|lane-2",
    ) in unknown_reasons(doc, "portfolio_continuity")


def successor() -> dict[str, Any]:
    """Revision r3: t:11 is gone, t:12 is new, the commitments shrink to two."""
    doc = two_commitments()
    doc["revision_ref"], doc["predecessor_revision_ref"] = "plan:l9@r3", "plan:l9@r2"
    doc["graph_digest"] = digest("e")
    doc["nodes"] = [n for n in doc["nodes"] if n["ref"] != "t:11"]
    doc["nodes"].append(node("t:12", T, "A third host resumes the same work"))
    doc["relations"].append(rel("r:15", "advances", "t:12", "g:mission"))
    return doc


def test_portfolio_continuity_with_a_previous_document() -> None:
    previous = full()
    later_state = state()
    later_state["scopes"] = later_state["scopes"][:1]
    doc = render(retrieval(successor()), evidence(), later_state, previous)
    since = doc["views"]["portfolio_continuity"]["since_previous"]
    assert since["previous_revision_ref"] == "plan:l9@r2"
    assert since["nodes"]["appeared"] == ["t:12"]
    assert since["nodes"]["disappeared"] == ["c:3", "c:4", "t:11"]
    assert "t:01" in since["nodes"]["carried_over"]
    assert since["executive_focus"] == {
        "carried_over": ["c:1", "c:2"],
        "appeared": ["t:04"],
        "dropped": ["c:3"],
    }
    assert since["state_refs"] == {
        "carried_over": ["state:campaign-x/lane-1@3"],
        "appeared": [],
        "disappeared": ["state:campaign-x/campaign@7"],
    }


def test_stale_views_say_what_they_were_refreshed_from() -> None:
    previous = full()
    doc = render(retrieval(successor()), evidence(), state(), previous)
    assert doc["refreshed_from"]["changed"] == ["graph_digest", "revision_ref"]
    assert doc["refreshed_from"]["previous"]["revision_ref"] == "plan:l9@r2"
    assert doc["refreshed_from"]["current"]["graph_digest"] == digest("e")
    changed = evidence()
    changed["items"][1]["digest"] = digest("9")
    doc = render(retrieval(), changed, state(), previous)
    assert doc["refreshed_from"]["changed"] == ["evidence_digest"]
    # Same revision, evidence and State: nothing was stale.
    assert render(retrieval(), evidence(), state(), previous)["refreshed_from"] is None


# --------------------------------------------------------------------------- change impact


def test_change_impact_without_previous_is_measured_against_the_revision() -> None:
    doc = full()
    view = doc["views"]["strategic_change_impact"]
    assert view["trigger_basis"] == "revision_evidence_refs"
    # e:1 is already cited by t:01 in the revision, so it is not a changed input.
    changed = {t["ref"]: t["change"] for t in view["trigger_sources"]}
    assert "e:1" not in changed
    assert changed["e:2"] == "not_cited_by_revision"
    assert changed["state:campaign-x/lane-1@3"] == "state"
    assert view["seed_refs"] == ["t:01", "t:04", "t:05", "t:06", "t:09"]
    # Seeds plus what depends on them, and what a seed enables.
    assert view["affected_plan_refs"] == [
        "t:01",
        "t:02",
        "t:03",
        "t:04",
        "t:05",
        "t:06",
        "t:09",
        "t:10",
    ]
    assert [a["ref"] for a in view["affected"]] == view["affected_plan_refs"]
    assert view["conflict_frontier"] == ["t:07"]
    assert view["unresolved_refs"] == ["x:gate"]
    assert view["closure"] == {
        "plan_ref": "plan:l9",
        "plan_revision_ref": "plan:l9@r2",
        "plan_graph_digest": GRAPH_DIGEST,
        "closure_digest": "NOT_COMPUTED: no digest coverage rule is declared",
        "algorithm": "consumer_local",
    }
    state_trigger = next(t for t in view["trigger_sources"] if t["change"] == "state")
    assert state_trigger["digest"] == digest("c")
    assert state_trigger["state_ref_before"] == "state:campaign-x/lane-1@2"
    assert state_trigger["subject_refs"] == ["t:05"]


def test_change_impact_with_previous_is_the_evidence_difference() -> None:
    previous = full()
    changed = evidence()
    changed["items"][3]["digest"] = digest("9")  # e:4, about t:09
    changed["items"] = [i for i in changed["items"] if i["ref"] != "e:7"]  # withdrawn
    changed["items"].append(item("e:11", ["g:workforce"], "UNKNOWN"))
    quiet = state()
    quiet["changed_since"] = []
    view = render(retrieval(), changed, quiet, previous)["views"]["strategic_change_impact"]
    assert view["trigger_basis"] == "previous_views"
    assert [(t["ref"], t["change"]) for t in view["trigger_sources"]] == [
        ("e:11", "added"),
        ("e:4", "digest_changed"),
        ("e:7", "withdrawn"),
    ]
    assert view["seed_refs"] == ["g:workforce", "t:06", "t:09"]
    # A changed goal reaches everything that advances it; t:09 reaches what it enables.
    assert view["affected_plan_refs"] == [
        "g:workforce",
        "t:04",
        "t:05",
        "t:06",
        "t:07",
        "t:09",
        "t:10",
    ]


def test_no_changed_input_is_an_empty_closure_not_an_error() -> None:
    previous = full()
    quiet = state()
    quiet["changed_since"] = []
    view = render(retrieval(), evidence(), quiet, previous)["views"]["strategic_change_impact"]
    assert view["trigger_sources"] == []
    assert view["affected_plan_refs"] == []


def test_a_state_change_that_touches_no_plan_node_stays_unresolved() -> None:
    bundle = evidence()
    bundle["items"] = [i for i in bundle["items"] if i["ref"] != "e:8"]
    doc = render(retrieval(), bundle, state())
    view = doc["views"]["strategic_change_impact"]
    assert "state:campaign-x/lane-1@3" in view["unresolved_refs"]
    assert (
        "state:campaign-x/lane-1@3",
        "does not resolve to a Plan-owned claim of this revision",
    ) in unknown_reasons(doc, "strategic_change_impact")


def test_the_closure_traversal_is_marked_unverified_if_upstream_declares_an_algorithm() -> None:
    schemas = copy.deepcopy(SCHEMAS)
    schemas["closure"]["closure_rules"][strategic_views.CLOSURE_ALGORITHM_UNDECLARED] = False
    doc = render(retrieval(), evidence(), schemas=schemas)
    view = doc["views"]["strategic_change_impact"]
    assert view["closure"]["algorithm"] == "consumer_local_UNVERIFIED_AGAINST_DECLARATION"
    assert any(
        subject == "algorithm" for subject, _ in unknown_reasons(doc, "strategic_change_impact")
    )


def test_affected_closure_follows_justification_and_nothing_else() -> None:
    relations = tuple(graph()["relations"])
    closure = strategic_views.affected_closure
    assert closure(relations, {"t:01"}) == {"t:01", "t:02", "t:03"}
    # A hypothesis reaches what is enabled under it; a conflict or supersession reaches nothing.
    assert closure(relations, {"h:1"}) == {"h:1", "t:10"}
    assert closure(relations, {"t:07"}) == {"t:07"}
    assert closure(relations, {"t:08"}) == {"t:08"}
    assert closure(relations, set()) == set()


# --------------------------------------------------------------------------- cli


def test_cli_renders_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    for name, doc in (("r", retrieval()), ("e", evidence()), ("s", state())):
        (inputs / f"{name}.json").write_text(json.dumps(doc), "utf-8")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    argv = [
        "render",
        "--revision",
        str(inputs / "r.json"),
        "--evidence",
        str(inputs / "e.json"),
        "--state",
        str(inputs / "s.json"),
    ]
    assert strategic_views.main(argv) == 0
    first = capsys.readouterr().out
    assert json.loads(first)["status"] == "RENDERED"
    (inputs / "p.json").write_text(first, "utf-8")
    assert strategic_views.main([*argv, "--previous", str(inputs / "p.json")]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["refreshed_from"] is None
    assert second["views"]["strategic_change_impact"]["trigger_basis"] == "previous_views"
    assert strategic_views.main([*argv, "--view", "executive_focus"]) == 0
    assert list(json.loads(capsys.readouterr().out)["views"]) == ["executive_focus"]
    assert list(work.iterdir()) == []
    assert sorted(path.name for path in inputs.iterdir()) == [
        "e.json",
        "p.json",
        "r.json",
        "s.json",
    ]


def test_cli_refusals_and_unreadable_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "r.json"
    absent = retrieval(status="PROVEN_ABSENT")
    absent["revision"] = None
    path.write_text(json.dumps(absent), "utf-8")
    assert strategic_views.main(["render", "--revision", str(path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert out["authority_effect"] == "none"
    assert "views" not in out
    assert out["reasons"][0].startswith("NO_AUTHORITATIVE_PLAN")
    path.write_text("[" * 200000, "utf-8")
    assert strategic_views.main(["render", "--revision", str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == [
        "UNREADABLE: revision (RecursionError)"
    ]
    assert strategic_views.main(["render", "--revision", str(tmp_path / "absent.json")]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"] == [
        "UNREADABLE: revision (FileNotFoundError)"
    ]


def test_cli_reports_an_unreadable_projection_as_unresolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "r.json"
    path.write_text(json.dumps(retrieval()), "utf-8")
    monkeypatch.setattr(strategic_plan, "PROJECTIONS", tmp_path / "gone")
    assert strategic_views.main(["render", "--revision", str(path)]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


# --------------------------------------------------------------------------- episodes

EPISODE_MODE = {
    "plan_access": {
        "retrieval_key": {
            "namespace": "quantum-l9",
            "repository": "Quantum-L9/Cursor-Governance",
            "tags": {
                "revision_manifest": "strategic-plan-revision",
                "planning_episode": "strategic-planning-episode",
                "outcome_evidence": "strategic-outcome-evidence",
            },
        }
    }
}
EPISODE_TAG, OUTCOME_TAG = "strategic-planning-episode", "strategic-outcome-evidence"
#: A reduced episode schema that uses only the types the structural validator judges at
#: origin/main, so the VALID path is asserted independently of validator coverage.
JUDGEABLE_SCHEMA: dict[str, Any] = {
    "properties": {
        "schema": {"const": "l9.strategic-planning-episode/v1"},
        "episode_ref": {"type": "semantic_ref"},
        "plan_ref": {"type": "semantic_ref"},
        "plan_revision_ref": {"type": "semantic_ref"},
        "plan_graph_digest": {"type": "semantic_digest"},
        "episode_digest": {"type": "semantic_digest"},
        "workspace": {"type": "object"},
        "recommendation": {"type": "object"},
    },
    "required": ["schema", "episode_ref", "plan_ref", "plan_revision_ref", "workspace"],
}


def episode(ref: str, revision_ref: str = "plan:l9@r2") -> dict[str, Any]:
    return {
        "schema": "l9.strategic-planning-episode/v1",
        "episode_ref": ref,
        "plan_ref": "plan:l9",
        "plan_revision_ref": revision_ref,
        "plan_graph_digest": GRAPH_DIGEST,
        "episode_digest": digest("7"),
        "workspace": {
            "decision_question": f"What should {ref} decide?",
            "observations": [],
            "assumptions": [
                {"ref": "a:1", "statement": "State stays reachable", "status": "provisional"}
            ],
            "candidate_paths": [
                {"ref": "p:1", "statement": "Retain the Plan", "disposition": "considered"},
                {"ref": "p:2", "statement": "Reorder t:04", "disposition": "rejected"},
            ],
            "evaluations": [{"ref": "v:1", "subject_ref": "p:1", "result": "favorable"}],
            "material_unknowns": [],
        },
        "recommendation": {"outcome": "retain_current_plan", "authority_effect": "none"},
    }


def record(record_id: str, tag: str, content: Any, created: str, **extra: Any) -> dict[str, Any]:
    found = {
        "record_id": record_id,
        "content": content if isinstance(content, str) else json.dumps(content),
        "original_digest": digest("8"),
        "idempotency_key": f"{tag}:{record_id}",
        "tags": [tag, "agent:claude-code"],
        "created_by": "claude-code",
        "provenance": {"repository": "Quantum-L9/Cursor-Governance"},
        "references": [],
        "created_at": created,
        "status": "active",
    }
    found.update(extra)
    return found


def outcome(evidence_ref: str, subjects: list[str], rung: str = "operational") -> dict[str, Any]:
    return {
        "schema": "l9.strategic-outcome-evidence/v1",
        "plan_ref": "plan:l9",
        "revision_ref": "plan:l9@r2",
        "evidence": item(evidence_ref, subjects, rung),
    }


def bundle(records: list[dict[str, Any]], **overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "l9.strategic-plan-memory-read/v1",
        "query": {
            "namespace": "quantum-l9",
            "repository": "Quantum-L9/Cursor-Governance",
            "tags": [EPISODE_TAG, OUTCOME_TAG],
        },
        "outcome": "RECORDS" if records else "EMPTY",
        "complete": True,
        "error": None,
        "records": records,
    }
    doc.update(overrides)
    return doc


def continuity(doc: Any, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("mode", EPISODE_MODE)
    kwargs.setdefault("schema", JUDGEABLE_SCHEMA)
    return strategic_views.episodes(doc, **kwargs)


def standard_records() -> list[dict[str, Any]]:
    return [
        record("mem:e2", EPISODE_TAG, episode("episode:2"), "2026-12-24T10:00:00Z"),
        record("mem:e1", EPISODE_TAG, episode("episode:1", "plan:l9@r1"), "2026-12-23T10:00:00Z"),
        # Matched by the Memory record reference.
        record(
            "mem:o1",
            OUTCOME_TAG,
            outcome("e:o1", ["t:01"]),
            "2026-12-24T12:00:00Z",
            references=["mem:e1"],
        ),
        # Matched by the episode ref among the evidence subjects.
        record("mem:o2", OUTCOME_TAG, outcome("e:o2", ["episode:1"]), "2026-12-24T13:00:00Z"),
        # Mentions the episode only in prose: never matched.
        record("mem:o3", OUTCOME_TAG, outcome("e:o3", ["t:02"]), "2026-12-24T14:00:00Z"),
        record("mem:m1", "strategic-plan-revision", {"schema": "x"}, "2026-12-22T10:00:00Z"),
    ]


def test_episodes_are_ordered_and_carry_what_the_meta_planner_reads() -> None:
    doc = continuity(bundle(standard_records()))
    assert doc["schema"] == "l9.planner-episode-continuity/v1"
    assert doc["status"] == "RECORD"
    assert doc["authority_effect"] == "none"
    assert doc["consumer"] == "strategic_plan_metacognitive_reasoner"
    assert doc["complete"] is True
    assert doc["order"] == "Memory created_at, then record_id"
    assert [e["episode_ref"] for e in doc["episodes"]] == ["episode:1", "episode:2"]
    first = doc["episodes"][0]
    assert first["validation"] == "VALID"
    assert first["record"] == {
        "record_id": "mem:e1",
        "original_digest": digest("8"),
        "created_at": "2026-12-23T10:00:00Z",
        "status": "active",
    }
    assert first["plan"] == {
        "plan_ref": "plan:l9",
        "plan_revision_ref": "plan:l9@r1",
        "plan_graph_digest": GRAPH_DIGEST,
    }
    assert first["episode_digest_binding"] == "UNVERIFIED"
    assert first["decision_question"] == "What should episode:1 decide?"
    assert first["assumptions"] == [
        {"ref": "a:1", "statement": "State stays reachable", "status": "provisional"}
    ]
    assert [(p["ref"], p["disposition"]) for p in first["candidate_paths"]] == [
        ("p:1", "considered"),
        ("p:2", "rejected"),
    ]
    assert first["evaluations"] == [{"ref": "v:1", "subject_ref": "p:1", "result": "favorable"}]
    assert first["recommendation"] == {"outcome": "retain_current_plan", "candidate_path_ref": None}


def test_outcome_evidence_is_matched_by_reference_and_unknown_otherwise() -> None:
    doc = continuity(bundle(standard_records()))
    first, second = doc["episodes"]
    assert first["outcome"] == "RECORDED"
    assert [(o["record_id"], o["matched_by"]) for o in first["outcome_evidence"]] == [
        ("mem:o1", ["record_reference"]),
        ("mem:o2", ["subject_ref"]),
    ]
    assert first["outcome_evidence"][0]["rung"] == "operational"
    assert first["outcome_evidence"][0]["evidence_ref"] == "e:o1"
    # No record references the second episode: its outcome stays Unknown.
    assert second["outcome"] == "UNKNOWN"
    assert second["outcome_evidence"] == []
    assert doc["outcome_evidence_matching_no_episode"] == ["mem:o3"]


def test_a_prose_mention_never_matches_an_episode() -> None:
    records = standard_records()[:1]
    prose = outcome("e:o9", ["t:01"])
    prose["evidence"]["statement"] = "This confirms episode:2 was right"
    records.append(record("mem:o9", OUTCOME_TAG, prose, "2026-12-25T10:00:00Z"))
    doc = continuity(bundle(records))
    assert doc["episodes"][0]["outcome"] == "UNKNOWN"
    assert doc["outcome_evidence_matching_no_episode"] == ["mem:o9"]


def test_an_invalid_record_is_kept_and_marked_never_dropped() -> None:
    broken = episode("episode:3")
    broken.pop("workspace")
    broken["priority"] = "high"
    records = [
        *standard_records(),
        record("mem:e3", EPISODE_TAG, broken, "2026-12-25T10:00:00Z"),
        record("mem:e4", EPISODE_TAG, "not json at all", "2026-12-26T10:00:00Z"),
    ]
    doc = continuity(bundle(records))
    assert [e["record"]["record_id"] for e in doc["episodes"]] == [
        "mem:e1",
        "mem:e2",
        "mem:e3",
        "mem:e4",
    ]
    third, fourth = doc["episodes"][2:]
    assert third["validation"] == "INVALID"
    assert third["episode_ref"] == "episode:3"
    assert any("missing required 'workspace'" in f for f in third["findings"])
    assert any("'priority' is not a declared field" in f for f in third["findings"])
    assert third["decision_question"] is None
    assert fourth["validation"] == "INVALID"
    assert fourth["episode_ref"] is None
    assert fourth["findings"] == ["content is not one JSON object"]
    assert fourth["outcome"] == "UNKNOWN"
    assert {u["subject"] for u in doc["unknowns"]} == {"mem:e3", "mem:e4"}


def test_a_record_the_validator_cannot_judge_is_marked_unvalidatable() -> None:
    schema = copy.deepcopy(JUDGEABLE_SCHEMA)
    schema["properties"]["workspace"] = {
        "type": "object",
        "fields": {
            "decision_question": {"type": "string"},
            "observations": {"type": "array", "items": {"type": "object", "fields": {}}},
            "assumptions": {"type": "object_of_a_type_nobody_declared"},
        },
    }
    whole = episode("episode:1")
    whole["workspace"] = {
        "decision_question": "q",
        "observations": [],
        "assumptions": [],
    }
    doc = continuity(
        bundle([record("mem:e1", EPISODE_TAG, whole, "2026-12-23T10:00:00Z")]), schema=schema
    )
    found = doc["episodes"][0]
    assert found["validation"] == "UNVALIDATABLE"
    assert all("is not understood" in f for f in found["findings"])
    assert doc["unknowns"][0]["reason"].startswith("episode record is UNVALIDATABLE")


def test_a_well_formed_episode_is_never_invalid_under_the_projected_schema() -> None:
    whole = episode("episode:1")
    whole.update(
        strategic_authority_ref="grant:founder-strategic",
        strategic_intent_refs=["intent:continuous-organization"],
        objective_refs=[],
        current_meta_view={"ref": "meta:1", "digest": digest("6")},
        trigger_sources=[],
        provenance={"source": "fixture"},
    )
    doc = strategic_views.episodes(
        bundle([record("mem:e1", EPISODE_TAG, whole, "2026-12-23T10:00:00Z")]), mode=EPISODE_MODE
    )
    found = doc["episodes"][0]
    # VALID once the structural validator judges every declared type; UNVALIDATABLE until then.
    assert found["validation"] in ("VALID", "UNVALIDATABLE"), found["findings"]
    assert found["decision_question"] == "What should episode:1 decide?"


def test_absence_of_episodes_is_proven_only_by_a_complete_empty_read() -> None:
    doc = continuity(bundle([]))
    assert (doc["status"], doc["complete"], doc["episodes"]) == ("NO_EPISODES", True, [])
    assert doc["unknowns"] == []
    doc = continuity(bundle([], complete=False))
    assert doc["status"] == "NO_EPISODES" and doc["complete"] is False
    assert doc["unknowns"][0]["subject"] == "listing"
    partial = continuity(bundle(standard_records(), complete=False))
    assert partial["unknowns"][0]["subject"] == "listing"


@pytest.mark.parametrize("failed", ["ERROR", "DENIED", "UNAVAILABLE", None])
def test_a_failed_read_says_nothing_about_which_episodes_exist(failed: Any) -> None:
    with pytest.raises(strategic_views.ViewsRefused) as caught:
        continuity(bundle([], outcome=failed, error="HTTP 502"))
    assert caught.value.reasons[0].startswith(f"MEMORY_READ_{failed}")


def test_the_bundle_must_be_read_by_the_declared_key() -> None:
    other = bundle(standard_records())
    other["query"]["namespace"] = "main"
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_OTHER_KEY"):
        continuity(other)
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_INVALID"):
        continuity({"schema": "x"})
    with pytest.raises(strategic_views.ViewsRefused, match="MEMORY_READ_INVALID"):
        continuity({**bundle([]), "outcome": "RECORDS", "records": "nope"})


def test_without_a_declared_retrieval_key_the_tags_are_not_assumed() -> None:
    undeclared: list[dict[str, Any]] = [
        {},
        {"plan_access": {}},
        {"plan_access": {"retrieval_key": {"tags": {}}}},
    ]
    for mode in undeclared:
        with pytest.raises(strategic_views.ViewsRefused, match="RETRIEVAL_KEY_UNDECLARED"):
            continuity(bundle(standard_records()), mode=mode)


def test_episode_continuity_mutates_nothing_and_is_deterministic() -> None:
    doc = bundle(standard_records())
    before = copy.deepcopy(doc)
    first = continuity(doc)
    assert doc == before
    shuffled = copy.deepcopy(doc)
    random.Random(3).shuffle(shuffled["records"])
    assert json.dumps(continuity(shuffled), sort_keys=True) == json.dumps(first, sort_keys=True)


def test_cli_episodes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    mode = tmp_path / "MODE.yaml"
    mode.write_text(json.dumps({**MODE, **EPISODE_MODE}), "utf-8")
    monkeypatch.setattr(strategic_views, "MODE_PATH", mode)
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle(standard_records())), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "RECORD"
    assert [e["episode_ref"] for e in out["episodes"]] == ["episode:1", "episode:2"]
    path.write_text(json.dumps(bundle([], outcome="UNAVAILABLE", error="HTTP 502")), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "l9.planner-episode-continuity/v1"
    assert out["status"] == "REFUSED"
    assert out["reasons"][0].startswith("MEMORY_READ_UNAVAILABLE")
    mode.write_text(json.dumps(MODE), "utf-8")
    assert strategic_views.main(["episodes", "--bundle", str(path)]) == 1
    assert json.loads(capsys.readouterr().out)["reasons"][0].startswith("RETRIEVAL_KEY_UNDECLARED")
