"""Plan reconciliation (FP-1 S6): verified evidence in, nothing authoritative out."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import strategic_reconcile  # noqa: E402

PROJECTION = (
    REPO
    / "generated/governance/strategic_planning_context/projections"
    / "strategic_planning_episode_schema.projection.json"
)
MERGE = "6067eef5147649605b66a5136b0318c84c37e1d2"
HEAD = "4df554dde8db14876af7ce7cfb26f8db3ad8ba92"


def pull(**overrides: Any) -> dict[str, Any]:
    """The fields GET /repos/{o}/{r}/pulls/{n} returned for Cursor-Governance#2122."""
    record: dict[str, Any] = {
        "number": 2122,
        "merged": True,
        "merged_at": "2026-12-14T12:51:11Z",
        "merge_commit_sha": MERGE,
        "head": {"sha": HEAD},
        "base": {"ref": "main"},
    }
    record.update(overrides)
    return record


def test_merged_pr_becomes_a_schema_shaped_trigger_source() -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    source = out["trigger_source"]
    assert source["ref"] == f"pr:Quantum-L9/Cursor-Governance#2122@{HEAD}"
    assert source["change_ref"] == f"commit:Quantum-L9/Cursor-Governance@{MERGE}"
    fields = json.loads(PROJECTION.read_text("utf-8"))["payload"]["properties"]["trigger_sources"]
    item = fields["items"]
    assert set(item["required"]) <= set(source)
    assert set(source) <= set(item["fields"])


def test_digest_is_reproducible_from_the_printed_evidence() -> None:
    out = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    canonical = json.dumps(out["evidence"], sort_keys=True, separators=(",", ":")).encode()
    assert out["trigger_source"]["digest"] == "sha256:" + hashlib.sha256(canonical).hexdigest()
    assert "grants no authority" in out["claim"]


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"merged": False}, "NOT_MERGED"),
        ({"merged": None}, "NOT_MERGED"),
        ({"merge_commit_sha": None}, "MERGE_SHA_INVALID"),
        ({"merge_commit_sha": "abc"}, "MERGE_SHA_INVALID"),
        ({"head": {"sha": "short"}}, "HEAD_SHA_INVALID"),
        ({"head": None}, "HEAD_SHA_INVALID"),
        ({"number": True}, "PR_NUMBER_INVALID"),
        ({"number": 0}, "PR_NUMBER_INVALID"),
    ],
)
def test_unverified_outcomes_are_refused(overrides: dict[str, Any], reason: str) -> None:
    with pytest.raises(strategic_reconcile.Refused, match=reason):
        strategic_reconcile.trigger_source(pull(**overrides), "Quantum-L9/Cursor-Governance")


def test_bad_repo_or_non_object_evidence_is_refused() -> None:
    with pytest.raises(strategic_reconcile.Refused, match="REPO_INVALID"):
        strategic_reconcile.trigger_source(pull(), "not a repo")
    with pytest.raises(strategic_reconcile.Refused, match="EVIDENCE_NOT_AN_OBJECT"):
        strategic_reconcile.trigger_source(None, "Quantum-L9/Cursor-Governance")


