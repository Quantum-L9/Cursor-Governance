"""Independent audit of scu-2026-12 lane A2 (Quantum-L9/Cursor-Governance#1530).

A2 spec, Enforcement: "SV listed before hard constraints, or ``after_step`` earlier than a
hard-constraint step" is REJECTED ``ALTERNATIVE_EVALUATION_ORDER``. In the A1 procedure,
``evaluate_preconditions_guarantees_forbidden_uses`` is the step that eliminates on
preconditions, forbidden uses and guarantees, which are three of the four hard constraints
``eliminates_on`` names. At 0baba23f the order check measures ``after_step`` only against the
contract's own ``within_steps``, so a contract that leaves that step out of ``within_steps``
places the Strategic Value comparison before those hard constraints and is accepted.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import architect_mode  # noqa: E402
from projection_mode import ContractError  # noqa: E402


def _contract() -> dict:
    return yaml.safe_load(architect_mode.MODE_CONTRACT.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("within", "after"),
    [
        (["resolve_obligations"], "resolve_obligations"),
        (["resolve_obligations", "find_applicable_patterns"], "find_applicable_patterns"),
    ],
    ids=["after-obligations", "after-find-patterns"],
)
def test_audit_sv_never_precedes_the_precondition_forbidden_guarantee_step(
    within: list[str], after: str
) -> None:
    doc = _contract()
    evaluation = copy.deepcopy(doc["alternative_evaluation"])
    assert set(evaluation["hard_constraints"]["eliminates_on"]) >= {
        "preconditions",
        "forbidden_uses",
        "guarantees",
    }
    evaluation["hard_constraints"]["within_steps"] = within
    evaluation["strategic_value_comparison"]["after_step"] = after
    refs = {entry["ref"] for entry in doc["selection"]["projections"]}
    with pytest.raises(ContractError, match="ALTERNATIVE_EVALUATION_ORDER"):
        architect_mode.check_alternative_evaluation(
            evaluation, doc["pattern_first_consumption"], refs
        )
