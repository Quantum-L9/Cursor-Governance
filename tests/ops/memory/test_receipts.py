"""Receipt views are structural, never a forked schema."""

from __future__ import annotations

import pytest
from memory_boundary_fixtures import (
    close_payload,
    health_payload,
    hydration_payload,
    search_payload,
)

from ops.memory import receipts


def test_hydration_receipt_collects_record_ids_across_sections() -> None:
    payload = hydration_payload("r1", "r2")
    payload["sections"].append(dict(payload["sections"][0], record_ids=["r2", "r3"]))
    receipt = receipts.HydrationReceipt.parse(payload)
    assert receipt.record_ids == ("r1", "r2", "r3")
    assert receipt.has_hits is True
    assert receipt.raw is payload


def test_hydration_receipt_without_sections_is_a_clean_no_hit() -> None:
    receipt = receipts.HydrationReceipt.parse(hydration_payload())
    assert receipt.has_hits is False
    assert receipt.status == "complete"


def test_missing_required_fields_raise_invalid_receipt() -> None:
    with pytest.raises(receipts.InvalidReceiptError, match="result_digest"):
        receipts.HydrationReceipt.parse({"receipt_id": "x", "status": "complete", "task": "t"})


def test_close_receipt_committed_requires_complete_and_record() -> None:
    assert receipts.CloseReceipt.parse(close_payload()).committed is True
    assert (
        receipts.CloseReceipt.parse(close_payload(status="partial", record_id=None)).committed
        is False
    )
    assert (
        receipts.CloseReceipt.parse(close_payload(status="failed", record_id=None)).committed
        is False
    )
    assert receipts.CloseReceipt.parse(close_payload(replayed=True)).replayed is True


def test_health_receipt_separates_store_from_projection() -> None:
    healthy = receipts.HealthReceipt.parse(health_payload())
    assert healthy.canonical_ready and healthy.projection_healthy is None
    degraded = receipts.HealthReceipt.parse(
        health_payload(projection="http", projection_healthy=False)
    )
    assert degraded.canonical_ready is True
    assert degraded.projection_healthy is False
    down = receipts.HealthReceipt.parse(health_payload(store_healthy=False))
    assert down.canonical_ready is False


def test_candidate_receipt_accepted_only_when_stored() -> None:
    base = {"status": "admitted", "candidate_id": "c", "namespace": "n", "record_id": "r"}
    assert receipts.CandidateReceipt.parse(base).accepted is True
    assert receipts.CandidateReceipt.parse({**base, "status": "duplicate"}).accepted is True
    assert (
        receipts.CandidateReceipt.parse({**base, "status": "rejected", "record_id": None}).accepted
        is False
    )
    assert receipts.CandidateReceipt.parse({**base, "status": "quarantined"}).accepted is False


def test_result_digest_is_content_independent_of_key_order() -> None:
    left = receipts.result_digest({"a": 1, "b": [1, 2]})
    right = receipts.result_digest({"b": [1, 2], "a": 1})
    assert left == right and len(left) == 64


def test_receipts_expose_no_second_validation_authority() -> None:
    """Canonical validation is owned by ops.memory.canonical_validation.

    The superseded in-process helper lived here and could only ever decline in
    pinned mode, where the memory package is in another interpreter. Keeping it
    beside the real validator is a dead second authority, and its decline path
    is exactly how structural acceptance became the silent default.
    """

    assert not hasattr(receipts, "validate_against_contract")
    assert "validate_against_contract" not in receipts.__all__


# ---------------------------------------------------------------------------
# MEM-G1: retrieval truth. attributions, dropped_record_ids and deadline_ms are
# parsed when the receipt carries them; an absent field is unknown, never
# "empty, therefore complete" (L9-UNKNOWN-001).
# ---------------------------------------------------------------------------

_ATTRIBUTION = {
    "record_id": "r1",
    "author": "claude-code",
    "recorded_at": "2026-12-07T10:00:00Z",
    "effective_trust": 0.75,
}


def _mg_hydration(
    *record_ids: str,
    dropped: list[str] | None = None,
    attributions: list[dict] | None = None,
    status: str = "complete",
    deadline_ms: int | None = None,
    with_deadline: bool = False,
) -> dict:
    payload = hydration_payload(*record_ids, status=status)
    section = {
        "memory_class": "semantic",
        "content": "canonical context" if record_ids else "",
        "record_ids": list(record_ids),
        "tokens_estimated": 12 if record_ids else 0,
        "highest_score": 0.9 if record_ids else 0.0,
    }
    if dropped is not None:
        section["dropped_record_ids"] = dropped
    if attributions is not None:
        section["attributions"] = attributions
    payload["sections"] = [section]
    if with_deadline:
        payload["deadline_ms"] = deadline_ms
    return payload