def test_episode_refuses_and_names_every_missing_input() -> None:
    verdict = strategic_reconcile.episode_refusal(None, [])
    assert verdict["status"] == "REFUSED"
    assert verdict["authority_effect"] == "none"
    assert verdict["reasons"] == [
        "NO_TRIGGER_SOURCES",
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_only_a_verified_retrieval_document_clears_the_plan_revision_refusal() -> None:
    """The old seam cleared it for any non-null revision; now the document must be VERIFIED."""
    verdict = strategic_reconcile.episode_refusal({"schema": "x"}, [{"trigger_source": {}}])
    assert verdict["status"] == "REFUSED"
    assert "PLAN_REVISION_ABSENT" in verdict["reasons"]
    assert "not a l9.strategic-plan-retrieval/v1" in verdict["details"]["PLAN_REVISION_ABSENT"]
    for status in ("RETRIEVAL_FAILED", "PLAN_HEAD_AMBIGUOUS", "PROVEN_ABSENT", "REJECTED"):
        verdict = strategic_reconcile.episode_refusal(retrieval(status=status), [])
        assert "PLAN_REVISION_ABSENT" in verdict["reasons"], status
    verdict = strategic_reconcile.episode_refusal(retrieval(), [{"trigger_source": {}}])
    assert verdict["status"] == "REFUSED"
    assert verdict["reasons"] == [
        "NO_TRIGGER_SOURCES",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_episode_counts_only_valid_trigger_outputs() -> None:
    valid = strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")
    verdict = strategic_reconcile.episode_refusal(None, [valid, {"not": "a trigger"}, [1, 2]])
    assert verdict["trigger_sources_accepted"] == 1
    assert "NO_TRIGGER_SOURCES" not in verdict["reasons"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda t: t["trigger_source"].__setitem__("digest", "sha256:" + "0" * 64),
        lambda t: t["trigger_source"].__setitem__("ref", "pr:Other/repo#1@" + "a" * 40),
        lambda t: t["trigger_source"].__setitem__("change_ref", "commit:x@" + "b" * 40),
        lambda t: t["evidence"].__setitem__("merged", False),
        lambda t: t.pop("evidence"),
    ],
)
def test_episode_does_not_count_a_tampered_or_partial_trigger(mutate: Any) -> None:
    trigger = json.loads(
        json.dumps(strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance"))
    )
    mutate(trigger)
    verdict = strategic_reconcile.episode_refusal(None, [trigger])
    assert verdict["trigger_sources_accepted"] == 0
    assert "NO_TRIGGER_SOURCES" in verdict["reasons"]


def test_episode_schema_still_requires_what_the_refusal_names() -> None:
    """If Foundation declares these sources, this test tells the refusal to change."""
    required = json.loads(PROJECTION.read_text("utf-8"))["payload"]["required"]
    for field in ("plan_revision_ref", "current_meta_view", "episode_digest"):
        assert field in required


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    evidence = tmp_path / "pr.json"
    evidence.write_text(json.dumps(pull()), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 0
    )
    trigger = tmp_path / "trigger.json"
    trigger.write_text(capsys.readouterr().out, "utf-8")
    assert strategic_reconcile.main(["episode", "--trigger", str(trigger)]) == 1
    assert "PLAN_REVISION_ABSENT" in json.loads(capsys.readouterr().out)["reasons"]
    evidence.write_text(json.dumps(pull(merged=False)), "utf-8")
    assert (
        strategic_reconcile.main(
            ["trigger", "--repo", "Quantum-L9/Cursor-Governance", "--evidence", str(evidence)]
        )
        == 1
    )
    capsys.readouterr()


# =========================================================================== PR-3 fixtures

strategic_plan = strategic_reconcile.strategic_plan
PLAN = "plan:l9"
REVISION = "plan:l9@r7"
GRAPH_DIGEST = "sha256:" + "7" * 64
TRIGGER_REF = f"pr:Quantum-L9/Cursor-Governance#2122@{HEAD}"


def trigger() -> dict[str, Any]:
    return strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")


def graph() -> dict[str, Any]:
    """One STRUCTURE_VALID revision: a goal, a target, a hypothesis and six commitments."""

    def node(ref: str, kind: str, **extra: Any) -> dict[str, Any]:
        return {"ref": ref, "kind": f"strategic_{kind}", "statement": f"{ref} statement", **extra}

    def rel(ref: str, relation: str, source: str, target: str, **extra: Any) -> dict[str, Any]:
        return {
            "ref": ref,
            "relation": relation,
            "source_ref": source,
            "target_ref": target,
            **extra,
        }

    return {
        "schema": "l9.strategic-plan-graph/v1",
        "plan_ref": PLAN,
        "revision_ref": REVISION,
        "strategic_authority_ref": "authority:founder-grant",
        "scope": "quantum-l9",
        "strategic_intent_refs": ["intent:autonomous-engineering"],
        "objective_refs": ["objective:continuity"],
        "nodes": [
            node("G1", "goal"),
            node("T1", "target"),
            node("H1", "hypothesis"),
            node("C1", "commitment", evidence_refs=[TRIGGER_REF]),
            node("C2", "commitment"),
            node("C3", "commitment"),
            node("C4", "commitment"),
            node("C5", "commitment"),
            node("C6", "commitment"),
        ],
        "relations": [
            rel("r1", "advances", "T1", "G1"),
            rel("r2", "advances", "C1", "T1"),
            rel("r3", "depends_on", "C2", "C1"),
            rel("r4", "enables", "C1", "T1", hypothesis_ref="H1"),
            rel("r5", "supersedes", "C3", "C2"),
            rel("r6", "depends_on", "C2", "capability:x"),
            rel("r7", "depends_on", "initiative:external", "C1"),
            rel("r8", "advances", "C4", "C2"),
            rel("r9", "depends_on", "C5", "C1"),
            rel("r10", "depends_on", "C6", "capability:y"),
        ],
        "provenance": {"source": "fixture"},
        "graph_digest": GRAPH_DIGEST,
    }


def retrieval(status: str = "VERIFIED", **overrides: Any) -> dict[str, Any]:
    """The shape ``strategic_plan.py retrieve-verify`` prints (shared interface)."""
    document: dict[str, Any] = {
        "schema": "l9.strategic-plan-retrieval/v1",
        "status": status,
        "reasons": [],
        "plan_ref": PLAN,
        "revision_ref": REVISION,
        "graph_digest": GRAPH_DIGEST,
        "graph_digest_binding": "UNVERIFIED",
        "manifest_record": {"record_id": "mem-1", "original_digest": "d", "idempotency_key": "k"},
        "admission": {"status": "ADMITTED"},
        "lineage": [],
        "revision": graph() if status == "VERIFIED" else None,
        "authority_effect": "none",
    }
    document.update(overrides)
    return document


def state_snapshot(**overrides: Any) -> dict[str, Any]:
    """The shape ``planner_state.py snapshot`` prints, with a lane an agent calls merged."""
    lane = "state:l9.cto.campaign/c1|lane.L1@4#" + "a" * 64
    document: dict[str, Any] = {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "reasons": [],
        "scopes": [
            {
                "state_ref": lane,
                "scope": "l9.cto.campaign/c1",
                "object": "lane.L1",
                "kind": "lane",
                "revision": 4,
                "digest": "a" * 64,
                "summary": {
                    "campaign": "c1",
                    "lane": "L1",
                    "state": "merged, deployed and operational in production",
                    "prs": [{"number": 7, "state": "merged", "head": "b" * 40}],
                    "blocker": None,
                    "claim_state": "merged",
                    "readiness": {"rung": "operational", "basis_ref": "receipt:agent-said-so"},
                },
            }
        ],
        "absent": [],
        "authority_effect": "none",
    }
    document.update(overrides)
    return document


def observation(metric: str, state: str = "available", **extra: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "metric_id": metric,
        "label": f"{metric} is deployed and operational in production",
        "state": state,
        "measure_kind": "point_in_time",
        "value": None if state == "unavailable" else 1,
        "source_locator": f"l9-deploy:receipts/{metric}.json",
        "observed_at": "2026-12-24T10:00:00Z",
    }
    if state != "available":
        record["reason"] = f"{metric} {state}"
    record.update(extra)
    return record


def cc_export(*observations: dict[str, Any], stale: bool = False) -> dict[str, Any]:
    return {
        "export": "l9.command-center-export.v1",
        "digest": "sha256:" + "c" * 64,
        "generated_at": "2026-12-24T10:00:00Z",
        "window": {"kind": "today"},
        "freshness": {"stale": stale, "reasons": ["older than the window"] if stale else []},
        "views": {"infrastructure": list(observations), "strategy": []},
    }


def bundle(**kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("triggers", [("trigger.json", trigger())])
    kwargs.setdefault("intel", False)
    return strategic_reconcile.evidence_bundle(**kwargs)


def by_ref(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ref"]: item for item in document["items"]}


def test_the_fixture_revision_is_structure_valid() -> None:
    verdict = strategic_plan.check_graph(
        graph(),
        strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
    )
    assert verdict["findings"] == []


# =========================================================================== evidence


def test_a_merged_pull_request_proves_implemented_and_no_more() -> None:
    document = bundle()
    assert document["schema"] == "l9.planner-evidence/v1"
    assert document["authority_effect"] == "none"
    (item,) = document["items"]
    source = trigger()["trigger_source"]
    assert (item["ref"], item["digest"]) == (source["ref"], source["digest"])
    assert item["source"] == {"kind": "merged_pull_request", "locator": source["change_ref"]}
    assert (item["rung"], item["claim_status"]) == ("implemented", "observed")
    assert set(item) == {
        "ref",
        "digest",
        "source",
        "subject_refs",
        "rung",
        "claim_status",
        "statement",
    }


def test_a_file_that_is_not_a_trigger_is_an_unavailable_source_not_an_item() -> None:
    tampered = trigger()
    tampered["evidence"]["merged"] = False
    document = bundle(triggers=[("bad.json", tampered), ("gone.json", None)])
    assert document["items"] == []
    assert document["unavailable_sources"] == [
        {"kind": "merged_pull_request", "locator": "bad.json", "reason": "TRIGGER_INVALID"},
        {"kind": "merged_pull_request", "locator": "gone.json", "reason": "TRIGGER_INVALID"},
    ]


def test_state_is_cited_by_locator_and_never_raises_a_rung() -> None:
    """Agent-reported progress (lane state, PR state, even a readiness claim) is not a rung."""
    document = bundle(triggers=[], state=state_snapshot())
    (item,) = document["items"]
    assert item["ref"] == item["source"]["locator"]
    assert item["ref"].startswith("state:l9.cto.campaign/c1|lane.L1@4#")
    assert item["digest"] == "sha256:" + "a" * 64
    assert item["source"]["kind"] == "state_revision"
    assert item["rung"] == "UNKNOWN"
    assert item["claim_status"] == "observed"
    assert "deployed and operational" in item["statement"]  # the text is carried, not believed
    assert item["subject_refs"] == ["campaign:c1", "lane:c1/L1"]


def test_a_partial_or_unavailable_state_snapshot_is_recorded_as_unavailable() -> None:
    partial = state_snapshot(
        status="PARTIAL",
        reasons=["FORBIDDEN: l9.cto.repo/o/r|reservations (state:SCOPE_FORBIDDEN)"],
        absent=[
            {
                "scope": "l9.cto.repo/o/r",
                "object": "reservations",
                "outcome": "FORBIDDEN",
                "detail": "state:SCOPE_FORBIDDEN",
            },
            {"scope": "l9.session/s", "object": "session", "outcome": "NOT_FOUND", "detail": ""},
        ],
    )
    document = bundle(triggers=[], state=partial)
    kinds = [(row["kind"], row["reason"][:9]) for row in document["unavailable_sources"]]
    assert kinds == [("state", "PARTIAL: "), ("state_revision", "FORBIDDEN")]
    assert len(document["items"]) == 1  # what was read is still cited
    down = bundle(
        triggers=[], state={"schema": "l9.planner-state-snapshot/v1", "status": "STATE_UNAVAILABLE"}
    )
    assert down["items"] == []
    assert down["unavailable_sources"][0]["reason"].startswith("STATE_UNAVAILABLE")
    wrong = bundle(triggers=[], state={"schema": "something/else"})
    assert wrong["unavailable_sources"][0]["reason"].startswith("NOT_A_STATE_SNAPSHOT")


def test_command_center_text_never_raises_a_rung_only_a_stated_basis_does() -> None:
    export = cc_export(
        observation("says-deployed"),
        observation("rung-without-basis", readiness={"rung": "deployed"}),
        observation("rung-not-in-vocabulary", readiness={"rung": "shipped", "basis_ref": "r:1"}),
        observation("stated", readiness={"rung": "deployed", "basis_ref": "l9.deployed.v1:abc"}),
        observation(
            "stated-but-partial",
            state="partial",
            readiness={"rung": "operational", "basis_ref": "receipt:1"},
        ),
        observation("conflicting", state="conflicting", subject_refs=["T1"]),
        observation("down", state="unavailable"),
        observation("na", state="not_applicable"),
    )
    document = bundle(triggers=[], cc_exports=[("export.json", export)])
    items = {item["ref"].rpartition("/")[2]: item for item in document["items"]}
    assert items["says-deployed"]["rung"] == "UNKNOWN"
    assert "deployed and operational" in items["says-deployed"]["statement"]
    assert items["rung-without-basis"]["rung"] == "UNKNOWN"
    assert items["rung-not-in-vocabulary"]["rung"] == "UNKNOWN"
    assert (items["stated"]["rung"], items["stated"]["claim_status"]) == ("deployed", "observed")
    assert items["stated"]["source"] == {
        "kind": "command_center_observation",
        "locator": "l9-deploy:receipts/stated.json",
    }
    partial = items["stated-but-partial"]
    assert (partial["rung"], partial["claim_status"]) == ("UNKNOWN", "hypothesized")
    assert items["conflicting"]["claim_status"] == "contradicted"
    assert items["conflicting"]["subject_refs"] == ["T1"]
    assert "down" not in items and "na" not in items
    (missing,) = document["unavailable_sources"]
    assert missing["kind"] == "command_center_observation"
    assert missing["locator"].endswith("#infrastructure/down")
    assert missing["reason"].startswith("unavailable")


def test_a_stale_export_proves_no_rung() -> None:
    export = cc_export(
        observation("stated", readiness={"rung": "deployed", "basis_ref": "l9.deployed.v1:abc"}),
        stale=True,
    )
    (item,) = bundle(triggers=[], cc_exports=[("export.json", export)])["items"]
    assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "hypothesized")


def test_an_unreadable_or_markdown_export_is_an_unavailable_source() -> None:
    document = bundle(
        triggers=[], cc_exports=[("export.md", None), ("other.json", {"export": "v0"})]
    )
    assert document["items"] == []
    assert [r["locator"] for r in document["unavailable_sources"]] == ["export.md", "other.json"]
    assert all(r["reason"].startswith("NOT_A_JSON_EXPORT") for r in document["unavailable_sources"])


def _intel_index(tmp_path: Path) -> Path:
    def entry(date: str, findings: list[dict[str, str]]) -> dict[str, Any]:
        return {
            "date": date,
            "kind": "delta",
            "path": f"docs/progress-reports/{date}/cto-delta.yaml",
            "blob_sha": "e" * 40,
            "sections": ["signals"],
            "finding_ids": "stable",
            "findings": findings,
        }

    index = {
        "schema": "l9.intelligence-index/v1",
        "status": "advisory_non_admitted",
        "grants_permission": False,
        "entries": [
            entry("2026-12-20", [{"id": "OLD-1", "classification": "risk", "summary": "old"}]),
            entry(
                "2026-12-23",
                [{"id": "SIG-9", "classification": "opportunity", "summary": "State is deployed"}],
            ),
        ],
    }
    path = tmp_path / "intelligence-index.json"
    path.write_text(json.dumps(index), "utf-8")
    return path


def test_the_brief_index_is_read_through_its_own_reader_as_hypotheses(tmp_path: Path) -> None:
    document = bundle(triggers=[], intel=True, intel_index=_intel_index(tmp_path))
    refs = sorted(by_ref(document))
    assert refs == [
        "intel-finding:SIG-9@" + "e" * 40,
        "intel:docs/progress-reports/2026-12-23/cto-delta.yaml@" + "e" * 40,
    ]  # the newest brief only, as intelligence_index.latest selects it
    for item in document["items"]:
        assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "hypothesized")
        assert item["source"]["kind"] == "executive_intelligence_brief"
    assert document["unavailable_sources"] == []


def test_an_unreadable_brief_index_is_recorded_never_dropped(tmp_path: Path) -> None:
    document = bundle(triggers=[], intel=True, intel_index=tmp_path / "absent.json")
    assert document["unavailable_sources"] == [
        {"kind": "executive_intelligence_brief", "reason": "INDEX_UNREADABLE: FileNotFoundError"}
    ]
    wrong = tmp_path / "index.json"
    wrong.write_text(json.dumps({"schema": "other"}), "utf-8")
    document = bundle(triggers=[], intel=True, intel_index=wrong)
    assert document["unavailable_sources"][0]["reason"] == "INDEX_UNREADABLE: ValueError"


def test_a_source_nobody_supplied_is_named_so_absence_is_not_read_as_empty() -> None:
    document = bundle(triggers=[])
    assert document["sources_not_supplied"] == [
        "merged_pull_request",
        "state_revision",
        "executive_intelligence_brief",
        "command_center_export",
    ]
    assert bundle(state=state_snapshot())["sources_not_supplied"] == [
        "executive_intelligence_brief",
        "command_center_export",
    ]


def test_the_rung_vocabulary_names_its_source_and_maps_to_the_skill_ladder() -> None:
    vocabulary = bundle()["rung_vocabulary"]
    assert vocabulary["rungs"] == [
        "implemented",
        "qualified",
        "deployed",
        "operational",
        "consumed",
        "demonstrated_value",
    ]
    assert vocabulary["foundation_ladder"] == "NOT_DECLARED"
    assert vocabulary["skill_ladder"][0] == "unknown"
    assert "integrated" in vocabulary["skill_ladder"]
    assert vocabulary["mapping_drift"] == []  # every mapped stage exists in priority.md today
    assert vocabulary["rung_to_skill_stage"]["qualified"] is None


def test_two_records_with_one_ref_and_different_content_are_not_both_used() -> None:
    first, second = observation("same"), observation("same", value=2)
    document = bundle(triggers=[], cc_exports=[("e.json", cc_export(first, second))])
    assert len(document["items"]) == 1
    assert document["unavailable_sources"][0]["reason"].startswith("CONFLICTING_DUPLICATE_REF")


# =========================================================================== declared rules

#: The absent revision the Foundation candidate declares; here it is fixture data that the
#: code must READ from the projection, never a value the code knows.
ABSENT = {
    "meaning": "no_revision_of_the_plan_lineage_has_been_admitted",
    "revision_ref": "l9.strategic-plan-revision/absent@1",
    "graph_digest": "sha256:74234e98afe7498fb5daf1f36ac2d78acc339464f950703b8c019892f982b90b",
}
EPISODE = "strategic_planning_episode_schema"
CLOSURE = "affected_strategic_closure_schema"
GRAPH = "strategic_plan_graph_schema"


def declare(
    monkeypatch: pytest.MonkeyPatch,
    rules: dict[str, list[str]],
    absent_revision: dict[str, Any] | None = None,
) -> None:
    """A test-only projection: the real payloads plus rule ids Foundation has not admitted."""
    real = strategic_reconcile.load_projection

    def loader(name: str) -> dict[str, Any]:
        payload = json.loads(json.dumps(real(name)))
        payload["semantic_rules"] = [*payload.get("semantic_rules", []), *rules.get(name, [])]
        if name == GRAPH and absent_revision is not None:
            payload["revision_rules"]["absent_revision"] = absent_revision
        return payload

    monkeypatch.setattr(strategic_reconcile, "load_projection", loader)


def declare_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """F-1, F-2 and F-3 as the Foundation candidate words them."""
    declare(
        monkeypatch,
        {
            EPISODE: [
                strategic_reconcile.EPISODE_DIGEST_RULE,
                strategic_reconcile.INAUGURAL_EPISODE_RULE,
                *strategic_reconcile.META_VIEW_RULES,
            ],
            CLOSURE: [strategic_reconcile.CLOSURE_DIGEST_RULE],
        },
        absent_revision=ABSENT,
    )


def test_the_rule_ids_are_the_foundation_candidates_exact_strings() -> None:
    assert strategic_reconcile.EPISODE_DIGEST_RULE == (
        "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
    )
    assert strategic_reconcile.CLOSURE_DIGEST_RULE == (
        "closure_digest_is_semantic_digest_of_this_document_without_its_closure_digest_field"
    )
    assert strategic_reconcile.INAUGURAL_EPISODE_RULE == (
        "episode_over_plan_lineage_without_admitted_revision_binds_absent_revision_as_"
        "plan_revision_ref_and_plan_graph_digest"
    )
    assert strategic_reconcile.META_VIEW_RULES == (
        "current_meta_view_ref_is_the_composition_profile_ref_of_one_composed_projection_and_"
        "its_digest_is_that_composition_digest",
        "current_meta_view_is_never_a_strategic_plan_metacognitive_analysis_and_requires_no_"
        "metacognitive_reasoner",
        "episode_without_one_resolvable_composed_projection_as_current_meta_view_is_not_"
        "expressible",
    )


def test_none_of_the_rules_is_in_the_projection_bound_today() -> None:
    """When a rebind brings them in, this test says the real-path refusals are due to change."""
    episode = strategic_plan.load_schema(EPISODE)["semantic_rules"]
    closure_rules = strategic_plan.load_schema(CLOSURE)["semantic_rules"]
    graph_rules = strategic_plan.load_schema(GRAPH)["revision_rules"]
    assert strategic_reconcile.EPISODE_DIGEST_RULE not in episode
    assert strategic_reconcile.INAUGURAL_EPISODE_RULE not in episode
    assert not set(strategic_reconcile.META_VIEW_RULES) & set(episode)
    assert strategic_reconcile.CLOSURE_DIGEST_RULE not in closure_rules
    assert "absent_revision" not in graph_rules


# =========================================================================== closure


def closure(**kwargs: Any) -> dict[str, Any]:
    evidence = kwargs.pop("evidence", None) or bundle()
    return strategic_reconcile.derive_closure(
        kwargs.pop("retrieval", retrieval()), evidence, **kwargs
    )


def test_closure_is_the_plan_claims_reachable_from_what_cites_the_trigger() -> None:
    result = closure()
    document = result["closure"]
    assert document["schema"] == "l9.affected-strategic-closure/v1"
    assert (document["plan_ref"], document["plan_revision_ref"]) == (PLAN, REVISION)
    assert document["plan_graph_digest"] == GRAPH_DIGEST
    source = trigger()["trigger_source"]
    assert document["trigger_sources"] == [source]
    # C1 cites the trigger; C2 and C5 depend on C1; T1 is enabled by C1; C4 advances C2.
    assert document["affected_plan_refs"] == ["C1", "C2", "C4", "C5", "T1"]
    assert "G1" not in document["affected_plan_refs"]  # nothing above T1 depends on it
    assert document["unresolved_refs"] == ["initiative:external"]  # externally owned: Unknown
    provenance = document["provenance"]
    assert provenance["closure_algorithm_declared_by_projection"] is False
    assert provenance["anchors"] == [
        {"plan_ref": "C1", "basis": "plan_node_cites_trigger", "trigger_ref": TRIGGER_REF}
    ]
    assert {row["plan_ref"]: row["via_relation_ref"] for row in provenance["reached"]} == {
        "C2": "r3",
        "T1": "r4",
        "C5": "r9",
        "C4": "r8",
    }
    assert result["authority_effect"] == "none"


def test_closure_digest_stays_unbound_until_the_projection_declares_the_rule() -> None:
    """On the real projection (F-2 undeclared) the closure is derived but not citable."""
    result = closure()
    assert result["status"] == "DERIVED_DIGEST_UNBOUND"
    assert result["closure_digest_binding"] == "UNBOUND"
    assert "closure_digest" not in result["closure"]
    assert "CLOSURE_DIGEST_RULE_UNDECLARED" in result["reasons"]
    assert result["findings"] == []  # everything else conforms to the projected schema


def test_closure_digest_is_bound_once_the_rule_is_declared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_reconcile.CLOSURE_DIGEST_RULE]})
    result = closure()
    assert result["status"] == "DERIVED"
    assert result["findings"] == []
    document = result["closure"]
    rest = {key: value for key, value in document.items() if key != "closure_digest"}
    canonical = json.dumps(rest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert document["closure_digest"] == "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
    required = strategic_plan.load_schema(CLOSURE)["required"]
    assert set(required) <= set(document)


def test_another_schemas_digest_rule_does_not_bind_the_closure_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_reconcile.EPISODE_DIGEST_RULE, "something_new"]})
    result = closure()
    assert result["status"] == "DERIVED_DIGEST_UNBOUND"
    assert "CLOSURE_DIGEST_RULE_UNDECLARED" in result["reasons"]


