"""A run may claim a terminal state only when its recorded state supports it.

The two bindings a run can claim (architecture intelligence, architecture synthesis) are stubbed
here as reports; ``test_claimed_bindings_are_established_by_their_owners`` proves that the real
program asks their owners instead of the run.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills/l9-global-architect"
SCRIPT = PACK / "scripts/validate_run_state.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("validate_run_state", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


v = _load()
DIGEST = "sha256:" + "a" * 64
RECORD = "sha256:" + "b" * 64
SYNTHESIS = {"status": "PASS", "composition_digest": DIGEST, "record_digest": RECORD}
INTELLIGENCE = {"status": "ADMITTED_AND_CURRENT", "composition_digest": DIGEST}
PATH = ("T-001", "T-002", "T-006", "T-012")
AT = "2026-12-26T23:00:00Z"
DECISION = {
    "objective": "one owner answers",
    "governing_cause": {"statement": "two owners answer today", "status": "verified"},
    "authoritative_owner": "Quantum-L9/L9-Ops-MCP",
    "decisive_intervention": "use the existing owner",
    "intervention_class": "USE_EXISTING",
    "work_expected_to_become_unnecessary": ["the second answer"],
    "residual_work_still_required": ["move one caller"],
}


def _evaluation(ref: str, result: str = "SATISFIED", evaluator: str = "EVAL-EVIDENCE-BOUND-MODEL"):
    return {
        "evaluation_id": f"ev-{ref}",
        "evaluator_id": evaluator,
        "property_ref": ref,
        "result": result,
        "evidence_refs": ["evidence-1"],
        "reason_codes": [],
        "observed_at": "2026-12-26T23:00:00Z",
    }


def _set(state: dict[str, Any], path: str, value: Any) -> None:
    *parents, leaf = path.split(".")
    for part in parents:
        state = state[part]
    state[leaf] = value


def _ending(terminal: str) -> str:
    """The declared transition from VERIFY's successor to *terminal*."""
    machine = v._pack("runtime/STATE_MACHINE.yaml")
    return next(
        t["transition_id"]
        for t in machine["transitions"]
        if t["from"] == "CONVERGENCE_CHECK" and t["to"] == terminal
    )


def _to_check() -> str:
    machine = v._pack("runtime/STATE_MACHINE.yaml")
    return next(
        t["transition_id"]
        for t in machine["transitions"]
        if t["from"] == "VERIFY" and t["to"] == "CONVERGENCE_CHECK"
    )


def _bound(decision: dict[str, Any] = DECISION, at: str = AT) -> dict[str, Any]:
    return v.bound_event(decision, datetime.fromisoformat(at).astimezone(UTC))


def _events(*refs: str) -> list[dict[str, Any]]:
    """The transitions in order, with the issued First-Order event before the design."""
    events = _transitions(*refs)
    if "T-006" in refs:
        events.insert(refs.index("T-006"), _bound())
    return events


def _transitions(*refs: str) -> list[dict[str, Any]]:
    return [
        {
            "event_id": f"e{i}",
            "occurred_at": "2026-12-26T23:00:00Z",
            "event_type": "STATE_TRANSITIONED",
            "state": "",
            "summary": "",
            "transition_ref": ref,
        }
        for i, ref in enumerate(refs)
    ]


