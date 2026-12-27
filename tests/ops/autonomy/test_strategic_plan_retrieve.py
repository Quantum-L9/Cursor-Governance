"""``strategic_plan.py retrieve-verify``: what Memory records prove about the Plan.

ADR-0064. Memory write permission is never Strategic Authority, so the Plan is decided when
it is READ. A manifest is the Plan only when the operator instruction it cites resolves in
this run (the operator's event in the cited session, or a live local receipt) and its graph
digest binds the content. Anything else is a claim: listed, never the head, never a reason
for ambiguity. Absence is proven only by an empty and complete listing read with exactly the
retrieval key.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402
import strategic_plan_fixture as fx  # noqa: E402

from ops.memory import plan_write as pw  # noqa: E402

R1_ID = "00000000-0000-4000-8000-000000000001"
R2_ID = "00000000-0000-4000-8000-000000000002"
R3_ID = "00000000-0000-4000-8000-000000000003"
E1 = "e0000000-0000-4000-8000-000000000001"
E2 = "e0000000-0000-4000-8000-000000000002"
E3 = "e0000000-0000-4000-8000-000000000003"
RULED = fx.ruled_schemas()


AUTHORITY = fx.ruled_authority()


def verify(bundle: Any, schemas: tuple[dict, dict] = RULED, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("key", fx.KEY)
    kwargs.setdefault("authority_model", AUTHORITY)
    return strategic_plan.retrieve_verify(
        bundle, graph_schema=schemas[0], candidate_schema=schemas[1], **kwargs
    )


def event_for(doc: dict, predecessor: dict | None, uuid: str, **over: Any) -> dict[str, Any]:
    """The operator's event that admits *doc* over *predecessor*."""
    line = fx.instruction_line(fx.candidate_for(doc, predecessor))
    return fx.event_envelope(line, event_uuid=uuid, **over)


def lineage() -> tuple[dict, dict, list[dict], dict, dict]:
    """Revisions r1 and r2, all their records, and the event that admitted each."""
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    records = [
        *fx.stored(r1, manifest_id=R1_ID, event_ref=E1),
        *fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E2),
    ]
    return r1, r2, records, event_for(r1, None, E1), event_for(r2, r1, E2)


def fabricated(doc: dict, predecessor: dict | None, record_id: str, **kwargs: Any) -> list[dict]:
    """Records anyone with Memory write permission can store: a manifest whose admission
    block is well formed and cites an operator event nobody typed."""
    return fx.stored(doc, predecessor, manifest_id=record_id, event_ref=E3, **kwargs)


# --- VERIFIED needs the cited instruction to resolve ---------------------------------------


def test_a_revision_is_verified_by_the_operators_event_and_returned_whole() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["schema"] == "l9.strategic-plan-retrieval/v1"
    assert out["revision"] == r1
    assert (out["plan_ref"], out["revision_ref"]) == (fx.PLAN, f"{fx.PLAN}@r1")
    assert out["graph_digest"] == r1["graph_digest"]
    assert out["graph_digest_binding"] == "VERIFIED"
    assert out["admission"]["status"] == "VERIFIED"
    assert out["admission"]["verified_by"] == "operator_event"
    assert out["admission"]["operator_instruction"]["event_ref"] == E1
    assert out["manifest_record"]["record_id"] == R1_ID
    assert out["lineage"] == [
        {"revision_ref": f"{fx.PLAN}@r1", "record_id": R1_ID, "admission": "VERIFIED"}
    ]
    assert out["unverified_claims"] == [] and out["head_currency"] == "NO_UNCHECKED_CLAIMS"
    assert out["authority_effect"] == "none" and out["reasons"] == []
    assert strategic_plan.RETRIEVAL_EXIT[out["status"]] == 0


def _restated(records: list[dict], **stated: str) -> list[dict]:
    """The same records with their lifecycle value stated only under the names in *stated*."""
    return [{k: v for k, v in r.items() if k != "status"} | stated for r in records]


def test_a_listing_is_read_exactly_as_live_memory_returns_it() -> None:
    """``memory_list`` names a record's lifecycle value ``state``; no field is renamed first."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    event = event_for(r1, None, E1)
    live = verify(fx.bundle(_restated(records, state="active")), admission_events=[event])
    assert live["status"] == "VERIFIED", live["reasons"]
    retired = verify(fx.bundle(_restated(records, state="superseded")), admission_events=[event])
    assert retired["status"] != "VERIFIED" and retired["revision"] is None
    for stated in ({}, {"state": "active", "status": "archived"}):
        out = verify(fx.bundle(_restated(records, **stated)), admission_events=[event])
        assert out["status"] == "RETRIEVAL_FAILED"
        assert "exactly one lifecycle value under state or status" in " ".join(out["reasons"])


def test_a_manifest_anyone_wrote_is_a_claim_never_the_plan() -> None:
    """Review finding 2: a well-formed admission block with no instruction behind it."""
    r1 = fx.graph("r1")
    out = verify(fx.bundle(fabricated(r1, None, R1_ID)))
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert strategic_plan.RETRIEVAL_EXIT[out["status"]] not in (0, 4)
    assert out["revision"] == r1, "what is claimed is shown"
    assert out["admission"]["status"] == "UNVERIFIED"
    (claim,) = out["unverified_claims"]
    assert (claim["session_id"], claim["event_ref"]) == (fx.REMOTE, E3)
    assert claim["checked"] is False and claim["evidence"] == "operator_event"
    assert f"fetch event {E3} of session {fx.REMOTE}" in out["reasons"][0]
    assert out["lineage"] == [] and out["head_currency"] is None


def test_a_listing_of_only_unverified_manifests_is_never_absence() -> None:
    out = verify(fx.bundle(fabricated(fx.graph("r1"), None, R1_ID)), plan_ref=fx.PLAN)
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert out["absence_scope"] is None and out["query"] is None


@pytest.mark.parametrize(
    ("over", "reason"),
    [
        ({"inbound_origin": "send_message"}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"inbound_origin": "mcp_create_session"}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"inbound_origin": "trigger"}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"inbound_origin": "something_new"}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"text_not_typed": True}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"client_platform": None}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"tool_use_result": {"stdout": "x"}}, "EVENT_NOT_OPERATOR_TYPED"),
        ({"isSynthetic": True}, "synthetic"),
    ],
)
def test_an_event_the_operator_did_not_type_verifies_nothing(over: dict, reason: str) -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1, **over)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    (claim,) = out["unverified_claims"]
    assert claim["checked"] is True and reason in claim["reason"]


def test_an_event_that_binds_other_digests_verifies_nothing() -> None:
    r1, other = fx.graph("r1"), fx.graph("r1", nodes=5)
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(other, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "EVENT_SUBJECT_MISMATCH" in out["unverified_claims"][0]["reason"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.update(session_id="session_01SomeOtherSession000000"),
        lambda e: e.update(event_uuid=E2),
        lambda e: e["event"]["ccr"]["data"][0]["user"].update(uuid=E2),
        lambda e: e["event"]["ccr"]["data"].append(e["event"]["ccr"]["data"][0]),
        lambda e: e.update(schema="something/v1"),
        lambda e: e.update(event=None, fetch_error="404 no such event"),
        lambda e: e.update(event="not json"),
    ],
)
def test_an_event_of_another_session_or_another_event_verifies_nothing(mutate: Any) -> None:
    r1 = fx.graph("r1")
    envelope = event_for(r1, None, E1)
    mutate(envelope)
    out = verify(
        fx.bundle(fx.stored(r1, manifest_id=R1_ID, event_ref=E1)), admission_events=[envelope]
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"


@pytest.mark.parametrize(
    "text",
    [
        lambda line: f"Do NOT do this:\n{line}",
        lambda line: f"{line} later",
        lambda line: line.upper(),
        lambda line: [{"type": "text", "text": line}, {"type": "image", "source": {}}],
    ],
)
def test_an_event_whose_text_is_not_exactly_the_line_verifies_nothing(text: Any) -> None:
    r1 = fx.graph("r1")
    line = fx.instruction_line(fx.candidate_for(r1, None))
    envelope = fx.event_envelope(text(line), event_uuid=E1)
    out = verify(
        fx.bundle(fx.stored(r1, manifest_id=R1_ID, event_ref=E1)), admission_events=[envelope]
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"


def test_a_citation_whose_digest_is_not_the_events_line_verifies_nothing() -> None:
    r1 = fx.graph("r1")
    block = fx.admission_block(fx.candidate_for(r1, None), event_ref=E1)
    block["operator_instruction"]["instruction_digest"] = "sha256:" + "9" * 64
    records = fx.stored(r1, manifest_id=R1_ID, admission=block)
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "EVENT_DIGEST_MISMATCH" in out["unverified_claims"][0]["reason"]


def test_on_the_bound_projection_nothing_ties_the_admitted_digest_to_content() -> None:
    """The instruction resolves, and no declared rule binds the graph digest to content, so
    the content is not provably what the operator admitted. Never VERIFIED."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), fx.UNDECLARED, admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert out["graph_digest_binding"] == "UNVERIFIED"
    assert "GRAPH_DIGEST_UNBOUND" in out["reasons"][0]
    assert fx.GRAPH_DIGEST_RULE in out["reasons"][0]


def test_a_manifest_whose_content_does_not_have_the_admitted_digest_is_junk() -> None:
    """Fully reassembled, its content is not the graph digest its admission names. It can
    never be the admitted revision, so it is named and ignored, and it is not the Plan."""
    wrong = fx.graph("r1")
    wrong["graph_digest"] = "sha256:" + "d" * 64
    records = fx.stored(wrong, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(wrong, None, E1)])
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("NO_ADMITTED_MANIFEST")
    (warning,) = [w for w in out["warnings"] if R1_ID in w]
    assert warning.startswith("SQUATTED_OR_JUNK_RECORD")
    assert "graph_digest: does not bind the revision content" in warning
    assert out["revision"] is None and out["unverified_claims"] == []


# --- a live local receipt is the other way to verify ----------------------------------------