def test_the_three_derived_lists_follow_relations_and_evidence_only() -> None:
    contradicting = cc_export(observation("conflicting", state="conflicting", subject_refs=["T1"]))
    evidence = bundle(cc_exports=[("e.json", contradicting)])
    result = closure(evidence=evidence)
    assert result["superseded"] == [
        {"ref": "C2", "superseded_by": "C3", "relation_ref": "r5", "target_is_local": True}
    ]
    unnecessary = {row["ref"]: row["reason"] for row in result["possibly_unnecessary"]}
    assert unnecessary == {"T1": "contradicting_evidence", "C4": "advances_only_superseded"}
    # C5 depends only on C1, which the merged pull request satisfies. C2 also depends on
    # capability:x, for which there is no evidence: Unknown stays Unknown.
    (eligible,) = result["newly_eligible"]
    assert eligible["ref"] == "C5"
    assert eligible["satisfied_dependencies"] == [
        {"target_ref": "C1", "evidence_ref": TRIGGER_REF, "rung": "implemented"}
    ]


def test_a_dependency_is_satisfied_only_at_the_rung_asked_for() -> None:
    assert closure(satisfied_at="deployed")["newly_eligible"] == []


def test_a_planner_declared_dependency_is_recorded_as_declared() -> None:
    result = closure(affects=[(TRIGGER_REF, "H1"), (TRIGGER_REF, "node:not-in-plan")])
    document = result["closure"]
    assert "H1" in document["affected_plan_refs"]
    assert "node:not-in-plan" in document["unresolved_refs"]
    assert {
        "plan_ref": "H1",
        "basis": "planner_declared",
        "trigger_ref": TRIGGER_REF,
    } in document["provenance"]["anchors"]