@pytest.fixture
def document() -> dict[str, Any]:
    """A DECISION run over an L9 target that converged with every obligation recorded."""
    state = copy.deepcopy(v._pack("runtime/RUN_STATE.yaml")["instance_template"])
    for path, value in {
        "run.run_id": "gar-test",
        "run.current_state": "CONVERGED",
        "run.terminal_state": "CONVERGED",
        "run.depth_profile": "STANDARD",
        "target.status": "BOUND",
        "target.bound_refs": ["Quantum-L9/L9-Ops-MCP@0abcf01"],
        "target.artifact_types": ["repository"],
        "target.inspection_scope": ["src/l9_ops_mcp/hosted"],
        "target.correction_scope": ["none: read-only decision"],
        "objective.realization_mode": "DECISION",
        "objective.validation_required": False,
        "objective.acceptance_conditions": ["one owner is named"],
        "delivery.required": False,
        "architecture_profile.applicability": "APPLICABLE",
        "architecture_profile.status": "SATISFIED",
        "architecture_intelligence.status": "ADMITTED_AND_CURRENT",
        "architecture_intelligence.composition_digest": DIGEST,
        "architecture.selected_candidate_ref": "candidate-1",
        "architecture.intervention_fidelity.status": "SATISFIED",
        "architecture.synthesis.status": "PASS",
        "architecture.synthesis.composition_digest": DIGEST,
        "architecture.synthesis.record_digest": RECORD,
        "policy_compliance.outcome_policy.decision_ref": "policy-1",
        "verification.required_obligations": ["ob-1"],
        "verification.evaluated_obligation_refs": ["ob-1"],
        "verification.all_required_obligations_evaluated": True,
        "convergence.status": "CONVERGED",
        "reasoning.applicable": True,
        "reasoning.overlay_status": "BOUND",
        "reasoning.materiality": "MATERIAL",
        "reasoning.first_order.status": "BOUND",
        "reasoning.first_order.intervention_class": "USE_EXISTING",
        "reasoning.second_order.before_ref": "so-1",
        "reasoning.second_order.before_disposition": "BOUND",
        "reasoning.second_order.after_disposition": "NOT_MATERIAL",
        "reasoning.leverage.predicted_ref": "lev-1",
        "reasoning.leverage.predicted_disposition": "BOUND",
        "reasoning.leverage.realized_disposition": "NOT_MATERIAL",
        "reasoning.leverage.validated_shared_gain_disposition": "NOT_MATERIAL",
        "reasoning.signal_leverage.prediction_propagation_disposition": "BOUND",
        "reasoning.signal_leverage.observation_propagation_disposition": "NOT_MATERIAL",
        "reasoning.signal_leverage.writeback_disposition": "NOT_MATERIAL",
        "reasoning.signal_leverage.required_episode_converged": True,
    }.items():
        _set(state, path, value)
    for question in state["architecture"]["required_questions"].values():
        question.update(answered=True, verdict="yes", evidence_refs=["evidence-1"])
    model = v._pack("runtime/RUN_STATE.yaml")
    state["convergence"]["receipt"] = {
        field: "recorded" for field in model["convergence_receipt_model"]["required_fields"]
    }
    state["events"] = _events(*PATH, _to_check(), _ending("CONVERGED"))
    judged = ("CV-001-OBJECTIVE-SATISFIED", "CV-004-NONMUTATING-OUTCOME-REALIZED")
    judged += ("CV-006-MATERIAL-UNKNOWNS-CLOSED", "CV-009-MATERIAL-FAILURES-RESOLVED")
    judged += ("CV-014-REASONING-OVERLAY-CLOSED",)
    judged += tuple(f"AI-00{n}" for n in range(1, 7))
    return {
        "runtime": {
            "version": v._pack("runtime/MANIFEST.yaml")["manifest"]["version"],
            "load_order_digest": v.write_plan_run.load_order_digest(
                v.write_plan_run.load_order_entries()
            ),
        },
        "run_state": state,
        "evaluations": [_evaluation(ref) for ref in judged],
        "first_order_decision": copy.deepcopy(DECISION),
    }


def _run(document: dict[str, Any], **inputs: Any) -> dict[str, Any]:
    given = {"synthesis": SYNTHESIS, "intelligence": INTELLIGENCE, **inputs}
    return v.RunCheck(document, **given).run()


def _codes(report: dict[str, Any]) -> set[str]:
    return {item["code"] for item in report["violations"]}


def test_a_fully_recorded_run_may_claim_convergence(document: dict[str, Any]) -> None:
    report = _run(document)
    assert report["status"] == "PASS", (report["blocking"], report["violations"])
    assert report["integration_mode"] == "STANDALONE"
    assert "CV-001-OBJECTIVE-SATISFIED" in report["judged_by_the_run_not_here"]
    assert "CV-015-TARGET-BINDING-CURRENT" not in report["judged_by_the_run_not_here"]