def test_a_local_receipt_verifies_a_local_admission_while_it_is_live(tmp_path: Path) -> None:
    home = tmp_path / "home"
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=None)
    without = verify(fx.bundle(records), local_instruction=fx.local(home))
    assert without["status"] == "ADMISSION_UNVERIFIED"
    (claim,) = without["unverified_claims"]
    assert claim["evidence"] == "local_receipt_only" and claim["checked"] is True
    assert "NO_OPERATOR_INSTRUCTION" in claim["reason"]
    fx.type_instruction(home, fx.instruction_line(fx.candidate_for(r1, None)))
    out = verify(fx.bundle(records), local_instruction=fx.local(home))
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["admission"]["verified_by"] == "local_receipt"
    never_read = verify(fx.bundle(records))
    assert never_read["status"] == "ADMISSION_UNVERIFIED"
    assert never_read["unverified_claims"][0]["checked"] is False


def test_a_relayed_local_instruction_verifies_nothing(tmp_path: Path) -> None:
    home = tmp_path / "home"
    r1 = fx.graph("r1")
    line = fx.instruction_line(fx.candidate_for(r1, None))
    fx.type_instruction(home, line, origin="task_notification")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=None)
    out = verify(fx.bundle(records), local_instruction=fx.local(home))
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "INSTRUCTION_NOT_OPERATOR_TYPED" in out["unverified_claims"][0]["reason"]


# --- the head, the lineage and what is left unchecked ---------------------------------------


def test_the_head_is_the_verified_revision_no_verified_manifest_names() -> None:
    r1, r2, records, e1, e2 = lineage()
    out = verify(fx.bundle(records), admission_events=[e1, e2])
    assert out["status"] == "VERIFIED", out["reasons"]
    assert out["revision"] == r2
    assert [step["revision_ref"] for step in out["lineage"]] == [f"{fx.PLAN}@r1", f"{fx.PLAN}@r2"]
    assert {step["admission"] for step in out["lineage"]} == {"VERIFIED"}
    reordered = verify(fx.bundle(list(reversed(records))), admission_events=[e2, e1])
    assert reordered["revision"] == r2, "order is irrelevant"


def test_an_ancestor_not_verified_in_this_run_is_said_so() -> None:
    _r1, r2, records, _e1, e2 = lineage()
    out = verify(fx.bundle(records), admission_events=[e2])
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    assert out["lineage"][0] == {
        "revision_ref": f"{fx.PLAN}@r1",
        "record_id": R1_ID,
        "admission": "UNVERIFIED_IN_THIS_RUN",
    }
    (claim,) = out["unverified_claims"]
    assert claim["in_lineage"] is True
    assert out["head_currency"] == "NO_UNCHECKED_CLAIMS"


def test_a_reader_holding_only_an_older_event_gets_head_uncertain_not_verified() -> None:
    """r2 is genuine; this run only read r1's event. r1's admission verifies, and the status
    is HEAD_UNCERTAIN: a consumer that reads only the status never takes r1 for the Plan."""
    r1, _r2, records, e1, _e2 = lineage()
    out = verify(fx.bundle(records), admission_events=[e1])
    assert out["status"] == "HEAD_UNCERTAIN", "never a clean success on a possibly stale head"
    assert strategic_plan.RETRIEVAL_EXIT[out["status"]] == 6
    assert out["revision"] == r1 and out["admission"]["status"] == "VERIFIED"
    assert out["head_currency"] == "UNCHECKED_CLAIMS"
    (claim,) = out["unverified_claims"]
    assert claim["revision_ref"] == f"{fx.PLAN}@r2" and claim["in_lineage"] is False
    assert (claim["session_id"], claim["event_ref"], claim["checked"]) == (fx.REMOTE, E2, False)
    (reason,) = out["reasons"]
    assert reason.startswith(f"HEAD_UNCERTAIN: revision {fx.PLAN}@r2 (record {R2_ID})")
    assert f"fetch event {E2} of session {fx.REMOTE}" in reason


def test_a_forged_successor_is_never_the_head_and_never_ambiguity() -> None:
    _r1, r2, records, e1, e2 = lineage()
    forged = fabricated(fx.graph("r3", "r2"), r2, R3_ID, predecessor_id=R2_ID)
    fork = fabricated(
        fx.graph("r3b", "r2"),
        r2,
        "00000000-0000-4000-8000-00000000000f",
        predecessor_id=R2_ID,
    )
    out = verify(fx.bundle([*records, *forged, *fork]), admission_events=[e1, e2])
    assert out["status"] == "HEAD_UNCERTAIN" and out["revision"] == r2
    assert {c["revision_ref"] for c in out["unverified_claims"]} == {
        f"{fx.PLAN}@r3",
        f"{fx.PLAN}@r3b",
    }
    assert out["head_currency"] == "UNCHECKED_CLAIMS" and len(out["reasons"]) == 2
    # The reader fetches the cited event; the host has none. The claim is checked and gone.
    missing = {
        "schema": "l9.operator-instruction-event/v1",
        "session_id": fx.REMOTE,
        "event_uuid": E3,
        "event": None,
        "fetch_error": "404 no such event",
    }
    checked = verify(fx.bundle([*records, *forged, *fork]), admission_events=[e1, e2, missing])
    assert checked["status"] == "VERIFIED" and checked["revision"] == r2
    assert checked["head_currency"] == "NO_UNCHECKED_CLAIMS"
    assert all("EVENT_NOT_FETCHED" in c["reason"] for c in checked["unverified_claims"])


def test_two_verified_heads_fail_closed() -> None:
    r1, _r2, records, e1, e2 = lineage()
    fork = fx.graph("r2b", "r1")
    records += fx.stored(fork, r1, manifest_id=R3_ID, predecessor_id=R1_ID, event_ref=E3)
    out = verify(fx.bundle(records), admission_events=[e1, e2, event_for(fork, r1, E3)])
    assert out["status"] == "PLAN_HEAD_AMBIGUOUS"
    assert f"{fx.PLAN}@r2" in out["reasons"][0] and f"{fx.PLAN}@r2b" in out["reasons"][0]
    assert out["revision"] is None and out["admission"] is None


def test_two_verified_initial_revisions_are_refused_by_the_declared_rule() -> None:
    first, other = fx.graph("r1"), fx.graph("r1b")
    records = [
        *fx.stored(first, manifest_id=R1_ID, event_ref=E1),
        *fx.stored(other, manifest_id=R2_ID, event_ref=E2),
    ]
    events = [event_for(first, None, E1), event_for(other, None, E2)]
    out = verify(fx.bundle(records), admission_events=events)
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith(
        "MULTIPLE_INITIAL_REVISIONS: plan_lineage_admits_at_most_one_initial_revision"
    )
    graph_schema, candidate_schema = fx.ruled_schemas()
    del graph_schema["revision_rules"]["plan_lineage_admits_at_most_one_initial_revision"]
    without_rule = verify(
        fx.bundle(records), (graph_schema, candidate_schema), admission_events=events
    )
    assert without_rule["status"] == "PLAN_HEAD_AMBIGUOUS"


def test_verified_manifests_of_two_plans_are_ambiguous_until_one_is_named() -> None:
    other = fx.graph("r1")
    other["plan_ref"], other["revision_ref"] = "plan:other", "plan:other@r1"
    other["graph_digest"] = fx.digest_without(other, "graph_digest")
    mine = fx.graph("r1")
    records = [
        *fx.stored(mine, manifest_id=R1_ID, event_ref=E1),
        *fx.stored(other, manifest_id=R2_ID, event_ref=E2),
    ]
    events = [event_for(mine, None, E1), event_for(other, None, E2)]
    assert verify(fx.bundle(records), admission_events=events)["status"] == "PLAN_HEAD_AMBIGUOUS"
    named = verify(fx.bundle(records), admission_events=events, plan_ref=fx.PLAN)
    assert named["status"] == "VERIFIED" and named["plan_ref"] == fx.PLAN


def test_a_lineage_that_does_not_reach_a_first_revision_is_rejected() -> None:
    r1, r2 = fx.graph("r1"), fx.graph("r2", "r1")
    only_r2 = fx.stored(r2, r1, manifest_id=R2_ID, predecessor_id=R1_ID, event_ref=E2)
    out = verify(fx.bundle(only_r2), admission_events=[event_for(r2, r1, E2)])
    assert out["status"] == "REJECTED" and out["reasons"][0].startswith("LINEAGE_BROKEN")
    _r1, _r2, records, e1, e2 = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["references"] = []
    out = verify(fx.bundle(records), admission_events=[e1, e2])
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("LINEAGE_REFERENCE_MISSING")


# --- absence, and every other read outcome ---------------------------------------------------


def test_proven_absent_says_exactly_what_was_proven_empty() -> None:
    whole = verify(fx.bundle([]))
    assert whole["status"] == "PROVEN_ABSENT" and whole["reasons"] == []
    assert whole["plan_ref"] is None and whole["absence_scope"] == "retrieval_key"
    assert whole["query"] == {
        "namespace": "quantum-l9",
        "repository": "Quantum-L9/Cursor-Governance",
        "tags": ["strategic-plan-revision"],
    }
    assert whole["authority_effect"] == "none" and whole["revision"] is None
    one = verify(fx.bundle([]), plan_ref=fx.PLAN)
    assert one["status"] == "PROVEN_ABSENT"
    assert one["plan_ref"] == fx.PLAN and one["absence_scope"] == "plan_lineage"
    assert one["query"] == whole["query"] and one["authority_effect"] == "none"
    assert strategic_plan.RETRIEVAL_EXIT["PROVEN_ABSENT"] == 4


def _query(**over: Any) -> dict[str, Any]:
    return {**fx.bundle([])["query"], **over}