def test_an_empty_closure_is_not_presented_as_proof_of_no_dependence() -> None:
    plain = graph()
    plain["nodes"][3].pop("evidence_refs")
    result = closure(retrieval=retrieval(revision=plain))
    assert result["closure"]["affected_plan_refs"] == []
    assert any(reason.startswith("EMPTY_CLOSURE_UNPROVEN") for reason in result["reasons"])


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"retrieval": retrieval(status="PROVEN_ABSENT")}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": {"schema": "x"}}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(graph_digest="sha256:" + "0" * 64)}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(revision={**graph(), "nodes": []})}, "REVISION_INVALID"),
        ({"evidence": {"schema": "x"}}, "EVIDENCE_INVALID"),
        ({"evidence": bundle(triggers=[])}, "NO_TRIGGER_SOURCES"),
        ({"affects": [("pr:unknown", "C1")]}, "AFFECTS_UNKNOWN_TRIGGER"),
        ({"trigger_refs": ["cc:nothing"]}, "TRIGGER_REF_UNKNOWN"),
    ],
)
def test_closure_refuses_without_a_verified_revision_evidence_or_triggers(
    kwargs: dict[str, Any], reason: str
) -> None:
    result = closure(**kwargs)
    assert result["status"] == "REFUSED"
    assert any(r.startswith(reason) for r in result["reasons"]), result["reasons"]
    assert "closure" not in result