@pytest.mark.parametrize(
    ("path", "value", "blocked"),
    [
        ("target.status", "UNBOUND", "CV-015-TARGET-BINDING-CURRENT"),
        ("target.ambiguity_refs", ["two repositories match"], "CV-015-TARGET-BINDING-CURRENT"),
        ("reasoning.first_order.status", "UNBOUND", "CV-014-REASONING-OVERLAY-CLOSED"),
        ("reasoning.applicable", None, "CV-014-REASONING-OVERLAY-CLOSED"),
        ("reasoning.second_order.before_ref", None, "CV-014-REASONING-OVERLAY-CLOSED"),
        (
            "reasoning.leverage.predicted_disposition",
            "UNRESOLVED",
            "CV-014-REASONING-OVERLAY-CLOSED",
        ),
        (
            "reasoning.signal_leverage.prediction_propagation_disposition",
            "UNRESOLVED",
            "CV-014-REASONING-OVERLAY-CLOSED",
        ),
        ("architecture_profile.applicability", "UNKNOWN", "CV-005-ARCHITECTURAL-INTEGRITY"),
        ("architecture_profile.status", "VIOLATED", "CV-005-ARCHITECTURAL-INTEGRITY"),
        ("objective.realization_mode", "UNKNOWN", "CV-004-NONMUTATING-OUTCOME-REALIZED"),
        ("objective.realization_mode", "MUTATION", "CV-002-MUTATION-OBSERVED"),
        ("objective.validation_required", True, "CV-007-VALIDATION-OBLIGATION-SATISFIED"),
        ("delivery.required", True, "CV-011-REQUESTED-DELIVERY-COMPLETED"),
        ("defects.open", [{"defect_id": "d1"}], "CV-009-MATERIAL-FAILURES-RESOLVED"),
        ("verification.evaluated_obligation_refs", [], "CV-012-VERIFICATION-OBLIGATIONS-EVALUATED"),
        ("verification.blocking_evaluation_refs", ["ev-9"], "CV-013-NO-BLOCKING-EVALUATION-RESULT"),
        (
            "policy_compliance.outcome_policy.decision_ref",
            None,
            "CV-010-OUTCOME-POLICY-OBLIGATIONS-FULFILLED",
        ),
        ("delegation.status", "ISSUED", "CV-016-CODING-DELEGATION-ACCEPTED"),
    ],
)
def test_a_missing_obligation_blocks_convergence(
    document: dict[str, Any], path: str, value: Any, blocked: str
) -> None:
    _set(document["run_state"], path, value)
    report = _run(document)
    assert report["status"] == "FAIL"
    assert blocked in report["blocking"]


@pytest.mark.parametrize("status", ["BLOCKED", "STALE", None])
def test_a_missing_required_binding_cannot_produce_convergence(
    document: dict[str, Any], status: str | None
) -> None:
    """The run says its semantics were bound. This host says they are not. The host decides."""
    absent = {"status": status} if status else None
    report = _run(document, synthesis=absent, intelligence=absent)
    assert report["status"] == "FAIL"
    assert "CV-005-ARCHITECTURAL-INTEGRITY" in report["blocking"]
    assert report["integrity"]["AI-006"] == "UNKNOWN"
    assert "CLAIMED_INPUT_NOT_VERIFIED" in _codes(report)


@pytest.mark.parametrize("field", ["composition_digest", "record_digest"])
def test_a_synthesis_judged_on_other_semantics_or_another_record_is_stale(
    document: dict[str, Any], field: str
) -> None:
    report = _run(document, synthesis={**SYNTHESIS, field: "sha256:" + "c" * 64})
    assert "CLAIMED_INPUT_STALE" in _codes(report)
    assert report["status"] == "FAIL"


def test_an_unbound_reasoning_overlay_is_refused(document: dict[str, Any]) -> None:
    _set(document["run_state"], "reasoning.overlay_status", "UNBOUND")
    assert "REASONING_OVERLAY_NOT_BOUND" in _codes(_run(document))


def test_integrated_mode_needs_every_activation_predicate(document: dict[str, Any]) -> None:
    state = document["run_state"]
    _set(state, "run.integration_mode", "L9_INTEGRATED")
    _set(state, "integration.binding_state", "ACTIVE")
    _set(state, "integration.discovered", True)
    assert "INTEGRATION_NOT_ACTIVATED" in _codes(_run(document))
    for name in ("active_runtime_binding_observed", "compatible_runtime_version"):
        _set(state, f"integration.{name}", True)
    for name in ("orchestration_authority_transferred", "execution_path_available"):
        _set(state, f"integration.{name}", True)
    _set(state, "integration.activation_evidence_refs", ["evidence-2"])
    assert _run(document)["status"] == "PASS"


