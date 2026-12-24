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
#: Text that exists only inside State payload fields of the fixture snapshot.
STATE_PAYLOAD = "STATE-PAYLOAD-must-stay-in-State"


def _sha(value: Any) -> str:
    """sha256 of the org canonical JSON, written out here so tests do not lean on the module."""
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def trigger() -> dict[str, Any]:
    return strategic_reconcile.trigger_source(pull(), "Quantum-L9/Cursor-Governance")


def graph(**evidence_refs: list[str]) -> dict[str, Any]:
    """One STRUCTURE_VALID revision: a goal, a target, a hypothesis and six commitments."""
    cited = {"C1": [TRIGGER_REF], **evidence_refs}

    def node(ref: str, kind: str) -> dict[str, Any]:
        base = {"ref": ref, "kind": f"strategic_{kind}", "statement": f"{ref} statement"}
        return {**base, "evidence_refs": cited[ref]} if ref in cited else base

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
            *[node(f"C{n}", "commitment") for n in range(1, 7)],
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
        "graph_digest_binding": "VERIFIED",
        "manifest_record": {"record_id": "mem-1", "original_digest": "d", "idempotency_key": "k"},
        "admission": {"status": "VERIFIED"},
        "lineage": [],
        "revision": graph() if status == "VERIFIED" else None,
        "authority_effect": "none",
    }
    document.update(overrides)
    return document


def state_snapshot(**overrides: Any) -> dict[str, Any]:
    """The shape ``planner_state.py snapshot`` prints; every payload text carries the marker."""

    def scope(scope_ref: str, object_id: str, kind: str, summary: dict[str, Any]) -> dict[str, Any]:
        digest = hashlib.sha256(f"{scope_ref}|{object_id}".encode()).hexdigest()
        return {
            "state_ref": f"state:{scope_ref}|{object_id}@4#{digest}",
            "scope": scope_ref,
            "object": object_id,
            "kind": kind,
            "revision": 4,
            "digest": digest,
            "summary": summary,
        }

    campaign = "l9.cto.campaign/c1"
    document: dict[str, Any] = {
        "schema": "l9.planner-state-snapshot/v1",
        "status": "OK",
        "reasons": [],
        "scopes": [
            scope(
                campaign,
                "lane.L1",
                "lane",
                {
                    "campaign": "c1",
                    "lane": "L1",
                    "state": f"merged, deployed and operational {STATE_PAYLOAD}",
                    "prs": [{"number": 7, "state": "merged", "head": "b" * 40}],
                    "blocker": {"what": f"waiting on {STATE_PAYLOAD}", "owner": STATE_PAYLOAD},
                    "claim_state": "merged",
                    "readiness": {"rung": "operational", "basis_ref": "receipt:agent-said-so"},
                },
            ),
            scope(
                campaign,
                "ledger",
                "ledger",
                {
                    "campaign": "c1",
                    "open_count": 1,
                    "closed_count": 0,
                    "open": [{"id": "L-1", "title": f"obligation {STATE_PAYLOAD}"}],
                },
            ),
            scope(
                campaign,
                "campaign",
                "campaign",
                {"campaign": "c1", "status": "open", "decisions": {"pending": 0}},
            ),
            scope(
                "l9.session/session_a",
                "session",
                "session",
                {"session": "session_a", "objective": f"finish {STATE_PAYLOAD}"},
            ),
            scope(
                "l9.cto.repo/Quantum-L9/Cursor-Governance",
                "reservations",
                "reservations",
                {"repo": "Quantum-L9/Cursor-Governance", "reservation_count": 2},
            ),
        ],
        "absent": [],
        "authority_effect": "none",
    }
    document.update(overrides)
    return document


def observation(metric: str, state: str = "available", **extra: Any) -> dict[str, Any]:
    """One observation in the service's own shape (l9-command-center model.py Observation)."""
    record: dict[str, Any] = {
        "metric_id": metric,
        "label": f"{metric} is deployed and operational in production",
        "state": state,
        "measure_kind": "point_in_time",
        "value": None if state == "unavailable" else 1,
        "unit": "",
        "source_locator": f"GitHub REST (GET) {metric}",
        "observed_at": "2026-12-24T10:00:00Z",
        "subject": {},
        "coverage": None,
        "limitations": [],
        "links": [],
    }
    if state != "available":
        record["reason"] = f"{metric} {state}"
    record.update(extra)
    return record


def deployment(project: str, outcome: str = "success", **extra: Any) -> dict[str, Any]:
    """A ``health.deployments`` row (l9-command-center current_source.read_deployments)."""
    return {
        "project": project,
        "environment": "c2",
        "version": "v0.1.0",
        "commit": "d" * 40,
        "repository": f"Quantum-L9/{project}",
        "outcome": outcome,
        "at": "2026-12-21T09:00:00Z",
        "url": f"https://github.com/Quantum-L9/l9-deploy/actions/runs/{len(project)}",
        **extra,
    }


def receipt(product: str, **extra: Any) -> dict[str, Any]:
    """An ``exec.conformance`` row (l9-command-center receipts_source._conformance_item)."""
    return {
        "product": product,
        "receipt_digest": "sha256:" + hashlib.sha256(product.encode()).hexdigest(),
        "overall_verdict": "pass",
        "evidence_grade": "canonical",
        "verification": "verified",
        "emitted_at": "2026-12-20T00:00:00Z",
        "source_revision": "e" * 40,
        "link": f"https://github.com/Quantum-L9/l9-conformance/blob/main/receipts/{product}/r.json",
        **extra,
    }


def cc_snapshot(views: dict[str, list[dict[str, Any]]], **overrides: Any) -> dict[str, Any]:
    """A snapshot sealed by the service's rule (l9-command-center snapshot.py:71-85, seal)."""
    snapshot: dict[str, Any] = {
        "schema": "l9.command-center-snapshot.v1",
        "authority": "derived",
        "derivation_version": "9",
        "generated_at": "2026-12-24T10:00:00Z",
        "window": {
            "kind": "today",
            "start_utc": "2026-12-24T00:00:00Z",
            "end_utc": "2026-12-25T00:00:00Z",
            "tz_label": "UTC",
        },
        "fleet": {"state": "available", "in_scope": [], "source_locator": "x", "observed_at": "y"},
        "permissions": {},
        "collection": {},
        "views": views,
        "comparison": {},
    }
    snapshot.update(overrides)
    snapshot["digest"] = _sha({k: v for k, v in snapshot.items() if k != "generated_at"})
    snapshot["integrity"] = _sha(snapshot)
    return snapshot