# =========================================================================== classify

DISCIPLINE = strategic_reconcile.load_scope_discipline()
ADVANCING = {
    "item": "Wire the State snapshot into the planner default screen",
    "advances_goal_ref": "G1",
    "supported_by_ref": "C1",
    "next_proof": "planner_state.py snapshot returns OK against campaign c1",
    "displaces": "the manual rehydration checklist",
}
PARKING = {"item": "x", "lacks": ["authorization"], "hypothesis": "h", "wake_condition": "w"}
ESCALATING = {"item": "x", "requires_material_change_in": ["authority"]}


def test_the_definitions_are_read_from_the_mode_contract() -> None:
    import yaml

    contract = yaml.safe_load((REPO / "governance/planner-mode/MODE.yaml").read_text("utf-8"))
    for label, item in (("ADVANCE", ADVANCING), ("PARK", PARKING), ("ESCALATE", ESCALATING)):
        declared = " ".join(contract["scope_discipline"]["labels"][label].split())
        verdict = strategic_reconcile.classify(item, DISCIPLINE)
        assert (verdict["status"], verdict["label"]) == ("CLASSIFIED", label)
        assert verdict["definition"] == declared
        assert verdict["labels_are_mode_local"] is True
        assert verdict["plan_node_kind"] is None
        assert verdict["scoring"] == "none"
        assert verdict["authority_effect"] == "none"
        numbers = [v for v in verdict.values() if isinstance(v, (int, float))]
        assert all(isinstance(v, bool) for v in numbers)  # no score, weight or rank


def test_advance_names_goal_support_next_proof_and_displacement() -> None:
    verdict = strategic_reconcile.classify(ADVANCING, DISCIPLINE)
    assert verdict["basis"]["advances_goal_ref"] == "G1"
    assert verdict["basis"]["displaces"] == "the manual rehydration checklist"
    assert verdict["basis"]["plan_resolution"].startswith("NOT_CHECKED")
    assert "name the goal it advances" in verdict["promotion_rule"]


@pytest.mark.parametrize(
    ("missing", "reason"),
    [
        ("advances_goal_ref", "GOAL_NOT_NAMED"),
        ("supported_by_ref", "SUPPORT_NOT_NAMED"),
        ("next_proof", "NEXT_PROOF_NOT_NAMED"),
        ("displaces", "DISPLACEMENT_NOT_NAMED"),
        ("item", "ITEM_NOT_STATED"),
    ],
)
def test_a_missing_input_is_a_refusal_that_names_it(missing: str, reason: str) -> None:
    item = {key: value for key, value in ADVANCING.items() if key != missing}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["status"] == "REFUSED"
    assert "label" not in verdict
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [reason]


def test_every_missing_input_is_named_at_once() -> None:
    verdict = strategic_reconcile.classify({"item": "just an idea"}, DISCIPLINE)
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [
        "GOAL_NOT_NAMED",
        "SUPPORT_NOT_NAMED",
        "NEXT_PROOF_NOT_NAMED",
        "DISPLACEMENT_NOT_NAMED",
    ]


def test_park_records_the_hypothesis_and_the_wake_condition() -> None:
    item = {
        "item": "Topology packets as planner evidence",
        "lacks": ["current_dependency"],
        "hypothesis": "A packet reader would prove deployed rungs without an export",
        "wake_condition": "l9-constellation-topology publishes a consumer contract",
    }
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["label"] == "PARK"
    assert verdict["park"] == {
        "hypothesis": item["hypothesis"],
        "wake_condition": item["wake_condition"],
    }
    for dropped, reason in (
        ("hypothesis", "PARK_HYPOTHESIS_MISSING"),
        ("wake_condition", "PARK_WAKE_CONDITION_MISSING"),
    ):
        partial = {key: value for key, value in item.items() if key != dropped}
        refused = strategic_reconcile.classify(partial, DISCIPLINE)
        assert refused["status"] == "REFUSED"
        assert refused["reasons"][0].startswith(reason)


def test_a_material_change_escalates_even_when_everything_else_is_named() -> None:
    item = {**ADVANCING, "requires_material_change_in": ["strategic_intent"], "lacks": []}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["label"] == "ESCALATE"
    assert verdict["basis"] == {"requires_material_change_in": ["strategic_intent"]}


def test_an_unknown_subject_is_refused_not_guessed() -> None:
    for key, reason in (
        ("requires_material_change_in", "ESCALATION_SUBJECT_UNKNOWN"),
        ("lacks", "PARK_LACK_UNKNOWN"),
    ):
        verdict = strategic_reconcile.classify({**ADVANCING, key: ["vibes"]}, DISCIPLINE)
        assert verdict["status"] == "REFUSED"
        assert verdict["reasons"][0].startswith(reason)
    assert strategic_reconcile.classify(["not", "an", "object"], DISCIPLINE)["reasons"] == [
        "ITEM_NOT_AN_OBJECT"
    ]


