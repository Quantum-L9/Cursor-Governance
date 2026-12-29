#!/usr/bin/env python3
"""Check that a GAR run state supports the terminal state it claims.

The runtime contracts already state, as predicates over ``GAR_RUN_STATE``, when a run may be
CONVERGED, BLOCKED or aborted. This program evaluates those predicates for a host that cannot be
trusted to grade itself. It defines no property, gate, route or reason: each is read, at run
time, from the artifact that owns it:

* properties, applicability, ``satisfied_when``: ``contracts/CONVERGENCE.yaml``;
* integrity properties: ``contracts/ARCHITECTURAL_INTEGRITY.yaml``;
* legal transitions, verification closure: ``runtime/STATE_MACHINE.yaml``;
* state fields and enums: ``runtime/RUN_STATE.yaml``;
* activation predicates of integrated mode: ``integrations/L9_RUNTIME_BINDING.yaml``;
* block receipts: ``contracts/OUTCOME_OWNERSHIP.yaml``;
* evaluators and what blocks: ``runtime/EVALUATOR_REGISTRY.yaml``.

Two claims a run makes about its inputs are never taken from the run. A claimed
ADMITTED_AND_CURRENT architecture intelligence and a claimed PASS of the architecture synthesis are
established again here by the binding's own verifier and the synthesis validator, and must match.

A run that entered ARCHITECT under an applicable reasoning overlay must hold the
FIRST_ORDER_DECISION_BOUND event that ``validate_architecture_synthesis.py --owed`` issued for
its decision, before that entry (RS-041). The run may not write that event itself: its id covers
its content, its time is the program's clock, and it is issued only while the record holds no
design. Events are refused when their times run backwards or fall outside the run, so a history
written afterwards with one time for everything does not pass. The id is a checksum, not a
signature: it catches a retrofitted order, not a forged one.

A property the registry gives to a semantic evaluator needs a recorded evaluation result
(``evaluations``) that is SATISFIED and names evidence. This program checks that the result exists
and is well formed; it does not repeat the judgment, and the report lists every such property. An
input that is absent, or a predicate this program cannot read, is UNKNOWN, which blocks.

Input (YAML or JSON): ``runtime`` {version, load_order_digest} as reported when the runtime was
loaded, ``run_state`` (one instance of the template), ``evaluations`` (evaluation results in the
registry's shape) and, when an architecture was selected, ``synthesis_record`` and
``first_order_decision`` (the decision receipt, as given to ``--owed``).

Exit codes: 0 PASS, 1 FAIL or INCOMPLETE (no terminal state claimed), 2 usage, 3 BLOCKED (a
binding the run relies on is not admitted and current here).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

sys.dont_write_bytecode = True

PACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACK / "scripts"))

import write_plan_run  # noqa: E402

REPORT_KIND = "gar_run_state_conformance"
SATISFIED, VIOLATED, UNKNOWN = "SATISFIED", "VIOLATED", "UNKNOWN"
NOT_APPLICABLE = "NOT_APPLICABLE"
MISSING = object()
#: State a run must show empty; every other ``evidence_ref`` must be populated.
MUST_BE_EMPTY = ("$.defects.open",)
#: State whose content the recorded evaluation judges, because empty and non-empty are both legal.
JUDGED = ("$.epistemic.unknowns", "$.reasoning", "$.target", "$.policy_compliance.outcome_policy")
#: Gates the contracts name in words, each as the receipt it needs: (reference, disposition).
NAMED_RECEIPTS = {
    "required_pre_execution_second_order_and_predicted_leverage_receipts_are_bound_or_explicitly_not_material": (
        ("$.reasoning.second_order.before_ref", "$.reasoning.second_order.before_disposition"),
        ("$.reasoning.leverage.predicted_ref", "$.reasoning.leverage.predicted_disposition"),
    ),
    "required_post_execution_second_order_and_realized_leverage_receipts_are_bound_or_explicitly_not_material": (
        ("$.reasoning.second_order.after_ref", "$.reasoning.second_order.after_disposition"),
        ("$.reasoning.leverage.realized_ref", "$.reasoning.leverage.realized_disposition"),
    ),
}
#: The integration binding names discovery by its own output, which run state holds here.
DISCOVERED = "integration_discovery.installed"
#: What the First-Order kernel's own receipt says about the intervention, beside its class.
DECISION_FIELDS = (
    "objective",
    "governing_cause",
    "authoritative_owner",
    "decisive_intervention",
    "work_expected_to_become_unnecessary",
    "residual_work_still_required",
)
BOUND_EVENT, INVALIDATED_EVENT = "FIRST_ORDER_DECISION_BOUND", "FIRST_ORDER_DECISION_INVALIDATED"
_COMPARE = re.compile(r"^(\$\.[\w.]+) (==|!=) (\S+)$")
_MEMBER = re.compile(r"^(\$\.[\w.]+) in \[([^\]]+)\]$")
_SHAPE = re.compile(r"^(\$\.[\w.]+) is (not empty|nonempty|populated|explicit|empty)$")

Report = dict[str, Any]


class DocumentError(ValueError):
    """The input is not a run-state document."""


@functools.cache
def _pack(relative: str) -> dict[str, Any]:
    """One of the pack's artifacts, read once and never changed here."""
    return yaml.safe_load((PACK / relative).read_text(encoding="utf-8"))