def cc_export(snapshot: dict[str, Any]) -> dict[str, Any]:
    """What ``make cc-export FORMAT=json`` prints (l9-command-center export_brief.export_json)."""
    return {
        "export": "l9.command-center-export.v1",
        "digest": snapshot["digest"],
        "generated_at": snapshot["generated_at"],
        "window": snapshot["window"],
        "freshness": {"stale": False, "reasons": []},
        "fleet": {k: snapshot["fleet"].get(k) for k in ("state", "source_locator", "observed_at")},
        "views": snapshot["views"],
        "comparison": snapshot.get("comparison"),
    }


def bundle(**kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("triggers", [("trigger.json", trigger())])
    kwargs.setdefault("intel", False)
    return strategic_reconcile.evidence_bundle(**kwargs)


def by_ref(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ref"]: item for item in document["items"]}


def by_tail(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ref"].partition("#")[2]: item for item in document["items"]}


def test_the_fixture_revision_is_structure_valid() -> None:
    verdict = strategic_plan.check_graph(
        graph(),
        strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
    )
    assert verdict["findings"] == []


def test_canonical_json_refuses_values_json_cannot_carry() -> None:
    with pytest.raises(ValueError):
        strategic_reconcile.semantic_digest({"value": float("nan")})
    assert strategic_reconcile.semantic_digest({"b": 1, "a": "é"}) == _sha({"a": "é", "b": 1})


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


def test_state_is_cited_by_locator_with_a_fixed_statement_and_never_raises_a_rung() -> None:
    """Agent-reported progress (lane state, PR state, even a readiness claim) is not a rung."""
    document = bundle(triggers=[], state=state_snapshot())
    statements = {
        item["ref"].partition("|")[2].partition("@")[0]: item for item in document["items"]
    }
    assert {key: item["statement"] for key, item in statements.items()} == {
        "lane.L1": "State holds a lane record; it reports a blocker.",
        "ledger": "State holds a ledger record with open items.",
        "campaign": "State holds a campaign record with no pending decisions.",
        "session": "State holds a session record.",
        "reservations": "State holds a reservations record with live reservations.",
    }
    for item in document["items"]:
        assert item["ref"] == item["source"]["locator"]
        assert item["ref"].startswith("state:")
        assert item["source"]["kind"] == "state_revision"
        assert (item["rung"], item["claim_status"]) == ("UNKNOWN", "observed")
    # Subjects come from the locator's own scope and object id, not from the payload.
    assert statements["lane.L1"]["subject_refs"] == ["campaign:c1", "lane:c1/L1"]
    assert statements["session"]["subject_refs"] == ["session:session_a"]
    assert statements["reservations"]["subject_refs"] == ["repo:Quantum-L9/Cursor-Governance"]


def test_no_state_payload_text_reaches_the_bundle_or_its_persistable_form() -> None:
    snapshot = state_snapshot(
        status="PARTIAL",
        reasons=[f"a reason that quotes {STATE_PAYLOAD}"],
    )
    assert STATE_PAYLOAD in json.dumps(snapshot)
    document = bundle(state=snapshot)
    assert len(document["items"]) == 6
    assert STATE_PAYLOAD not in json.dumps(document)
    assert "deployed and operational" not in json.dumps(document)


def test_the_persistable_bundle_carries_refs_digests_sources_rungs_and_no_free_text() -> None:
    sealed = cc_snapshot(
        {"health": [observation("health.deployments", detail={"rows": [deployment("l9-state")]})]}
    )
    document = bundle(state=state_snapshot(), cc_snapshots=[("s.json", sealed), ("gone.md", None)])
    persistable = document["persistable"]
    assert persistable["schema"] == "l9.planner-evidence-record/v1"
    assert persistable["authority_effect"] == "none"
    assert len(persistable["items"]) == len(document["items"])
    for row in persistable["items"]:
        assert set(row) == {"ref", "digest", "source", "subject_refs", "rung", "claim_status"}
    assert "statement" not in json.dumps(persistable)
    assert [row["reason"] for row in persistable["unavailable_sources"]] == ["EXPORT_UNREADABLE"]
    assert {row["rung"] for row in persistable["items"]} == {"implemented", "deployed", "UNKNOWN"}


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
    assert len(document["items"]) == 5  # what was read is still cited
    down = bundle(
        triggers=[], state={"schema": "l9.planner-state-snapshot/v1", "status": "STATE_UNAVAILABLE"}
    )
    assert down["items"] == []
    assert down["unavailable_sources"][0]["reason"].startswith("STATE_UNAVAILABLE")
    wrong = bundle(triggers=[], state={"schema": "something/else"})
    assert wrong["unavailable_sources"][0]["reason"].startswith("NOT_A_STATE_SNAPSHOT")


def _cc_views() -> dict[str, list[dict[str, Any]]]:
    return {
        "health": [
            observation(
                "health.deployments",
                detail={
                    "rows": [
                        deployment("l9-state"),
                        deployment("l9-gate", outcome="failure"),
                        deployment("l9-memory", outcome="in_progress"),
                        deployment("", outcome="success"),
                    ]
                },
            ),
            observation("health.services", readiness={"rung": "operational", "basis_ref": "x:1"}),
            observation("health.security", state="unavailable"),
            observation("health.workflows", state="not_applicable", value=None),
        ],
        "executive": [
            observation(
                "exec.conformance",
                state="partial",
                detail={
                    "receipts": [
                        receipt("l9.state"),
                        receipt("l9.gate", verification="not verified (read over GitHub)"),
                        receipt("l9.memory", evidence_grade="candidate_authority_rehearsal"),
                        receipt("l9.deploy", overall_verdict="unresolved"),
                    ]
                },
            ),
        ],
    }


def test_only_a_sealed_snapshots_own_records_prove_a_rung() -> None:
    """A successful l9-deploy run proves deployed; a verified canonical pass proves qualified."""
    document = bundle(triggers=[], cc_snapshots=[("snapshot.json", cc_snapshot(_cc_views()))])
    items = by_tail(document)
    state = items["health/health.deployments/l9-state/c2"]
    assert (state["rung"], state["claim_status"]) == ("deployed", "observed")
    assert state["source"]["kind"] == "command_center_record"
    assert state["source"]["locator"].startswith("https://github.com/Quantum-L9/l9-deploy/")
    assert state["subject_refs"] == ["deployment:l9-state/c2", "repo:Quantum-L9/l9-state"]
    assert items["health/health.deployments/l9-gate/c2"]["rung"] == "UNKNOWN"
    assert items["health/health.deployments/l9-memory/c2"]["rung"] == "UNKNOWN"
    qualified = [tail for tail, item in items.items() if item["rung"] == "qualified"]
    assert [tail.split("/")[2] for tail in qualified] == ["l9.state"]
    for product in ("l9.gate", "l9.memory", "l9.deploy"):
        (row,) = [
            i for t, i in items.items() if t.startswith(f"executive/exec.conformance/{product}/")
        ]
        assert row["rung"] == "UNKNOWN", product
    # The observations themselves, and any text or field in them, prove nothing.
    for tail in (
        "health/health.deployments",
        "health/health.services",
        "executive/exec.conformance",
    ):
        assert items[tail]["rung"] == "UNKNOWN"
    assert "deployed and operational" in items["health/health.services"]["statement"]
    assert items["executive/exec.conformance"]["claim_status"] == "hypothesized"  # partial
    reasons = sorted((row["kind"], row["reason"][:11]) for row in document["unavailable_sources"])
    assert reasons == [
        ("command_center_observation", "unavailable"),
        ("command_center_record", "RECORD_UNRE"),
    ]
    assert {item["rung"] for item in document["items"]} == {"deployed", "qualified", "UNKNOWN"}


def test_operational_consumed_and_value_are_unreachable_from_every_source() -> None:
    rungs = bundle()["rungs"]
    assert rungs["reachable"] == {
        "implemented": "merged_pull_request",
        "deployed": "command_center_record:health.deployments",
        "qualified": "command_center_record:exec.conformance",
    }
    assert rungs["unreachable"] == ["operational", "consumed", "demonstrated_value"]


def test_a_hand_written_file_with_a_wrong_digest_raises_nothing() -> None:
    sealed = cc_snapshot(_cc_views())
    forged = json.loads(json.dumps(sealed))
    forged["views"]["health"][0]["detail"]["rows"].append(deployment("l9-invented"))
    redated = {**sealed, "generated_at": "2026-12-25T10:00:00Z"}  # integrity covers the date
    unsealed = {k: v for k, v in sealed.items() if k not in ("digest", "integrity")}
    named = [("forged.json", forged), ("redated.json", redated), ("unsealed.json", unsealed)]
    document = bundle(triggers=[], cc_snapshots=named)
    assert document["items"] == []
    assert [row["locator"] for row in document["unavailable_sources"]] == [n for n, _ in named]
    for row in document["unavailable_sources"]:
        assert row["kind"] == "command_center_snapshot"
        assert row["reason"].startswith("EXPORT_UNVERIFIABLE")


def test_the_cc_export_hand_off_cannot_be_verified_so_it_proves_nothing() -> None:
    """``make cc-export`` quotes the snapshot digest but not the fields that digest covers."""
    export = cc_export(cc_snapshot(_cc_views()))
    document = bundle(triggers=[], cc_snapshots=[("export.json", export), ("export.md", None)])
    assert document["items"] == []
    reasons = [row["reason"].partition(":")[0] for row in document["unavailable_sources"]]
    assert reasons == ["EXPORT_UNVERIFIABLE", "EXPORT_UNREADABLE"]


def test_the_api_snapshot_payload_is_accepted_and_a_stale_one_proves_no_rung() -> None:
    sealed = cc_snapshot(_cc_views())
    fresh = {"snapshot": sealed, "freshness": {"stale": False, "reasons": []}}
    assert (
        by_tail(bundle(triggers=[], cc_snapshots=[("p.json", fresh)]))[
            "health/health.deployments/l9-state/c2"
        ]["rung"]
        == "deployed"
    )
    stale = {"snapshot": sealed, "freshness": {"stale": True, "reasons": ["30 h old"]}}
    items = by_tail(bundle(triggers=[], cc_snapshots=[("p.json", stale)]))
    row = items["health/health.deployments/l9-state/c2"]
    assert (row["rung"], row["claim_status"]) == ("UNKNOWN", "hypothesized")
    assert {item["rung"] for item in items.values()} == {"UNKNOWN"}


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


INTEL_FINDING = "intel-finding:SIG-9@" + "e" * 40


def test_the_brief_index_is_read_through_its_own_reader_as_hypotheses(tmp_path: Path) -> None:
    document = bundle(triggers=[], intel=True, intel_index=_intel_index(tmp_path))
    refs = sorted(by_ref(document))
    assert refs == [
        INTEL_FINDING,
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
        "command_center_snapshot",
    ]
    assert bundle(state=state_snapshot())["sources_not_supplied"] == [
        "executive_intelligence_brief",
        "command_center_snapshot",
    ]


def test_two_records_with_one_ref_and_different_content_are_not_both_used() -> None:
    views = {"health": [observation("health.services"), observation("health.services", value=2)]}
    document = bundle(triggers=[], cc_snapshots=[("s.json", cc_snapshot(views))])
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

MISSING_DIGEST = "closure: missing required 'closure_digest'"


def closure(**kwargs: Any) -> dict[str, Any]:
    evidence = kwargs.pop("evidence", None) or bundle()
    kwargs.setdefault("satisfied_at", "implemented")  # each test states the mark it asks for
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
    assert result["findings"] == [MISSING_DIGEST]  # reported, and the only departure


def test_closure_digest_is_bound_once_the_rule_is_declared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_reconcile.CLOSURE_DIGEST_RULE]})
    result = closure()
    assert result["status"] == "DERIVED"
    assert result["findings"] == []
    document = result["closure"]
    rest = {key: value for key, value in document.items() if key != "closure_digest"}
    assert document["closure_digest"] == _sha(rest)
    required = strategic_plan.load_schema(CLOSURE)["required"]
    assert set(required) <= set(document)