def test_with_a_verified_revision_the_named_goal_must_be_a_goal_of_it() -> None:
    ok = strategic_reconcile.classify(ADVANCING, DISCIPLINE, retrieval())
    assert ok["label"] == "ADVANCE"
    assert ok["basis"]["plan_resolution"].startswith("goal and commitment resolve")
    external = strategic_reconcile.classify(
        {**ADVANCING, "supported_by_ref": "ledger:c1/L-3"}, DISCIPLINE, retrieval()
    )
    assert "external to the Plan" in external["basis"]["plan_resolution"]
    for change, reason in (
        ({"advances_goal_ref": "C1"}, "GOAL_REF_NOT_A_PLAN_GOAL"),
        ({"advances_goal_ref": "nowhere"}, "GOAL_REF_NOT_A_PLAN_GOAL"),
        ({"supported_by_ref": "T1"}, "SUPPORT_REF_NOT_A_COMMITMENT"),
    ):
        verdict = strategic_reconcile.classify({**ADVANCING, **change}, DISCIPLINE, retrieval())
        assert verdict["reasons"][0].startswith(reason)
    unverified = strategic_reconcile.classify(ADVANCING, DISCIPLINE, retrieval(status="REJECTED"))
    assert unverified["reasons"][0].startswith("PLAN_REVISION_ABSENT")


def test_a_mode_contract_without_the_three_labels_cannot_classify(tmp_path: Path) -> None:
    contract = tmp_path / "MODE.yaml"
    contract.write_text("scope_discipline:\n  labels: {ADVANCE: a}\n", "utf-8")
    with pytest.raises(strategic_reconcile.ModeUnreadable):
        strategic_reconcile.load_scope_discipline(contract)
    with pytest.raises(strategic_reconcile.ModeUnreadable):
        strategic_reconcile.load_scope_discipline(tmp_path / "absent.yaml")


# =========================================================================== episode


