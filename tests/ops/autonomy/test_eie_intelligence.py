"""EIE `l9-ops` intelligence consumption (increment 3), against a fake EIE port.

The fake keeps the parts of EIE's converge contract this module relies on:
response.v2 answers ``fields`` plus per-field ``field_evidence`` entries
(``state``, ``value``, ``confidence``, ``sources`` with ``source_ref``
lineage, ``derivation`` for inferred fields, ``conflict.candidates`` when
disputed). Fixtures mirror the entry shapes EIE's own consumer-path tests
produce (Enrichment.Inference.Engine ``test_l9_ops_consumer_path.py``).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import eie_intelligence  # noqa: E402
import planner_ceg  # noqa: E402
import strategic_reconcile  # noqa: E402

REPO_ID = "repo:x/y"
EARLY = "2026-11-02T03:04:05Z"
LATE = "2026-12-26T00:58:23Z"
OBSERVATION = {
    "field": "provided_capability_count",
    "value": 3,
    "source_kind": "l9.observed.topology",
    "source_ref": "topology:packet-1:batch",
    "observed_at": LATE,
    "confidence": 0.9,
}


def _answer() -> dict[str, Any]:
    """One converge answer: observed + inferred + conflicting + unknown fields."""
    return {
        "state": "completed",
        "failure_reason": None,
        "fields": {
            "revision": "git:" + "0" * 40,
            "provides_capabilities": True,
        },
        "field_evidence": {
            "revision": {
                "state": "observed",
                "value": "git:" + "0" * 40,
                "confidence": 0.9,
                "admitted": True,
                "sources": [{"source_ref": "topology:packet-1:repo", "confidence": 0.9}],
            },
            "provided_capability_count": {
                "state": "observed",
                "value": 3,
                "confidence": 0.9,
                "sources": [{"source_ref": "late-count", "confidence": 0.9}],
                "superseded": {
                    "basis": "observed_at",
                    "candidates": [
                        {"value": 1, "confidence": 0.9, "sources": [{"source_ref": "early-count"}]}
                    ],
                },
            },
            "provides_capabilities": {
                "state": "inferred",
                "value": True,
                "confidence": 0.9,
                "derivation": {
                    "rule_id": "repository-provides-capabilities",
                    "input_sources": {"provided_capability_count": ["late-count"]},
                },
                "sources": [{"source_ref": "late-count", "confidence": 0.9}],
            },
            "repository_dependent_count": {
                "state": "conflicting",
                "value": None,
                "confidence": None,
                "admitted": False,
                "conflict": {
                    "candidates": [
                        {"value": 1, "sources": [{"source_ref": "count-a"}]},
                        {"value": 2, "sources": [{"source_ref": "count-b"}]},
                    ],
                    "resolution": None,
                },
            },
            "has_observed_dependencies": {
                "state": "unknown",
                "value": None,
                "confidence": None,
            },
        },
    }


class FakeEiePort:
    """Records calls; answers converge from a fixed response.v2 body."""

    def __init__(self, answer: dict[str, Any]) -> None:
        self.answer = answer
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, payload))
        return copy.deepcopy(self.answer)


def _reading(answer: dict[str, Any] | None = None) -> dict[str, Any]:
    port = FakeEiePort(_answer() if answer is None else answer)
    return eie_intelligence.read_repository(
        REPO_ID,
        [OBSERVATION],
        open_port=lambda: port,  # type: ignore[return-value]
    )


# ── The bounded port ─────────────────────────────────────────────────────────


def test_only_converge_on_l9_ops_is_sent() -> None:
    port = FakeEiePort(_answer())
    reading = eie_intelligence.read_repository(REPO_ID, [OBSERVATION], open_port=lambda: port)  # type: ignore[return-value]
    assert reading["status"] == planner_ceg.OK
    assert [action for action, _ in port.calls] == ["converge"]
    assert port.calls[0][1]["entity"] == {"id": REPO_ID, "repository_id": REPO_ID}
    assert reading["authority_effect"] == "none"


def test_the_port_refuses_any_other_action() -> None:
    # GateEiePort.call refuses before any client exists only when constructed;
    # the refusal class itself is the bound. Exercise it via a bare instance.
    port = object.__new__(eie_intelligence.GateEiePort)
    with pytest.raises(eie_intelligence.EieActionRefused):
        port.call("enrich", {})


def test_failures_are_classified_by_type() -> None:
    class Refusing:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            raise planner_ceg.CegFailure("TenantNotAllowedError", "no")

    reading = eie_intelligence.read_repository(REPO_ID, [OBSERVATION], open_port=lambda: Refusing())  # type: ignore[return-value]
    assert reading["status"] == planner_ceg.FORBIDDEN

    class Down:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            raise RuntimeError("connection refused")

    reading = eie_intelligence.read_repository(REPO_ID, [OBSERVATION], open_port=lambda: Down())  # type: ignore[return-value]
    assert reading["status"] == eie_intelligence.EIE_UNAVAILABLE


def test_the_request_is_the_whole_v2_body() -> None:
    port = FakeEiePort(_answer())
    eie_intelligence.read_repository(REPO_ID, [OBSERVATION], open_port=lambda: port)
    fields = [
        "revision",
        "packet_id",
        "provided_capability_count",
        "provided_capability_kinds",
        "repository_dependency_count",
        "repository_dependent_count",
        "provides_capabilities",
        "has_observed_dependents",
        "has_observed_dependencies",
        "provides_command_capability",
        "provides_http_route_capability",
        "provides_library_export_capability",
        "has_multi_kind_capability_surface",
        "is_dependency_integration_point",
    ]
    assert port.calls == [
        (
            "converge",
            {
                "contract": "eie.converge.request/v2",
                "cartridge": {"id": "l9-ops", "version": "0.4.0"},
                "node": "Repository",
                "targets": [{"field": name} for name in fields],
                "observations": [OBSERVATION],
                "entity": {"id": REPO_ID, "repository_id": REPO_ID},
                "object_type": "repository",
                "objective": "Establish the observed topology facts of one repository",
                "max_passes": 1,
            },
        )
    ]


def test_a_call_without_observations_is_refused_before_any_request() -> None:
    def never() -> Any:
        raise AssertionError("no port may be opened")

    reading = eie_intelligence.read_repository(REPO_ID, [], open_port=never)
    assert reading["status"] == planner_ceg.REFUSED
    assert reading["detail"].startswith("no observations")
    assert eie_intelligence.eie_items(reading)[0] == []


# ── The answer's state comes first ───────────────────────────────────────────


def _failed(reason: str | None) -> dict[str, Any]:
    """A refusal that still carries evidence, which must not become a claim."""
    return {**_answer(), "state": "failed", "failure_reason": reason}


def test_an_eie_without_the_cartridge_does_not_serve_the_domain() -> None:
    reading = _reading(_failed("cartridge_not_found: l9-ops"))
    assert reading["status"] == eie_intelligence.EIE_NOT_SERVED
    assert reading["detail"] == "cartridge_not_found: l9-ops"


@pytest.mark.parametrize(
    ("reason", "detail"),
    [
        (
            "cartridge_pin_mismatch: version '0.4.0' requested",
            "cartridge_pin_mismatch: version '0.4.0' requested",
        ),
        ("no_valid_responses", "no_valid_responses"),
        (None, "no reason given"),
        ("x" * 5000, "x" * planner_ceg.MAX_TEXT),
    ],
)
def test_any_other_failure_is_a_refusal_with_its_reason(reason: str | None, detail: str) -> None:
    reading = _reading(_failed(reason))
    assert (reading["status"], reading["detail"]) == (planner_ceg.REFUSED, detail)


def test_a_completed_run_is_an_answer() -> None:
    reading = _reading()
    assert reading["status"] == planner_ceg.OK and "detail" not in reading


def test_a_degraded_run_is_an_answer_marked_incomplete() -> None:
    reading = _reading({**_answer(), "state": "degraded", "failure_reason": "deadline_exceeded"})
    assert (reading["status"], reading["detail"]) == (planner_ceg.PARTIAL, "deadline_exceeded")
    assert eie_intelligence.eie_items(reading)[0] == eie_intelligence.eie_items(_reading())[0]
    nothing_yet = _reading({"state": "degraded", "fields": {}, "field_evidence": {}})
    assert nothing_yet["status"] == planner_ceg.PARTIAL
    assert eie_intelligence.eie_items(nothing_yet) == ([], [])


@pytest.mark.parametrize(
    "answer",
    [
        {**_answer(), "state": None},
        {**_answer(), "state": "running"},
        {"state": "completed", "fields": {}},
        {"state": "completed", "fields": {}, "field_evidence": {}},
    ],
)
def test_an_answer_that_cannot_be_read_is_no_answer(answer: dict[str, Any]) -> None:
    assert _reading(answer)["status"] == eie_intelligence.EIE_UNREADABLE


def test_each_outcome_has_its_own_status() -> None:
    class Down:
        def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
            raise ConnectionError("no route")

    readings = [
        eie_intelligence.read_repository(REPO_ID, [OBSERVATION], open_port=lambda: Down()),
        _reading(_failed("cartridge_not_found: l9-ops")),
        _reading(_failed("invalid_request: targets")),
        _reading(),
    ]
    assert len({reading["status"] for reading in readings}) == 4
    claims = [eie_intelligence.eie_items(reading) for reading in readings]
    assert [bool(items) for items, _ in claims] == [False, False, False, True]
    reasons = [missing[0]["reason"] for _, missing in claims[:3]]
    for reading, reason in zip(readings, reasons, strict=False):
        assert reason.startswith(reading["status"])


# ── Translation into reconcile claims ────────────────────────────────────────


def test_known_fields_become_hypothesized_claims_with_lineage() -> None:
    items, missing = eie_intelligence.eie_items(_reading())
    assert missing == []
    by_ref = {item["ref"]: item for item in items}
    # unknown abstains: no item. conflicting: one item naming both candidates.
    assert set(by_ref) == {item["ref"] for item in items} and len(items) == 4
    revision = next(i for i in items if "#revision@" in i["ref"])
    assert revision["source"]["kind"] == strategic_reconcile.EIE_FIELD_EVIDENCE
    assert revision["claim_status"] == "hypothesized"
    assert revision["rung"] == strategic_reconcile.UNKNOWN_RUNG
    assert "topology:packet-1:repo" in revision["statement"]
    inferred = next(i for i in items if "#provides_capabilities@" in i["ref"])
    assert "provided_capability_count from late-count" in inferred["statement"]
    disputed = next(i for i in items if "#repository_dependent_count@" in i["ref"])
    assert "conflicting (1, 2)" in disputed["statement"]
    assert "neither candidate is admitted" in disputed["statement"]
    assert not any("#has_observed_dependencies@" in i["ref"] for i in items)


def test_an_edited_reading_is_refused_whole() -> None:
    reading = _reading()
    reading["field_evidence"]["provided_capability_count"]["value"] = 99
    items, missing = eie_intelligence.eie_items(reading)
    assert items == []
    assert missing[0]["reason"] == "EIE_READING_DIGEST_MISMATCH"


def test_a_non_reading_yields_a_typed_reason() -> None:
    items, missing = eie_intelligence.eie_items({"schema": "nope"})
    assert items == []
    assert missing[0]["reason"].startswith("NOT_AN_EIE_READING")


# ── Wiring into evidence_bundle ──────────────────────────────────────────────


def test_evidence_bundle_takes_eie_beside_ceg() -> None:
    bundle = strategic_reconcile.evidence_bundle(eie=_reading(), intel=False)
    document = bundle.document if hasattr(bundle, "document") else bundle  # type: ignore[attr-defined]
    kinds = {item["source"]["kind"] for item in document["items"]}
    assert strategic_reconcile.EIE_FIELD_EVIDENCE in kinds
    assert strategic_reconcile.EIE_FIELD_EVIDENCE not in document["sources_not_supplied"]


def test_evidence_bundle_without_eie_declares_it_not_supplied() -> None:
    bundle = strategic_reconcile.evidence_bundle(intel=False)
    document = bundle.document if hasattr(bundle, "document") else bundle  # type: ignore[attr-defined]
    assert strategic_reconcile.EIE_FIELD_EVIDENCE in document["sources_not_supplied"]
    assert not any(
        item["source"]["kind"] == strategic_reconcile.EIE_FIELD_EVIDENCE
        for item in document["items"]
    )