def test_another_schemas_digest_rule_does_not_bind_the_closure_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    declare(monkeypatch, {CLOSURE: [strategic_reconcile.EPISODE_DIGEST_RULE, "something_new"]})
    result = closure()
    assert result["status"] == "DERIVED_DIGEST_UNBOUND"
    assert "CLOSURE_DIGEST_RULE_UNDECLARED" in result["reasons"]


def test_the_default_closure_ref_names_the_triggers_and_the_declared_dependencies() -> None:
    plain = closure()["closure"]["closure_ref"]
    assert plain == closure()["closure"]["closure_ref"]  # deterministic
    declared = closure(affects=[(TRIGGER_REF, "H1")])["closure"]["closure_ref"]
    assert declared != plain
    other_digest = bundle()
    other_digest["items"][0]["digest"] = "sha256:" + "1" * 64
    assert closure(evidence=other_digest)["closure"]["closure_ref"] != plain
    assert closure(closure_ref="closure:named")["closure"]["closure_ref"] == "closure:named"


def _contradicted() -> tuple[dict[str, Any], dict[str, Any]]:
    """A revision whose T1 cites a Command Center observation the service reports conflicting."""
    conflict = observation(
        "exec.assurance",
        state="conflicting",
        conflicts=[{"source": "a", "value": 1}, {"source": "b", "value": 2}],
    )
    sealed = cc_snapshot({"executive": [conflict]})
    ref = f"cc:{sealed['digest']}#executive/exec.assurance"
    return retrieval(revision=graph(T1=[ref])), bundle(cc_snapshots=[("s.json", sealed)])