def composed_view(ref: str = "l9.compose/strategic-planning-context@2") -> dict[str, Any]:
    """A composed projection whose content hashes to its composition digest."""
    body = {
        "schema": "l9.composed-projection/v1",
        "composition_profile": {"ref": ref, "digest": "sha256:" + "9" * 64},
        "components": [],
        "payload": {"note": "fixture"},
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
    return {**body, "composition_digest": digest}


META_VIEW = composed_view()
VIEW_SHA = "sha256:" + "4" * 64


def consumption(*views: dict[str, Any], mode: str = "ACTIVE") -> dict[str, Any]:
    """The receipt ``planner_mode.py consume`` writes (planner_mode.consumption_receipt)."""
    return {
        "schema": "l9.planner-mode-consumption/v1",
        "mode": mode,
        "session_id": "session_planner",
        "contract_digest": "sha256:" + "3" * 64,
        "consumed_at": "2026-12-24T10:00:00Z",
        "views": [
            {
                "ref": "l9.projection/strategic-planning-context@2",
                "composed_view": "generated/governance/strategic_planning_context/composed.json",
                "composition_digest": view["composition_digest"],
                "file_sha256": VIEW_SHA,
            }
            for view in views
        ],
        "claim": "fixture",
    }


CONSUMED = consumption(META_VIEW)
STATE_LOCATOR = state_snapshot()["scopes"][0]["state_ref"]


def reasoning(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "episode_ref": "episode:2026-12-24/1",
        "decision_question": "Does the merge of #2122 change what C2 should do next?",
        "observations": [
            {"ref": "o1", "statement": "#2122 merged.", "source_refs": [TRIGGER_REF]},
            {"ref": "o2", "statement": "Lane L1 is recorded.", "source_refs": [STATE_LOCATOR]},
        ],
        "assumptions": [{"ref": "a1", "statement": "C1 is done.", "status": "provisional"}],
        "candidate_paths": [
            {"ref": "p1", "statement": "Keep the Plan as it is.", "disposition": "considered"},
            {"ref": "p2", "statement": "Drop C2.", "disposition": "rejected"},
        ],
        "evaluations": [{"ref": "e1", "subject_ref": "p1", "result": "favorable"}],
        "material_unknowns": [{"ref": "u1", "statement": "Whether capability:x exists."}],
        "recommendation": {"outcome": "retain_current_plan", "rationale_refs": ["e1"]},
    }
    document.update(overrides)
    return document


def teach_the_two_types(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stand in for PR-2: ``strategic_plan._check_value`` learning the episode schema's two types.

    This is the one call ``schema_findings`` depends on. Everything else is the real checker.
    """
    real = strategic_plan._check_value

    def taught(where: str, value: Any, spec: dict[str, Any], findings: list[str]) -> None:
        kind = spec.get("type")
        if kind == "semantic_ref_or_null":
            if value is not None and not (isinstance(value, str) and value.strip()):
                findings.append(f"{where}: must be a semantic reference or null")
        elif kind == "unknown_list":
            if not isinstance(value, list):
                findings.append(f"{where}: must be a list of Unknowns")
        else:
            real(where, value, spec, findings)

    monkeypatch.setattr(strategic_plan, "_check_value", taught)


def assemble(**overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "revision": retrieval(),
        "triggers": [trigger()],
        "reasoning": reasoning(),
        "meta_view": META_VIEW,
        "consumption": CONSUMED,
        "evidence": bundle(state=state_snapshot()),
        "state": state_snapshot(),
    }
    kwargs.update(overrides)
    return strategic_reconcile.assemble_episode(**kwargs)


def test_on_the_real_projection_a_complete_episode_still_refuses_for_what_is_undeclared() -> None:
    """Verified revision, valid trigger, reasoning and a consumed Meta View: two reasons remain."""
    result = assemble()
    assert result["status"] == "REFUSED"
    assert result["reasons"] == ["META_VIEW_SOURCE_UNDECLARED", "EPISODE_DIGEST_RULE_UNDECLARED"]
    assert result["authority_effect"] == "none"
    assert result["trigger_sources_accepted"] == 1
    assert "episode" not in result


def test_on_the_real_projection_an_absent_plan_names_the_undeclared_inaugural_case() -> None:
    result = assemble(revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == [
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]
    assert "does not declare the inaugural case" in result["details"]["PLAN_REVISION_ABSENT"]


def test_with_the_rules_declared_the_only_open_dependency_is_the_value_checker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Passes before and after ``strategic_plan`` learns the two types: never any other finding."""
    declare_all(monkeypatch)
    result = assemble()
    if result["status"] == "REJECTED":
        assert result["reasons"] == ["EPISODE_SCHEMA_INVALID"]
        assert result["findings"]
        for finding in result["findings"]:
            assert "is not understood" in finding
            assert "unknown_list" in finding or "semantic_ref_or_null" in finding
    else:
        assert result["status"] == "ASSEMBLED"


def test_with_the_rules_declared_a_schema_valid_episode_is_assembled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble()
    assert result["status"] == "ASSEMBLED", result
    assert result["writes"] == "none"
    assert result["authority_effect"] == "none"
    episode = result["episode"]
    schema = strategic_plan.load_schema(EPISODE)
    assert set(schema["required"]) <= set(episode)
    assert set(episode) <= set(schema["properties"])
    assert strategic_reconcile.schema_findings(episode, schema, "episode") == []
    assert episode["schema"] == "l9.strategic-planning-episode/v1"
    assert (episode["plan_ref"], episode["plan_revision_ref"]) == (PLAN, REVISION)
    assert episode["plan_graph_digest"] == GRAPH_DIGEST
    assert episode["strategic_authority_ref"] == "authority:founder-grant"
    assert episode["current_meta_view"] == {
        "ref": "l9.compose/strategic-planning-context@2",
        "digest": META_VIEW["composition_digest"],
    }
    assert episode["trigger_sources"] == [trigger()["trigger_source"]]
    assert episode["recommendation"] == {
        "outcome": "retain_current_plan",
        "rationale_refs": ["e1"],
        "authority_effect": "none",
    }
    assert episode["workspace"]["material_unknowns"] == reasoning()["material_unknowns"]
    assert episode["provenance"]["state_refs"] == [STATE_LOCATOR]
    assert episode["provenance"]["plan"]["manifest_record"]["record_id"] == "mem-1"
    rest = {key: value for key, value in episode.items() if key != "episode_digest"}
    canonical = json.dumps(rest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert episode["episode_digest"] == "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
    assert result["revision_candidate"] is None


def test_expected_outcomes_and_hypotheses_ride_as_assumptions_because_the_schema_has_no_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble(
        reasoning=reasoning(
            expected_outcomes=[{"ref": "x1", "statement": "C5 starts within a week."}],
            hypotheses=[{"ref": "h9", "statement": "C1 unblocks C5.", "basis_refs": ["o1"]}],
        )
    )
    assert result["status"] == "ASSEMBLED", result
    episode = result["episode"]
    assert "expected_outcomes" not in episode and "expected_outcomes" not in episode["workspace"]
    carried = {a["ref"]: a for a in episode["workspace"]["assumptions"]}
    assert carried["x1"] == {
        "ref": "x1",
        "statement": "Expected outcome: C5 starts within a week.",
        "status": "provisional",
    }
    assert carried["h9"]["statement"] == "Hypothesis: C1 unblocks C5."
    assert carried["h9"]["basis_refs"] == ["o1"]
    assert episode["provenance"]["carried_as_assumptions"] == {
        "hypotheses": ["h9"],
        "expected_outcomes": ["x1"],
    }
    assert len(result["schema_gaps"]) == 2


def proposing(*recommended: str, chosen: str | None = "p2") -> dict[str, Any]:
    paths = [
        {
            "ref": ref,
            "statement": f"path {ref}",
            "disposition": "recommended_for_candidate" if ref in recommended else "considered",
        }
        for ref in ("p1", "p2", "p3")
    ]
    recommendation: dict[str, Any] = {"outcome": "propose_revision"}
    if chosen is not None:
        recommendation["candidate_path_ref"] = chosen
    return reasoning(candidate_paths=paths, recommendation=recommendation)


def test_an_episode_recommends_at_most_one_path_for_a_revision_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    one = assemble(reasoning=proposing("p2"))
    assert one["status"] == "ASSEMBLED", one
    assert one["episode"]["recommendation"]["candidate_path_ref"] == "p2"
    assert "one separate revision candidate" in one["revision_candidate"]
    two = assemble(reasoning=proposing("p2", "p3"))
    assert two["status"] == "REFUSED"
    assert two["reasons"][0].startswith("MULTIPLE_REVISION_CANDIDATES")
    for bad in (proposing("p2", chosen="p1"), proposing("p2", chosen=None), proposing()):
        refused = assemble(reasoning=bad)
        assert refused["reasons"][0].startswith("RECOMMENDATION_INCONSISTENT"), refused
    retained = reasoning(candidate_paths=proposing("p2")["candidate_paths"])
    refused = assemble(reasoning=retained)
    assert refused["reasons"][0].startswith("RECOMMENDATION_INCONSISTENT")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"episode_ref": ""}, "EPISODE_REF_MISSING"),
        ({"decision_question": None}, "DECISION_QUESTION_MISSING"),
        ({"material_unknowns": None}, "WORKSPACE_FIELD_MISSING: material_unknowns"),
        ({"observations": "none"}, "WORKSPACE_FIELD_MISSING: observations"),
        ({"recommendation": {"outcome": "ship_it"}}, "RECOMMENDATION_OUTCOME_INVALID"),
        (
            {"recommendation": {"outcome": "unresolved", "authority_effect": "admit"}},
            "RECOMMENDATION_AUTHORITY_EFFECT",
        ),
        ({"expected_outcomes": [{"statement": "no ref"}]}, "WORKSPACE_FIELD_INVALID"),
        (
            {"observations": [{"ref": "o9", "statement": "s", "source_refs": ["memory:made-up"]}]},
            "OBSERVATION_SOURCE_UNKNOWN: o9 cites memory:made-up",
        ),
    ],
)
def test_the_reasoning_is_carried_as_supplied_or_refused_never_repaired(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble(reasoning=reasoning(**change))
    assert result["status"] == "REFUSED"
    assert any(r.startswith(reason) for r in result["reasons"]), result["reasons"]
    assert "episode" not in result


def test_without_reasoning_the_open_gate_still_assembles_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare_all(monkeypatch)
    assert assemble(reasoning=None)["reasons"][0].startswith("REASONING_ABSENT")
    gate = strategic_reconcile.episode_refusal(
        retrieval(), [trigger()], meta_view=META_VIEW, consumption=CONSUMED
    )
    assert (gate["status"], gate["reasons"]) == ("INPUTS_ACCEPTED", [])


def test_the_meta_view_is_a_composed_projection_this_session_consumed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Declared, the value must resolve. There is no absent value and no fallback."""
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    other = composed_view("l9.compose/strategic-value@1")
    tampered = {**META_VIEW, "payload": {"note": "edited after consumption"}}
    cases = [
        ({"meta_view": None}, "no composed projection"),
        ({"meta_view": {"schema": "l9.composed-projection/v1"}}, "no composed projection"),
        ({"consumption": None}, "receipt of an ACTIVE session"),
        ({"consumption": consumption(META_VIEW, mode="BLOCKED")}, "receipt of an ACTIVE session"),
        ({"consumption": {"schema": "other", "mode": "ACTIVE"}}, "receipt of an ACTIVE session"),
        ({"consumption": consumption(other)}, "does not list this composed projection"),
        ({"meta_view": tampered}, "does not hash to its composition digest"),
        ({"meta_view_sha256": "sha256:" + "0" * 64}, "does not list this composed projection"),
    ]
    for overrides, why in cases:
        result = assemble(**overrides)
        assert result["status"] == "REFUSED", overrides
        assert result["reasons"] == ["META_VIEW_NOT_RESOLVED"], overrides
        assert why in result["details"]["META_VIEW_NOT_RESOLVED"], overrides
    both = assemble(meta_view=other, consumption=consumption(META_VIEW, other))
    assert both["status"] == "ASSEMBLED", both
    assert both["episode"]["current_meta_view"]["ref"] == "l9.compose/strategic-value@1"
    assert assemble(meta_view_sha256=VIEW_SHA)["status"] == "ASSEMBLED"


def test_the_digest_rule_alone_leaves_the_meta_view_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {EPISODE: [strategic_reconcile.EPISODE_DIGEST_RULE]})
    assert assemble()["reasons"] == ["META_VIEW_SOURCE_UNDECLARED"]


def test_two_of_the_three_meta_view_rules_open_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    declare(monkeypatch, {EPISODE: list(strategic_reconcile.META_VIEW_RULES[:2])})
    assert assemble()["reasons"] == [
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_an_inaugural_episode_binds_the_absent_revision_the_graph_schema_declares(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    header = {
        "plan_ref": PLAN,
        "strategic_authority_ref": "authority:founder-grant",
        "strategic_intent_refs": ["intent:autonomous-engineering"],
        "objective_refs": [],
    }
    absent = retrieval(status="PROVEN_ABSENT")
    missing = assemble(revision=absent)
    assert missing["reasons"][0].startswith("INAUGURAL_HEADER_MISSING")
    result = assemble(revision=absent, inaugural=header)
    assert result["status"] == "ASSEMBLED", result
    episode = result["episode"]
    assert episode["plan_revision_ref"] == ABSENT["revision_ref"]
    assert episode["plan_graph_digest"] == ABSENT["graph_digest"]
    assert episode["provenance"]["plan"] == {
        "initialization": "absent_revision",
        "plan_revision": "PROVEN_ABSENT",
    }
    # Only PROVEN_ABSENT is an absent Plan: a failed retrieval is not.
    failed = assemble(revision=retrieval(status="RETRIEVAL_FAILED"), inaugural=header)
    assert failed["reasons"] == ["PLAN_REVISION_ABSENT"]


def test_the_absent_revision_is_read_from_the_projection_never_assumed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The inaugural rule without a declared absent revision opens nothing."""
    assert ABSENT["revision_ref"] not in (REPO / "ops/autonomy/strategic_reconcile.py").read_text()
    declare(
        monkeypatch,
        {
            EPISODE: [
                strategic_reconcile.EPISODE_DIGEST_RULE,
                strategic_reconcile.INAUGURAL_EPISODE_RULE,
                *strategic_reconcile.META_VIEW_RULES,
            ]
        },
    )
    result = assemble(revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == ["PLAN_REVISION_ABSENT"]
    assert "declares no revision_rules.absent_revision" in result["details"]["PLAN_REVISION_ABSENT"]


def test_a_closure_is_cited_only_when_its_digest_is_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    unbound = closure()  # the real projection: derived, digest unbound
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    refused = assemble(closure=unbound)
    assert refused["reasons"][0].startswith("CLOSURE_NOT_CITABLE")
    bound = closure()
    result = assemble(closure=bound)
    assert result["status"] == "ASSEMBLED", result
    assert result["episode"]["affected_closure"] == {
        "ref": bound["closure"]["closure_ref"],
        "digest": bound["closure"]["closure_digest"],
    }


def test_an_unreadable_projection_is_a_named_refusal_not_a_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreadable(name: str) -> dict[str, Any]:
        raise strategic_plan.ProjectionUnreadable(name)

    monkeypatch.setattr(strategic_reconcile, "load_projection", unreadable)
    assert strategic_reconcile.episode_refusal(None, [])["reasons"] == ["PROJECTION_UNRESOLVED"]


# =========================================================================== CLI


def _write(path: Path, document: Any) -> str:
    path.write_text(json.dumps(document), "utf-8")
    return str(path)


def test_cli_evidence_closure_classify_and_episode(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main = strategic_reconcile.main
    trig = _write(tmp_path / "trigger.json", trigger())
    state = _write(tmp_path / "state.json", state_snapshot())
    absent = str(tmp_path / "absent.json")
    assert (
        main(["evidence", "--trigger", trig, "--state", state, "--no-intel", "--cc-export", absent])
        == 0
    )
    evidence = json.loads(capsys.readouterr().out)
    assert [item["rung"] for item in evidence["items"]] == ["implemented", "UNKNOWN"]
    assert evidence["unavailable_sources"][0]["locator"] == "absent.json"
    bundle_path = _write(tmp_path / "evidence.json", evidence)
    revision = _write(tmp_path / "revision.json", retrieval())

    # F-2 is undeclared on the bound projection: derived, digest unbound, exit 3.
    assert main(["closure", "--revision", revision, "--evidence", bundle_path]) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "DERIVED_DIGEST_UNBOUND"
    assert (
        main(["closure", "--revision", revision, "--evidence", bundle_path, "--affects", "x"]) == 1
    )
    assert "AFFECTS_INVALID" in json.loads(capsys.readouterr().out)["reason"]

    item = _write(tmp_path / "item.json", ADVANCING)
    assert main(["classify", "--file", item, "--revision", revision]) == 0
    assert json.loads(capsys.readouterr().out)["label"] == "ADVANCE"
    assert main(["classify", "--file", _write(tmp_path / "idea.json", {"item": "idea"})]) == 1
    capsys.readouterr()

    args = ["episode", "--trigger", trig, "--revision", revision]
    args += ["--reasoning", _write(tmp_path / "reasoning.json", reasoning())]
    args += ["--meta-view", _write(tmp_path / "view.json", META_VIEW)]
    args += ["--consumption", _write(tmp_path / "consumption.json", CONSUMED)]
    args += ["--evidence", bundle_path, "--state", state]
    assert main(args) == 1
    refused = json.loads(capsys.readouterr().out)
    assert refused["reasons"] == ["META_VIEW_SOURCE_UNDECLARED", "EPISODE_DIGEST_RULE_UNDECLARED"]
    assert main(["episode", "--trigger", absent]) == 1
    assert json.loads(capsys.readouterr().out)["reason"].startswith("UNREADABLE")


def test_cli_checks_the_meta_view_file_against_the_receipts_sha256(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    view = tmp_path / "view.json"
    view.write_text(json.dumps(META_VIEW), "utf-8")
    receipt = consumption(META_VIEW)
    args = ["episode", "--trigger", _write(tmp_path / "trigger.json", trigger())]
    args += ["--revision", _write(tmp_path / "revision.json", retrieval())]
    args += ["--reasoning", _write(tmp_path / "reasoning.json", reasoning(observations=[]))]
    args += ["--meta-view", str(view)]
    wrong = args + ["--consumption", _write(tmp_path / "wrong.json", receipt)]
    assert strategic_reconcile.main(wrong) == 1  # the fixture receipt names other bytes
    assert json.loads(capsys.readouterr().out)["reasons"] == ["META_VIEW_NOT_RESOLVED"]
    receipt["views"][0]["file_sha256"] = "sha256:" + hashlib.sha256(view.read_bytes()).hexdigest()
    right = args + ["--consumption", _write(tmp_path / "right.json", receipt)]
    assert strategic_reconcile.main(right) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ASSEMBLED"


def test_cli_reports_an_unreadable_projection_with_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real = strategic_plan.load_schema
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: real(name, tmp_path))
    trig = _write(tmp_path / "trigger.json", trigger())
    assert strategic_reconcile.main(["episode", "--trigger", trig]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


def test_this_module_opens_no_network_and_writes_no_store() -> None:
    """Static: nothing here imports a network, process, Memory or State client, or writes."""
    source = (REPO / "ops/autonomy/strategic_reconcile.py").read_text("utf-8")
    for forbidden in (
        "urllib",
        "http.client",
        "socket",
        "subprocess",
        "command_center_client",
        "cto_state_backend",
        "ops.memory",
        "write_text",
        "write_bytes",
        "open(",
    ):
        assert forbidden not in source, forbidden