def test_transferred_authority_is_not_taken_back_silently(document: dict[str, Any]) -> None:
    state = document["run_state"]
    _set(state, "integration.orchestration_authority_transferred", True)
    assert "AUTHORITY_RECLAIMED_WITHOUT_RELEASE" in _codes(_run(document))
    _set(state, "integration.authority_release_evidence_refs", ["release-1"])
    assert _run(document)["status"] == "PASS"


def test_a_degraded_integration_cannot_converge(document: dict[str, Any]) -> None:
    _set(document["run_state"], "integration.binding_state", "ACTIVE_DEGRADED")
    assert "CONVERGED_WHILE_DEGRADED" in _codes(_run(document))


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda d: d.pop("runtime"), "RUNTIME_NOT_CURRENT"),
        (lambda d: d["runtime"].update(version="0.8.0"), "RUNTIME_NOT_CURRENT"),
        (lambda d: d["runtime"].update(load_order_digest="0" * 64), "RUNTIME_NOT_CURRENT"),
        (lambda d: d["run_state"].update(events=[]), "TERMINAL_STATE_NOT_REACHED"),
        (lambda d: d["run_state"].update(events=_events("T-012")), "TRANSITION_ILLEGAL"),
        (lambda d: d["run_state"].update(made_up=1), "STATE_FIELD_UNKNOWN"),
        (lambda d: d["run_state"].pop("reasoning"), "STATE_FIELD_ABSENT"),
        (
            lambda d: d["run_state"]["convergence"].update(receipt=None),
            "CONVERGENCE_RECEIPT_INCOMPLETE",
        ),
        (lambda d: d["run_state"]["run"].update(terminal_state="DONE"), "TERMINAL_STATE_UNKNOWN"),
        (lambda d: d["evaluations"][0].pop("evidence_refs"), "EVALUATION_MALFORMED"),
        (lambda d: d["evaluations"].append(d["evaluations"][0]), "EVALUATION_DUPLICATE"),
    ],
)
def test_a_false_or_malformed_claim_is_refused(
    document: dict[str, Any], change: Any, code: str
) -> None:
    change(document)
    report = _run(document)
    assert report["status"] == "FAIL"
    assert code in _codes(report)


def test_a_judgment_without_evidence_or_without_a_record_is_unknown(
    document: dict[str, Any],
) -> None:
    document["evaluations"][0]["evidence_refs"] = []
    document["evaluations"] = [
        e for e in document["evaluations"] if not e["property_ref"].startswith("CV-006")
    ]
    assert {"CV-001-OBJECTIVE-SATISFIED", "CV-006-MATERIAL-UNKNOWNS-CLOSED"} <= set(
        _run(document)["blocking"]
    )


def test_an_unfinished_run_is_incomplete_and_lists_what_is_open(document: dict[str, Any]) -> None:
    _set(document["run_state"], "run.terminal_state", None)
    document["evaluations"] = []
    report = _run(document)
    assert report["status"] == "INCOMPLETE"
    assert "CV-001-OBJECTIVE-SATISFIED" in report["blocking"]


def _blocked(document: dict[str, Any]) -> dict[str, Any]:
    state = document["run_state"]
    _set(state, "run.current_state", "BLOCKED")
    _set(state, "run.terminal_state", "BLOCKED")
    _set(state, "convergence.status", "BLOCKED")
    state["events"] = _events(*PATH, _to_check(), _ending("BLOCKED"))
    fields = v._pack("contracts/OUTCOME_OWNERSHIP.yaml")["block_receipt_requirements"]
    state["block"]["receipt"] = {name: ["evidence-1"] for name in fields["required_fields"]} | {
        "block_type": "EXTERNAL_DEPENDENCY",
        "reason_code": "SEMANTIC_BINDING_NOT_CURRENT",
    }
    document["evaluations"] = [_evaluation("VALID_BLOCK_RECEIPT", evaluator="EVAL-HYBRID")]
    _set(state, "architecture_intelligence.status", "STALE")
    _set(state, "architecture.synthesis.status", "BLOCKED")
    return document


def test_a_proven_block_is_a_legitimate_end(document: dict[str, Any]) -> None:
    report = _run(_blocked(document), synthesis={"status": "BLOCKED"}, intelligence=None)
    assert report["status"] == "PASS", report["violations"]