def test_the_three_derived_lists_follow_relations_and_evidence_only() -> None:
    revision, evidence = _contradicted()
    result = closure(retrieval=revision, evidence=evidence)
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
    assert result["satisfied_at"] == "implemented"


def test_the_caller_states_the_rung_that_satisfies_a_dependency() -> None:
    assert closure(satisfied_at="deployed")["newly_eligible"] == []
    with pytest.raises(TypeError):
        strategic_reconcile.derive_closure(retrieval(), bundle())  # no pass mark is assumed
    assert closure(satisfied_at="shipped")["reasons"] == ["RUNG_UNKNOWN: 'shipped'"]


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
    result = closure(retrieval=retrieval(revision=graph(C1=[])))
    assert result["closure"]["affected_plan_refs"] == []
    assert any(reason.startswith("EMPTY_CLOSURE_UNPROVEN") for reason in result["reasons"])


def test_only_an_observed_item_may_be_named_a_trigger(tmp_path: Path) -> None:
    evidence = bundle(intel=True, intel_index=_intel_index(tmp_path))
    result = closure(evidence=evidence, trigger_refs=[INTEL_FINDING])
    assert result["status"] == "REFUSED"
    assert result["reasons"] == [
        f"TRIGGER_REF_NOT_OBSERVED: {INTEL_FINDING} is hypothesized",
        "NO_TRIGGER_SOURCES",
    ]
    named = closure(evidence=evidence, trigger_refs=[TRIGGER_REF])
    assert named["closure"]["trigger_sources"] == [trigger()["trigger_source"]]


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"retrieval": retrieval(status="PROVEN_ABSENT")}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": {"schema": "x"}}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(graph_digest="sha256:" + "0" * 64)}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(graph_digest_binding="UNVERIFIED")}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(admission={"status": "REJECTED"})}, "PLAN_REVISION_ABSENT"),
        ({"retrieval": retrieval(admission={"status": "RECORDED"})}, "PLAN_REVISION_ABSENT"),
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


# =========================================================================== retrieval


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"graph_digest_binding": "UNVERIFIED"}, "graph_digest_binding is 'UNVERIFIED'"),
        ({"graph_digest_binding": None}, "graph_digest_binding is None"),
        ({"admission": {"status": "REJECTED"}}, "admission status is 'REJECTED'"),
        ({"admission": None}, "admission status is None"),
        ({"admission": {"status": "RECORDED"}}, "admission is RECORDED, not re-verified"),
        ({"plan_ref": "plan:other"}, "retrieval plan_ref does not match"),
        ({"authority_effect": "admit"}, "authority_effect: none"),
    ],
)
def test_a_document_that_merely_says_verified_is_not_accepted(
    overrides: dict[str, Any], why: str
) -> None:
    graph_found, reason = strategic_reconcile.verified_revision(retrieval(**overrides))
    assert graph_found is None
    assert why in reason


def test_a_recorded_admission_counts_only_when_the_caller_says_so() -> None:
    recorded = retrieval(admission={"status": "RECORDED"})
    accepted, _why = strategic_reconcile.verified_revision(recorded, accept_recorded_admission=True)
    assert accepted is not None
    rejected = retrieval(admission={"status": "REJECTED"})
    refused, _why = strategic_reconcile.verified_revision(rejected, accept_recorded_admission=True)
    assert refused is None
    assert closure(retrieval=recorded, accept_recorded_admission=True)["status"] != "REFUSED"


# =========================================================================== classify

DISCIPLINE = strategic_reconcile.load_scope_discipline()
ADVANCING = {
    "item": "Wire the State snapshot into the planner default screen",
    "advances_goal_ref": "G1",
    "supported_by_ref": "C1",
    "next_proof": "planner_state.py snapshot returns OK against campaign c1",
    "displaces": "the manual rehydration checklist",
    "requires_material_change_in": [],
    "lacks": [],
}
PARKING = {
    "item": "x",
    "requires_material_change_in": [],
    "lacks": ["authorization"],
    "hypothesis": "h",
    "wake_condition": "w",
}
ESCALATING = {"item": "x", "requires_material_change_in": ["authority"], "lacks": []}


def _mode_labels() -> dict[str, str]:
    import yaml

    contract = yaml.safe_load((REPO / "governance/planner-mode/MODE.yaml").read_text("utf-8"))
    labels = contract["scope_discipline"]["labels"]
    return {label: " ".join(text.split()) for label, text in labels.items()}


