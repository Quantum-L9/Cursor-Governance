"""Independent audit of scu-2026-12 lane V1a (Quantum-L9/Cursor-Governance#1532).

At 7605d368, ``planner_mode.appraise`` iterates ``evidence`` and ``quantities`` without checking
that they are lists. A scalar string is therefore read character by character:

* ``evidence: "see doc"`` becomes six one-character evidence items, and the answer is accepted
  as evidenced. The appraisal record misstates its evidence (L9-EVIDENCE-001, L9-UNKNOWN-001).
* ``quantities: "recovered_agent_time founder_attention"`` names two quantities the contract
  declares non-equivalent. It bypasses ``APPRAISAL_NON_EQUIVALENT_QUANTITIES_COMBINED`` and the
  quantities are silently dropped (V1a objective: never treated as equivalent).

A malformed answer has to be refused (AppraisalError), as the module already does for other
malformed shapes. It must never be coerced into an accepted record.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import planner_mode  # noqa: E402


def _section() -> dict:
    return planner_mode.check_appraisal(planner_mode.MODE.load_contract())


def test_audit_scalar_evidence_is_never_split_into_characters() -> None:
    answers = {"objective": {"answer": "advances X", "status": "observed", "evidence": "see doc"}}
    try:
        record = planner_mode.appraise(answers, _section())
    except planner_mode.AppraisalError:
        return
    evidence = record["answers"]["objective"]
    assert evidence == planner_mode.UNKNOWN or evidence["evidence"] == ["see doc"], evidence


def test_audit_scalar_quantities_cannot_combine_non_equivalent_quantities() -> None:
    answers = {
        "objective": {
            "answer": "saves time and attention",
            "status": "observed",
            "evidence": ["doc"],
            "quantities": "recovered_agent_time founder_attention",
        }
    }
    with pytest.raises(planner_mode.AppraisalError):
        planner_mode.appraise(answers, _section())