def test_hydration_fields_present_are_parsed() -> None:
    receipt = receipts.HydrationReceipt.parse(
        _mg_hydration(
            "r1",
            dropped=["r8", "r9"],
            attributions=[_ATTRIBUTION],
            deadline_ms=1500,
            with_deadline=True,
        )
    )
    assert receipt.sections[0].dropped_record_ids == ("r8", "r9")
    assert receipt.dropped_record_ids == ("r8", "r9")
    assert receipt.deadline_ms == 1500
    assert receipt.deadline_ms_reported is True
    (attribution,) = receipt.attributions
    assert attribution == receipts.RecordAttributionView(
        record_id="r1",
        author="claude-code",
        recorded_at="2026-12-07T10:00:00Z",
        effective_trust=0.75,
    )


def test_hydration_fields_absent_are_unknown_not_empty() -> None:
    receipt = receipts.HydrationReceipt.parse(_mg_hydration("r1"))
    assert receipt.sections[0].dropped_record_ids is None
    assert receipt.sections[0].attributions is None
    assert receipt.dropped_record_ids is None
    assert receipt.attributions is None
    assert receipt.deadline_ms is None
    assert receipt.deadline_ms_reported is False


def test_hydration_deadline_reported_as_none_is_known_absent() -> None:
    """``deadline_ms: null`` is memory saying the request had no deadline."""

    receipt = receipts.HydrationReceipt.parse(_mg_hydration("r1", with_deadline=True))
    assert receipt.deadline_ms is None
    assert receipt.deadline_ms_reported is True


def test_one_silent_section_makes_dropped_unknown() -> None:
    payload = _mg_hydration("r1", dropped=[], attributions=[_ATTRIBUTION])
    payload["sections"].append(
        {"memory_class": "decision", "content": "", "record_ids": [], "tokens_estimated": 0}
    )
    receipt = receipts.HydrationReceipt.parse(payload)
    assert receipt.dropped_record_ids is None
    assert receipt.attributions is None


def test_hydration_tolerates_malformed_field_types() -> None:
    payload = _mg_hydration("r1", attributions=[{"author": "no id"}, "junk", _ATTRIBUTION])
    payload["sections"][0]["dropped_record_ids"] = "not-a-list"
    payload["deadline_ms"] = "soon"
    receipt = receipts.HydrationReceipt.parse(payload)
    assert receipt.sections[0].dropped_record_ids is None
    assert [a.record_id for a in receipt.attributions] == ["r1"]
    assert receipt.deadline_ms is None
    assert receipt.deadline_ms_reported is True


def test_hydration_proven_empty_requires_complete_and_known_zero_dropped() -> None:
    assert receipts.HydrationReceipt.parse(_mg_hydration(dropped=[])).proven_empty is True
    assert receipts.HydrationReceipt.parse(hydration_payload()).proven_empty is True
    assert receipts.HydrationReceipt.parse(_mg_hydration()).proven_empty is False
    assert receipts.HydrationReceipt.parse(_mg_hydration(dropped=["r9"])).proven_empty is False
    assert (
        receipts.HydrationReceipt.parse(_mg_hydration(dropped=[], status="partial")).proven_empty
        is False
    )
    deferred = receipts.HydrationReceipt.parse(_mg_hydration(dropped=[], status="deferred"))
    assert deferred.deadline_hit is True
    assert deferred.proven_empty is False


def test_search_window_truncation_is_parsed_and_absence_is_unknown() -> None:
    unreported = search_payload()
    unreported.pop("candidate_window_truncated", None)
    absent = receipts.SearchReceipt.parse(unreported)
    assert absent.candidate_window_truncated is None
    assert absent.proven_empty is False
    for value in (True, False):
        payload = dict(search_payload(), candidate_window_truncated=value)
        receipt = receipts.SearchReceipt.parse(payload)
        assert receipt.candidate_window_truncated is value
        assert receipt.proven_empty is (not value)
    deferred = receipts.SearchReceipt.parse(
        dict(search_payload(status="deferred"), candidate_window_truncated=False)
    )
    assert deferred.deadline_hit is True
    assert deferred.proven_empty is False


# ---------------------------------------------------------------------------
# MEM-G2: a hydration section exposes its own record ids; an absent field is
# reported as unknown rather than read as "this section holds no record".
# ---------------------------------------------------------------------------


def test_hydration_section_exposes_its_own_record_ids() -> None:
    payload = hydration_payload("r1")
    payload["sections"] = [
        dict(payload["sections"][0], record_ids=["r1", "r2", "r3"]),
        dict(payload["sections"][0], record_ids=["r4"]),
    ]
    receipt = receipts.HydrationReceipt.parse(payload)
    assert [s.record_ids for s in receipt.sections] == [("r1", "r2", "r3"), ("r4",)]
    assert all(s.record_ids_reported for s in receipt.sections)
    assert receipt.record_ids == ("r1", "r2", "r3", "r4")


def test_hydration_section_absent_or_malformed_ids_are_unknown() -> None:
    payload = hydration_payload("r1")
    absent = {k: v for k, v in payload["sections"][0].items() if k != "record_ids"}
    malformed = dict(payload["sections"][0], record_ids="r9")
    payload["sections"] = [absent, malformed]
    receipt = receipts.HydrationReceipt.parse(payload)
    for section in receipt.sections:
        assert section.record_ids == ()
        assert section.record_ids_reported is False