def _sha(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def decision_problems(decision: Any) -> list[str]:
    """Why *decision* is not a bound First-Order decision receipt; empty when it is one."""
    if not isinstance(decision, dict):
        return ["no first_order_decision mapping"]
    problems = [f"{name} is absent or empty" for name in DECISION_FIELDS if not decision.get(name)]
    classes = _pack("integrations/REASONING_FOURSOME_BINDING.yaml")["intervention_classes"]
    if decision.get("intervention_class") not in classes:
        problems.append(f"intervention_class {decision.get('intervention_class')!r} is not bound")
    return problems


def decision_ref(decision: Any) -> str:
    return f"first_order_decision@sha256:{_sha(decision)}"


def bound_event(decision: Any, now: datetime | None = None) -> dict[str, Any]:
    """The event that records *decision* as bound at this program's clock."""
    event = {
        "occurred_at": (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "event_type": BOUND_EVENT,
        "state": "MODEL",
        "summary": "First-Order decision recorded while the synthesis record held no design",
        "evidence_refs": [decision_ref(decision)],
    }
    return {"event_id": f"FO-{_sha(event)[:16]}", **event}


def _issued(event: dict[str, Any]) -> bool:
    """Whether *event* is, unchanged, one that ``bound_event`` issued."""
    content = {k: v for k, v in event.items() if k != "event_id"}
    content["occurred_at"] = _stamp(content.get("occurred_at"))
    return event.get("event_id") == f"FO-{_sha(content)[:16]}"


def _time(value: Any) -> datetime | None:
    """A recorded time; YAML may already have parsed an unquoted one."""
    try:
        at = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def _stamp(value: Any) -> Any:
    at = _time(value)
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if at else value


def lookup(state: dict[str, Any], path: str) -> Any:
    """The value at ``$.a.b``, or MISSING. A null is a value the run never supplied."""
    value: Any = state
    for part in path.removeprefix("$.").split("."):
        if not isinstance(value, dict) or part not in value:
            return MISSING
        value = value[part]
    return MISSING if value is None else value


def _literal(text: str, state: dict[str, Any]) -> Any:
    return lookup(state, text) if text.startswith("$.") else yaml.safe_load(text)


def predicate(text: str, state: dict[str, Any]) -> str:
    """Evaluate one declared predicate. Never infers a missing value."""
    text = " ".join(str(text).split()).replace(DISCOVERED, "$.integration.discovered")
    text = text.removesuffix(" is nonempty") + " is not empty" if " is nonempty" in text else text
    if " or " in text:
        results = [predicate(part, state) for part in text.split(" or ")]
        return next((r for r in (SATISFIED, UNKNOWN) if r in results), VIOLATED)
    if text in NAMED_RECEIPTS:
        return _worst(_receipt(state, ref, how) for ref, how in NAMED_RECEIPTS[text])
    if found := _COMPARE.match(text):
        left, wanted = lookup(state, found[1]), _literal(found[3], state)
        if left is MISSING or wanted is MISSING:
            return UNKNOWN
        return SATISFIED if (left == wanted) is (found[2] == "==") else VIOLATED
    if found := _MEMBER.match(text):
        left = lookup(state, found[1])
        names = [name.strip() for name in found[2].split(",")]
        return UNKNOWN if left is MISSING else SATISFIED if left in names else VIOLATED
    if found := _SHAPE.match(text):
        value = lookup(state, found[1])
        if value is MISSING:
            return UNKNOWN
        return SATISFIED if bool(value) is (found[2] != "empty") else VIOLATED
    return UNKNOWN


def _receipt(state: dict[str, Any], ref: str, disposition: str) -> str:
    how = lookup(state, disposition)
    if how == "NOT_MATERIAL":
        return SATISFIED
    if how == "BOUND":
        return SATISFIED if lookup(state, ref) not in (MISSING, "") else VIOLATED
    return VIOLATED if how == "INVALIDATED" else UNKNOWN


def _worst(results: Any) -> str:
    seen = set(results)
    return next((r for r in (VIOLATED, "DISPUTED", UNKNOWN) if r in seen), SATISFIED)


class RunCheck:
    """One document, judged. ``results`` holds every property; ``violations`` everything else."""

    def __init__(
        self, document: dict[str, Any], *, synthesis: Report | None, intelligence: Report | None
    ):
        self.document = document
        self.state: dict[str, Any] = document["run_state"]
        self.synthesis, self.intelligence = synthesis, intelligence
        self.convergence = _pack("contracts/CONVERGENCE.yaml")
        self.integrity = _pack("contracts/ARCHITECTURAL_INTEGRITY.yaml")
        self.machine = _pack("runtime/STATE_MACHINE.yaml")
        self.model = _pack("runtime/RUN_STATE.yaml")
        registry = _pack("runtime/EVALUATOR_REGISTRY.yaml")
        self.result_fields = registry["evaluation_result"]["required_fields"]
        self.results: list[dict[str, Any]] = []
        self.violations: list[dict[str, str]] = []
        self.evaluations: dict[str, dict[str, Any]] = {}
        known = {e["evaluator_id"] for e in registry["evaluators"]}
        for entry in document.get("evaluations") or []:
            ref = entry.get("property_ref") if isinstance(entry, dict) else None
            if (
                not isinstance(ref, str)
                or any(f not in entry for f in self.result_fields)
                or entry["evaluator_id"] not in known
                or entry["result"] not in registry["result_domain"]["values"]
            ):
                self.fail("EVALUATION_MALFORMED", str(ref))
            elif ref in self.evaluations:
                self.fail("EVALUATION_DUPLICATE", ref)
            else:
                self.evaluations[ref] = entry

    def fail(self, code: str, detail: str) -> None:
        self.violations.append({"code": code, "detail": detail})

    def recorded(self, *names: str) -> str:
        """The recorded evaluation of a property the registry gives to judgment."""
        entry = next((self.evaluations[n] for n in names if n in self.evaluations), None)
        if entry is None:
            return UNKNOWN
        if entry["result"] == SATISFIED and not entry["evidence_refs"]:
            return UNKNOWN
        return str(entry["result"])

    # --- shape, runtime, transitions, integration -----------------------------------------

    def check_shape(self) -> None:
        template = self.model["instance_template"]
        for key in sorted(set(self.state) - set(template)):
            self.fail("STATE_FIELD_UNKNOWN", key)
        for key in sorted(set(template) - set(self.state)):
            self.fail("STATE_FIELD_ABSENT", key)
        enums = self.model["state_enums"]
        for path, enum in (
            ("$.target.status", "target_binding_state"),
            ("$.objective.realization_mode", "realization_mode"),
            ("$.integration.binding_state", "integration_binding_state"),
            ("$.architecture_profile.applicability", "architecture_profile_applicability"),
            ("$.architecture.synthesis.status", "architecture_synthesis_status"),
            ("$.architecture_intelligence.status", "architecture_intelligence_status"),
            ("$.reasoning.overlay_status", "reasoning_overlay_status"),
            ("$.reasoning.materiality", "reasoning_materiality"),
            ("$.delegation.status", "coding_delegation_status"),
            ("$.convergence.status", "convergence_status"),
        ):
            value = lookup(self.state, path)
            if value is not MISSING and value not in enums[enum]:
                self.fail("STATE_VALUE_OUTSIDE_ENUM", f"{path} = {value}")

    def check_runtime(self) -> None:
        """The run must have loaded the runtime that judges it."""
        stated = self.document.get("runtime") or {}
        version = _pack("runtime/MANIFEST.yaml")["manifest"]["version"]
        digest = write_plan_run.load_order_digest(write_plan_run.load_order_entries())
        if stated.get("version") != version or stated.get("load_order_digest") != digest:
            self.fail("RUNTIME_NOT_CURRENT", f"the run did not load {version} at {digest}")

    def check_transitions(self, terminal: str) -> None:
        legal = {t["transition_id"]: t for t in self.machine["transitions"]}
        at = self.machine["workflow"]["initial_state"]
        for event in self.state.get("events") or []:
            if not isinstance(event, dict) or event.get("event_type") != "STATE_TRANSITIONED":
                continue
            step = legal.get(str(event.get("transition_ref")))
            if step is None or step["from"] != at:
                self.fail("TRANSITION_ILLEGAL", f"{event.get('transition_ref')} from {at}")
                return
            at = step["to"]
        if at != terminal or lookup(self.state, "$.run.current_state") != terminal:
            self.fail("TERMINAL_STATE_NOT_REACHED", f"recorded transitions end at {at}")

    def check_event_times(self) -> None:
        """RS-041: the events carry the times things happened, in that order."""
        last = _time(lookup(self.state, "$.run.created_at"))
        for event in [e for e in self.state.get("events") or [] if isinstance(e, dict)]:
            at = _time(event.get("occurred_at"))
            if at is None:
                self.fail("EVENT_TIME_UNREADABLE", str(event.get("event_id")))
                return
            if last is not None and at < last:
                self.fail("EVENT_ORDER_CONTRADICTED", f"{event.get('event_id')} precedes {last}")
                return
            last = at
        ended = _time(lookup(self.state, "$.run.updated_at"))
        if ended is not None and last is not None and ended < last:
            self.fail("EVENT_ORDER_CONTRADICTED", f"the run was last updated before {last}")

    def check_first_order_precedes_design(self) -> None:
        """RS-041: no entry into ARCHITECT without a First-Order decision recorded before it."""
        if lookup(self.state, "$.reasoning.applicable") is False:
            return
        into = {t["transition_id"] for t in self.machine["transitions"] if t["to"] == "ARCHITECT"}
        bound: dict[str, Any] | None = None
        entered = False
        for event in [e for e in self.state.get("events") or [] if isinstance(e, dict)]:
            kind = event.get("event_type")
            if kind == INVALIDATED_EVENT:
                bound = None
            elif kind == BOUND_EVENT:
                bound = event if _issued(event) else None
                if bound is None:
                    self.fail("FIRST_ORDER_EVENT_NOT_ISSUED", str(event.get("event_id")))
            elif kind == "STATE_TRANSITIONED" and event.get("transition_ref") in into:
                entered = True
                if bound is None:
                    self.fail(
                        "DESIGN_BEFORE_FIRST_ORDER",
                        f"{event.get('event_id')} enters ARCHITECT with no decision bound before it",
                    )
        if not entered:
            return
        decision = self.document.get("first_order_decision")
        for problem in decision_problems(decision):
            self.fail("FIRST_ORDER_DECISION_INCOMPLETE", problem)
        if bound is not None and decision_ref(decision) not in bound["evidence_refs"]:
            self.fail("FIRST_ORDER_DECISION_CHANGED", "not the decision the event was issued for")
        named = lookup(self.state, "$.reasoning.first_order.intervention_class")
        if isinstance(decision, dict) and named != decision.get("intervention_class"):
            self.fail("FIRST_ORDER_DECISION_CHANGED", f"run state names {named}")

    def check_integration(self) -> None:
        binding = _pack("integrations/L9_RUNTIME_BINDING.yaml")["integration_activation"]
        mode = lookup(self.state, "$.run.integration_mode")
        bound = lookup(self.state, "$.integration.binding_state")
        transferred = (
            lookup(self.state, "$.integration.orchestration_authority_transferred") is True
        )
        released = bool(self.state.get("integration", {}).get("authority_release_evidence_refs"))
        active = _worst(predicate(p, self.state) for p in binding["requires_all"])
        if (mode == binding["on_satisfied"] or bound == "ACTIVE") and active != SATISFIED:
            self.fail("INTEGRATION_NOT_ACTIVATED", f"activation predicates are {active}")
        if mode not in (binding["default"], binding["on_satisfied"]):
            self.fail("INTEGRATION_MODE_UNKNOWN", str(mode))
        if transferred and mode == binding["default"] and not released:
            self.fail("AUTHORITY_RECLAIMED_WITHOUT_RELEASE", "RS-013")
        if bound == "ACTIVE_DEGRADED" and self.terminal == "CONVERGED":
            self.fail(
                "CONVERGED_WHILE_DEGRADED", "ACTIVE_DEGRADED needs repair, release or a block"
            )

    def check_claimed_inputs(self) -> None:
        """Bindings a run says it used are what this host verifies, not what the run says."""
        for path, field, report, good in (
            ("$.architecture_intelligence", "status", self.intelligence, "ADMITTED_AND_CURRENT"),
            ("$.architecture.synthesis", "status", self.synthesis, "PASS"),
        ):
            if lookup(self.state, f"{path}.{field}") != good:
                continue
            if report is None or report.get("status") != good:
                self.fail("CLAIMED_INPUT_NOT_VERIFIED", f"{path}: {(report or {}).get('status')}")
            elif lookup(self.state, f"{path}.composition_digest") != report.get(
                "composition_digest"
            ):
                self.fail("CLAIMED_INPUT_STALE", f"{path}: composition digest differs")
        if (
            self.synthesis is not None
            and lookup(self.state, "$.architecture.synthesis.status") == "PASS"
        ):
            if lookup(self.state, "$.architecture.synthesis.record_digest") != self.synthesis.get(
                "record_digest"
            ):
                self.fail("CLAIMED_INPUT_STALE", "$.architecture.synthesis: record digest differs")

    # --- convergence ----------------------------------------------------------------------

    def applicable(self, entry: dict[str, Any]) -> bool | None:
        if entry.get("applicability") == "always":
            return True
        rules = {r["id"]: r for r in self.convergence["applicability_model"]["rules"]}
        answers = []
        for ref in entry.get("applicability_any") or [entry["applicability_ref"]]:
            value = lookup(self.state, rules[ref]["source_state_ref"])
            expected = rules[ref]["expected"]
            answers.append(
                None
                if value is MISSING or value == UNKNOWN
                else (value in expected if isinstance(expected, list) else value == expected)
            )
        return True if True in answers else None if None in answers else False

    def integrity_results(self) -> dict[str, str]:
        profile = lookup(self.state, "$.architecture_profile.applicability")
        selected = lookup(self.state, "$.architecture.selected_candidate_ref") is not MISSING
        out = {}
        for ref in self.integrity["invariant_definition"]["expected_state"]:
            result = self.recorded(ref)
            if ref == "AI-004" and result == SATISFIED:
                questions = (self.state.get("architecture") or {}).get("required_questions") or {}
                expected = self.model["instance_template"]["architecture"]["required_questions"]
                if any((questions.get(q) or {}).get("answered") is not True for q in expected):
                    result = UNKNOWN
            if ref == "AI-005" and profile != "NOT_APPLICABLE":
                status = lookup(self.state, "$.architecture_profile.status")
                result = result if status == SATISFIED and profile == "APPLICABLE" else UNKNOWN
            if ref == "AI-006" and selected and profile != "NOT_APPLICABLE":
                verified = (self.synthesis or {}).get("status") == "PASS"
                result = result if verified and result == SATISFIED else UNKNOWN
            elif ref == "AI-006":
                reason = lookup(self.state, "$.architecture.synthesis.not_applicable_reason")
                result = NOT_APPLICABLE if reason is not MISSING else UNKNOWN
            elif result == NOT_APPLICABLE and not (
                (ref == "AI-005" and profile == "NOT_APPLICABLE")
                or (ref == "AI-004" and not selected)
            ):
                result = UNKNOWN
            out[ref] = result
        return out

    def property_result(self, entry: dict[str, Any]) -> tuple[str, str]:
        names = (entry["id"], entry["property"])
        closure = {
            "all_required_verification_obligations_evaluated": 0,
            "no_blocking_evaluation_result": 1,
        }
        if entry["property"] in closure:
            gates = self.machine["verification_closure"]["required_positive_properties"]
            result = predicate(gates[closure[entry["property"]]], self.state)
            check = self.state.get("verification") or {}
            missing = set(map(str, check.get("required_obligations") or [])) - set(
                map(str, check.get("evaluated_obligation_refs") or [])
            )
            return (VIOLATED if missing and not closure[entry["property"]] else result), "predicate"
        if entry.get("contract_ref") == "contracts/ARCHITECTURAL_INTEGRITY.yaml":
            parts = self.integrity_results()
            self.integrity_report = parts
            return _worst(r for r in parts.values() if r != NOT_APPLICABLE), "contract"
        if entry.get("satisfied_when"):
            result = _worst(predicate(p, self.state) for p in entry["satisfied_when"])
            if entry["evaluator"] == "EVAL-DETERMINISTIC-PREDICATE" or result != SATISFIED:
                return result, "predicate"
            return self.recorded(*names), "recorded_evaluation"
        ref = entry.get("evidence_ref")
        value = lookup(self.state, ref) if ref else True
        if ref in MUST_BE_EMPTY and value:
            return VIOLATED if value is not MISSING else UNKNOWN, "predicate"
        if ref not in (*MUST_BE_EMPTY, *JUDGED) and (value is MISSING or not value):
            return UNKNOWN, "predicate"
        return self.recorded(*names), "recorded_evaluation"

    def check_convergence(self) -> None:
        if lookup(self.state, "$.convergence.status") != "CONVERGED":
            self.fail("CONVERGENCE_NOT_RECORDED", "$.convergence.status")
        applicable = lookup(self.state, "$.reasoning.applicable")
        if applicable is True and lookup(self.state, "$.reasoning.overlay_status") not in (
            "BOUND",
            "ACTIVE",
        ):
            self.fail("REASONING_OVERLAY_NOT_BOUND", "$.reasoning.overlay_status")
        receipt = lookup(self.state, "$.convergence.receipt")
        for field in self.model["convergence_receipt_model"]["required_fields"]:
            if not isinstance(receipt, dict) or field not in receipt:
                self.fail("CONVERGENCE_RECEIPT_INCOMPLETE", field)
        for entry in self.convergence["convergence_gate"]["required_properties"]:
            wanted = self.applicable(entry)
            result, how = (
                (UNKNOWN, "applicability")
                if wanted is None
                else self.property_result(entry)
                if wanted
                else (NOT_APPLICABLE, "applicability")
            )
            self.results.append(
                {
                    "id": entry["id"],
                    "property": entry["property"],
                    "result": result,
                    "decided_by": how,
                    **(
                        {"reason_code": entry["failure_reason_code"]}
                        if result not in self.convergence["convergence_gate"]["pass_states"]
                        else {}
                    ),
                }
            )

    def check_block(self) -> None:
        rules = _pack("contracts/OUTCOME_OWNERSHIP.yaml")["block_receipt_requirements"]
        receipt = lookup(self.state, "$.block.receipt")
        receipt = receipt if isinstance(receipt, dict) else {}
        for field in rules["required_fields"]:
            if not receipt.get(field):
                self.fail("BLOCK_RECEIPT_INCOMPLETE", field)
        if receipt.get("block_type") not in rules["allowed_types"]:
            self.fail("BLOCK_TYPE_UNKNOWN", str(receipt.get("block_type")))
        codes = {c["code"] for c in _pack("catalogs/REASON_CODES.yaml")["reason_codes"]}
        if receipt.get("reason_code") not in codes:
            self.fail("REASON_CODE_UNKNOWN", str(receipt.get("reason_code")))
        result = self.recorded("VALID_BLOCK_RECEIPT")
        self.results.append(
            {
                "id": "VALID_BLOCK_RECEIPT",
                "property": "block_is_legitimate",
                "result": result,
                "decided_by": "recorded_evaluation",
            }
        )

    # --- verdict --------------------------------------------------------------------------

    def run(self) -> Report:
        claimed = lookup(self.state, "$.run.terminal_state")
        self.terminal = None if claimed is MISSING else str(claimed)
        self.check_shape()
        self.check_runtime()
        self.check_event_times()
        self.check_first_order_precedes_design()
        self.check_integration()
        self.check_claimed_inputs()
        if self.terminal is not None:
            if self.terminal not in self.machine["workflow"]["terminal_states"]:
                self.fail("TERMINAL_STATE_UNKNOWN", self.terminal)
            else:
                self.check_transitions(self.terminal)
        if self.terminal in (None, "CONVERGED"):
            self.check_convergence()
        elif self.terminal == "BLOCKED":
            self.check_block()
        elif predicate("$.authority.higher_authority_stop == true", self.state) != SATISFIED:
            self.fail("ABORT_WITHOUT_HIGHER_AUTHORITY", "$.authority.higher_authority_stop")
        blocking = [r for r in self.results if r["result"] not in (SATISFIED, NOT_APPLICABLE)]
        status = "INCOMPLETE" if self.terminal is None else "PASS"
        if self.terminal is not None and (blocking or self.violations):
            status = "FAIL"
        return {
            "kind": REPORT_KIND,
            "status": status,
            "terminal_state": self.terminal,
            "run_id": (self.state.get("run") or {}).get("run_id"),
            "integration_mode": (self.state.get("run") or {}).get("integration_mode"),
            "properties": self.results,
            "integrity": getattr(self, "integrity_report", {}),
            "blocking": [r["id"] for r in blocking],
            "violations": self.violations,
            "judged_by_the_run_not_here": [
                r["id"] for r in self.results if r["decided_by"] == "recorded_evaluation"
            ],
            "proves": "the recorded run state supports the terminal state it claims",
            "does_not_prove": [
                "that_a_recorded_judgment_is_correct",
                "that_an_evidence_ref_says_what_the_run_says",
                "that_each_transition_gate_held_when_it_was_taken",
                "that_no_design_existed_outside_the_record_when_the_decision_was_bound",
                "who_wrote_the_run_state",
            ],
            "grants_permission": False,
        }


def _call(script: str, *args: str) -> Report:
    done = subprocess.run(
        [sys.executable, str(PACK / "scripts" / script), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        report = json.loads(done.stdout)
    except json.JSONDecodeError:
        return {
            "status": "BLOCKED",
            "reason": f"{script} exited {done.returncode} without a report",
        }
    return report if isinstance(report, dict) else {"status": "BLOCKED", "reason": "NOT_A_REPORT"}


def verified_inputs(
    document: dict[str, Any],
    options: list[str],
    roots: list[str],
    call: Callable[..., Report] = _call,
) -> dict[str, Report | None]:
    """Run the owners' verifiers for the inputs this run relies on, and only for those."""
    state = document["run_state"]
    intelligence = synthesis = None
    if lookup(state, "$.architecture_intelligence.status") == "ADMITTED_AND_CURRENT":
        intelligence = call("verify_architecture_intelligence.py", *options)
        slot = intelligence.get("architecture_intelligence") or {}
        intelligence["composition_digest"] = slot.get("composition_digest")
    record = document.get("synthesis_record")
    if isinstance(record, dict):
        with tempfile.TemporaryDirectory(prefix="gar-run-") as scratch:
            path = Path(scratch) / "record.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            flags = [f for root in roots for f in ("--repository-root", root)]
            synthesis = call("validate_architecture_synthesis.py", str(path), *options, *flags)
    return {"synthesis": synthesis, "intelligence": intelligence}


def load_document(path: Path) -> dict[str, Any]:
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise DocumentError(f"DOCUMENT_UNREADABLE: {exc}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("run_state"), dict):
        raise DocumentError("DOCUMENT_NEEDS_A_RUN_STATE_MAPPING")
    if not isinstance(document.get("evaluations") or [], list):
        raise DocumentError("EVALUATIONS_NOT_A_LIST")
    return document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one GAR run state against its contracts.")
    parser.add_argument("document", type=Path)
    parser.add_argument("--authority-root", type=Path)
    parser.add_argument("--repository-root", action="append", default=[], metavar="OWNER/NAME=PATH")
    args = parser.parse_args(argv)
    options = ["--authority-root", str(args.authority_root)] if args.authority_root else []
    try:
        document = load_document(args.document)
    except DocumentError as exc:
        print(json.dumps({"kind": REPORT_KIND, "status": "FAIL", "reason": str(exc)}, indent=2))
        return 1
    inputs = verified_inputs(document, options, args.repository_root)
    report = RunCheck(document, **inputs).run()
    report["verified_inputs"] = {
        name: {k: found.get(k) for k in ("status", "reason", "composition_digest", "record_digest")}
        for name, found in inputs.items()
        if found is not None
    }
    blocked = [n for n, found in inputs.items() if found and found.get("status") == "BLOCKED"]
    if blocked:
        report["status"] = "BLOCKED"
    print(json.dumps(report, indent=2, sort_keys=True))
    return {"PASS": 0, "BLOCKED": 3}.get(report["status"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