def test_a_complete_block_receipt_without_proof_of_legitimacy_is_refused(
    document: dict[str, Any],
) -> None:
    _blocked(document)["evaluations"] = []
    assert _run(document)["blocking"] == ["VALID_BLOCK_RECEIPT"]
    document["run_state"]["block"]["receipt"]["reason_code"] = "TOO_TIRED"
    assert "REASON_CODE_UNKNOWN" in _codes(_run(document))


def test_an_abort_needs_a_higher_authority_stop(document: dict[str, Any]) -> None:
    state = document["run_state"]
    _set(state, "run.terminal_state", "ABORTED_BY_HIGHER_AUTHORITY")
    _set(state, "run.current_state", "ABORTED_BY_HIGHER_AUTHORITY")
    state["events"] = _events(*PATH, "T-ABORT-08")
    assert "ABORT_WITHOUT_HIGHER_AUTHORITY" in _codes(_run(document))
    _set(state, "authority.higher_authority_stop", True)
    assert _run(document)["status"] == "PASS"


def test_every_declared_predicate_is_readable() -> None:
    """A predicate this program cannot read is UNKNOWN; the shipped contracts must hold none."""
    declared = [
        text
        for entry in v._pack("contracts/CONVERGENCE.yaml")["convergence_gate"][
            "required_properties"
        ]
        for text in entry.get("satisfied_when", [])
    ]
    declared += v._pack("integrations/L9_RUNTIME_BINDING.yaml")["integration_activation"][
        "requires_all"
    ]
    declared += v._pack("runtime/STATE_MACHINE.yaml")["verification_closure"][
        "required_positive_properties"
    ]
    assert len(declared) > 20
    for text in declared:
        text = " ".join(text.split()).replace(v.DISCOVERED, "$.integration.discovered")
        for part in text.replace(" is nonempty", " is not empty").split(" or "):
            known = part in v.NAMED_RECEIPTS or any(
                pattern.match(part) for pattern in (v._COMPARE, v._MEMBER, v._SHAPE)
            )
            assert known, part
    assert v.predicate("the architecture is lovely", {}) == "UNKNOWN"


def test_claimed_bindings_are_established_by_their_owners(document: dict[str, Any]) -> None:
    asked: list[str] = []

    def call(script: str, *args: str) -> dict[str, Any]:
        asked.append(script)
        return {"status": "BLOCKED", "architecture_intelligence": {"composition_digest": DIGEST}}

    document["synthesis_record"] = {"synthesis_contract": "architecture_synthesis"}
    inputs = v.verified_inputs(document, [], [], call)
    assert asked == ["verify_architecture_intelligence.py", "validate_architecture_synthesis.py"]
    assert _run(document, **inputs)["status"] == "FAIL"
    _set(document["run_state"], "architecture_intelligence.status", "NOT_REQUESTED")
    del document["synthesis_record"]
    assert v.verified_inputs(document, [], [], call) == {"synthesis": None, "intelligence": None}