def test_the_definitions_are_read_from_the_mode_contract() -> None:
    declared = _mode_labels()
    for label, item in (("ADVANCE", ADVANCING), ("PARK", PARKING), ("ESCALATE", ESCALATING)):
        verdict = strategic_reconcile.classify(item, DISCIPLINE)
        assert (verdict["status"], verdict["label"]) == ("CLASSIFIED", label)
        assert verdict["definition"] == declared[label]
        assert verdict["labels_are_mode_local"] is True
        assert verdict["plan_node_kind"] is None
        assert verdict["scoring"] == "none"
        assert verdict["authority_effect"] == "none"
        numbers = [v for v in verdict.values() if isinstance(v, (int, float))]
        assert all(isinstance(v, bool) for v in numbers)  # no score, weight or rank


def _named_in(text: str, start: str, end: str) -> set[str]:
    """The things a MODE definition enumerates between ``start`` and ``end``."""
    listed = text.partition(start)[2].partition(end)[0]
    parts = [part for chunk in listed.split(",") for part in chunk.split(" or ")]
    return {"_".join(part.lower().split()) for part in parts if part.strip()}


def test_the_subject_lists_are_exactly_what_the_mode_definitions_enumerate() -> None:
    """Drift guard: the two lists restate MODE prose, so MODE changing must fail here."""
    declared = _mode_labels()
    escalate = _named_in(declared["ESCALATE"], "material change in ", ".")
    assert escalate == set(strategic_reconcile.ESCALATION_SUBJECTS)
    park = _named_in(declared["PARK"], "lacks a ", ";")
    assert park == set(strategic_reconcile.PARK_LACKS)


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
        ("requires_material_change_in", "MATERIAL_CHANGE_NOT_STATED"),
        ("lacks", "LACKS_NOT_STATED"),
    ],
)
def test_a_missing_input_is_a_refusal_that_names_it(missing: str, reason: str) -> None:
    item = {key: value for key, value in ADVANCING.items() if key != missing}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["status"] == "REFUSED"
    assert "label" not in verdict
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [reason]


def test_four_names_and_nothing_else_is_not_an_advance() -> None:
    """Omitting both questions used to default to "no" and label the item ADVANCE."""
    item = {k: ADVANCING[k] for k in ("item", "advances_goal_ref", "supported_by_ref")}
    item |= {"next_proof": ADVANCING["next_proof"], "displaces": ADVANCING["displaces"]}
    verdict = strategic_reconcile.classify(item, DISCIPLINE)
    assert verdict["status"] == "REFUSED"
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [
        "MATERIAL_CHANGE_NOT_STATED",
        "LACKS_NOT_STATED",
    ]


def test_every_missing_name_is_reported_at_once() -> None:
    idea = {"item": "just an idea", "requires_material_change_in": [], "lacks": []}
    verdict = strategic_reconcile.classify(idea, DISCIPLINE)
    assert [r.partition(":")[0] for r in verdict["reasons"]] == [
        "GOAL_NOT_NAMED",
        "SUPPORT_NOT_NAMED",
        "NEXT_PROOF_NOT_NAMED",
        "DISPLACEMENT_NOT_NAMED",
    ]


def test_park_records_the_hypothesis_and_the_wake_condition() -> None:
    item = {
        "item": "Topology packets as planner evidence",
        "requires_material_change_in": [],
        "lacks": ["current_dependency"],
        "hypothesis": "A packet reader would prove deployed rungs without a snapshot",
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
    item = {**ADVANCING, "requires_material_change_in": ["strategic_intent"]}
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
        verdict = strategic_reconcile.classify({**ADVANCING, key: None}, DISCIPLINE)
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

GOVERNANCE = REPO / "generated/governance"
CONTEXT_VIEW = GOVERNANCE / "strategic_planning_context/composed.json"
VALUE_VIEW = GOVERNANCE / "domain_strategic_value/composed.json"


def consumed(path: Path, ref: str, **overrides: Any) -> dict[str, Any]:
    """One receipt entry for a committed composed view, as ``planner_mode.py consume`` records it.

    The recorded path is another clone's: the code must find the view in its own checkout.
    """
    data = path.read_bytes()
    entry = {
        "ref": ref,
        "composed_view": "/root/.cursor-governance/" + str(path.relative_to(REPO)),
        "composition_digest": json.loads(data)["composition_digest"],
        "file_sha256": "sha256:" + hashlib.sha256(data).hexdigest(),
    }
    return {**entry, **overrides}


CONTEXT_ENTRY = consumed(CONTEXT_VIEW, "l9.projection/strategic-planning-context@2")
VALUE_ENTRY = consumed(VALUE_VIEW, "l9.projection/strategic-value@1")
CONTEXT_META = {
    "ref": "l9.compose/strategic-planning-context@2",
    "digest": CONTEXT_ENTRY["composition_digest"],
}


def workspace(root: Path, *entries: dict[str, Any], mode: str = "ACTIVE") -> Path:
    """A workspace holding the consumption receipt ``planner_mode.py consume`` writes."""
    receipt_path = root / ".l9/planner-mode/consumption.json"
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "schema": "l9.planner-mode-consumption/v1",
        "mode": mode,
        "session_id": "session_planner",
        "contract_digest": "sha256:" + "3" * 64,
        "consumed_at": "2026-12-24T10:00:00Z",
        "views": list(entries),
        "claim": "fixture",
    }
    receipt_path.write_text(json.dumps(document), "utf-8")
    return root


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    return workspace(tmp_path / "ws", CONTEXT_ENTRY)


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


def assemble(ws: Path | None, **overrides: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "revision": retrieval(),
        "triggers": [trigger()],
        "reasoning": reasoning(),
        "workspace": ws,
        "evidence": bundle(state=state_snapshot()),
        "state": state_snapshot(),
    }
    kwargs.update(overrides)
    return strategic_reconcile.assemble_episode(**kwargs)


def test_on_the_real_projection_a_complete_episode_still_refuses_for_what_is_undeclared(
    ws: Path,
) -> None:
    """Verified revision, valid trigger, reasoning and a consumed Meta View: two reasons remain."""
    result = assemble(ws)
    assert result["status"] == "REFUSED"
    assert result["reasons"] == ["META_VIEW_SOURCE_UNDECLARED", "EPISODE_DIGEST_RULE_UNDECLARED"]
    assert result["authority_effect"] == "none"
    assert result["trigger_sources_accepted"] == 1
    assert "episode" not in result


