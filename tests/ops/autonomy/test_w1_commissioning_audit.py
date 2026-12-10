"""Auditor criteria for lane W1 (conformance-auditor-2026-12-08): M-W1-2 and CA-D23, every kind.

Spec: docs/campaigns/12-08-26/conformance-auditor/W1-commissioning.md SPEC item 2 (M-W1-2,
CA-D22) and the CTO ruling CA-D23 (M-AUD-36 / M-W1-3):

* a PASS stating a registration-style obligation (every obligation except
  ``native_consumer_resolution`` and ``integrated_subject_review``) as PASS must state
  ``native_consumer_resolution``, else NATIVE_CONSUMER_EVIDENCE_MISSING;
* ``integrated_subject_review`` (the CTO combined proof) is not a registration claim: alone it
  is accepted (CA-D23 part 2);
* the native line closes a claim in state PASS, never FAIL or UNKNOWN;
* ``NOT_APPLICABLE`` closes a claim only beside a Consumer census that states zero consumers;
  a census that does not plainly say zero ("None of the consumers were checked", "0 consumers
  in CG; l9-ci-core consumes it") is not a zero census (L9-UNKNOWN-001).

Revised by the auditor under M-AUD-36: the earlier revision listed integrated_subject_review
among the claims, which contradicts CA-D23.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
HEAD = "c" * 40
NOT_CLAIMS = (av.NATIVE_CONSUMER_OBLIGATION, "integrated_subject_review")
CLAIMS = [name for name in av.OBLIGATIONS if name not in NOT_CLAIMS]
NA = "Obligation native_consumer_resolution: NOT_APPLICABLE"


def _pass(*lines: str) -> dict[str, Any]:
    body = [
        f"AUDIT PASS {REPO}#7@{HEAD}",
        "",
        "Auditor: auditor-1",
        f"Required CI at {HEAD}: 1/1 success",
        f"Lane spec: {REPO}:docs/campaigns/x.md@{'d' * 40}",
        "",
        *lines,
    ]
    return {
        "id": 5,
        "created_at": "2026-12-08T01:00:00Z",
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/7",
        "body": "\n".join(body),
    }


def _census(text: str) -> tuple[str, ...]:
    return (
        "",
        "**Finding F1: the admitted subject's consumers**",
        f"- **Consumer census:** {text}",
    )


def test_the_registration_claims_are_every_kind_but_native_and_integrated_review() -> None:
    assert set(NOT_CLAIMS) <= set(av.OBLIGATIONS)
    assert len(CLAIMS) == len(av.OBLIGATIONS) - 2 >= 4


@pytest.mark.parametrize("claim", CLAIMS)
def test_each_registration_claim_without_a_native_line_is_refused(claim: str) -> None:
    result = av.parse_comment(_pass(f"Obligation {claim}: PASS — evidence"))
    assert isinstance(result, av.Refusal), claim
    assert result.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING


def test_integrated_subject_review_alone_is_not_a_registration_claim() -> None:
    record = av.parse_comment(_pass("Obligation integrated_subject_review: PASS — CTO proof"))
    assert isinstance(record, av.VerdictRecord), record


@pytest.mark.parametrize("claim", CLAIMS)
@pytest.mark.parametrize("state", ["FAIL", "UNKNOWN"])
def test_a_native_line_that_is_not_pass_never_closes_a_claim(claim: str, state: str) -> None:
    result = av.parse_comment(
        _pass(f"Obligation {claim}: PASS", f"Obligation native_consumer_resolution: {state}")
    )
    assert isinstance(result, av.Refusal), (claim, state)


@pytest.mark.parametrize("claim", CLAIMS)
def test_a_native_pass_closes_each_claim(claim: str) -> None:
    record = av.parse_comment(
        _pass(f"Obligation {claim}: PASS", "Obligation native_consumer_resolution: PASS — consumer")
    )
    assert isinstance(record, av.VerdictRecord), record
    av.validate_record(record.to_dict())


@pytest.mark.parametrize("claim", CLAIMS)
def test_not_applicable_without_a_census_is_refused(claim: str) -> None:
    result = av.parse_comment(_pass(f"Obligation {claim}: PASS", NA))
    assert isinstance(result, av.Refusal), claim
    assert result.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING


@pytest.mark.parametrize("census", ["none", "zero consumers", "0 consumers", "no consumers"])
def test_not_applicable_beside_a_zero_census_is_accepted(census: str) -> None:
    record = av.parse_comment(
        _pass("Obligation admitted_subjects_verifiable: PASS", NA, *_census(census))
    )
    assert isinstance(record, av.VerdictRecord), (census, record)


@pytest.mark.parametrize(
    "census",
    [
        "None of the consumers were checked",
        "0 consumers in CG; l9-ci-core consumes it",
        "no consumers verified",
        "zero consumers found so far, one suspected",
    ],
)
def test_a_census_that_does_not_plainly_say_zero_never_closes_a_claim(census: str) -> None:
    result = av.parse_comment(
        _pass("Obligation admitted_subjects_verifiable: PASS", NA, *_census(census))
    )
    assert isinstance(result, av.Refusal), f"census {census!r} was read as zero consumers"
    assert result.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING
