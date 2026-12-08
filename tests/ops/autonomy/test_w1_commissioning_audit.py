"""Auditor criteria for lane W1 (conformance-auditor-2026-12-08): the M-W1-2 rule, every kind.

Spec: docs/campaigns/12-08-26/conformance-auditor/W1-commissioning.md SPEC item 2 (amendment
M-W1-2, CA-D22): a PASS that states any obligation other than ``native_consumer_resolution`` as
PASS must also state ``native_consumer_resolution``, else it is refused with
NATIVE_CONSUMER_EVIDENCE_MISSING. The builder's tests exercise one registration kind. These pin
every kind, so a later narrowing of the rule to some kinds fails here. They also pin that the
native line closes the claim only in state PASS (FAIL or UNKNOWN stay refused). The NOT_APPLICABLE
case is accepted by the merged A4 contract (test_audit_verdict_evidence.py::
test_obligation_lines_parse) and is deliberately not pinned here; it is a CTO question.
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
CLAIMS = [name for name in av.OBLIGATIONS if name != av.NATIVE_CONSUMER_OBLIGATION]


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


def test_every_obligation_kind_but_native_is_a_registration_claim() -> None:
    assert av.NATIVE_CONSUMER_OBLIGATION in av.OBLIGATIONS
    assert len(CLAIMS) == len(av.OBLIGATIONS) - 1 >= 5


@pytest.mark.parametrize("claim", CLAIMS)
def test_each_registration_claim_without_a_native_line_is_refused(claim: str) -> None:
    result = av.parse_comment(_pass(f"Obligation {claim}: PASS — evidence"))
    assert isinstance(result, av.Refusal), claim
    assert result.reason == av.NATIVE_CONSUMER_EVIDENCE_MISSING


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
