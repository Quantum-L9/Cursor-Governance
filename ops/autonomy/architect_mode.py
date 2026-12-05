#!/usr/bin/env python3
"""Architect mode — opt-in, session-bound binding of the architecture and strategic-planning
domain projections.

Binds seven admitted Quantum-L9/.github domain projections (v3.36.0, ADR-033): the required
set of l9.domain-consumer-binding/gar@1 (architecture, governance, evidence-provenance,
contracts-conformance, capabilities-dependencies) plus what
l9.domain-consumer-binding/strategic-planner@1 adds (strategic-value, signals). It is not the
default operating plane and it replaces invoking /l9-global-architect for architectural
context.

Contract: governance/architect-mode/MODE.yaml (`l9.cursor-governance.architect-mode/v1`).
State: <workspace>/.l9/architect-mode/session.json (`l9.architect-mode-session/v1`).
Entrypoint: commands/architect.md. The implementation is ops/autonomy/projection_mode.py.

Pattern-first consumption (`pattern_first_consumption` in the contract): the mode resolves
obligations, then admitted patterns (preconditions, guarantees, forbidden uses), composes them,
names the residual demand, and expresses the architecture as a delta in exactly the output
fields of the `architecture_synthesis` contract carried by the bound
l9.projection/architecture@1 bundle. When ACTIVE it reads that contract from the composed view
and blocks on drift, so the mode never emits a format of its own.

Alternative evaluation (`alternative_evaluation`, lane A2): hard constraints (obligations,
preconditions, forbidden uses, guarantees) eliminate infeasible alternatives first; only the
feasible survivors are compared, qualitatively, through the bound
l9.projection/strategic-value@1. Strategic Value never rescues an eliminated alternative and
never outranks a hard constraint. A contract that orders it otherwise, or that carries anything
numeric, is REJECTED with a named reason.

Commands: on | off | status. Exit codes: 0 ACTIVE or OFF, 3 BLOCKED, 1 REJECTED or STALE.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from projection_mode import (  # noqa: E402
    ADMITTED,
    REPO,
    SESSION_ENVS,
    ContractError,
    ProjectionMode,
    resolve_session_id,
)

SECTION = "pattern_first_consumption"
# The procedure, in order. Each step names the synthesis process steps it performs; together
# they must cover the bound synthesis contract's process exactly once.
PROCEDURE = (
    "resolve_obligations",
    "find_applicable_patterns",
    "evaluate_preconditions_guarantees_forbidden_uses",
    "compose",
    "find_residual_demand",
    "express_delta",
)
DELTA_PARTS = (
    "existing_obligations",
    "selected_patterns",
    "new_domain_meaning",
    "composed_architecture",
)
DRIFT = "PATTERN_SYNTHESIS_CONTRACT_DRIFT"


def _str_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(v, str) and v.strip() for v in value)
        and len(set(value)) == len(value)
    )


def check_pattern_first(section: Any) -> None:
    """Fail closed on a pattern-first section that is malformed, claims authority, or
    declares a delta field outside its own output list."""
    if not isinstance(section, dict):
        raise ContractError(f"{SECTION.upper()}_MALFORMED")
    if section.get("grants_permission") is not False:
        raise ContractError(f"{SECTION.upper()}_MUST_GRANT_NO_PERMISSION")
    for key in ("projection", "source_class", "synthesis_contract"):
        if not isinstance(section.get(key), str) or not section[key].strip():
            raise ContractError(f"{SECTION.upper()}_FIELD_MISSING: {key}")
    authority = section.get("authority")
    if not isinstance(authority, dict) or not all(
        isinstance(authority.get(k), str) and authority[k]
        for k in ("repository", "path", "revision")
    ):
        raise ContractError(f"{SECTION.upper()}_AUTHORITY_UNCITED")
    procedure = section.get("procedure")
    if not isinstance(procedure, list) or [
        s.get("step") if isinstance(s, dict) else None for s in procedure
    ] != list(PROCEDURE):
        raise ContractError(f"{SECTION.upper()}_PROCEDURE_ORDER")
    for step in procedure:
        if not _str_list(step.get("synthesis_process")) or not isinstance(
            step.get("statement"), str
        ):
            raise ContractError(f"{SECTION.upper()}_STEP_MALFORMED: {step['step']}")
    delta = section.get("delta")
    if not isinstance(delta, dict) or not _str_list(delta.get("output")):
        raise ContractError(f"{SECTION.upper()}_DELTA_MALFORMED")
    parts = delta.get("parts")
    if not isinstance(parts, dict) or list(parts) != list(DELTA_PARTS):
        raise ContractError(f"{SECTION.upper()}_DELTA_PARTS")
    mapped: list[str] = []
    for name, fields in parts.items():
        if not _str_list(fields):
            raise ContractError(f"{SECTION.upper()}_DELTA_PART_MALFORMED: {name}")
        mapped.extend(fields)
    # Every part is written only in output fields, and every output field belongs to one part:
    # no part may introduce a field of its own.
    if sorted(mapped) != sorted(delta["output"]):
        raise ContractError(f"{SECTION.upper()}_DELTA_FIELDS_OUTSIDE_OUTPUT")


EVALUATION = "alternative_evaluation"
EVALUATION_ORDER = ("hard_constraints", "strategic_value_comparison")
HARD_CONSTRAINTS = ("obligations", "preconditions", "forbidden_uses", "guarantees")
# The pattern-first step that eliminates on each hard constraint (A1 procedure). The order check
# is measured against these canonical steps, never only against the contract's own within_steps:
# a contract that omits a step must not move Strategic Value ahead of the constraint it checks.
HARD_CONSTRAINT_STEP = {
    "obligations": "resolve_obligations",
    "preconditions": "evaluate_preconditions_guarantees_forbidden_uses",
    "forbidden_uses": "evaluate_preconditions_guarantees_forbidden_uses",
    "guarantees": "evaluate_preconditions_guarantees_forbidden_uses",
}
STRATEGIC_VALUE = "l9.projection/strategic-value@1"
# The bound comparisons section must hold these, or the qualitative comparison has no footing.
COMPARISON_GUARDS = (
    "valuation_does_not_override_mandatory_constraints",
    "output_is_not_authorization",
    "unknown_is_not_zero",
    "compatible_objective_and_units_required",
    "stale_model_or_evidence_invalidates_affected_assessment",
)
# A return of the bound comparisons that is numeric by construction is never a qualitative
# outcome; any key naming a numeric quantity is refused wherever it appears in the section.
NUMERIC_OUTCOMES = frozenset({"portfolio_or_allocation_vector"})
NUMERIC_KEY_WORDS = ("score", "weight", "numeric", "points", "threshold", "rank_value", "utility")
EVALUATION_DRIFT = "ALTERNATIVE_EVALUATION_CONTRACT_DRIFT"


def _numeric_entries(value: Any, path: str = "") -> list[str]:
    """Every numeric value, or key naming a numeric quantity, inside *value*."""
    found: list[str] = []
    if isinstance(value, bool):
        return found
    if isinstance(value, (int, float)):
        return [path or "<value>"]
    if isinstance(value, dict):
        for key, item in value.items():
            where = f"{path}.{key}" if path else str(key)
            if any(word in str(key).lower() for word in NUMERIC_KEY_WORDS):
                found.append(where)
            found.extend(_numeric_entries(item, where))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(_numeric_entries(item, f"{path}[{index}]"))
    return found


def check_alternative_evaluation(
    section: Any, pattern_first: dict[str, Any], selected: set[str]
) -> None:
    """Fail closed unless hard constraints filter first and Strategic Value only orders the
    feasible survivors, qualitatively, from the bound projection, in synthesis output fields."""
    tag = EVALUATION.upper()
    if not isinstance(section, dict):
        raise ContractError(f"{tag}_MALFORMED")
    if section.get("grants_permission") is not False:
        raise ContractError(f"{tag}_MUST_GRANT_NO_PERMISSION")
    numeric = _numeric_entries(section)
    if numeric:
        raise ContractError(f"{tag}_NUMERIC: {', '.join(numeric)}")
    if section.get("order") != list(EVALUATION_ORDER):
        raise ContractError(f"{tag}_ORDER: {section.get('order')}")
    hard = section.get("hard_constraints")
    sv = section.get("strategic_value_comparison")
    if not isinstance(hard, dict) or not isinstance(sv, dict):
        raise ContractError(f"{tag}_MALFORMED")
    if hard.get("eliminates_on") != list(HARD_CONSTRAINTS):
        raise ContractError(f"{tag}_HARD_CONSTRAINTS: {hard.get('eliminates_on')}")
    if hard.get("elimination_reason_required") is not True:
        raise ContractError(f"{tag}_ELIMINATION_REASON_UNRECORDED")
    steps = [step["step"] for step in pattern_first["procedure"]]
    within = hard.get("within_steps")
    after = sv.get("after_step")
    if not _str_list(within) or not set(within) <= set(steps) or after not in steps:
        raise ContractError(f"{tag}_ORDER: steps {within} / {after}")
    # The steps that eliminate are fixed by what eliminates_on names, in procedure order; the
    # contract restates them and may neither omit nor add one.
    canonical = sorted({HARD_CONSTRAINT_STEP[name] for name in HARD_CONSTRAINTS}, key=steps.index)
    if within != canonical:
        raise ContractError(
            f"{tag}_ORDER: within_steps {within} != hard-constraint steps {canonical}"
        )
    # Strategic Value is judged only after the last step that eliminates on a hard constraint.
    if steps.index(after) < max(steps.index(step) for step in canonical):
        raise ContractError(f"{tag}_ORDER: strategic value after {after} precedes {canonical}")
    if (
        sv.get("applies_to") != "feasible_alternatives_only"
        or sv.get("may_admit_eliminated_alternative") is not False
        or sv.get("may_outrank_hard_constraint") is not False
    ):
        raise ContractError(f"{tag}_SV_ADMITS_ELIMINATED")
    if sv.get("source") != STRATEGIC_VALUE or STRATEGIC_VALUE not in selected:
        raise ContractError(f"{tag}_SV_SOURCE: {sv.get('source')}")
    if not all(isinstance(sv.get(k), str) and sv[k] for k in ("source_class", "section")):
        raise ContractError(f"{tag}_SV_SOURCE: source_class/section")
    outcomes = sv.get("outcomes")
    if sv.get("method") != "qualitative" or not _str_list(outcomes):
        raise ContractError(f"{tag}_NUMERIC: method {sv.get('method')}")
    if NUMERIC_OUTCOMES & set(outcomes):
        raise ContractError(f"{tag}_NUMERIC: outcomes {sorted(NUMERIC_OUTCOMES & set(outcomes))}")
    output = set(pattern_first["delta"]["output"])
    for name, part in (("hard_constraints", hard), ("strategic_value_comparison", sv)):
        records = part.get("records_in")
        if not _str_list(records) or not set(records) <= output:
            raise ContractError(f"{tag}_RECORDS_OUTSIDE_OUTPUT: {name} {records}")


def evaluation_view(section: dict[str, Any], composed: Path) -> tuple[dict[str, Any], list[str]]:
    """The bound comparisons section and the drift between it and the declared evaluation."""
    sv = section["strategic_value_comparison"]
    doc = json.loads(composed.read_text(encoding="utf-8"))
    model = (doc.get("payload") or {}).get(sv["source_class"]) or {}
    comparisons = model.get(sv["section"])
    if not isinstance(comparisons, dict):
        return {}, [f"{sv['section']} absent from {sv['source_class']}"]
    drift = [
        f"{guard} is not true" for guard in COMPARISON_GUARDS if comparisons.get(guard) is not True
    ]
    returns = comparisons.get("may_return") or []
    extra = [o for o in sv["outcomes"] if o not in returns]
    if extra:
        drift.append(f"outcomes {extra} not in bound may_return {returns}")
    view = {
        "source": sv["source"],
        "source_class": sv["source_class"],
        "section": sv["section"],
        "composed_view": str(composed),
        "composition_digest": doc.get("composition_digest"),
        "order": section["order"],
        "comparisons": comparisons,
    }
    return view, drift


def _composed_view(report: dict[str, Any], ref: str) -> Path | None:
    for item in report.get("load", []):
        if item.get("ref") == ref and item.get("composed_view"):
            return Path(item["composed_view"])
    return None


def effective_view(section: dict[str, Any], composed: Path) -> tuple[dict[str, Any], list[str]]:
    """The bound synthesis contract and the drift between it and the declared procedure."""
    doc = json.loads(composed.read_text(encoding="utf-8"))
    source = (doc.get("payload") or {}).get(section["source_class"]) or {}
    synthesis = source.get(section["synthesis_contract"])
    drift: list[str] = []
    if not isinstance(synthesis, dict):
        return {}, [f"{section['synthesis_contract']} absent from {section['source_class']}"]
    output = synthesis.get("output")
    if output != section["delta"]["output"]:
        drift.append(f"delta.output {section['delta']['output']} != bound output {output}")
    covered = [p for step in section["procedure"] for p in step["synthesis_process"]]
    process = synthesis.get("process") or []
    if sorted(covered) != sorted(process) or len(set(covered)) != len(covered):
        drift.append(f"procedure covers {covered}, bound process is {process}")
    component = next(
        (c for c in doc.get("components", []) if c.get("source_class") == section["source_class"]),
        {},
    )
    view = {
        "projection": section["projection"],
        "source_class": section["source_class"],
        "composed_view": str(composed),
        "composition_digest": doc.get("composition_digest"),
        "projection_ref": component.get("projection_ref"),
        "projection_digest": component.get("projection_digest"),
        "authority": section["authority"],
        "synthesis_contract": section["synthesis_contract"],
        "synthesis": synthesis,
    }
    return view, drift


@dataclass(frozen=True)
class ArchitectMode(ProjectionMode):
    """Architect mode: the generic projection mode plus pattern-first consumption."""

    def load_contract(self, path: Path | None = None) -> dict[str, Any]:
        doc = super().load_contract(path)
        if SECTION not in doc:
            raise ContractError(f"{SECTION.upper()}_ABSENT")
        section = doc[SECTION]
        check_pattern_first(section)
        refs = {e["ref"] for e in doc["selection"]["projections"]}
        if section["projection"] not in refs:
            raise ContractError(f"{SECTION.upper()}_PROJECTION_NOT_SELECTED")
        if EVALUATION not in doc:
            raise ContractError(f"{EVALUATION.upper()}_ABSENT")
        check_alternative_evaluation(doc[EVALUATION], section, refs)
        return doc

    def evaluate(self, workspace: Path, **kwargs: Any) -> dict[str, Any]:
        report = super().evaluate(workspace, **kwargs)
        if report.get("mode") == "REJECTED":
            return report
        contract = self.load_contract(kwargs.get("contract_path"))
        section = contract[SECTION]
        # The procedure is behavior, not projection semantics: it is emitted whenever the
        # contract loads. Its effective view is read only from an admitted composed view.
        report[SECTION] = section
        report[EVALUATION] = contract[EVALUATION]
        if report.get("mode") != "ACTIVE":
            return report
        composed = _composed_view(report, section["projection"])
        if composed is None:
            drift = [f"{section['projection']} composed view not loaded"]
            view: dict[str, Any] = {}
        else:
            view, drift = effective_view(section, composed)
        if drift:
            blocker = {
                "ref": section["projection"],
                "required": True,
                "status": DRIFT,
                "reason": "; ".join(drift),
            }
            return {**report, "mode": "BLOCKED", "blockers": [blocker], "load": []}
        report["pattern_first_effective_view"] = view
        evaluation = contract[EVALUATION]
        sv_composed = _composed_view(report, evaluation["strategic_value_comparison"]["source"])
        if sv_composed is None:
            sv_drift = [f"{STRATEGIC_VALUE} composed view not loaded"]
            sv_view: dict[str, Any] = {}
        else:
            sv_view, sv_drift = evaluation_view(evaluation, sv_composed)
        if sv_drift:
            blocker = {
                "ref": STRATEGIC_VALUE,
                "required": True,
                "status": EVALUATION_DRIFT,
                "reason": "; ".join(sv_drift),
            }
            report.pop("pattern_first_effective_view")
            return {**report, "mode": "BLOCKED", "blockers": [blocker], "load": []}
        report["alternative_evaluation_effective_view"] = sv_view
        return report


MODE = ArchitectMode("architect")
MODE_CONTRACT = MODE.contract
STATE_REL = MODE.state_rel
load_contract = MODE.load_contract
evaluate = MODE.evaluate
request = MODE.request
release = MODE.release
state_path = MODE.state_path
main = MODE.main

__all__ = [
    "ADMITTED",
    "DELTA_PARTS",
    "DRIFT",
    "EVALUATION",
    "EVALUATION_DRIFT",
    "PROCEDURE",
    "SECTION",
    "ArchitectMode",
    "check_alternative_evaluation",
    "check_pattern_first",
    "effective_view",
    "evaluation_view",
    "MODE",
    "MODE_CONTRACT",
    "REPO",
    "SESSION_ENVS",
    "STATE_REL",
    "ContractError",
    "evaluate",
    "load_contract",
    "main",
    "release",
    "request",
    "resolve_session_id",
    "state_path",
]

if __name__ == "__main__":
    sys.exit(main())
