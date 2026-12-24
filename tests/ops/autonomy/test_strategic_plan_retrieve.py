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


def verify(bundle: Any, schemas: tuple[dict, dict] = RULED, **kwargs: Any) -> dict[str, Any]:
    return strategic_plan.retrieve_verify(
        bundle, key=fx.KEY, graph_schema=schemas[0], candidate_schema=schemas[1], **kwargs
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
    out = verify(fx.bundle(records), fx.REAL, admission_events=[event_for(r1, None, E1)])
    assert out["status"] == "ADMISSION_UNVERIFIED"
    assert out["graph_digest_binding"] == "UNVERIFIED"
    assert "GRAPH_DIGEST_UNBOUND" in out["reasons"][0]
    assert fx.GRAPH_DIGEST_RULE in out["reasons"][0]


def test_a_graph_whose_digest_does_not_bind_its_content_is_rejected() -> None:
    wrong = fx.graph("r1")
    wrong["graph_digest"] = "sha256:" + "d" * 64
    records = fx.stored(wrong, manifest_id=R1_ID, event_ref=E1)
    out = verify(fx.bundle(records), admission_events=[event_for(wrong, None, E1)])
    assert out["status"] == "REJECTED"
    assert "graph_digest: does not bind the revision content" in " ".join(out["reasons"])
    assert out["revision"] is None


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


def test_a_reader_holding_only_an_older_event_is_told_a_newer_claim_is_unchecked() -> None:
    """r2 is genuine; this run was only given r1's event. r1 verifies, and the document says
    a claim that may be newer was not checked, with the session and event to fetch."""
    r1, _r2, records, e1, _e2 = lineage()
    out = verify(fx.bundle(records), admission_events=[e1])
    assert out["status"] == "VERIFIED" and out["revision"] == r1
    assert out["head_currency"] == "UNCHECKED_CLAIMS"
    (claim,) = out["unverified_claims"]
    assert claim["revision_ref"] == f"{fx.PLAN}@r2" and claim["in_lineage"] is False
    assert (claim["session_id"], claim["event_ref"], claim["checked"]) == (fx.REMOTE, E2, False)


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
    assert out["status"] == "VERIFIED" and out["revision"] == r2
    assert {c["revision_ref"] for c in out["unverified_claims"]} == {
        f"{fx.PLAN}@r3",
        f"{fx.PLAN}@r3b",
    }
    assert out["head_currency"] == "UNCHECKED_CLAIMS"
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
    without_rule = verify(
        fx.bundle(records), fx.ruled_schemas(initialization=False), admission_events=events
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
        ({"outcome": "RECORDS"}, "RETRIEVAL_FAILED", "RECORDS with no record"),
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


# --- command line ---------------------------------------------------------------------------


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    mode = tmp_path / "MODE.yaml"
    declared = {
        "namespace": fx.KEY.namespace,
        "repository": fx.KEY.repository,
        "tag": pw.TAG_MANIFEST,
    }
    mode.write_text(yaml.safe_dump({"plan_access": {"retrieval_key": declared}}), "utf-8")
    schemas = {
        strategic_plan.GRAPH_SCHEMA: RULED[0],
        strategic_plan.CANDIDATE_SCHEMA: RULED[1],
    }
    monkeypatch.setattr(strategic_plan, "load_schema", lambda name: schemas[name])

    def run(bundle: Any, *extra: str, events: tuple[dict, ...] = (), contract: Path = mode) -> list:
        path = tmp_path / "bundle.json"
        path.write_text(json.dumps(bundle), "utf-8")
        argv = ["retrieve-verify", "--bundle", str(path), "--mode-contract", str(contract)]
        for index, event in enumerate(events):
            event_path = tmp_path / f"event-{index}.json"
            event_path.write_text(json.dumps(event), "utf-8")
            argv += ["--admission-event", str(event_path)]
        return [strategic_plan.main([*argv, *extra])]

    run.tmp = tmp_path  # type: ignore[attr-defined]
    return run


def _out(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    return json.loads(capsys.readouterr().out)


def test_cli_exit_codes(cli: Any, capsys: pytest.CaptureFixture[str]) -> None:
    r1, _r2, records, e1, e2 = lineage()
    assert cli(fx.bundle(records), events=(e1, e2)) == [0]
    assert _out(capsys)["status"] == "VERIFIED"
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
    assert cli(fx.bundle([*records, *forked]), events=(e1, e2, event_for(fork, r1, E3))) == [1]
    assert _out(capsys)["status"] == "PLAN_HEAD_AMBIGUOUS"
    head_part = next(i for i, item in enumerate(records) if "revision r2" in item["content"])
    without = records[:head_part] + records[head_part + 1 :]
    assert cli(fx.bundle(without), events=(e1, e2)) == [1]
    assert _out(capsys)["status"] == "REJECTED"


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
    good = cli.tmp / "bundle.json"
    good.write_text(json.dumps(fx.bundle([])), "utf-8")
    argv = ["retrieve-verify", "--bundle", str(good), "--mode-contract", mode]
    assert strategic_plan.main([*argv, "--admission-event", str(path)]) == 3
    assert _out(capsys)["status"] == "RETRIEVAL_FAILED"