@pytest.mark.parametrize(
    ("over", "status", "reason"),
    [
        ({"outcome": "EMPTY", "complete": False}, "RETRIEVAL_FAILED", "EMPTY_BUT_INCOMPLETE"),
        ({"outcome": "ERROR", "error": "timeout"}, "RETRIEVAL_FAILED", "RETRIEVAL_ERROR: timeout"),
        ({"outcome": "DENIED", "error": "no read grant"}, "PERMISSION_DENIED", "no read grant"),
        ({"outcome": "UNAVAILABLE", "error": "502"}, "SERVICE_UNAVAILABLE", "502"),
        (
            {"outcome": "RECORDS", "query": fx.KEY.read_query()},
            "RETRIEVAL_FAILED",
            "RECORDS with no record",
        ),
        # A read that holds records and did not read the revocations cannot see a withdrawal.
        ({"outcome": "RECORDS"}, "RETRIEVAL_FAILED", "did not read the revocation tag"),
        ({"outcome": "NOTHING"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"complete": "yes"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"schema": "something/v1"}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        ({"records": None}, "RETRIEVAL_FAILED", "BUNDLE_MALFORMED"),
        # An EMPTY listing proves absence only for the exact key.
        ({"query": _query(namespace="other")}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
        ({"query": _query(repository="Quantum-L9/l9-state")}, "RETRIEVAL_FAILED", "QUERY_KEY"),
        ({"query": _query(tags=["strategic-plan-part"])}, "RETRIEVAL_FAILED", "QUERY_KEY"),
        ({"query": _query(tags=["strategic-planning-episode"])}, "RETRIEVAL_FAILED", "QUERY_KEY"),
        ({"query": _query(tags=[])}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
        ({"query": _query(tags=None)}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
        (
            {"query": _query(tags=["strategic-plan-revision", "strategic-plan-part"])},
            "RETRIEVAL_FAILED",
            "QUERY_KEY_MISMATCH",
        ),
        ({"query": _query(tags=["strategic-plan-revision", "x"])}, "RETRIEVAL_FAILED", "QUERY_KEY"),
        ({"query": _query(idempotency_key="k")}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
        ({"query": {"namespace": "quantum-l9"}}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
        ({"query": None}, "RETRIEVAL_FAILED", "QUERY_KEY_MISMATCH"),
    ],
)
def test_every_read_outcome_is_told_apart(over: dict, status: str, reason: str) -> None:
    out = verify({**fx.bundle([]), **over})
    assert out["status"] == status
    assert out["revision"] is None and out["authority_effect"] == "none"
    assert reason in " ".join(out["reasons"])


def test_absence_is_never_inferred() -> None:
    """Only EMPTY and complete, read with the key, proves absence."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    cases = [
        fx.bundle([], complete=False),
        fx.bundle(records, outcome="EMPTY"),
        fx.bundle(records, complete=False),
        fx.bundle([], outcome="ERROR"),
        "not a bundle",
        None,
    ]
    for case in cases:
        assert verify(case)["status"] == "RETRIEVAL_FAILED"
    partial = verify(fx.bundle(records, complete=False), admission_events=[event_for(r1, None, E1)])
    assert "RECORDS_INCOMPLETE" in partial["reasons"][0]
    wrong_tags = fx.bundle(records, query=_query(tags=["strategic-plan-part"]))
    assert verify(wrong_tags)["status"] == "RETRIEVAL_FAILED"


# --- records are selected by content; junk and squatted keys are survivable -----------------


def _junk(tag: str, key: str, record_id: str = "0000dead-0000-4000-8000-000000000000") -> dict:
    """A record someone wrote first under a key the Plan would use."""
    arguments = {
        "content": '{"junk":true}',
        "idempotency_key": key,
        "tags": [f"agent:{fx.AGENT}", tag],
        "repository": fx.KEY.repository,
    }
    return fx.record(arguments, record_id)


def test_a_missing_part_rejects_the_verified_head_and_names_the_part() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records[1:]), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("PART_MISSING: node_ref='n:00' digest=sha256:")
    assert out["revision"] is None and out["revision_ref"] == f"{fx.PLAN}@r1"


def test_a_part_whose_stored_content_changed_is_named_with_its_record() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    records[0]["content"] = records[0]["content"].replace("Node 0", "Node zero")
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("PART_DIGEST_MISMATCH: node_ref='n:00'")
    assert records[0]["record_id"] in out["reasons"][0]
    assert any("SQUATTED_OR_JUNK_RECORD" in warning for warning in out["warnings"])


def test_a_part_rewritten_under_its_old_key_is_not_the_named_part() -> None:
    """Recomputing ``original_digest`` over altered content does not make it the part: the
    part is found by the digest of its content, never by the key it sits under."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    altered = records[0]["content"].replace("Node 0", "Node zero")
    records[0]["content"] = altered
    records[0]["original_digest"] = pw.stored_digest(altered)
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "REJECTED" and "n:00" in out["reasons"][0]


def test_a_squatted_part_key_is_survived_by_a_salted_rewrite() -> None:
    """Finding 5: someone wrote the part's key first. Memory answers DUPLICATE, the writer
    re-emits under a salted key, and the reader, which ignores keys, finds the part."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    squatter = _junk(pw.TAG_PART, records[0]["idempotency_key"])
    salted = fx.record(pw.part_arguments(r1, key=fx.KEY, agent_id=fx.AGENT, key_salt="retry")[0])
    event = [event_for(r1, None, E1)]
    blocked = verify(fx.bundle([squatter, *records[1:]]), admission_events=event)
    assert blocked["status"] == "REJECTED"
    assert "holds that part's key with other content" in blocked["reasons"][0]
    out = verify(fx.bundle([squatter, salted, *records[1:]]), admission_events=event)
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert any(squatter["record_id"] in warning for warning in out["warnings"])


def test_a_squatted_manifest_key_is_survived_by_a_salted_rewrite() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    genuine = records[-1]
    squatter = _junk(pw.TAG_MANIFEST, genuine["idempotency_key"])
    genuine["idempotency_key"] += ":retry"
    out = verify(fx.bundle([squatter, *records]), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert out["manifest_record"]["idempotency_key"].endswith(":retry")
    assert any("tagged a manifest and is not one" in warning for warning in out["warnings"])


def test_the_idempotency_key_is_never_trusted() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    for index, item in enumerate(records):
        item["idempotency_key"] = f"anything-at-all:{index}"
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1


def test_only_junk_under_the_key_is_named_not_a_plan_and_not_absence() -> None:
    out = verify(fx.bundle([_junk(pw.TAG_MANIFEST, "strategic-plan:" + "0" * 64)]))
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("NO_ADMITTED_MANIFEST")
    assert any("SQUATTED_OR_JUNK_RECORD" in warning for warning in out["warnings"])


def test_a_copied_admission_block_on_other_content_is_ignored() -> None:
    """The citation is public. Copying it onto a manifest with other content does not make
    that content admitted, and does not break the genuine revision."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    copied = json.loads(records[-1]["content"])
    copied["revision_ref"] = f"{fx.PLAN}@r9"
    copied["predecessor_revision_ref"] = f"{fx.PLAN}@r1"
    forged = fx.record(
        {
            "content": pw.canonical_json(copied),
            "idempotency_key": pw.manifest_key(fx.PLAN, f"{fx.PLAN}@r9"),
            "tags": [f"agent:{fx.AGENT}", pw.TAG_MANIFEST],
            "repository": fx.KEY.repository,
            "references": [R1_ID],
        },
        R3_ID,
    )
    out = verify(fx.bundle([*records, forged]), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert any(R3_ID in warning for warning in out["warnings"])


def test_a_manifest_without_a_complete_admission_block_is_inert() -> None:
    r1 = fx.graph("r1")
    manifest = pw.manifest_object(r1, fx.admission_block(fx.candidate_for(r1, None)))
    manifest["admission"] = {"candidate_ref": "cand:x"}
    record = fx.record(
        {
            "content": pw.canonical_json(manifest),
            "idempotency_key": pw.manifest_key(fx.PLAN, r1["revision_ref"]),
            "tags": [f"agent:{fx.AGENT}", pw.TAG_MANIFEST],
            "repository": fx.KEY.repository,
        },
        R1_ID,
    )
    parts = [fx.record(item) for item in pw.part_arguments(r1, key=fx.KEY, agent_id=fx.AGENT)]
    out = verify(fx.bundle([*parts, record]))
    assert out["status"] == "REJECTED" and out["reasons"][0].startswith("NO_ADMITTED_MANIFEST")
    assert any("it is inert" in note for note in out["notes"])
    draft = pw.draft_manifest_arguments(r1, key=fx.KEY, agent_id=fx.AGENT)
    stored_draft = fx.record(draft["write_governed"]["arguments"], R2_ID)
    out = verify(fx.bundle([*parts, stored_draft]))
    assert out["status"] == "REJECTED", "a stored draft is never a claim, let alone the Plan"


def test_records_of_another_repository_or_state_are_not_the_plan() -> None:
    r1, _r2, records, e1, e2 = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["provenance"] = {"repository": "Quantum-L9/l9-state"}
    out = verify(fx.bundle(records), admission_events=[e1, e2])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    _r1, _r2, records, e1, e2 = lineage()
    for item in records:
        if item["record_id"] == R2_ID:
            item["status"] = "quarantined"
    out = verify(fx.bundle(records), admission_events=[e1, e2])
    assert out["revision"] == r1
    assert any("not active" in note for note in out["notes"])


def test_a_verified_head_that_is_not_a_valid_plan_graph_is_rejected() -> None:
    bad = fx.graph("r1")
    bad["priority"] = "high"
    bad["graph_digest"] = fx.digest_without(bad, "graph_digest")
    records = fx.stored(bad, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(bad, None, E1)])
    assert out["status"] == "REJECTED"
    assert "REVISION_REJECTED" in out["reasons"][0] and "priority" in out["reasons"][0]


def test_a_malformed_record_fails_the_retrieval() -> None:
    records = fx.stored(fx.graph("r1"), manifest_id=R1_ID)
    del records[0]["original_digest"]
    out = verify(fx.bundle(records))
    assert out["status"] == "RETRIEVAL_FAILED" and "records[0]" in out["reasons"][0]


def test_the_inputs_are_never_changed() -> None:
    r1 = fx.graph("r1")
    bundle = fx.bundle(fx.stored(r1, manifest_id=R1_ID, event_ref=E1))
    events = [event_for(r1, None, E1)]
    before = copy.deepcopy((bundle, events))
    verify(bundle, admission_events=events)
    assert (bundle, events) == before


# --- a typed line is not a permanent grant: revocation on read ------------------------------

ER = "e0000000-0000-4000-8000-00000000000a"
REV_ID = "00000000-0000-4000-8000-0000000000aa"


def _digest_of(doc: dict, predecessor: dict | None) -> str:
    return fx.candidate_for(doc, predecessor)["candidate_digest"]


def _revoke_event(candidate_digest: str, uuid: str = ER, **over: Any) -> dict[str, Any]:
    return fx.event_envelope(fx.revocation_line(candidate_digest), event_uuid=uuid, **over)


def test_a_revoked_admission_is_not_verified_by_its_old_admit_event() -> None:
    """Review round 2, finding 1: the operator revoked, the reader holds the admit event."""
    r1 = fx.graph("r1")
    candidate = _digest_of(r1, None)
    records = [
        *fx.stored(r1, manifest_id=R1_ID, event_ref=E1),
        fx.revocation(candidate, event_ref=ER, record_id=REV_ID),
    ]
    events = [event_for(r1, None, E1), _revoke_event(candidate)]
    out = verify(fx.bundle(records), admission_events=events)
    assert out["status"] == "ADMISSION_REVOKED", "its own status: the operator withdrew it"
    assert strategic_plan.RETRIEVAL_EXIT[out["status"]] == 7
    assert out["revision"] == r1, "what was claimed and withdrawn is shown; it is not the Plan"
    assert out["admission"]["status"] == "ADMISSION_REVOKED"
    assert [w["revision_ref"] for w in out["withdrawn"]] == [f"{fx.PLAN}@r1"]
    assert out["reasons"][0].startswith("ADMISSION_REVOKED") and ER in out["reasons"][0]
    (claim,) = out["unverified_claims"]
    assert claim["checked"] is True and claim["reason"].startswith("ADMISSION_REVOKED")
    assert out["revocations"] == [
        {
            "candidate_digest": candidate,
            "record_id": REV_ID,
            "session_id": fx.REMOTE,
            "event_ref": ER,
            "status": "VERIFIED",
            "reason": None,
        }
    ]


def test_a_withdrawn_head_falls_back_to_the_verified_revision_beneath_it_and_says_so() -> None:
    """A verified revocation withdraws ONE admission. r1 was admitted and never withdrawn,
    so it is the Plan again, and the document names what was withdrawn on top of it."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    records.append(fx.revocation(candidate, event_ref=ER, record_id=REV_ID))
    out = verify(fx.bundle(records), admission_events=[e1, e2, _revoke_event(candidate)])
    assert (out["status"], strategic_plan.RETRIEVAL_EXIT[out["status"]]) == ("VERIFIED", 0)
    assert out["revision"] == r1 and out["revision_ref"] == f"{fx.PLAN}@r1"
    assert out["withdrawn"] == [
        {
            "revision_ref": f"{fx.PLAN}@r2",
            "predecessor_revision_ref": f"{fx.PLAN}@r1",
            "record_id": R2_ID,
            "candidate_digest": candidate,
            "admission": "VERIFIED",
            "revocation_record_id": REV_ID,
            "session_id": fx.REMOTE,
            "event_ref": ER,
        }
    ]
    (warning,) = [w for w in out["warnings"] if w.startswith("HEAD_ADMISSION_WITHDRAWN")]
    assert f"{fx.PLAN}@r2" in warning and ER in warning
    (claim,) = out["unverified_claims"]
    assert claim["revision_ref"] == f"{fx.PLAN}@r2" and claim["checked"] is True
    assert claim["reason"].startswith("ADMISSION_REVOKED")
    assert out["head_currency"] == "NO_UNCHECKED_CLAIMS"


def test_an_archived_revocation_reads_exactly_as_an_active_one() -> None:
    """Final review, finding 5 (probe D9). Retiring the revocation record must not make the
    withdrawn r2 read VERIFIED: a verified revocation is honoured whatever its status."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    events = [e1, e2, _revoke_event(candidate)]
    active = fx.revocation(candidate, event_ref=ER, record_id=REV_ID)
    expected = verify(fx.bundle([*records, active]), admission_events=events)
    assert expected["status"] == "VERIFIED" and expected["revision"] == r1
    for status in ("archived", "superseded", "quarantined"):
        retired = {**active, "status": status}
        out = verify(fx.bundle([*records, retired]), admission_events=events)
        assert any("judged whatever its status" in note for note in out["notes"])
        out["notes"] = expected["notes"]
        assert out == expected, status


@pytest.mark.parametrize("names", ["r2", "r1"])
def test_an_unread_claim_beside_a_withdrawn_head_makes_the_head_uncertain(names: str) -> None:
    """r1 and r2 verified, r2 withdrawn, and an unread claim r3 naming r2 or r1. r1 is not
    reported VERIFIED: the claim may be a newer admitted revision."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    base, base_id = (r2, R2_ID) if names == "r2" else (r1, R1_ID)
    claim = fx.stored(
        fx.graph("r3", names), base, manifest_id=R3_ID, predecessor_id=base_id, event_ref=E3
    )
    stored = [*records, fx.revocation(candidate, event_ref=ER, record_id=REV_ID), *claim]
    out = verify(fx.bundle(stored), admission_events=[e1, e2, _revoke_event(candidate)])
    assert (out["status"], strategic_plan.RETRIEVAL_EXIT[out["status"]]) == ("HEAD_UNCERTAIN", 6)
    assert out["revision"] == r1 and out["head_currency"] == "UNCHECKED_CLAIMS"
    assert [w["revision_ref"] for w in out["withdrawn"]] == [f"{fx.PLAN}@r2"]
    assert f"{fx.PLAN}@r3" in out["reasons"][0] and f"fetch event {E3}" in out["reasons"][0]


def test_a_writer_cannot_cause_the_fallback() -> None:
    """Only an operator-typed revoke event verifies. A writer's revocation of the head,
    unread or read and not that line, never makes the older revision VERIFIED."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    stored = [*records, fx.revocation(candidate, event_ref=ER, record_id=REV_ID)]
    unread = verify(fx.bundle(stored), admission_events=[e1, e2])
    assert unread["status"] == "HEAD_UNCERTAIN" and unread["withdrawn"] == []
    machine = _revoke_event(candidate, inbound_origin="send_message")
    out = verify(fx.bundle(stored), admission_events=[e1, e2, machine])
    assert out["status"] == "VERIFIED" and out["revision"] == r2 and out["withdrawn"] == []


# --- three revisions: each admission is withdrawn only by its own revoke line ---------------

R3A_ID = "00000000-0000-4000-8000-0000000000c3"
EA = "e0000000-0000-4000-8000-0000000000e3"
EB = "e0000000-0000-4000-8000-0000000000e4"
EC = "e0000000-0000-4000-8000-0000000000e5"


def _three() -> tuple[list[dict], list[dict], list[dict], dict[str, tuple[str, dict, dict]]]:
    """r1, r2 and r3, all verified: the graphs, the records, the admit events, and for each
    revision its candidate digest, a revocation record and the operator's revoke event."""
    r1, r2, records, e1, e2 = lineage()
    r3 = fx.graph("r3", "r2")
    records += fx.stored(r3, r2, manifest_id=R3A_ID, predecessor_id=R2_ID, event_ref=EA)
    events = [e1, e2, event_for(r3, r2, EA)]
    revoke: dict[str, tuple[str, dict, dict]] = {}
    for name, doc, base, uuid in (("r1", r1, None, ER), ("r2", r2, r1, EB), ("r3", r3, r2, EC)):
        digest = _digest_of(doc, base)
        record = fx.revocation(digest, event_ref=uuid, record_id=f"rv-{name}")
        revoke[name] = (digest, record, _revoke_event(digest, uuid))
    return [r1, r2, r3], records, events, revoke


@pytest.mark.parametrize(
    ("revoked", "status", "head", "withdrawn", "revoked_ancestors"),
    [
        # Fourth review, finding 2 (probe D-c): the middle revision is withdrawn.
        (("r2",), "VERIFIED", "r3", [], ["r2"]),
        (("r1",), "VERIFIED", "r3", [], ["r1"]),
        (("r1", "r2"), "VERIFIED", "r3", [], ["r1", "r2"]),
        (("r3",), "VERIFIED", "r2", ["r3"], []),
        (("r3", "r2"), "VERIFIED", "r1", ["r2", "r3"], []),
        (("r3", "r1"), "VERIFIED", "r2", ["r3"], ["r1"]),
        (("r1", "r2", "r3"), "ADMISSION_REVOKED", "r3", ["r1", "r2", "r3"], []),
    ],
)
def test_the_head_is_the_verified_revision_with_no_verified_descendant(
    revoked: tuple[str, ...],
    status: str,
    head: str,
    withdrawn: list[str],
    revoked_ancestors: list[str],
) -> None:
    """Descent runs through every admitted manifest, withdrawn or not. Revoking an ancestor
    does not withdraw its descendants: r3 was admitted on its own typed line, and its graph
    is whole in its own parts."""
    graphs, records, events, revoke = _three()
    by_name = dict(zip(("r1", "r2", "r3"), graphs, strict=True))
    for name in revoked:
        records.append(revoke[name][1])
        events.append(revoke[name][2])
    out = verify(fx.bundle(records), admission_events=events)
    assert out["status"] == status, out["reasons"]
    assert out["revision"] == by_name[head]
    assert sorted(w["revision_ref"] for w in out["withdrawn"]) == [
        f"{fx.PLAN}@{name}" for name in withdrawn
    ]
    named = sorted(
        w.split("revision ")[1].split(" ")[0]
        for w in out["warnings"]
        if w.startswith("REVOKED_ANCESTOR")
    )
    assert named == [f"{fx.PLAN}@{name}" for name in revoked_ancestors]
    assert len([w for w in out["warnings"] if w.startswith("HEAD_ADMISSION_WITHDRAWN")]) == len(
        withdrawn if status == "VERIFIED" else []
    )


def test_two_verified_leaves_stay_ambiguous_with_a_withdrawn_revision_between() -> None:
    graphs, records, events, revoke = _three()
    r1 = graphs[0]
    fork = fx.graph("r2b", "r1")
    records += fx.stored(fork, r1, manifest_id=R3_ID, predecessor_id=R1_ID, event_ref=E3)
    events += [event_for(fork, r1, E3), revoke["r2"][2]]
    records.append(revoke["r2"][1])
    out = verify(fx.bundle(records), admission_events=events)
    assert out["status"] == "PLAN_HEAD_AMBIGUOUS"
    assert f"{fx.PLAN}@r2b" in out["reasons"][0] and f"{fx.PLAN}@r3" in out["reasons"][0]


def test_a_withdrawal_is_reported_even_when_the_withdrawn_admit_event_was_not_read() -> None:
    """Fourth review, finding 3 (probe T-g). The revoke event was read; r2's admit event was
    not. The fallback to r1 is never silent."""
    r1, r2, records, e1, _e2 = lineage()
    candidate = _digest_of(r2, r1)
    records.append(fx.revocation(candidate, event_ref=ER, record_id=REV_ID))
    out = verify(fx.bundle(records), admission_events=[e1, _revoke_event(candidate)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    (entry,) = out["withdrawn"]
    assert entry["revision_ref"] == f"{fx.PLAN}@r2"
    assert entry["admission"] == "UNVERIFIED_IN_THIS_RUN" and entry["event_ref"] == ER
    assert len([w for w in out["warnings"] if w.startswith("HEAD_ADMISSION_WITHDRAWN")]) == 1


def test_near_copies_of_a_withdrawn_revision_are_one_withdrawal() -> None:
    """Fourth review, finding 4 (probe R-c): one entry and one warning per candidate."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    head = next(item for item in records if item["record_id"] == R2_ID)
    near = {**_rewritten(head, lambda m: m.update(zz_extra=1)), "record_id": "near-copy-r2"}
    twin = {**head, "record_id": "twin-r2"}
    stored = [*records, near, twin, fx.revocation(candidate, event_ref=ER, record_id=REV_ID)]
    out = verify(fx.bundle(stored), admission_events=[e1, e2, _revoke_event(candidate)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    (entry,) = out["withdrawn"]
    assert entry["candidate_digest"] == candidate and entry["admission"] == "VERIFIED"
    assert len([w for w in out["warnings"] if w.startswith("HEAD_ADMISSION_WITHDRAWN")]) == 1
    only = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    first = _digest_of(r1, None)
    root = next(item for item in only if item["record_id"] == R1_ID)
    near_root = {**_rewritten(root, lambda m: m.update(zz_extra=1)), "record_id": "near-r1"}
    stored = [*only, near_root, fx.revocation(first, event_ref=ER, record_id=REV_ID)]
    out = verify(fx.bundle(stored), admission_events=[e1, _revoke_event(first)])
    assert out["status"] == "ADMISSION_REVOKED" and len(out["withdrawn"]) == 1


def test_an_unread_revocation_is_never_admission_revoked() -> None:
    """Final review, finding 3 (probes C8, C9). Only a revocation whose operator event was
    read and matches gives the status. A writer's unread record gives exit 5 or 6."""
    r1, _r2, records, e1, e2 = lineage()
    only = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    unread = fx.revocation(_digest_of(r1, None), event_ref=ER, record_id=REV_ID)
    out = verify(fx.bundle([*only, unread]), admission_events=[e1])
    assert (out["status"], strategic_plan.RETRIEVAL_EXIT[out["status"]]) == (
        "ADMISSION_UNVERIFIED",
        5,
    )
    on_head = fx.revocation(_digest_of(_r2, r1), event_ref=ER, record_id=REV_ID)
    out = verify(fx.bundle([*records, on_head]), admission_events=[e1, e2])
    assert (out["status"], strategic_plan.RETRIEVAL_EXIT[out["status"]]) == ("HEAD_UNCERTAIN", 6)


def test_a_writer_cannot_force_admission_revoked_with_a_withdrawn_candidate_digest() -> None:
    """A withdrawn candidate digest is public. A manifest that merely names it, stored on
    top of the good head, is a dead claim: it never verified, so nothing was withdrawn."""
    r1, r2, records, e1, e2 = lineage()
    old = fx.graph("rz", "r2")
    withdrawn = _digest_of(old, r2)
    forged = fx.stored(old, r2, manifest_id=R3_ID, predecessor_id=R2_ID, event_ref=E3)
    stored = [*records, *forged, fx.revocation(withdrawn, event_ref=ER, record_id=REV_ID)]
    out = verify(fx.bundle(stored), admission_events=[e1, e2, _revoke_event(withdrawn)])
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    (claim,) = out["unverified_claims"]
    assert claim["reason"].startswith("ADMISSION_REVOKED") and claim["checked"] is True


def test_a_replacement_admitted_after_a_withdrawal_is_the_head() -> None:
    """r2 was withdrawn and r2b admitted over r1. Unread, r2b makes the head uncertain; read,
    it is the head, and the withdrawn r2 is a dead sibling."""
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r2, r1)
    r2b = fx.graph("r2b", "r1")
    stored = [
        *records,
        fx.revocation(candidate, event_ref=ER, record_id=REV_ID),
        *fx.stored(r2b, r1, manifest_id=R3_ID, predecessor_id=R1_ID, event_ref=E3),
    ]
    events = [e1, e2, _revoke_event(candidate)]
    unread = verify(fx.bundle(stored), admission_events=events)
    assert unread["status"] == "HEAD_UNCERTAIN" and unread["revision"] == r1
    out = verify(fx.bundle(stored), admission_events=[*events, event_for(r2b, r1, E3)])
    assert out["status"] == "VERIFIED" and out["revision"] == r2b


def test_a_revoked_ancestor_is_said_so_and_the_head_stands_on_its_own_admission() -> None:
    r1, r2, records, e1, e2 = lineage()
    candidate = _digest_of(r1, None)
    records.append(fx.revocation(candidate, event_ref=ER, record_id=REV_ID))
    out = verify(fx.bundle(records), admission_events=[e1, e2, _revoke_event(candidate)])
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    assert [step["admission"] for step in out["lineage"]] == ["ADMISSION_REVOKED", "VERIFIED"]
    assert any(w.startswith("REVOKED_ANCESTOR") for w in out["warnings"])


@pytest.mark.parametrize(
    ("event", "reason"),
    [
        (lambda d: _revoke_event(d, inbound_origin="send_message"), "EVENT_NOT_OPERATOR_TYPED"),
        (lambda d: _revoke_event(d, text_not_typed=True), "EVENT_NOT_OPERATOR_TYPED"),
        (lambda d: _revoke_event("sha256:" + "0" * 64), "EVENT_NOT_A_REVOCATION"),
        (lambda d: fx.event_envelope("please revoke it", event_uuid=ER), "EVENT_NOT_A_REVOCATION"),
        (
            lambda d: fx.event_envelope(f"Do it:\n{fx.revocation_line(d)}", event_uuid=ER),
            "EVENT_NOT_A_REVOCATION",
        ),
        (
            lambda d: {
                "schema": "l9.operator-instruction-event/v1",
                "session_id": fx.REMOTE,
                "event_uuid": ER,
                "event": None,
                "fetch_error": "404",
            },
            "EVENT_NOT_FETCHED",
        ),
    ],
)
def test_a_writer_cannot_revoke_by_assertion(event: Any, reason: str) -> None:
    """A revocation record whose cited event was read and is not the operator's revoke line
    for that candidate withdraws nothing. It is named under warnings."""
    r1 = fx.graph("r1")
    candidate = _digest_of(r1, None)
    records = [
        *fx.stored(r1, manifest_id=R1_ID, event_ref=E1),
        fx.revocation(candidate, event_ref=ER, record_id=REV_ID),
    ]
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1), event(candidate)])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    (warning,) = [w for w in out["warnings"] if w.startswith("REVOCATION_UNVERIFIED")]
    assert REV_ID in warning and reason in warning and "withdraws nothing" in warning
    assert out["revocations"][0]["status"] == "UNVERIFIED"


def test_a_revocation_that_cites_another_line_withdraws_nothing() -> None:
    r1 = fx.graph("r1")
    candidate = _digest_of(r1, None)
    forged = fx.revocation(candidate, event_ref=ER, record_id=REV_ID, line="another line")
    records = [*fx.stored(r1, manifest_id=R1_ID, event_ref=E1), forged]
    events = [event_for(r1, None, E1), _revoke_event(candidate)]
    out = verify(fx.bundle(records), admission_events=events)
    assert out["status"] == "VERIFIED"
    assert "EVENT_DIGEST_MISMATCH" in out["revocations"][0]["reason"]


def test_a_revocation_whose_event_was_not_read_leaves_the_admission_unverified() -> None:
    """Whether the operator withdrew it is not known until the cited event is read. One
    fetch settles it either way, so a writer gains a fetch, not a withdrawal."""
    r1, r2, records, e1, e2 = lineage()
    only = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    pending = fx.revocation(_digest_of(r1, None), event_ref=ER, record_id=REV_ID)
    out = verify(fx.bundle([*only, pending]), admission_events=[e1])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "REVOCATION_UNCHECKED" in out["reasons"][0]
    assert f"fetch event {ER} of session {fx.REMOTE}" in out["reasons"][0]
    assert out["revocations"][0]["status"] == "UNCHECKED"
    on_head = fx.revocation(_digest_of(r2, r1), event_ref=ER, record_id=REV_ID)
    out = verify(fx.bundle([*records, on_head]), admission_events=[e1, e2])
    assert out["status"] == "HEAD_UNCERTAIN" and out["revision"] == r1


def test_a_record_tagged_a_revocation_that_is_not_one_is_junk() -> None:
    r1 = fx.graph("r1")
    junk = fx.record(
        {
            "content": '{"schema":"l9.strategic-plan-admission-revocation/v1","withdraw":"all"}',
            "idempotency_key": "strategic-plan-admission-revocation:" + "0" * 64,
            "tags": [f"agent:{fx.AGENT}", pw.TAG_REVOCATION],
            "repository": fx.KEY.repository,
        },
        REV_ID,
    )
    records = [*fx.stored(r1, manifest_id=R1_ID, event_ref=E1), junk]
    out = verify(fx.bundle(records), admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "VERIFIED" and out["revocations"] == []
    assert any("tagged a revocation and is not one" in w for w in out["warnings"])


def test_nothing_is_verified_until_the_key_declares_the_revocation_tag() -> None:
    """Fail closed: a contract that does not tell readers to read revocations cannot make a
    withdrawal durable, so no admission reads as verified under it."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    read = fx.bundle(records)
    read["query"]["tags"] = [pw.TAG_MANIFEST, pw.TAG_PART]
    out = verify(read, key=fx.KEY_WITHOUT_REVOCATIONS, admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "REVOCATION_TAG_UNDECLARED" in out["reasons"][0]


# --- the projected rules are evaluated again when the manifest is read ----------------------


def test_a_first_revision_is_not_verified_while_initialization_is_undeclared() -> None:
    """Review round 2, finding 1: F-2 declared, F-1 not, a first revision anyone wrote."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    schemas = fx.ruled_schemas(initialization=False)
    out = verify(fx.bundle(records), schemas, admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "INITIALIZATION_UNDECLARED" in out["reasons"][0]
    assert out["unverified_claims"][0]["checked"] is True


@pytest.mark.parametrize("model", [fx.UNDECLARED_AUTHORITY, None, {}])
def test_an_admission_is_not_verified_while_the_authority_ref_cannot_resolve(model: Any) -> None:
    """D-8 on read. The bound authority model names no resolution target."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(
        fx.bundle(records), authority_model=model, admission_events=[event_for(r1, None, E1)]
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "STRATEGIC_AUTHORITY_REF_UNRESOLVED" in out["reasons"][0]


def test_an_admission_is_not_verified_while_the_candidate_digest_rule_is_undeclared() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    graph_schema, candidate_schema = fx.ruled_schemas()
    candidate_schema["semantic_rules"].remove(fx.CANDIDATE_DIGEST_RULE)
    out = verify(
        fx.bundle(records),
        (graph_schema, candidate_schema),
        admission_events=[event_for(r1, None, E1)],
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "DIGEST_RULE_UNDECLARED" in out["reasons"][0]
    assert fx.CANDIDATE_DIGEST_RULE in out["reasons"][0]


def test_the_bound_projection_names_every_rule_it_lacks() -> None:
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(
        fx.bundle(records),
        fx.UNDECLARED,
        authority_model=fx.UNDECLARED_AUTHORITY,
        admission_events=[event_for(r1, None, E1)],
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"
    for code in (
        "GRAPH_DIGEST_UNBOUND",
        "DIGEST_RULE_UNDECLARED",
        "STRATEGIC_AUTHORITY_REF_UNRESOLVED",
        "INITIALIZATION_UNDECLARED",
    ):
        assert code in out["reasons"][0], code


# --- poison: a broken manifest that cites a genuine event -----------------------------------

EX = "e0000000-0000-4000-8000-00000000000b"
RX_ID = "00000000-0000-4000-8000-0000000000bb"


def _rewritten(record: dict[str, Any], mutate: Any) -> dict[str, Any]:
    """*record* with its content object changed, as a writer would store it."""
    content = json.loads(record["content"])
    mutate(content)
    text = pw.canonical_json(content)
    return {**record, "content": text, "original_digest": pw.stored_digest(text)}


def _never_landed(r2: dict) -> tuple[dict, list[dict], dict]:
    """A revision the operator admitted (a genuine event) and that never landed, as a writer
    stores it: its records, and the operator's event."""
    rx = fx.graph("rx", "r2")
    records = fx.stored(rx, r2, manifest_id=RX_ID, predecessor_id=R2_ID, event_ref=EX)
    return rx, records, event_for(rx, r2, EX)


def test_an_inconsistent_manifest_citing_a_genuine_event_does_not_stop_the_good_revision() -> None:
    """Review round 2, finding 3. The manifest cites the operator's event for a revision that
    never landed, and its content is not what that event admitted. It is junk."""
    _r1, r2, records, e1, e2 = lineage()
    _rx, poison, ex = _never_landed(r2)
    poison[-1] = _rewritten(poison[-1], lambda m: m["header"].update(title="Something else"))
    out = verify(fx.bundle([*records, *poison]), admission_events=[e1, e2, ex])
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    (warning,) = [w for w in out["warnings"] if RX_ID in w]
    assert warning.startswith("SQUATTED_OR_JUNK_RECORD")
    assert "contradicts the admission it cites" in warning
    assert out["unverified_claims"] == [] and out["head_currency"] == "NO_UNCHECKED_CLAIMS"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda m: m.update(revision_ref="plan:l9@other"),
        lambda m: m.update(predecessor_revision_ref=None),
        lambda m: m.update(header="not a header"),
        lambda m: m.update(parts="not a list"),
    ],
)
def test_a_malformed_manifest_citing_a_genuine_event_is_junk(mutate: Any) -> None:
    _r1, r2, records, e1, e2 = lineage()
    _rx, poison, ex = _never_landed(r2)
    poison[-1] = _rewritten(poison[-1], mutate)
    out = verify(fx.bundle([*records, *poison]), admission_events=[e1, e2, ex])
    assert out["status"] == "VERIFIED" and out["revision"] == r2, out["reasons"]
    assert any(RX_ID in w and w.startswith("SQUATTED_OR_JUNK_RECORD") for w in out["warnings"])


def test_a_correctly_stored_admitted_revision_is_the_head_whoever_stored_it() -> None:
    """The other side of the poison case: the operator admitted rx, and its records are
    whole. Memory write permission is not authority, and it is not needed either."""
    _r1, r2, records, e1, e2 = lineage()
    rx, landed, ex = _never_landed(r2)
    landed[-1] = _rewritten(landed[-1], lambda m: m["parts"].reverse())
    out = verify(fx.bundle([*records, *landed]), admission_events=[e1, e2, ex])
    assert out["status"] == "VERIFIED" and out["revision"] == rx


def test_junk_is_junk_without_fetching_the_event_it_cites() -> None:
    """A self-contradicting manifest can never be the Plan, so it costs the reader no fetch
    and never makes the head uncertain."""
    _r1, r2, records, e1, e2 = lineage()
    _rx, poison, _ex = _never_landed(r2)
    poison[-1] = _rewritten(poison[-1], lambda m: m["header"].update(title="Something else"))
    out = verify(fx.bundle([*records, *poison]), admission_events=[e1, e2])
    assert out["status"] == "VERIFIED" and out["revision"] == r2


def test_an_admitted_revision_with_a_missing_part_blocks_until_the_operator_withdraws_it() -> None:
    """A manifest with a resolved admission and a missing part may be the real head, damaged.
    Ignoring it would report a stale Plan as verified, so the read is REJECTED and names it.
    It is survivable: the operator withdraws that admission, and the next read verifies."""
    _r1, r2, records, e1, e2 = lineage()
    rx, poison, ex = _never_landed(r2)
    missing = next(i for i, item in enumerate(poison) if "revision rx" in item["content"])
    del poison[missing]
    stored = [*records, *poison]
    out = verify(fx.bundle(stored), admission_events=[e1, e2, ex])
    assert out["status"] == "REJECTED"
    assert out["reasons"][0].startswith("PART_MISSING")
    assert f"revision {fx.PLAN}@rx, admission verified" in out["reasons"][0]
    candidate = _digest_of(rx, r2)
    stored.append(fx.revocation(candidate, event_ref=ER, record_id=REV_ID))
    out = verify(fx.bundle(stored), admission_events=[e1, e2, ex, _revoke_event(candidate)])
    assert out["status"] == "VERIFIED" and out["revision"] == r2


# --- copies, and claims that reuse an ancestor's name ---------------------------------------


def _twin_without_references(records: list[dict], record_id: str) -> dict[str, Any]:
    """A copy of the head's manifest record that references nothing, as anyone can store."""
    twin = copy.deepcopy(next(item for item in records if item["record_id"] == R2_ID))
    twin["record_id"] = record_id
    twin["references"] = []
    return twin


@pytest.mark.parametrize(
    "twin_id",
    ["00000000-0000-4000-8000-000000000000", "ffffffff-0000-4000-8000-000000000000"],
)
def test_a_copy_of_the_head_without_references_is_a_duplicate_not_a_rejection(
    twin_id: str,
) -> None:
    """Final review, finding 1 (probe D3). Among copies the record that references its
    predecessor is used, whichever record id sorts first."""
    _r1, r2, records, e1, e2 = lineage()
    twin = _twin_without_references(records, twin_id)
    for stored in ([*records, twin], [twin, *records]):
        out = verify(fx.bundle(stored), admission_events=[e1, e2])
        assert out["status"] == "VERIFIED" and out["revision"] == r2, out["reasons"]
        assert out["manifest_record"]["record_id"] == R2_ID
        (warning,) = [w for w in out["warnings"] if w.startswith("DUPLICATE_MANIFEST")]
        assert twin_id in warning and R2_ID in warning


def test_the_outcome_does_not_depend_on_created_at_being_present() -> None:
    """Final review, finding 1 (probe D3c): the bundle carries no ``created_at`` at all."""
    _r1, r2, records, e1, e2 = lineage()
    stored = [*records, _twin_without_references(records, "00000000-0000-4000-8000-000000000000")]
    for item in stored:
        item.pop("created_at", None)
    out = verify(fx.bundle(stored), admission_events=[e1, e2])
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    assert any(w.startswith("DUPLICATE_MANIFEST") for w in out["warnings"])


def _junk_r1(records: list[dict]) -> dict[str, Any]:
    """A manifest-tagged record for r1 that contradicts itself (junk), as anyone can store."""
    junk = _rewritten(
        next(item for item in records if item["record_id"] == R1_ID),
        lambda m: m.update(predecessor_revision_ref=f"{fx.PLAN}@r0"),
    )
    return {**junk, "record_id": "junk-r1"}


@pytest.mark.parametrize(
    "twin_id",
    ["00000000-0000-4000-8000-000000000000", "ffffffff-0000-4000-8000-000000000000"],
)
@pytest.mark.parametrize("near_copy", [False, True])
def test_a_copy_of_the_head_that_references_junk_never_rejects_the_read(
    twin_id: str, near_copy: bool
) -> None:
    """Fourth review, finding 1 (probes S-a, S-d). The copy references a junk manifest of
    the predecessor's revision. Copies share the union of their references, and a junk
    record neither satisfies nor breaks the lineage, in either id order."""
    _r1, r2, records, e1, e2 = lineage()
    twin = _twin_without_references(records, twin_id)
    twin["references"] = ["junk-r1"]
    if near_copy:
        twin = _rewritten(twin, lambda m: m.update(zz_extra=1))
    for stored in ([*records, _junk_r1(records), twin], [twin, _junk_r1(records), *records]):
        out = verify(fx.bundle(stored), admission_events=[e1, e2])
        assert out["status"] == "VERIFIED" and out["revision"] == r2, out["reasons"]
        assert out["manifest_record"]["record_id"] == R2_ID
        assert [step["record_id"] for step in out["lineage"]] == [R1_ID, R2_ID]
        assert any(w.startswith("DUPLICATE_MANIFEST") and twin_id in w for w in out["warnings"])
        assert any(
            w.startswith("SQUATTED_OR_JUNK_RECORD") and "junk-r1" in w for w in out["warnings"]
        )


def test_a_copy_of_an_ancestor_does_not_break_the_walk() -> None:
    """A copy of r1's manifest, with a record id that sorts first. r2 references the genuine
    record; a reference to any copy of the predecessor is a reference to it."""
    _r1, r2, records, e1, e2 = lineage()
    copy_of_r1 = copy.deepcopy(next(item for item in records if item["record_id"] == R1_ID))
    copy_of_r1["record_id"] = "00000000-0000-4000-8000-000000000000"
    out = verify(fx.bundle([*records, copy_of_r1]), admission_events=[e1, e2])
    assert out["status"] == "VERIFIED" and out["revision"] == r2


def test_an_unread_claim_that_reuses_an_ancestors_name_makes_the_head_uncertain() -> None:
    """Final review, finding 4 (probe D6). Ancestry is by record and content, not by
    ``revision_ref``: other content under r1's name is a claim, not an ancestor."""
    _r1, r2, records, e1, e2 = lineage()
    other = fx.graph("r1", nodes=5)
    claim = fx.stored(other, None, manifest_id=R3_ID, event_ref=E3)
    out = verify(fx.bundle([*records, *claim]), admission_events=[e1, e2])
    assert out["status"] == "HEAD_UNCERTAIN" and out["revision"] == r2
    (listed,) = out["unverified_claims"]
    assert listed["record_id"] == R3_ID and listed["in_lineage"] is False
    missing = {
        "schema": "l9.operator-instruction-event/v1",
        "session_id": fx.REMOTE,
        "event_uuid": E3,
        "event": None,
        "fetch_error": "404",
    }
    checked = verify(fx.bundle([*records, *claim]), admission_events=[e1, e2, missing])
    assert checked["status"] == "VERIFIED"


def test_a_manifest_tagged_record_that_is_not_a_manifest_is_never_absence() -> None:
    """Final review, finding 2 (probe3). Junk is not free: the listing is not empty, so the
    read is REJECTED, not PROVEN_ABSENT. Treating junk as absence would let a writer hide a
    Plan behind a filtered read. ``test_strategic_plan_admit.py`` pins what it does to a
    first admission."""
    junk = {
        "record_id": "junk-1",
        "content": "not json",
        "original_digest": pw.stored_digest("not json"),
        "idempotency_key": "k",
        "tags": [pw.TAG_MANIFEST, "agent:x"],
        "provenance": {"repository": fx.KEY.repository},
        "status": "active",
    }
    out = verify(fx.bundle([junk]), plan_ref=fx.PLAN)
    assert out["status"] == "REJECTED" and out["absence_scope"] is None
    assert out["reasons"][0].startswith("NO_ADMITTED_MANIFEST")
    assert out["warnings"] == [
        "SQUATTED_OR_JUNK_RECORD: record junk-1 is tagged a manifest and is not one"
    ]


# --- what counts as the operator's event, and where it comes from ---------------------------


def test_an_event_of_two_text_blocks_is_not_the_line() -> None:
    """Review round 2, nit: the line plus a second, blank block was accepted."""
    r1 = fx.graph("r1")
    line = fx.instruction_line(fx.candidate_for(r1, None))
    blocks = [{"type": "text", "text": line}, {"type": "text", "text": ""}]
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[fx.event_envelope(blocks, event_uuid=E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "not one block of typed text" in out["unverified_claims"][0]["reason"]
    one = [{"type": "text", "text": line}]
    out = verify(fx.bundle(records), admission_events=[fx.event_envelope(one, event_uuid=E1)])
    assert out["status"] == "VERIFIED"


def test_a_local_receipt_never_verifies_a_manifest_that_cites_an_event(tmp_path: Path) -> None:
    """Review round 2, nit: code and documents now agree. A manifest that cites an event is
    verified by that event and by nothing else."""
    home = tmp_path / "home"
    r1 = fx.graph("r1")
    line = fx.instruction_line(fx.candidate_for(r1, None))
    fx.type_instruction(home, line)
    block = fx.admission_block(fx.candidate_for(r1, None), event_ref=E1, session=fx.SESSION)
    records = fx.stored(r1, manifest_id=R1_ID, admission=block)
    assert fx.local(home)(
        strategic_plan._admission_subject(json.loads(records[-1]["content"])), fx.SESSION
    )["ok"]
    out = verify(fx.bundle(records), local_instruction=fx.local(home))
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert "EVENT_NOT_SUPPLIED" in out["unverified_claims"][0]["reason"]


def test_events_are_the_get_event_calls_the_host_transcript_records(tmp_path: Path) -> None:
    """The session and the event of an envelope are the INPUT of the recorded tool call; the
    event is the host's recorded answer. Nothing comes from a file written for the purpose."""
    home = tmp_path / "home"
    r1 = fx.graph("r1")
    fx.record_get_event(home, event_for(r1, None, E1))
    refused = {"schema": "x", "session_id": fx.REMOTE, "event_uuid": E3, "event": None}
    fx.record_get_event(home, refused, error=True)
    envelopes = strategic_plan.session_events(fx.host_transcript(home))
    assert [(e["session_id"], e["event_uuid"], e["source"]) for e in envelopes] == [
        (fx.REMOTE, E1, "host_transcript"),
        (fx.REMOTE, E3, "host_transcript"),
    ]
    read = [strategic_plan.read_instruction_event(e) for e in envelopes]
    assert read[0]["ok"] is True and read[0]["subject"]["plan_ref"] == fx.PLAN
    assert read[1]["reason"].startswith("EVENT_NOT_FETCHED")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    assert verify(fx.bundle(records), admission_events=envelopes)["status"] == "VERIFIED"


def test_an_event_fetched_from_another_session_verifies_nothing_for_this_citation(
    tmp_path: Path,
) -> None:
    """The recorded call says which session was asked. The same event text under another
    session id is not the cited event."""
    home = tmp_path / "home"
    r1 = fx.graph("r1")
    elsewhere = event_for(r1, None, E1)
    elsewhere["session_id"] = "session_01SomeOtherSession000000"
    fx.record_get_event(home, elsewhere)
    envelopes = strategic_plan.session_events(fx.host_transcript(home))
    out = verify(
        fx.bundle(fx.stored(r1, manifest_id=R1_ID, event_ref=E1)), admission_events=envelopes
    )
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert out["unverified_claims"][0]["checked"] is False


def test_a_host_with_no_single_transcript_reads_no_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    monkeypatch.setattr(strategic_plan, "_home", lambda: home)
    envelopes, note = strategic_plan.host_events(fx.HOSTED_HOST)
    assert envelopes == [] and "none read" in note
    fx.record_get_event(home, event_for(fx.graph("r1"), None, E1))
    envelopes, note = strategic_plan.host_events(fx.HOSTED_HOST)
    assert len(envelopes) == 1 and "tripwire strength" in note
    # A second file for the same session id: the host convention no longer names one file.
    second = home / ".claude" / "projects" / "-other" / f"{fx.SESSION}.jsonl"
    second.parent.mkdir(parents=True)
    second.write_text("", "utf-8")
    assert strategic_plan.host_events(fx.HOSTED_HOST)[0] == []
    nohost = strategic_plan.Host(session=None, hosted=False, remote_session="")
    assert strategic_plan.host_events(nohost)[0] == []


# --- command line ---------------------------------------------------------------------------


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """``retrieve-verify`` in a hosted session whose transcript is under a scratch home."""
    home = tmp_path / "home"
    mode = tmp_path / "MODE.yaml"
    declared = {
        "namespace": fx.KEY.namespace,
        "repository": fx.KEY.repository,
        "tag": pw.TAG_MANIFEST,
        "tags": {"admission_revocation": pw.TAG_REVOCATION},
    }
    mode.write_text(yaml.safe_dump({"plan_access": {"retrieval_key": declared}}), "utf-8")
    schemas = {
        strategic_plan.GRAPH_SCHEMA: RULED[0],
        strategic_plan.CANDIDATE_SCHEMA: RULED[1],
    }
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: schemas[name])
    monkeypatch.setattr(strategic_plan, "load_payload", lambda _name: AUTHORITY)
    monkeypatch.setattr(strategic_plan, "host_binding", lambda: fx.HOSTED_HOST)
    monkeypatch.setattr(strategic_plan, "_home", lambda: home)

    def run(bundle: Any, *extra: str, events: tuple[dict, ...] = (), contract: Path = mode) -> list:
        path = tmp_path / "bundle.json"
        path.write_text(json.dumps(bundle), "utf-8")
        for event in events:
            fx.record_get_event(home, event)
        argv = ["retrieve-verify", "--bundle", str(path), "--mode-contract", str(contract)]
        return [strategic_plan.main([*argv, *extra])]

    run.tmp = tmp_path  # type: ignore[attr-defined]
    run.home = home  # type: ignore[attr-defined]
    return run


def _out(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    return json.loads(capsys.readouterr().out)


def test_cli_exit_codes(cli: Any, capsys: pytest.CaptureFixture[str]) -> None:
    r1, r2, records, e1, e2 = lineage()
    assert cli(fx.bundle(records), events=(e1,)) == [6]
    out = _out(capsys)
    assert out["status"] == "HEAD_UNCERTAIN" and out["revision"] == r1
    assert cli(fx.bundle(records), events=(e2,)) == [0]
    out = _out(capsys)
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    assert any("get_event call(s) read from the host transcript" in n for n in out["notes"])
    assert cli(fx.bundle([])) == [4]
    assert _out(capsys)["status"] == "PROVEN_ABSENT"
    assert cli(fx.bundle([]), "--plan-ref", fx.PLAN) == [4]
    assert _out(capsys)["absence_scope"] == "plan_lineage"
    assert cli(fx.bundle([], outcome="UNAVAILABLE")) == [3]
    assert _out(capsys)["status"] == "SERVICE_UNAVAILABLE"
    assert cli(fx.bundle([], outcome="DENIED")) == [3]
    assert _out(capsys)["status"] == "PERMISSION_DENIED"
    assert cli(fx.bundle([], complete=False)) == [3]
    assert _out(capsys)["status"] == "RETRIEVAL_FAILED"
    fork = fx.graph("r2b", "r1")
    forked = fx.stored(fork, r1, manifest_id=R3_ID, predecessor_id=R1_ID, event_ref=E3)
    assert cli(fx.bundle([*records, *forked]), events=(event_for(fork, r1, E3),)) == [1]
    assert _out(capsys)["status"] == "PLAN_HEAD_AMBIGUOUS"
    head_part = next(i for i, item in enumerate(records) if "revision r2" in item["content"])
    without = records[:head_part] + records[head_part + 1 :]
    assert cli(fx.bundle(without)) == [1]
    assert _out(capsys)["status"] == "REJECTED"
    candidate = _digest_of(r2, r1)
    revoked = [*records, fx.revocation(candidate, event_ref=ER, record_id=REV_ID)]
    assert cli(fx.bundle(revoked), events=(_revoke_event(candidate),)) == [0]
    out = _out(capsys)
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert out["withdrawn"][0]["revision_ref"] == f"{fx.PLAN}@r2"
    assert out["revocations"][0]["status"] == "VERIFIED"
    only = [*fx.stored(r1, manifest_id=R1_ID, event_ref=E1)]
    first = _digest_of(r1, None)
    only.append(fx.revocation(first, event_ref=E3, record_id=REV_ID))
    assert cli(fx.bundle(only), events=(_revoke_event(first, E3),)) == [7]
    out = _out(capsys)
    assert out["status"] == "ADMISSION_REVOKED" and out["revision"] == r1


def test_cli_never_exits_zero_on_an_unverified_admission(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review finding 2: rc 0 and VERIFIED with no instruction, with or without the flag."""
    records = fabricated(fx.graph("r1"), None, R1_ID)
    for extra in ((), ("--verify-admission",)):
        assert cli(fx.bundle(records), *extra) == [5]
        out = _out(capsys)
        assert out["status"] == "ADMISSION_UNVERIFIED"
        assert out["unverified_claims"][0]["event_ref"] == E3
        assert any("none read" in note for note in out["notes"])


def test_cli_accepts_no_event_file(cli: Any, capsys: pytest.CaptureFixture[str]) -> None:
    """Review round 2, finding 5: an envelope is not a file the acting agent hands over."""
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    event_file = cli.tmp / "event.json"
    event_file.write_text(json.dumps(event_for(r1, None, E1)), "utf-8")
    bundle_file = cli.tmp / "b.json"
    bundle_file.write_text(json.dumps(fx.bundle(records)), "utf-8")
    argv = ["retrieve-verify", "--bundle", str(bundle_file), "--admission-event", str(event_file)]
    with pytest.raises(SystemExit):
        strategic_plan.main(argv)
    capsys.readouterr()
    assert cli(fx.bundle(records)) == [5]
    assert _out(capsys)["status"] == "ADMISSION_UNVERIFIED"


def test_cli_fails_closed_on_the_contract_that_declares_no_revocation_tag(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    bare = cli.tmp / "today.yaml"
    declared = {"namespace": fx.KEY.namespace, "repository": fx.KEY.repository}
    bare.write_text(yaml.safe_dump({"plan_access": {"retrieval_key": declared}}), "utf-8")
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    assert cli(fx.bundle(records), events=(event_for(r1, None, E1),), contract=bare) == [5]
    assert "REVOCATION_TAG_UNDECLARED" in _out(capsys)["reasons"][0]


def test_cli_refuses_without_a_declared_retrieval_key(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    bare = cli.tmp / "bare.yaml"
    bare.write_text(yaml.safe_dump({"plan_access": {"plan_source": "prose"}}), "utf-8")
    assert cli(fx.bundle([]), contract=bare) == [3]
    out = _out(capsys)
    assert out["status"] == "RETRIEVAL_FAILED"
    assert out["reasons"][0].startswith("RETRIEVAL_KEY_UNDECLARED")


def test_cli_reports_an_unreadable_input_as_a_failed_retrieval(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    path = cli.tmp / "broken.json"
    path.write_text("{not json", "utf-8")
    mode = str(cli.tmp / "MODE.yaml")
    argv = ["retrieve-verify", "--bundle", str(path), "--mode-contract", mode]
    assert strategic_plan.main(argv) == 3
    assert _out(capsys)["status"] == "RETRIEVAL_FAILED"


def test_the_in_process_entry_returns_what_the_command_prints(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    r1, r2, records, e1, e2 = lineage()
    assert cli(fx.bundle(records), events=(e2,)) == [0]
    printed = _out(capsys)
    document = strategic_plan.retrieve_verify_file(
        cli.tmp / "bundle.json", mode_contract=cli.tmp / "MODE.yaml"
    )
    assert document == printed
    assert document["status"] == "VERIFIED" and document["revision"] == r2


def test_a_stored_graph_naming_another_authority_never_reads_verified() -> None:
    """The operator's event resolves and the digest binds; ``admit`` would have refused it."""
    doc = fx.graph("r1")
    doc["strategic_authority_ref"] = "grant:founder-strategic"
    doc["graph_digest"] = fx.digest_without(doc, "graph_digest")
    records = fx.stored(doc, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(doc, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert any("STRATEGIC_AUTHORITY_REF_UNRESOLVED: the stored graph" in r for r in out["reasons"])


def test_the_in_process_entry_takes_no_event_or_admission_argument() -> None:
    import inspect

    parameters = set(inspect.signature(strategic_plan.retrieve_verify_file).parameters)
    assert parameters == {"bundle_path", "mode_contract", "plan_ref"}


def test_the_in_process_entry_never_verifies_without_the_operator_event(cli: Any) -> None:
    r1, r2, records, e1, e2 = lineage()
    (cli.tmp / "bundle.json").write_text(json.dumps(fx.bundle(records)), "utf-8")
    document = strategic_plan.retrieve_verify_file(
        cli.tmp / "bundle.json", mode_contract=cli.tmp / "MODE.yaml"
    )
    assert document["status"] != "VERIFIED"


def test_the_transcript_is_read_from_the_account_home_never_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import account_home

    monkeypatch.setenv("HOME", str(tmp_path))
    assert strategic_plan._home() == account_home.account_home() != tmp_path


@pytest.mark.parametrize("spoil", ["references", "surrogate", "depth"])
def test_an_unreadable_record_is_a_failed_read_not_a_traceback(cli: Any, spoil: str) -> None:
    _r1, _r2, records, _e1, e2 = lineage()
    path = cli.tmp / "bundle.json"
    if spoil == "references":
        text = json.dumps(fx.bundle([{**item, "references": 7} for item in records]))
    elif spoil == "surrogate":
        text = json.dumps(fx.bundle([{**item, "content": "\ud800"} for item in records]))
    else:
        text = "[" * 200_000
    path.write_text(text, "utf-8")
    fx.record_get_event(cli.home, e2)
    document = strategic_plan.retrieve_verify_file(path, mode_contract=cli.tmp / "MODE.yaml")
    assert document["status"] in {"RETRIEVAL_FAILED", "REJECTED"}
    assert document["revision"] is None


def test_the_command_prints_a_verdict_that_quotes_text_with_no_utf8_form(
    cli: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle = {**fx.bundle([]), "outcome": "DENIED", "error": "\ud800"}
    code = cli(bundle)[0]
    assert (code, _out(capsys)["status"]) == (3, "PERMISSION_DENIED")


def test_the_in_process_entry_reports_an_unreadable_bundle(cli: Any) -> None:
    path = cli.tmp / "broken.json"
    path.write_text("{not json", "utf-8")
    document = strategic_plan.retrieve_verify_file(path, mode_contract=cli.tmp / "MODE.yaml")
    assert document["status"] == "RETRIEVAL_FAILED"


def test_cli_reports_an_unreadable_authority_model_as_exit_two(
    cli: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Final review, finding 6. It was a traceback; it is the documented refusal envelope."""

    def unreadable(name: str) -> dict[str, Any]:
        raise strategic_plan.ProjectionUnreadable(f"{name}.projection.json: unreadable")

    monkeypatch.setattr(strategic_plan, "load_payload", unreadable)
    r1 = fx.graph("r1")
    records = fx.stored(r1, manifest_id=R1_ID, event_ref=E1)
    assert cli(fx.bundle(records)) == [2]
    out = _out(capsys)
    assert out["status"] == "UNRESOLVED" and "authority_model" in out["reason"]