def test_the_program_reports_one_document(
    document: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _set(document["run_state"], "architecture_intelligence.status", "NOT_REQUESTED")
    path = tmp_path / "run.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    assert v.main([str(path)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["integrity"]["AI-006"] == "UNKNOWN"  # a PASS claimed with no record
    path.write_text("[]", encoding="utf-8")
    assert v.main([str(path)]) == 1
    assert "DOCUMENT_NEEDS_A_RUN_STATE_MAPPING" in capsys.readouterr().out


# --- the First-Order decision comes before the design (RS-041, GAR-EVAL-066) ---

NO_DECISION_YET = "DESIGN_BEFORE_FIRST_ORDER"


def _order_codes(document: dict[str, Any]) -> set[str]:
    return _codes(_run(document))


def test_a_history_written_afterwards_with_one_time_for_everything_is_refused(
    document: dict[str, Any],
) -> None:
    """What both sessions of GAR-EVAL-066 did: no issued event, receipts claimed in prose."""
    events = _transitions(*PATH, _to_check(), _ending("CONVERGED"))
    events[2]["summary"] = "receipts bound, patterns checked"
    document["run_state"]["events"] = events
    document["run_state"]["reasoning"]["pre_architecture_ready"] = True
    report = _run(document)
    assert report["status"] == "FAIL"
    assert NO_DECISION_YET in _codes(report)


def test_a_blocked_run_shows_the_order_too(document: dict[str, Any]) -> None:
    _blocked(document)
    assert _run(document)["status"] == "PASS"
    document["run_state"]["events"] = _transitions(*PATH, _to_check(), _ending("BLOCKED"))
    assert NO_DECISION_YET in _order_codes(document)


def test_a_decision_bound_after_the_design_does_not_count(document: dict[str, Any]) -> None:
    events = document["run_state"]["events"]
    events.insert(3, events.pop(2))
    assert events[2]["transition_ref"] == "T-006"
    assert _order_codes(document) == {NO_DECISION_YET}


@pytest.mark.parametrize(
    "change",
    [
        {"occurred_at": "2026-12-26T22:59:00Z"},
        {"summary": "receipts bound"},
        {"event_id": "FO-1"},
        {"evidence_refs": ["reasoning.yaml#first_order_decision"]},
    ],
)
def test_an_event_the_program_did_not_issue_is_refused(
    document: dict[str, Any], change: dict[str, Any]
) -> None:
    document["run_state"]["events"][2].update(change)
    assert {"FIRST_ORDER_EVENT_NOT_ISSUED", NO_DECISION_YET} <= _order_codes(document)


def test_the_issued_event_survives_a_yaml_round_trip(document: dict[str, Any]) -> None:
    event = document["run_state"]["events"][2]
    event["occurred_at"] = datetime.fromisoformat(event["occurred_at"])
    assert _run(document)["status"] == "PASS"


def test_a_decision_changed_after_it_was_bound_needs_a_new_event(document: dict[str, Any]) -> None:
    document["first_order_decision"]["decisive_intervention"] = "something else"
    assert _order_codes(document) == {"FIRST_ORDER_DECISION_CHANGED"}
    _set(document["run_state"], "reasoning.first_order.intervention_class", "BUILD_NEW")
    document["first_order_decision"] = copy.deepcopy(DECISION)
    assert _order_codes(document) == {"FIRST_ORDER_DECISION_CHANGED"}


def test_an_invalidated_decision_must_be_bound_again_before_the_next_design(
    document: dict[str, Any],
) -> None:
    events = document["run_state"]["events"]
    invalidated = {**_transitions("T-001")[0], "event_type": v.INVALIDATED_EVENT}
    events.insert(4, invalidated)
    assert _run(document)["status"] == "PASS"  # the design had already been entered
    events[:] = _transitions(*PATH, _to_check(), _ending("CONVERGED"))
    events[2:2] = [_bound(), invalidated]
    assert _order_codes(document) == {NO_DECISION_YET}


@pytest.mark.parametrize("field", [*v.DECISION_FIELDS, "intervention_class"])
def test_an_incomplete_decision_is_not_a_decision(document: dict[str, Any], field: str) -> None:
    del document["first_order_decision"][field]
    assert "FIRST_ORDER_DECISION_INCOMPLETE" in _order_codes(document)
    assert v.decision_problems(document["first_order_decision"])


def test_a_run_whose_overlay_does_not_apply_or_that_designs_nothing_needs_no_decision(
    document: dict[str, Any],
) -> None:
    del document["first_order_decision"]
    state = document["run_state"]
    state["events"] = _transitions(*PATH, _to_check(), _ending("CONVERGED"))
    _set(state, "reasoning.applicable", False)
    assert NO_DECISION_YET not in _order_codes(document)
    _set(state, "reasoning.applicable", True)
    state["events"] = _transitions("T-001")
    assert not {c for c in _order_codes(document) if "FIRST_ORDER" in c}


@pytest.mark.parametrize(
    ("path", "value"),
    [("run.created_at", "2026-12-26T23:30:00Z"), ("run.updated_at", "2026-12-26T22:30:00Z")],
)
def test_events_outside_the_run_are_refused(
    document: dict[str, Any], path: str, value: str
) -> None:
    """A run stamped at its end cannot hold a decision bound before it began."""
    _set(document["run_state"], path, value)
    assert _order_codes(document) == {"EVENT_ORDER_CONTRADICTED"}


def test_event_times_do_not_run_backwards(document: dict[str, Any]) -> None:
    events = document["run_state"]["events"]
    events[0]["occurred_at"] = "2026-12-27T00:00:00Z"
    assert _order_codes(document) == {"EVENT_ORDER_CONTRADICTED"}
    events[0]["occurred_at"] = "later"
    assert _order_codes(document) == {"EVENT_TIME_UNREADABLE"}