def test_on_the_real_projection_an_absent_plan_names_the_undeclared_inaugural_case(
    ws: Path,
) -> None:
    result = assemble(ws, revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == [
        "PLAN_REVISION_ABSENT",
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]
    assert "does not declare the inaugural case" in result["details"]["PLAN_REVISION_ABSENT"]


def test_with_the_rules_declared_the_only_open_dependency_is_the_value_checker(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Passes before and after ``strategic_plan`` learns the two types: never any other finding."""
    declare_all(monkeypatch)
    result = assemble(ws)
    if result["status"] == "REJECTED":
        assert result["reasons"] == ["EPISODE_SCHEMA_INVALID"]
        assert result["findings"]
        for finding in result["findings"]:
            assert "is not understood" in finding
            assert "unknown_list" in finding or "semantic_ref_or_null" in finding
    else:
        assert result["status"] == "ASSEMBLED"


def test_with_the_rules_declared_a_schema_valid_episode_is_assembled(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble(ws)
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
    assert episode["current_meta_view"] == CONTEXT_META
    assert episode["trigger_sources"] == [trigger()["trigger_source"]]
    assert episode["recommendation"] == {
        "outcome": "retain_current_plan",
        "rationale_refs": ["e1"],
        "authority_effect": "none",
    }
    assert episode["workspace"]["material_unknowns"] == reasoning()["material_unknowns"]
    assert STATE_LOCATOR in episode["provenance"]["state_refs"]
    assert episode["provenance"]["plan"] == {
        "manifest_record": retrieval()["manifest_record"],
        "graph_digest_binding": "VERIFIED",
        "admission_status": "VERIFIED",
    }
    rest = {key: value for key, value in episode.items() if key != "episode_digest"}
    assert episode["episode_digest"] == _sha(rest)
    assert result["revision_candidate"] is None


def test_an_episode_is_bound_to_an_admitted_revision_not_to_a_document_that_says_verified(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    for overrides in (
        {"graph_digest_binding": "UNVERIFIED"},
        {"admission": {"status": "REJECTED"}},
        {"admission": {"status": "RECORDED"}},
    ):
        result = assemble(ws, revision=retrieval(**overrides))
        assert result["reasons"] == ["PLAN_REVISION_ABSENT"], overrides
    recorded = retrieval(admission={"status": "RECORDED"})
    result = assemble(ws, revision=recorded, accept_recorded_admission=True)
    assert result["status"] == "ASSEMBLED", result
    assert result["episode"]["provenance"]["plan"]["admission_status"] == "RECORDED"


def test_expected_outcomes_and_hypotheses_ride_as_assumptions_because_the_schema_has_no_field(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble(
        ws,
        reasoning=reasoning(
            expected_outcomes=[{"ref": "x1", "statement": "C5 starts within a week."}],
            hypotheses=[{"ref": "h9", "statement": "C1 unblocks C5.", "basis_refs": ["o1"]}],
        ),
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
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    one = assemble(ws, reasoning=proposing("p2"))
    assert one["status"] == "ASSEMBLED", one
    assert one["episode"]["recommendation"]["candidate_path_ref"] == "p2"
    assert "one separate revision candidate" in one["revision_candidate"]
    two = assemble(ws, reasoning=proposing("p2", "p3"))
    assert two["status"] == "REFUSED"
    assert two["reasons"][0].startswith("MULTIPLE_REVISION_CANDIDATES")
    for bad in (proposing("p2", chosen="p1"), proposing("p2", chosen=None), proposing()):
        refused = assemble(ws, reasoning=bad)
        assert refused["reasons"][0].startswith("RECOMMENDATION_INCONSISTENT"), refused
    retained = reasoning(candidate_paths=proposing("p2")["candidate_paths"])
    refused = assemble(ws, reasoning=retained)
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
        ({"next_steps": ["ship"]}, "REASONING_FIELD_UNKNOWN: next_steps"),
        (
            {"recommendation": {"outcome": "unresolved", "priority": 1}},
            "REASONING_FIELD_UNKNOWN: recommendation.priority",
        ),
    ],
)
def test_the_reasoning_is_carried_as_supplied_or_refused_never_repaired_or_trimmed(
    ws: Path, monkeypatch: pytest.MonkeyPatch, change: dict[str, Any], reason: str
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    result = assemble(ws, reasoning=reasoning(**change))
    assert result["status"] == "REFUSED"
    assert any(r.startswith(reason) for r in result["reasons"]), result["reasons"]
    assert "episode" not in result


def test_without_reasoning_the_open_gate_still_assembles_nothing(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    assert assemble(ws, reasoning=None)["reasons"][0].startswith("REASONING_ABSENT")
    gate = strategic_reconcile.episode_refusal(retrieval(), [trigger()], workspace=ws)
    assert (gate["status"], gate["reasons"]) == ("INPUTS_ACCEPTED", [])


def test_the_meta_view_is_an_entry_of_the_workspaces_own_receipt_and_the_committed_view(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Declared, the value must resolve from the workspace. There is no absent value."""
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    outside = tmp_path / "composed.json"
    outside.write_bytes(CONTEXT_VIEW.read_bytes())
    traversal = "/x/generated/governance/../../governance/planner-mode/MODE.yaml"
    cases: list[tuple[Path | None, str | None, str]] = [
        (None, None, "no workspace was named"),
        (tmp_path / "empty", None, "holds no readable"),
        (workspace(tmp_path / "a", CONTEXT_ENTRY, mode="BLOCKED"), None, "ACTIVE session"),
        (workspace(tmp_path / "b"), None, "lists 0 views"),
        (workspace(tmp_path / "c", CONTEXT_ENTRY, VALUE_ENTRY), None, "lists 2 views"),
        (workspace(tmp_path / "d", CONTEXT_ENTRY), "l9.compose/unknown@1", "no view named"),
        (
            workspace(
                tmp_path / "e", {**CONTEXT_ENTRY, "composition_digest": "sha256:" + "0" * 64}
            ),
            None,
            "not the one the receipt recorded",
        ),
        (
            workspace(tmp_path / "f", {**CONTEXT_ENTRY, "file_sha256": "sha256:" + "0" * 64}),
            None,
            "not the one the receipt recorded",
        ),
        (
            workspace(tmp_path / "g", {**CONTEXT_ENTRY, "composed_view": str(outside)}),
            None,
            "no composed view under generated/governance/",
        ),
        (
            workspace(tmp_path / "h", {**CONTEXT_ENTRY, "composed_view": traversal}),
            None,
            "no composed view under generated/governance/",
        ),
    ]
    for root, view_ref, why in cases:
        result = assemble(root, meta_view_ref=view_ref)
        assert result["status"] == "REFUSED", why
        assert result["reasons"] == ["META_VIEW_NOT_RESOLVED"], why
        assert why in result["details"]["META_VIEW_NOT_RESOLVED"], why
    both = workspace(tmp_path / "both", CONTEXT_ENTRY, VALUE_ENTRY)
    by_projection = assemble(both, meta_view_ref="l9.projection/strategic-planning-context@2")
    assert by_projection["episode"]["current_meta_view"] == CONTEXT_META
    by_profile = assemble(both, meta_view_ref="l9.compose/strategic-value@1")
    assert by_profile["status"] == "ASSEMBLED", by_profile
    assert by_profile["episode"]["current_meta_view"] == {
        "ref": "l9.compose/strategic-value@1",
        "digest": VALUE_ENTRY["composition_digest"],
    }


def test_the_digest_rule_alone_leaves_the_meta_view_refusal(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(monkeypatch, {EPISODE: [strategic_reconcile.EPISODE_DIGEST_RULE]})
    assert assemble(ws)["reasons"] == ["META_VIEW_SOURCE_UNDECLARED"]


def test_two_of_the_three_meta_view_rules_open_nothing(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare(monkeypatch, {EPISODE: list(strategic_reconcile.META_VIEW_RULES[:2])})
    assert assemble(ws)["reasons"] == [
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


HEADER = {
    "plan_ref": PLAN,
    "strategic_authority_ref": "authority:founder-grant",
    "strategic_intent_refs": ["intent:autonomous-engineering"],
    "objective_refs": [],
}


def test_an_inaugural_episode_binds_the_absent_revision_the_graph_schema_declares(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    absent = retrieval(status="PROVEN_ABSENT")
    missing = assemble(ws, revision=absent)
    assert missing["reasons"][0].startswith("INAUGURAL_HEADER_MISSING")
    result = assemble(ws, revision=absent, inaugural=HEADER)
    assert result["status"] == "ASSEMBLED", result
    episode = result["episode"]
    assert episode["plan_ref"] == PLAN
    assert episode["plan_revision_ref"] == ABSENT["revision_ref"]
    assert episode["plan_graph_digest"] == ABSENT["graph_digest"]
    assert episode["provenance"]["plan"] == {
        "initialization": "absent_revision",
        "plan_revision": "PROVEN_ABSENT",
    }
    # Only PROVEN_ABSENT is an absent Plan: a failed retrieval is not.
    failed = assemble(ws, revision=retrieval(status="RETRIEVAL_FAILED"), inaugural=HEADER)
    assert failed["reasons"] == ["PLAN_REVISION_ABSENT"]


def test_an_inaugural_episode_is_about_the_plan_that_was_proven_absent(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    for absent in (
        retrieval(status="PROVEN_ABSENT", plan_ref="plan:A"),
        retrieval(status="PROVEN_ABSENT", plan_ref=None),
    ):
        result = assemble(ws, revision=absent, inaugural={**HEADER, "plan_ref": PLAN})
        assert result["status"] == "REFUSED"
        assert result["reasons"][0].startswith("PLAN_REF_MISMATCH")


def test_the_absent_revision_is_read_from_the_projection_never_assumed(
    ws: Path, monkeypatch: pytest.MonkeyPatch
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
    result = assemble(ws, revision=retrieval(status="PROVEN_ABSENT"))
    assert result["reasons"] == ["PLAN_REVISION_ABSENT"]
    assert "declares no revision_rules.absent_revision" in result["details"]["PLAN_REVISION_ABSENT"]


def test_a_closure_is_cited_only_when_it_is_bound_to_this_episode(
    ws: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unbound = closure()  # the real projection: derived, digest unbound
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    bound = closure()
    assert bound["status"] == "DERIVED"
    result = assemble(ws, closure=bound)
    assert result["status"] == "ASSEMBLED", result
    assert result["episode"]["affected_closure"] == {
        "ref": bound["closure"]["closure_ref"],
        "digest": bound["closure"]["closure_digest"],
    }

    def edited(**changes: Any) -> dict[str, Any]:
        return {**bound, "closure": {**bound["closure"], **changes}}

    other_revision = closure(
        retrieval=retrieval(
            revision_ref="plan:l9@r8", revision={**graph(), "revision_ref": "plan:l9@r8"}
        )
    )
    cases = [
        (unbound, "does not conform"),  # no closure_digest at all
        (edited(closure_digest="sha256:" + "0" * 64), "does not recompute"),
        (edited(affected_plan_refs=["G1"]), "does not recompute"),
        (edited(plan_graph_digest="sha256:" + "0" * 64), "plan_graph_digest is not this episode's"),
        (other_revision, "plan_revision_ref is not this episode's"),
        ({"status": "DERIVED", "closure": "hand-written"}, "not a closure result"),
        (edited(invented_field=1), "does not conform"),
    ]
    for document, why in cases:
        refused = assemble(ws, closure=document)
        assert refused["status"] == "REFUSED", why
        assert refused["reasons"][0].startswith("CLOSURE_NOT_BOUND"), refused["reasons"]
        assert why in refused["reasons"][0], refused["reasons"]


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


def _cli_files(tmp_path: Path) -> dict[str, str]:
    return {
        "trigger": _write(tmp_path / "trigger.json", trigger()),
        "state": _write(tmp_path / "state.json", state_snapshot()),
        "snapshot": _write(tmp_path / "snapshot.json", cc_snapshot(_cc_views())),
        "export": _write(tmp_path / "export.json", cc_export(cc_snapshot(_cc_views()))),
        "revision": _write(tmp_path / "revision.json", retrieval()),
        "item": _write(tmp_path / "item.json", ADVANCING),
        "reasoning": _write(tmp_path / "reasoning.json", reasoning()),
        "intel": str(_intel_index(tmp_path)),
        "workspace": str(workspace(tmp_path / "ws", CONTEXT_ENTRY)),
    }


def _run_every_subcommand(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    main, files, out = strategic_reconcile.main, _cli_files(tmp_path), {}
    args = ["evidence", "--trigger", files["trigger"], "--state", files["state"]]
    args += ["--cc-snapshot", files["snapshot"], "--cc-export", files["export"]]
    args += ["--cc-snapshot", str(tmp_path / "absent.json"), "--intel-index", files["intel"]]
    assert main(args) == 0
    out["evidence"] = json.loads(capsys.readouterr().out)
    files["evidence"] = _write(tmp_path / "evidence.json", out["evidence"])
    args = ["closure", "--revision", files["revision"], "--evidence", files["evidence"]]
    out["closure_exit"] = main([*args, "--satisfied-at", "implemented"])
    out["closure"] = json.loads(capsys.readouterr().out)
    assert main([*args, "--satisfied-at", "implemented", "--affects", "x"]) == 1
    assert "AFFECTS_INVALID" in json.loads(capsys.readouterr().out)["reason"]
    with pytest.raises(SystemExit):
        main(args)  # no --satisfied-at: no pass mark is assumed
    capsys.readouterr()
    assert main(["classify", "--file", files["item"], "--revision", files["revision"]]) == 0
    out["classify"] = json.loads(capsys.readouterr().out)
    idea = _write(tmp_path / "idea.json", {"item": "idea"})
    assert main(["classify", "--file", idea]) == 1
    capsys.readouterr()
    args = ["episode", "--trigger", files["trigger"], "--revision", files["revision"]]
    args += ["--reasoning", files["reasoning"], "--workspace", files["workspace"]]
    args += ["--evidence", files["evidence"], "--state", files["state"]]
    out["episode_exit"] = main(args)
    out["episode"] = json.loads(capsys.readouterr().out)
    assert main(["episode", "--trigger", str(tmp_path / "absent.json")]) == 1
    assert json.loads(capsys.readouterr().out)["reason"].startswith("UNREADABLE")
    return out


def test_cli_evidence_closure_classify_and_episode(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = _run_every_subcommand(tmp_path, capsys)
    rungs = {item["rung"] for item in out["evidence"]["items"]}
    assert rungs == {"implemented", "deployed", "qualified", "UNKNOWN"}
    reasons = [row["reason"].partition(":")[0] for row in out["evidence"]["unavailable_sources"]]
    assert reasons.count("EXPORT_UNVERIFIABLE") == 1
    assert reasons.count("EXPORT_UNREADABLE") == 1
    # F-2 is undeclared on the bound projection: derived, digest unbound, exit 3.
    assert (out["closure_exit"], out["closure"]["status"]) == (3, "DERIVED_DIGEST_UNBOUND")
    assert out["classify"]["label"] == "ADVANCE"
    assert out["episode_exit"] == 1
    assert out["episode"]["reasons"] == [
        "META_VIEW_SOURCE_UNDECLARED",
        "EPISODE_DIGEST_RULE_UNDECLARED",
    ]


def test_cli_assembles_from_the_workspace_receipt_once_the_rules_are_declared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    out = _run_every_subcommand(tmp_path, capsys)
    assert (out["closure_exit"], out["closure"]["status"]) == (0, "DERIVED")
    assert out["episode_exit"] == 0
    assert out["episode"]["status"] == "ASSEMBLED"
    assert out["episode"]["episode"]["current_meta_view"] == CONTEXT_META


def test_cli_reports_an_unreadable_projection_with_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real = strategic_plan.load_schema
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: real(name, tmp_path))
    trig = _write(tmp_path / "trigger.json", trigger())
    assert strategic_reconcile.main(["episode", "--trigger", trig]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "UNRESOLVED"


def test_no_subcommand_opens_a_socket_starts_a_process_or_writes_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Behavioural: every subcommand runs with the network, subprocesses and writes trapped."""
    import socket
    import subprocess

    calls: list[str] = []

    def trap(name: str) -> Any:
        def refuse(*_args: Any, **_kwargs: Any) -> Any:
            calls.append(name)
            raise AssertionError(f"{name} was called")

        return refuse

    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    (tmp_path / "in").mkdir()
    _cli_files(tmp_path / "in")  # inputs are written before the traps are set
    for module, names in (
        (socket, ("socket", "create_connection", "getaddrinfo")),
        (subprocess, ("Popen", "run", "check_output", "call")),
    ):
        for name in names:
            monkeypatch.setattr(module, name, trap(f"{module.__name__}.{name}"))
    for name in ("write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "touch"):
        monkeypatch.setattr(Path, name, trap(f"Path.{name}"))
    main = strategic_reconcile.main
    base = tmp_path / "in"
    args = [
        "evidence",
        "--trigger",
        str(base / "trigger.json"),
        "--state",
        str(base / "state.json"),
    ]
    args += ["--cc-snapshot", str(base / "snapshot.json")]
    assert main(args) == 0  # the default brief index is read through its own reader
    evidence = capsys.readouterr().out
    assert main(["trigger", "--repo", "o/r", "--evidence", str(base / "trigger.json")]) == 1
    assert main(["classify", "--file", str(base / "item.json")]) == 0
    capsys.readouterr()
    monkeypatch.undo()
    declare_all(monkeypatch)
    teach_the_two_types(monkeypatch)
    bundle_path = _write(tmp_path / "evidence.json", json.loads(evidence))
    for module, names in (
        (socket, ("socket", "create_connection", "getaddrinfo")),
        (subprocess, ("Popen", "run", "check_output", "call")),
    ):
        for name in names:
            monkeypatch.setattr(module, name, trap(f"{module.__name__}.{name}"))
    for name in ("write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "touch"):
        monkeypatch.setattr(Path, name, trap(f"Path.{name}"))
    args = ["closure", "--revision", str(base / "revision.json"), "--evidence", bundle_path]
    assert main([*args, "--satisfied-at", "implemented"]) == 0
    capsys.readouterr()
    args = ["episode", "--trigger", str(base / "trigger.json")]
    args += ["--revision", str(base / "revision.json"), "--reasoning", str(base / "reasoning.json")]
    args += ["--workspace", str(base / "ws"), "--evidence", bundle_path]
    args += ["--state", str(base / "state.json")]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ASSEMBLED"
    assert calls == []
