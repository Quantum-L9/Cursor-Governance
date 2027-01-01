from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .attempts import (
    ATTEMPT_ABANDONED,
    ATTEMPT_DISPATCHING,
    ATTEMPT_FENCED,
    ATTEMPT_ORPHANED,
    ATTEMPT_RUNNING,
    ATTEMPT_TERMINAL,
    FENCE_FENCED,
    capture_baseline,
    effected_paths,
    load_baseline_artifact,
    load_baseline_head,
    write_baseline_artifact,
)
from .blueprint import (
    RESUME_EXACT_MATCH,
    RESUME_TASK_SCOPED_DRIFT,
    BlueprintError,
    build_program_lock,
    classify_lock_drift,
    lock_integrity_errors,
    relock_tasks,
    stale_task_ids,
    verify_program_lock,
)
from .common import (
    ControllerError,
    digest_object,
    load_json,
    load_yaml,
    parse_time,
    run_git,
    utc_now,
    write_json,
)
from .contracts import (
    LOCALLY_EXECUTABLE_ACTIONS,
    OWNER_STATEMENT_KIND,
    RISK_ORDER,
    ContractError,
    decision_provenance,
    forbidden_write_directory,
    path_allowed,
    validate_source_contract,
)
from .exec_env import ExecEnv, ExecEnvError, resolve_exec_env, run_validation_command
from .gates import GATE_EXPECTATION_MISMATCH, REASON_TEXT, derive_gate_result
from .ledger import EventLedger
from .runtime import (
    _require_stack_proof_reentry,
    _runtime_config,
    campaign_status_path,
    open_runtime,
    read_campaign_status,
    verification_receipt_path,
)
from .state import StateDB
from .workspace_reset import (
    _validated_task_id,
    clean_task_execution,
    fresh_execution_workspace,
    task_branches,
)

CAMPAIGN_STATUS_SCHEMA = "program-execution-controller.campaign-status.v1"
SOURCE_STATUSES = {"operator_intake", "registered", "withdrawn"}
RUNTIME_STATUSES = {"operator_intake", "active", "halted", "completed"}
TERMINAL_RUNTIME = {"halted", "completed"}
TERMINAL_VERDICTS = {"CONVERGED", "CONVERGED_WITH_NON_BLOCKING_RISKS", "NOT_CONVERGED"}
SUCCESS_VERDICTS = {"CONVERGED", "CONVERGED_WITH_NON_BLOCKING_RISKS"}
TERMINAL_TASK_STATES = {"COMPLETED", "FAILED", "CANCELLED"}


def _campaign_completion_blockers(db: StateDB, verdict: str) -> dict[str, list[str]]:
    """Canonical task/lease/gate truth that refuses a premature campaign close.

    A successful verdict requires every task COMPLETED; NOT_CONVERGED permits
    terminal failed/cancelled children but never live children or active
    leases. Blocking gates are only a success-side requirement.
    """
    success = verdict in SUCCESS_VERDICTS
    tasks = db.tasks()
    if success:
        unfinished = [str(item["id"]) for item in tasks if item["runtime_state"] != "COMPLETED"]
    else:
        unfinished = [
            str(item["id"]) for item in tasks if item["runtime_state"] not in TERMINAL_TASK_STATES
        ]
    blockers: dict[str, list[str]] = {}
    if unfinished:
        blockers["tasks"] = unfinished
    active = db.active_leases()
    if active:
        blockers["active_leases"] = [str(item["lease_id"]) for item in active]
    live = db.live_execution_attempts()
    if live:
        blockers["active_execution_attempts"] = [str(item["attempt_id"]) for item in live]
    if success:
        blocked_gates = [
            str(item["id"])
            for item in db.gates()
            if bool(item.get("blocking")) and item.get("result") != "PASS"
        ]
        if blocked_gates:
            blockers["blocking_gates"] = blocked_gates
    return blockers


def write_campaign_status(
    workspace: Path,
    *,
    campaign_id: str,
    source_status: str,
    runtime_status: str,
    actor: str,
    db: StateDB | None = None,
    ledger: EventLedger | None = None,
    verdict: str | None = None,
    evidence: dict[str, Any] | None = None,
    closure_receipt: str | None = None,
) -> dict[str, Any]:
    if source_status not in SOURCE_STATUSES:
        raise ControllerError(f"invalid source_status={source_status}")
    if runtime_status not in RUNTIME_STATUSES:
        raise ControllerError(f"invalid runtime_status={runtime_status}")
    # The JSON file is a recovery-friendly projection, never an authority
    # source. A pre-commit file write used to make an interrupted close look
    # terminal forever; StateDB is the canonical status record.
    current = (
        db.get_meta("campaign_status") if db is not None else read_campaign_status(workspace)
    ) or {}
    activated_at = current.get("activated_at")
    if runtime_status == "active" and not activated_at:
        activated_at = utc_now()
    payload = {
        "schema": CAMPAIGN_STATUS_SCHEMA,
        "campaign_id": campaign_id,
        "source_status": source_status,
        "runtime_status": runtime_status,
        "activated_at": activated_at,
        "completed_at": utc_now() if runtime_status == "completed" else current.get("completed_at"),
        "verdict": verdict if runtime_status == "completed" else current.get("verdict"),
        "evidence": evidence or current.get("evidence") or {},
        "closure_receipt": closure_receipt
        if runtime_status == "completed"
        else current.get("closure_receipt"),
        "actor": actor,
    }
    if db is None:
        write_json(campaign_status_path(workspace), payload)
    else:
        db.set_meta("campaign_status", payload)
        db.on_commit(lambda: write_json(campaign_status_path(workspace), payload))
    if ledger is not None and runtime_status == "active":
        ledger.append("CAMPAIGN_ACTIVATED", actor, payload)
    if ledger is not None and runtime_status == "completed":
        ledger.append("CAMPAIGN_COMPLETED", actor, payload)
    return payload


def _canonical_campaign_status(db: StateDB, workspace: Path) -> dict[str, Any]:
    """Return canonical status, falling back only for a pre-status legacy runtime."""
    return db.get_meta("campaign_status") or read_campaign_status(workspace) or {}


def _program_recommendation(db: StateDB, ledger: EventLedger) -> tuple[str, dict[str, Any]]:
    """The one verdict computation `export-handoff` and `close` both consult.

    Returns the recommended terminal verdict and the facts it rests on. A
    success verdict is recommended only when every required task is COMPLETED,
    every blocking gate is satisfied, no decision or Unknown is open, the
    runtime is not halted and the ledger verifies.
    """
    tasks = db.tasks()
    gates = db.gates()
    blocking_gates = [gate for gate in gates if gate["blocking"]]
    required_tasks = [
        task for task in tasks if task["definition_status"] not in {"cancelled", "superseded"}
    ]
    open_risks = [
        risk["id"]
        for risk in db.get_meta("risks", [])
        if risk.get("status") not in {"closed", "superseded"}
    ]
    unresolved_decisions = [item["id"] for item in db.decisions() if item["status"] == "pending"]
    unresolved_unknowns = [item["id"] for item in db.unknowns() if item["status"] == "open"]
    ledger_ok, ledger_message = ledger.verify()
    halted = bool(db.get_meta("global_halt", False))
    if any(gate["result"] == "FAIL" for gate in blocking_gates):
        recommendation = "NOT_CONVERGED"
    elif unresolved_decisions or unresolved_unknowns or halted or not ledger_ok:
        recommendation = "INCONCLUSIVE"
    elif (
        required_tasks
        and all(task["runtime_state"] == "COMPLETED" for task in required_tasks)
        and all(_gate_satisfied(db, gate) for gate in blocking_gates)
    ):
        recommendation = "CONVERGED_WITH_NON_BLOCKING_RISKS" if open_risks else "CONVERGED"
    else:
        recommendation = "INCONCLUSIVE"
    facts = {
        "unresolved_decisions": unresolved_decisions,
        "unresolved_unknowns": unresolved_unknowns,
        "open_risks": open_risks,
        "global_halt": halted,
        "ledger_valid": ledger_ok,
        "ledger_message": ledger_message,
        "required_tasks": len(required_tasks),
        "blocking_gates": len(blocking_gates),
    }
    return recommendation, facts


CLOSURE_RECEIPT_SCHEMA = "program-execution-controller.closure-receipt.v1"
CLOSURE_PRODUCER = "Program Execution Controller"


def closure_receipt_path(workspace: Path, closure_id: str) -> Path:
    return workspace.resolve() / "receipts" / "closure" / f"{closure_id}.json"


def _closure_blockers(db: StateDB, ledger: EventLedger, workspace: Path, verdict: str) -> dict:
    """Every condition a terminal close must prove, success or not (R6 §10.5)."""
    blockers = _campaign_completion_blockers(db, verdict)
    ledger_ok, ledger_message = ledger.verify()
    if not ledger_ok:
        blockers["ledger"] = [ledger_message]
    lock_path = workspace / "runtime" / "program-lock.json"
    try:
        lock = load_json(lock_path)
    except (OSError, ValueError) as exc:
        blockers["program_lock"] = [f"unreadable: {exc}"]
    else:
        integrity = lock_integrity_errors(lock)
        if integrity:
            blockers["program_lock"] = integrity
        elif lock.get("lock_digest") != db.get_meta("program_digest"):
            blockers["program_lock"] = ["runtime program digest does not match the lock on disk"]
    recovering = [
        str(task["id"])
        for task in db.tasks()
        if str(task.get("last_error") or "").startswith("recovery:")
        and task["runtime_state"] not in {"COMPLETED", "CANCELLED", "STALE", "FAILED"}
    ]
    if recovering:
        blockers["unresolved_recovery"] = recovering
    return blockers


def complete_campaign(
    workspace: Path,
    actor: str,
    verdict: str,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The one Controller operation that turns an active runtime terminal.

    Produces the Controller Closure Receipt: the only artifact an external
    campaign projection may accept as terminal truth (PEC-P1-002). Handoff
    export reports; this closes. A repeated close with the same verdict replays
    the existing receipt; a different verdict on a closed runtime is refused.
    """
    if verdict not in TERMINAL_VERDICTS:
        raise ControllerError(f"closeout requires a terminal verdict, got {verdict}")
    db, ledger = open_runtime(workspace)
    workspace = workspace.resolve()
    try:
        current = _canonical_campaign_status(db, workspace)
        if current.get("runtime_status") == "completed":
            existing = current.get("closure_receipt")
            if current.get("verdict") == verdict and existing and Path(existing).is_file():
                replay = load_json(Path(existing))
                return {**current, "closure": replay, "replayed": True}
            raise ControllerError(
                f"campaign already closed with verdict {current.get('verdict')}; "
                f"refusing to close again as {verdict}",
                error_code="TERMINAL_ALREADY_CLOSED",
            )
        blockers = _closure_blockers(db, ledger, workspace, verdict)
        if blockers:
            code = (
                "TERMINAL_BLOCKED_ACTIVE_ATTEMPT"
                if "active_execution_attempts" in blockers
                else "TERMINAL_BLOCKED_ACTIVE_LEASE"
                if "active_leases" in blockers
                else "TERMINAL_BLOCKED"
            )
            raise ControllerError(
                "campaign close refused; canonical child/gate/lease state is not terminal: "
                + json.dumps(blockers, sort_keys=True),
                error_code=code,
            )
        recommendation, facts = _program_recommendation(db, ledger)
        if verdict in SUCCESS_VERDICTS and recommendation not in SUCCESS_VERDICTS:
            # The caller's verdict is a claim; the runtime's own facts decide
            # whether a success verdict is supportable. Pending decisions, open
            # Unknowns, a halt or a broken ledger recommend INCONCLUSIVE, and a
            # close may not declare more than the Controller can recommend.
            raise ControllerError(
                f"campaign close refused; verdict {verdict} exceeds the Controller "
                f"recommendation {recommendation}: " + json.dumps(facts, sort_keys=True)
            )
        campaign_id = str(
            current.get("campaign_id") or _campaign_id_from_program(db.get_meta("program"))
        )
        program = db.get_meta("program") or {}
        closure_id = f"CLOSURE-{uuid.uuid4().hex[:16]}"
        receipt = {
            "schema": CLOSURE_RECEIPT_SCHEMA,
            "closure_id": closure_id,
            "producer": CLOSURE_PRODUCER,
            "controller_id": _runtime_config(workspace)["controller_id"],
            "campaign_id": campaign_id,
            "program_id": str(program.get("id") or ""),
            "program_digest": db.get_meta("program_digest"),
            "runtime_workspace": str(workspace),
            "verdict": verdict,
            "recommendation": recommendation,
            "facts": facts,
            "blockers_checked": [
                "tasks",
                "active_leases",
                "active_execution_attempts",
                "blocking_gates",
                "ledger",
                "program_lock",
                "unresolved_recovery",
            ],
            "evidence": dict(evidence or {}),
            "closed_by": actor,
            "closed_at": utc_now(),
        }
        receipt["receipt_digest"] = digest_object(receipt)
        target = closure_receipt_path(workspace, closure_id)
        with db.controller_transaction():
            _record_receipt(
                db,
                receipt_id=closure_id,
                receipt_type="closure",
                entity_id=campaign_id,
                payload=receipt,
                artifact=target,
            )
            payload = write_campaign_status(
                workspace,
                campaign_id=campaign_id,
                source_status=str(current.get("source_status") or "operator_intake"),
                runtime_status="completed",
                actor=actor,
                db=db,
                ledger=None,
                verdict=verdict,
                evidence={**dict(evidence or {}), "closure_id": closure_id},
                closure_receipt=str(target),
            )
            ledger.append(
                "CAMPAIGN_COMPLETED",
                actor,
                {**payload, "closure_receipt_digest": receipt["receipt_digest"]},
            )
        return {**payload, "closure": receipt}
    finally:
        db.close()


def _campaign_id_from_program(program: dict[str, Any] | None) -> str:
    return str((program or {}).get("id") or "unknown")


def ensure_campaign_active(
    workspace: Path,
    actor: str,
    db: StateDB,
    ledger: EventLedger,
) -> dict[str, Any]:
    current = _canonical_campaign_status(db, workspace)
    if current and current.get("runtime_status") == "active":
        # A missing or stale status file is a projection fault, not terminal
        # authority. The canonical record already committed, so repair the
        # materialized convenience view before returning.
        if read_campaign_status(workspace) != current:
            write_json(campaign_status_path(workspace), current)
        return current
    if current and current.get("runtime_status") in TERMINAL_RUNTIME:
        raise ControllerError(
            f"campaign cannot run; runtime_status={current.get('runtime_status')}"
        )
    source_status = str((current or {}).get("source_status") or "operator_intake")
    with db.controller_transaction():
        payload = write_campaign_status(
            workspace,
            campaign_id=_campaign_id_from_program(db.get_meta("program")),
            source_status=source_status,
            runtime_status="active",
            actor=actor,
            db=db,
            ledger=ledger,
        )
    return payload


def load_json_or_yaml(path: Path) -> Any:
    return load_json(path) if path.suffix == ".json" else load_yaml(path)


def _validate_schema(workspace: Path, schema_name: str, value: Any) -> None:
    # Imported here, not at module scope: jsonschema costs ~0.19s to import and
    # every `pec.py` CLI invocation paid it whether or not it validated anything.
    # The conformance suite spawns that CLI ~14 times per campaign test, so the
    # import alone was minutes of the suite's wall clock.
    from jsonschema import Draft202012Validator  # noqa: PLC0415 - deferred: see above

    config = _runtime_config(workspace)
    schema_path = Path(config["template_root"]) / "schemas" / schema_name
    schema = load_json(schema_path)
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda e: list(e.path))
    if errors:
        messages = [f"{'.'.join(str(p) for p in e.path) or '<root>'}: {e.message}" for e in errors]
        raise ControllerError(f"schema validation failed for {schema_name}: " + "; ".join(messages))


def _validate_blueprint(blueprint: Path, mode: str) -> list[str]:
    path = (
        Path(__file__).resolve().parents[3]
        / "program-execution-blueprint-template"
        / "scripts"
        / "validate_blueprint.py"
    )
    if not path.is_file():
        raise ControllerError(f"validate_blueprint.py missing; refuse start: {path}")
    spec = importlib.util.spec_from_file_location("pec_validate_blueprint", path)
    if spec is None or spec.loader is None:
        raise ControllerError(f"cannot load validate_blueprint.py: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.validate(blueprint, mode))


def _complete_pair(blueprint: Path) -> bool:
    return (blueprint / "MANIFEST.yaml").is_file() and (blueprint / "README.md").is_file()


def _admission_errors(blueprint: Path, *, admission_draft: bool) -> list[str]:
    program = load_yaml(blueprint / "PROGRAM.yaml").get("program") or {}
    status = program.get("definition_status")
    if admission_draft:
        if _complete_pair(blueprint):
            return _validate_blueprint(blueprint, "template")
        return []
    if status != "accepted":
        return [
            "bootstrap requires an accepted Blueprint; "
            f"found definition_status={status}; "
            "live campaigns use make campaign INTENT= "
            "(do not pass --admission-draft)"
        ]
    if _complete_pair(blueprint):
        return _validate_blueprint(blueprint, "instantiated")
    # A hand-assembled blueprint (the Controller's own fixtures) carries no
    # MANIFEST/README pair, so the instantiated validator cannot run. Live
    # blueprints always carry both (instantiate copies README, accept writes
    # MANIFEST). The skip is recorded in the ledger by `bootstrap`, never silent.
    return []


_TEMPLATE_PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}")


def _controller_identity(definition: dict[str, Any], program_id: str) -> str:
    """The identity this runtime's receipts carry for their Controller.

    An instantiated Controller declares its own id and that id is used as is.
    A campaign hosted directly by the sealed template has no instantiation
    step, so the declared id is still the unrendered template variable; every
    handoff and closure receipt then named `{{CONTROLLER_ID}}` as its issuer.
    A runtime hosted by the template is identified by the Program it was
    bootstrapped for, in the form `TEMPLATE_VARIABLES.yaml` requires of an id.
    """
    declared = str(definition.get("id") or "").strip()
    if declared and not _TEMPLATE_PLACEHOLDER.search(declared):
        return declared
    slug = re.sub(r"[^a-z0-9]+", "-", program_id.lower()).strip("-")
    if not slug:
        raise ControllerError("cannot derive a Controller id: the Program Lock names no program id")
    return f"controller-{slug}"


def bootstrap(
    workspace: Path,
    blueprint: Path,
    template_root: Path,
    *,
    admission_draft: bool = False,
) -> dict[str, Any]:
    workspace = workspace.resolve()
    blueprint = blueprint.resolve()
    template_root = template_root.resolve()
    admission_errors = _admission_errors(blueprint, admission_draft=admission_draft)
    if admission_errors:
        raise ControllerError("blueprint admission failed: " + "; ".join(admission_errors))
    if workspace.exists() and any(item.name != "telemetry" for item in workspace.iterdir()):
        raise ControllerError(f"workspace is not empty: {workspace}")
    # Validate BEFORE the first write. A lock written ahead of a failed check
    # left `runtime/program-lock.json` behind, and every retry then hit
    # "workspace is not empty" until an operator deleted it by hand.
    try:
        lock = build_program_lock(blueprint)
    except BlueprintError as exc:
        raise ControllerError(str(exc)) from exc
    program_id = str((lock.get("program") or {}).get("id") or "")
    if re.fullmatch(r"pe-[0-9a-f]{8,}", program_id):
        raise ControllerError(
            f"{program_id} is a program-execution.intent.v1 hash id; pec bootstrap refuses it"
        )
    controller_definition = load_yaml(template_root / "CONTROLLER.yaml")["controller"]
    if controller_definition["contracts"]["blueprint"] != lock["blueprint_contract"]:
        raise ControllerError("Controller and Blueprint contract versions are incompatible")
    for rel in [
        "config",
        "runtime",
        "ledger",
        "contracts/source",
        "contracts/rendered",
        "attempts",
        "receipts/verification",
        "receipts/gates",
        "receipts/approvals",
        "receipts/handoffs",
        "worktrees",
        "recovery",
    ]:
        (workspace / rel).mkdir(parents=True, exist_ok=True)
    write_json(workspace / "runtime" / "program-lock.json", lock)
    config = {
        "schema": "program-execution-controller.runtime-config.v2",
        "template_root": str(template_root),
        "blueprint_root": str(blueprint),
        "controller_id": _controller_identity(controller_definition, program_id),
        "controller_contract": controller_definition["contracts"]["controller"],
        "global_halt": False,
    }
    write_json(workspace / "config" / "controller.json", config)
    db = StateDB(workspace / "runtime" / "state.sqlite")
    ledger = EventLedger(workspace / "ledger" / "events.jsonl", anchor_store=db)
    try:
        db.set_meta("program_digest", lock["lock_digest"])
        db.set_meta("program", lock["program"])
        db.set_meta("targets", lock["targets"])
        db.set_meta("waves", lock["waves"])
        db.set_meta("risks", lock["risks"])
        db.set_meta("global_halt", False)
        db.set_meta("admission_draft", bool(admission_draft))
        db.set_meta(
            "definition_status",
            "draft" if admission_draft else lock["program"].get("definition_status"),
        )
        for target in lock["targets"]:
            if target.get("repository_id"):
                db.upsert_repository(target["repository_id"], target["id"])
        for task in lock["tasks"]:
            db.upsert_task(task)
        for gate in lock["gates"]:
            db.upsert_gate(gate)
        intake = [_intake_decision(decision) for decision in lock["decisions"]]
        for decision, _record, _errors in intake:
            db.upsert_decision(decision)
        for item in lock["unknowns"]:
            db.upsert_unknown(item)
        for waiver in lock["waivers"]:
            db.upsert_waiver(waiver)
        for evidence in lock["evidence"]:
            db.upsert_evidence(evidence)
        for decision, record, errors in intake:
            if record is not None:
                db.upsert_evidence(record)
                ledger.append(
                    "DECISION_OWNER_STATEMENT_IMPORTED",
                    owner_statement_actor(record),
                    {
                        "decision_id": decision["id"],
                        "evidence_id": record["id"],
                        "source": record["source"],
                        "source_ref": record["source_ref"],
                        "said_at": record["said_at"],
                        "recorded_by": record["recorded_by"],
                        "statement_sha256": record["statement_sha256"],
                    },
                )
            elif errors:
                ledger.append(
                    "DECISION_ACCEPTANCE_UNPROVEN",
                    "controller",
                    {"decision_id": decision["id"], "status": "pending", "reasons": errors},
                )
        blueprint_validation = "instantiated" if _complete_pair(blueprint) else "skipped"
        ledger.append(
            "CONTROLLER_BOOTSTRAPPED",
            "controller",
            {
                "workspace": str(workspace),
                "blueprint": str(blueprint),
                "program_digest": lock["lock_digest"],
                "controller_contract": config["controller_contract"],
                "blueprint_validation": blueprint_validation,
            },
        )
        if blueprint_validation == "skipped":
            # Visible, never silent: the pair was incomplete so the
            # instantiated validator did not run over this blueprint.
            ledger.append(
                "BLUEPRINT_VALIDATION_SKIPPED",
                "controller",
                {
                    "blueprint": str(blueprint),
                    "reason": "incomplete MANIFEST.yaml/README.md pair",
                },
            )
        campaign_status = write_campaign_status(
            workspace,
            campaign_id=_campaign_id_from_program(lock.get("program")),
            source_status="operator_intake",
            runtime_status="operator_intake" if admission_draft else "active",
            actor="controller",
            db=db,
            ledger=None if admission_draft else ledger,
        )
    finally:
        db.close()
    return {
        "status": "BOOTSTRAPPED",
        "workspace": str(workspace),
        "program_digest": lock["lock_digest"],
        "tasks": len(lock["tasks"]),
        "targets": len(lock["targets"]),
        "admission_draft": bool(admission_draft),
        "definition_status": (
            "draft" if admission_draft else lock["program"].get("definition_status")
        ),
        "campaign_status": campaign_status,
        "blueprint_validation": blueprint_validation,
    }


def relock_definitions(
    workspace: Path, *, actor: str, task_ids: Iterable[str] | None = None
) -> dict[str, Any]:
    """Adopt edited task definitions without discarding execution history.

    Definition state and execution history were conflated: an edited task card
    made the whole lock stale, and the only cure was a fresh workspace, which
    threw away every completed task to adopt one changed definition.

    This separates them. The definitions that moved are relocked; the tasks that
    did not move are untouched. A task still in flight loses its contract
    binding, because that contract was rendered from a definition that no longer
    exists and re-rendering it is cheap. A task already COMPLETED keeps its
    state and its receipts: the work happened, and the provenance record below
    is what makes "which definition produced that code" answerable afterwards.

    Which definitions moved is either inferred here from the blueprint on disk,
    or named by the caller. Naming them exists because inference reads compiled
    blueprint files, and admission annotates several of those after the lock
    freezes them -- so on a live campaign every rerun looks program-wide even
    when the operator edited one task card. A caller that compared the authored
    campaign source knows better than the annotated output does, and takes
    responsibility for that comparison by passing the ids.
    """
    db, ledger = open_runtime(workspace)
    lock_path = workspace / "runtime" / "program-lock.json"
    try:
        stale = (
            stale_task_ids(lock_path)
            if task_ids is None
            else sorted(dict.fromkeys(str(item) for item in task_ids))
        )
        if stale is None:
            raise ControllerError(
                "definition drift cannot be attributed to individual tasks "
                "(program-wide source changed, or the lock is unreadable); "
                "start a fresh workspace instead of relocking"
            )
        if not stale:
            return {"status": "CURRENT", "relocked": [], "superseded_after_completion": []}

        try:
            outcome = relock_tasks(lock_path, stale)
        except BlueprintError as exc:
            error = ControllerError(str(exc))
            error.error_code = getattr(exc, "error_code", None)  # type: ignore[attr-defined]
            raise error from exc
        if outcome["status"] == "CURRENT":
            # The caller offered a scope and the Controller found nothing inside
            # it that moved; an unchanged Program relocks to itself.
            return {
                "status": "CURRENT",
                "relocked": [],
                "superseded_after_completion": [],
                "lock_digest": outcome["lock_digest"],
            }
        superseded: list[str] = []
        for task_id in outcome["relocked"]:
            existing = db.task(task_id)
            state = str((existing or {}).get("runtime_state") or "")
            db.upsert_task(outcome["tasks"][task_id])
            if state == "COMPLETED":
                # History survives: the receipt stays bound to the definition it
                # was verified against, and provenance records the supersession.
                superseded.append(task_id)
                continue
            db.update_task(
                task_id,
                scope_status="intent_only",
                source_contract_path=None,
                source_contract_digest=None,
                rendered_contract_path=None,
                rendered_contract_digest=None,
            )
            for name in ("source", "rendered"):
                (workspace / "contracts" / name / f"{task_id}.json").unlink(missing_ok=True)
            lease = db.active_lease_for_task(task_id)
            if lease is not None:
                db.release_lease(str(lease["lease_id"]))
            _settle_live_attempt(db, task_id, state=ATTEMPT_ABANDONED, reason="definition_relocked")
            if state not in {"WAITING", "BLOCKED", "ELIGIBLE"}:
                # STALE is the state model's own word for "the definition this
                # was working from was replaced", and unlike BLOCKED it is
                # reachable from every active state. Land on ELIGIBLE from
                # there: readiness is recomputed per call, so an unmet
                # dependency still blocks the task.
                db.transition_task(task_id, "STALE", last_error=None)
                db.transition_task(task_id, "ELIGIBLE", last_error=None)

        db.set_meta("program_digest", outcome["lock_digest"])
        record = {
            "schema": "program-execution-controller.definition-provenance.v1",
            "recorded_at": utc_now(),
            "actor": actor,
            "previous_lock_digest": outcome["previous_lock_digest"],
            "lock_digest": outcome["lock_digest"],
            "definitions": outcome["definitions"],
            "superseded_after_completion": sorted(superseded),
        }
        history = workspace / "runtime" / "definition-provenance.jsonl"
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        ledger.append(
            "TASK_DEFINITIONS_RELOCKED",
            actor,
            {
                "relocked": outcome["relocked"],
                "lock_digest": outcome["lock_digest"],
                "superseded_after_completion": sorted(superseded),
            },
        )
        return {
            "status": "RELOCKED",
            "relocked": outcome["relocked"],
            "superseded_after_completion": sorted(superseded),
            "lock_digest": outcome["lock_digest"],
            "provenance": str(history),
        }
    finally:
        db.close()


def admit_resume(workspace: Path) -> dict[str, Any]:
    """Decide whether a live runtime may resume against the Blueprint on disk.

    Immutable Program identity is decided here, by the Controller, from the
    full semantic delta between the active Program Lock and the current
    Blueprint -- never by a caller's path-compatibility check (PEC-P1-001).
    Read-only: the answer names the canonical next step and this function
    takes none of them.

    Decisions, in canonical order: LOCK_INVALID, SCHEMA_INCOMPATIBLE,
    SOURCE_UNAVAILABLE, TARGET_MISMATCH, WIDER_PROGRAM_DRIFT,
    TASK_SCOPED_DRIFT, EXACT_MATCH. Only EXACT_MATCH may execute directly;
    TASK_SCOPED_DRIFT must pass through `relock_definitions` and be re-admitted;
    everything else stops the resume.
    """
    db, _ = open_runtime(workspace)
    try:
        lock_path = workspace.resolve() / "runtime" / "program-lock.json"
        verdict = classify_lock_drift(lock_path)
        delta = verdict.get("delta") or {}
        recorded_digest = db.get_meta("program_digest")
        lock_digest = None
        if lock_path.is_file():
            try:
                lock_digest = load_json(lock_path).get("lock_digest")
            except (OSError, ValueError):
                lock_digest = None
        decision = verdict["decision"]
        reasons = list(verdict["reasons"])
        if decision == RESUME_EXACT_MATCH and recorded_digest != lock_digest:
            decision = "LOCK_INVALID"
            reasons.append("runtime state records a different program digest than the lock on disk")
        return {
            "status": decision,
            "decision": decision,
            "may_execute": decision == RESUME_EXACT_MATCH,
            "relock_scope": list(delta.get("tasks_changed") or [])
            if decision == RESUME_TASK_SCOPED_DRIFT
            else [],
            "reasons": reasons,
            "program_digest": recorded_digest,
            "lock_digest": lock_digest,
            "source_digests_moved": list(delta.get("source_digests_moved") or []),
        }
    finally:
        db.close()


def reconcile_legacy(workspace: Path, actor: str) -> dict[str, Any]:
    """One-time legacy-state reconciliation for runtimes created under older law.

    Authority-critical repairs cannot assume every existing runtime was created
    under the new guarantees (R12). This command classifies, never blesses:

    * the active Program Lock is semantically revalidated against the Blueprint
      on disk (`source_digests` alone are not trusted for a legacy lock);
    * an EXECUTING task with no live execution attempt is marked as requiring
      recovery -- never auto-resumed, never given a synthesized baseline;
    * a runtime already marked completed is checked for terminal consistency
      (no active lease, no live attempt, task and gate states compatible,
      a closure receipt present) and flagged TERMINAL_STATE_INCONSISTENT when
      it is not -- history is preserved, never rewritten;
    * receipt files with a canonical record are LEGACY_VERIFIED, those without
      one are LEGACY_UNVERIFIED and are never promoted to authoritative use.

    Read-mostly: the only writes are the recovery-required marker on affected
    tasks and one ledger event describing the disposition.
    """
    db, ledger = open_runtime(workspace)
    workspace = workspace.resolve()
    try:
        report: dict[str, Any] = {
            "status": "RECONCILED",
            "program_lock": None,
            "executing_without_attempt": [],
            "terminal": None,
            "receipts": {"verified": [], "unverified": []},
            "halt_required": False,
        }
        lock_verdict = admit_resume(workspace)
        report["program_lock"] = {
            "decision": lock_verdict["decision"],
            "reasons": lock_verdict["reasons"],
            "disposition": "ATTESTED"
            if lock_verdict["decision"] == RESUME_EXACT_MATCH
            else "HALT_ROUTE_THROUGH_ADMISSION",
        }
        if lock_verdict["decision"] != RESUME_EXACT_MATCH:
            report["halt_required"] = True
        marked: list[str] = []
        for task in db.tasks():
            if task["runtime_state"] != "EXECUTING":
                continue
            if db.live_execution_attempt(str(task["id"])) is not None:
                continue
            marker = "recovery_required:legacy_executing_without_attempt"
            if str(task.get("last_error") or "") != marker:
                db.update_task(str(task["id"]), last_error=marker)
            marked.append(str(task["id"]))
        report["executing_without_attempt"] = marked
        if marked:
            report["halt_required"] = True
        status_payload = _canonical_campaign_status(db, workspace)
        if status_payload.get("runtime_status") == "completed":
            problems: list[str] = []
            if db.active_leases():
                problems.append("active_lease")
            if db.live_execution_attempts():
                problems.append("live_execution_attempt")
            verdict = str(status_payload.get("verdict") or "")
            blockers = _campaign_completion_blockers(db, verdict) if verdict else {"verdict": []}
            for name in ("tasks", "blocking_gates"):
                if blockers.get(name):
                    problems.append(f"{name}:{','.join(blockers[name])}")
            closure = status_payload.get("closure_receipt")
            if not closure or not Path(str(closure)).is_file():
                problems.append("closure_receipt_missing")
            elif db.receipt_by_artifact(str(closure)) is None:
                problems.append("closure_receipt_unrecorded")
            report["terminal"] = {
                "verdict": verdict,
                "consistent": not problems,
                "problems": problems,
                "disposition": "CONSISTENT" if not problems else "TERMINAL_STATE_INCONSISTENT",
            }
            if problems:
                report["halt_required"] = True
        for pattern in ("receipts/verification/*.json", "receipts/gates/*/*.json"):
            for path in sorted(workspace.glob(pattern)):
                bucket = "verified" if db.receipt_by_artifact(str(path)) else "unverified"
                report["receipts"][bucket].append(str(path.relative_to(workspace)))
        if report["halt_required"]:
            report["status"] = "RUNTIME_RECONCILIATION_REQUIRED"
        ledger.append(
            "LEGACY_RUNTIME_RECONCILED",
            actor,
            {
                "status": report["status"],
                "program_lock": report["program_lock"]["decision"],
                "executing_without_attempt": marked,
                "terminal": (report["terminal"] or {}).get("disposition"),
                "unverified_receipts": len(report["receipts"]["unverified"]),
            },
        )
        return report
    finally:
        db.close()


def validate_runtime(workspace: Path) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    errors: list[str] = []
    try:
        ok, lock_errors = verify_program_lock(workspace / "runtime" / "program-lock.json")
        if not ok:
            errors.extend(lock_errors)
        ledger_ok, ledger_message = ledger.verify()
        if not ledger_ok:
            errors.append(ledger_message)
        if db.get_meta("program_digest") is None:
            errors.append("program digest missing from state")
        task_ids = {task["id"] for task in db.tasks()}
        gate_ids = {gate["id"] for gate in db.gates()}
        decision_ids = {item["id"] for item in db.decisions()}
        unknown_ids = {item["id"] for item in db.unknowns()}
        for task in db.tasks():
            for dep in task["dependencies"]:
                if dep not in task_ids:
                    errors.append(f"{task['id']}: unresolved dependency {dep}")
            for gate_id in task["completion_gates"]:
                if gate_id not in gate_ids:
                    errors.append(f"{task['id']}: unresolved completion gate {gate_id}")
            for decision_id in task["required_decisions"]:
                if decision_id not in decision_ids:
                    errors.append(f"{task['id']}: unresolved decision {decision_id}")
            for unknown_id in task["blocking_unknowns"]:
                if unknown_id not in unknown_ids:
                    errors.append(f"{task['id']}: unresolved Unknown {unknown_id}")
        for lease in db.active_leases():
            if lease["task_id"] not in task_ids:
                errors.append(f"lease references unknown task: {lease['task_id']}")
    finally:
        db.close()
    return {"status": "PASS" if not errors else "FAIL", "errors": errors}


def _porcelain(repo: Path) -> str:
    return run_git(repo, "status", "--porcelain", check=False).stdout


def ensure_clean_repository(repo: Path, workspace: Path) -> Path:
    """The checkout a campaign executes in. A dirty tree is never that checkout.

    Uncommitted files in the operator checkout stay there. They are not the
    campaign, and carrying them forward is what blocks ``make pr``. A clean
    repository is used as itself. A dirty one is left untouched, and a detached
    worktree at the same HEAD — empty porcelain — becomes the execution root.
    """
    if not _porcelain(repo).strip():
        return repo
    head = run_git(repo, "rev-parse", "HEAD").stdout.strip()
    dest = workspace / "worktrees" / "_execution"
    if dest.exists():
        current = run_git(dest, "rev-parse", "HEAD", check=False)
        if (
            (dest / ".git").exists()
            and not _porcelain(dest).strip()
            and current.returncode == 0
            and current.stdout.strip() == head
        ):
            return dest
        stamp = re.sub(r"[^0-9TZ]", "", utc_now())
        parked = workspace / "recovery" / f"_execution-{stamp}"
        parked.parent.mkdir(parents=True, exist_ok=True)
        dest.rename(parked)
        run_git(repo, "worktree", "prune", check=False)
    dest.parent.mkdir(parents=True, exist_ok=True)
    added = run_git(repo, "worktree", "add", "--detach", str(dest), head, check=False)
    if added.returncode != 0:
        detail = added.stderr.strip() or added.stdout.strip()
        raise ControllerError(f"cannot create a clean execution worktree from {repo}: {detail}")
    if _porcelain(dest).strip():
        raise ControllerError(f"execution worktree {dest} was created dirty")
    return dest


def reconcile_repositories(workspace: Path, mappings: list[str]) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    results: list[dict[str, Any]] = []
    try:
        target_by_repo = {
            target.get("repository_id"): target
            for target in db.get_meta("targets", [])
            if target.get("repository_id")
        }
        for mapping in mappings:
            if "=" not in mapping:
                raise ControllerError(f"repository mapping must be repository_id=/path: {mapping}")
            repository_id, raw_path = mapping.split("=", 1)
            if repository_id not in target_by_repo:
                raise ControllerError(
                    f"repository ID is not declared by the Blueprint: {repository_id}"
                )
            repo = Path(raw_path).expanduser().resolve()
            if run_git(repo, "rev-parse", "--git-dir", check=False).returncode != 0:
                raise ControllerError(f"not a Git repository: {repo}")
            repo = ensure_clean_repository(repo, workspace)
            branch = run_git(repo, "branch", "--show-current").stdout.strip()
            head = run_git(repo, "rev-parse", "HEAD").stdout.strip()
            dirty = bool(run_git(repo, "status", "--porcelain").stdout.strip())
            remote = (
                run_git(repo, "remote", "get-url", "origin", check=False).stdout.strip() or None
            )
            target = target_by_repo[repository_id]
            record = {
                "repository_id": repository_id,
                "target_id": target["id"],
                "local_path": str(repo),
                "current_branch": branch,
                "head_sha": head,
                "dirty": dirty,
                "remote_url": remote,
                "reconciled_at": utc_now(),
            }
            db.upsert_repository(
                repository_id,
                target["id"],
                **{k: v for k, v in record.items() if k not in {"repository_id", "target_id"}},
            )
            results.append(record)
        ledger.append("REPOSITORIES_RECONCILED", "controller", {"repositories": results})
    finally:
        db.close()
    return {"status": "RECONCILED", "repositories": results}


def _evidence_valid(db: StateDB, evidence_id: str) -> bool:
    item = db.evidence(evidence_id)
    if item is None:
        return False
    status = item.get("status")
    if status in {"invalidated", "expired", "UNKNOWN", "planned"}:
        return False
    # STATE_MODEL.evidence_result: UNKNOWN is non-passing, and a FAIL or BLOCKED
    # result is not evidence FOR anything. `verify_attempt` records a FAILED
    # verdict with `result: FAIL, status: available`; it must not satisfy a
    # decision, an unknown, a gate, or a waiver.
    if str(item.get("result") or "") in {"FAIL", "BLOCKED", "UNKNOWN"}:
        return False
    expires_at = item.get("expires_at")
    if expires_at and parse_time(expires_at) <= dt.datetime.now(dt.UTC):
        return False
    return True


# --- owner decisions with provenance (lane P1-E, owner decision D1 = C) ------------------
#
# A decision becomes `accepted` from exactly two places: intake of a campaign-source
# decision that carries the owner's own statement (`owner_evidence`, relayed or direct), or
# `set-decision ... accepted --actor operator` corroborated by a host prompt-hook receipt.
# No agent signs as the operator: every other actor may set pending or rejected, never
# accepted, and a source decision marked accepted without valid owner evidence stays
# blocking.

OWNER_EVIDENCE_FIELDS = (
    "statement",
    "statement_sha256",
    "said_at",
    "source",
    "recorded_by",
    "source_ref",
)
OWNER_EVIDENCE_SOURCES = frozenset({"relayed", "direct"})
OPERATOR_ACTOR = "operator"


def owner_evidence_errors(evidence: Any) -> list[str]:
    """Why ``evidence`` is not a valid owner statement; empty when it is."""
    if not isinstance(evidence, Mapping):
        return ["owner_evidence is missing or not a mapping"]
    errors = [
        f"owner_evidence.{name} is missing"
        for name in OWNER_EVIDENCE_FIELDS
        if not isinstance(evidence.get(name), str) or not str(evidence.get(name)).strip()
    ]
    if errors:
        return errors
    if evidence["source"] not in OWNER_EVIDENCE_SOURCES:
        errors.append(
            f"owner_evidence.source {evidence['source']!r} is not one of "
            f"{sorted(OWNER_EVIDENCE_SOURCES)}"
        )
    digest = hashlib.sha256(str(evidence["statement"]).encode("utf-8")).hexdigest()
    if evidence["statement_sha256"] != digest:
        errors.append("owner_evidence.statement_sha256 does not match the statement")
    return errors


def owner_statement_actor(evidence: Mapping[str, Any]) -> str:
    """The ledger actor of an intake acceptance; never the string ``operator``."""
    return f"intake:owner_statement:{evidence['source']}:{evidence['recorded_by']}"


def owner_statement_evidence_id(decision_id: str) -> str:
    return f"{decision_id}-OWNER-STATEMENT"


def _intake_decision(
    decision: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None, list[str]]:
    """(decision to store, owner-statement evidence record or None, refusal reasons).

    An ``accepted`` decision is kept accepted only with valid owner evidence; then its
    evidence ids gain the owner-statement record. Otherwise it is stored pending, so it
    blocks exactly as an unaccepted decision does today.
    """
    item = dict(decision)
    if item.get("status") != "accepted":
        return item, None, []
    errors = owner_evidence_errors(item.get("owner_evidence"))
    if errors:
        item["status"] = "pending"
        return item, None, errors
    evidence = item["owner_evidence"]
    record = {
        "id": owner_statement_evidence_id(str(item["id"])),
        "kind": OWNER_STATEMENT_KIND,
        "status": "available",
        "result": "PASS",
        "decision_id": item["id"],
        **{name: evidence[name] for name in OWNER_EVIDENCE_FIELDS},
    }
    item["evidence_ids"] = [*list(item.get("evidence_ids") or []), record["id"]]
    return item, record, []


#: The host prompt-hook recorder that holds operator receipts (#1499).
_OPERATOR_RECORDER = Path("ops") / "autonomy" / "operator_merge_instruction.py"
_OPERATOR_RECORDER_MODULE = "pec_operator_instruction_recorder"


def _operator_recorder() -> Any | None:
    """Bind ``ops/autonomy/operator_merge_instruction.py`` by file location.

    The governance checkout this template ships in comes first, then
    ``$HOME/.cursor-governance``. None when neither carries it, which the
    caller reports as OPERATOR_RECEIPT_UNAVAILABLE.
    """
    roots = [Path(__file__).resolve().parents[6], Path.home() / ".cursor-governance"]
    for root in roots:
        source = root / _OPERATOR_RECORDER
        if not source.is_file():
            continue
        existing = sys.modules.get(_OPERATOR_RECORDER_MODULE)
        if existing is not None and Path(getattr(existing, "__file__", "")).resolve() == (
            source.resolve()
        ):
            return existing
        spec = importlib.util.spec_from_file_location(_OPERATOR_RECORDER_MODULE, source)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules[_OPERATOR_RECORDER_MODULE] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(_OPERATOR_RECORDER_MODULE, None)
            raise
        if hasattr(module, "decision_acceptance_verdict"):
            return module
    return None


def _operator_receipt_verdict(
    workspace: Path, decision_id: str, *, consume: bool = False
) -> dict[str, Any]:
    """Whether a host prompt-hook operator receipt corroborates accepting ``decision_id``.

    The verifier is ``decision_acceptance_verdict`` in
    ``ops/autonomy/operator_merge_instruction.py``: only a host-recorded
    ``accept decision <id>`` receipt counts, bound to this decision, the
    workspace that holds it, the decision record's revision digest and the
    recording session, and carried by a human turn of that session's host
    transcript. It refuses a replay, a stale revision and an agent-authored
    receipt, and it authorizes nothing but this one acceptance
    (INV-DECISION-ACCEPT-01). ``consume=True`` spends the receipt.

    The agent runs this reader, so it reads only the account's receipt store
    (``account_store_path``: the password-database home, never ``$HOME`` and
    never an environment override). A store the agent names is not the
    operator's.
    """
    recorder = _operator_recorder()
    if recorder is None:
        return {
            "ok": False,
            "code": "OPERATOR_RECEIPT_UNAVAILABLE",
            "reason": (
                "OPERATOR_RECEIPT_UNAVAILABLE: ops/autonomy/operator_merge_instruction.py "
                f"is not reachable, so accepting {decision_id} as the operator cannot be "
                "corroborated"
            ),
        }
    verdict = recorder.decision_acceptance_verdict(
        decision_id, workspace=workspace, path=recorder.account_store_path(), consume=consume
    )
    receipt = verdict.get("receipt") or {}
    return {
        "ok": bool(verdict.get("ok")),
        "code": verdict.get("code"),
        "reason": verdict.get("reason"),
        "receipt_id": receipt.get("id"),
        "decision_revision_sha256": receipt.get("decision_revision_sha256"),
        "session_id": receipt.get("session_id"),
    }


def _realize_planned_evidence(
    db: StateDB,
    workspace: Path,
    task_id: str,
    candidate_sha: str | None,
    verification: Mapping[str, Any],
) -> None:
    """Declared evidence whose collection is this task's own validation.

    Bootstrap materializes declared evidence requirements as ``planned`` rows.
    A requirement collected at task validation is realized when the task its
    gates scope verifies PASSED_LOCAL: status available, result PASS, bound
    to the candidate revision, produced by the Controller. Without this step
    a completion gate that requires such evidence can only ever see it
    planned (GATE_EVIDENCE_STALE) and stays UNKNOWN.
    """
    lock_path = workspace / "runtime" / "program-lock.json"
    try:
        lock = load_json(lock_path)
    except (OSError, ValueError):
        return
    gate_scopes: dict[str, set[str]] = {}
    for gate in lock.get("gates") or []:
        if not isinstance(gate, dict):
            continue
        gate_scopes[str(gate.get("id") or "")] = {
            str(item) for item in ((gate.get("scope") or {}).get("task_ids") or [])
        }
    revision = str(candidate_sha or "").strip()
    for item in lock.get("evidence") or []:
        if not isinstance(item, dict):
            continue
        if str(item.get("status") or "") != "planned":
            continue
        if str(item.get("method") or "") != "command":
            continue
        scoped: set[str] = set()
        for support in item.get("supports") or []:
            scoped |= gate_scopes.get(str(support), set())
        if task_id not in scoped:
            continue
        realized = dict(item)
        realized.update(
            {
                "status": "available",
                "environment": "local_worktree",
                "producer": "Program Execution Controller",
                "produced_at": verification.get("verified_at") or utc_now(),
                "revision": revision,
                "digest": verification.get("receipt_digest"),
                "result": "PASS",
            }
        )
        db.upsert_evidence(realized)


def _require_ledger_integrity(ledger: EventLedger) -> None:
    """A Program-state transition never lands on top of a tampered ledger.

    `verify()` used to run only where a reader happened to ask; a middle event
    could be rewritten and every later mutation still appended on top of it.
    Every transition that changes Program truth checks the chain first.
    """
    ok, message = ledger.verify()
    if not ok:
        raise ControllerError(
            f"ledger integrity failure; refusing to mutate Program state: {message}"
        )


def _risk_tier_policy() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "policy" / "risk-tiers.yaml"
    if not path.is_file():
        raise ControllerError(f"risk tier policy missing: {path}")
    document = load_json_or_yaml(path)
    tiers = document.get("tiers") if isinstance(document, dict) else None
    if not isinstance(tiers, dict):
        raise ControllerError(f"risk tier policy has no tiers: {path}")
    return tiers


def _budget_tier(task: dict[str, Any]) -> str:
    """Blueprint tier, raised when a registered Source Contract names a higher one."""
    tier = str(task.get("risk_tier") or "")
    path = task.get("source_contract_path")
    if not path:
        return tier
    try:
        contract = load_json(Path(str(path)))
    except (OSError, ValueError, TypeError):
        return tier
    if not isinstance(contract, dict):
        return tier
    contract_tier = str(contract.get("risk_tier") or "")
    if RISK_ORDER.get(contract_tier, -1) > RISK_ORDER.get(tier, -1):
        return contract_tier
    return tier


def _max_attempts(task: dict[str, Any]) -> int:
    """The retry budget the risk policy grants this task. Undefined is refused."""
    tier = _budget_tier(task)
    policy = _risk_tier_policy().get(tier)
    budget = (policy or {}).get("max_attempts") if isinstance(policy, dict) else None
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        raise ControllerError(
            f"risk tier {tier!r} declares no positive max_attempts; retries are finite or refused"
        )
    return budget


ACTIVE_RUNTIME_STATES = {
    "LEASED",
    "PREPARED",
    "CONTRACTED",
    "EXECUTING",
    "SUBMITTED",
    "VERIFYING",
    "PASSED_LOCAL",
}


def _current_work(tasks: list[dict[str, Any]]) -> dict[str, str] | None:
    for task in tasks:
        state = str(task.get("runtime_state") or "")
        if state in ACTIVE_RUNTIME_STATES:
            return {"task_id": str(task["id"]), "runtime_state": state}
    return None


def _campaign_integration_branch(workspace: Path) -> str | None:
    status = read_campaign_status(workspace) or {}
    campaign_id = str(status.get("campaign_id") or "").strip()
    if not campaign_id or campaign_id == "unknown":
        return None
    return f"campaign/{campaign_id}"


def _integration_branch_in_force(db: StateDB, workspace: Path, task: dict[str, Any]) -> bool:
    """Is fan-in through `campaign/<id>` live for this task's repository?

    The same test `_integrate_candidate` applies: a named integration branch
    that does not exist in the reconciled repository is not in force, and a
    standalone runtime keeps PASSED_LOCAL as a satisfying dependency state.
    """
    branch = _campaign_integration_branch(workspace)
    if branch is None or not task.get("repository_id"):
        return False
    repo = db.repository(str(task["repository_id"]))
    if repo is None or not repo.get("local_path"):
        return False
    repo_path = Path(str(repo["local_path"]))
    if not repo_path.is_dir():
        return False
    return (
        run_git(repo_path, "rev-parse", "--verify", f"refs/heads/{branch}", check=False).returncode
        == 0
    )


def _lease_base_sha(workspace: Path, repo: dict[str, Any], task_id: str) -> str:
    """Local execution lineage comes from the campaign integration branch.

    STACK.json and PR bases describe publication topology only; they never
    choose a local task execution base. When the reconciled repository carries
    the campaign integration branch (`campaign/<campaign_id>`), every task
    worktree fans out from that branch's current clean HEAD — dependent tasks
    see accumulated fan-in because verified candidates are integrated back
    into the branch before their task COMPLETEs. Without an integration
    branch (a standalone Controller runtime), the reconciled repository head
    remains the base.
    """
    del task_id  # lineage is per-campaign, never per-task publication routing
    repo_path = Path(repo["local_path"])
    branch = _campaign_integration_branch(workspace)
    if branch is None:
        return str(repo["head_sha"])
    resolved = run_git(repo_path, "rev-parse", "--verify", f"refs/heads/{branch}", check=False)
    if resolved.returncode != 0:
        # No integration branch in this repository: campaign lineage is not in
        # force here (standalone Controller runtimes never create one).
        return str(repo["head_sha"])
    sha = resolved.stdout.strip()
    kind = run_git(repo_path, "cat-file", "-t", sha, check=False)
    if kind.returncode != 0 or kind.stdout.strip() != "commit":
        raise ControllerError(f"campaign integration head is not a commit: {branch}={sha}")
    # The lease base is the commit. Porcelain in the parent checkout does not
    # enter the task worktree `git worktree add` creates from this SHA.
    recorded = str(repo.get("head_sha") or "")
    if recorded and recorded != sha:
        ancestry = run_git(repo_path, "merge-base", "--is-ancestor", recorded, sha, check=False)
        if ancestry.returncode != 0:
            raise ControllerError(
                f"campaign integration branch {branch} does not descend from the "
                f"reconciled repository record {recorded}; reconcile before leasing"
            )
    return sha


def _refuse_operator_memo_cwd(workspace: Path) -> None:
    launch_path = workspace / "runtime" / "LAUNCH.json"
    if not launch_path.is_file():
        return
    launch = load_json(launch_path)
    if launch.get("load_operator_brief") is not False:
        return
    brief = launch.get("operator_brief") or launch.get("brief_path")
    if not brief:
        return
    cwd = Path.cwd().resolve()
    memo = Path(str(brief)).expanduser().resolve()
    if cwd == memo or cwd == memo.parent:
        raise ControllerError("pec start refuses operator memo as working context")


def _gate_satisfied(db: StateDB, gate: dict[str, Any]) -> bool:
    if gate["result"] == "PASS":
        return True
    if gate["result"] != "NOT_APPLICABLE_WITH_REASON" or not gate.get("evaluation_receipt"):
        return False
    receipt_path = Path(gate["evaluation_receipt"])
    if not receipt_path.is_file():
        return False
    # Deliberately broad and fail-CLOSED: any fault reading or validating the
    # waiver returns False, i.e. "no active waiver". Narrowing risks a fault
    # propagating as an exception where the caller expects a boolean verdict.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        receipt = load_json(receipt_path)
        waiver_id = receipt.get("waiver_id")
        waiver = db.waiver(waiver_id) if waiver_id else None
        return bool(
            waiver
            and waiver.get("status") == "active"
            and gate["id"] in (waiver.get("scope") or [])
            and parse_time(waiver["expires_at"]) > dt.datetime.now(dt.UTC)
            and all(_evidence_valid(db, item) for item in waiver.get("evidence_ids") or [])
        )
    except Exception:
        return False


def _approval_valid(
    db: StateDB, task: dict[str, Any], repo: dict[str, Any] | None, requested_actions: list[str]
) -> bool:
    requires = task["risk_tier"] == "T4" or "destructive_change" in requested_actions
    if not requires:
        return True
    if repo is None:
        return False
    now = dt.datetime.now(dt.UTC)
    program_digest = db.get_meta("program_digest")
    for approval in db.approvals():
        if approval.get("action") != "execute_task":
            continue
        if approval.get("task_id") != task["id"] or approval.get("target_id") != task["target_id"]:
            continue
        if approval.get("repository_id") != task.get("repository_id"):
            continue
        if approval.get("program_digest") != program_digest or approval.get("base_sha") != repo.get(
            "head_sha"
        ):
            continue
        if not set(requested_actions) <= set(approval.get("permits") or []):
            continue
        if set(requested_actions) & set(approval.get("forbids") or []):
            continue
        if not all(
            _evidence_valid(db, item) for item in approval.get("prerequisite_evidence_ids") or []
        ):
            continue
        if parse_time(approval["expires_at"]) <= now:
            continue
        return True
    return False


def lock_trusted_for_task(workspace: Path, task_id: str) -> bool:
    """Is the locked plan still authoritative for this one task?

    Editing one task card used to make every task in the program unready and
    every verification STALE, because the lock is verified at file granularity
    and all task cards share a file. That conflates the definition of a task
    with the history recorded against every other task.

    A task is judged against its own definition: unchanged means the lock still
    describes it, whatever was edited elsewhere in the file. When the change
    cannot be attributed to particular tasks, `stale_task_ids` says so and the
    global verdict stands.
    """
    lock_path = workspace / "runtime" / "program-lock.json"
    stale = stale_task_ids(lock_path)
    if stale is None:
        return verify_program_lock(lock_path)[0]
    return task_id not in stale


# Readiness reason kinds (ADR-0023). "waiting" is ordinary sequencing or a
# setup step the runtime can deterministically progress toward; "blocking" is
# a genuine inability to proceed; "state" is a runtime lifecycle position
# (already executing, terminal) that is neither waiting nor blocked.
_WAITING = "waiting"
_BLOCKING = "blocking"
_STATE = "state"


#: A verification mechanism that can actually produce a verdict. `inspection`
#: alone cannot: it yields a reading, not the pass/fail the Controller acts on.
_TERMINAL_VERIFICATION_METHODS = {"command", "command_and_inspection", "external_adapter"}

#: Ceiling flags that make a task mutating, and so require a terminal verifier.
_MUTATING_AUTHORIZATIONS = ("local_write", "commit", "destructive_change")


def missing_terminal_verifier(task: dict[str, Any]) -> bool:
    """A mutating repo-local task the Controller could never verify.

    Acceptance already refuses this before a Blueprint is sealed. This is the
    defence in depth: a lock written before that rule existed, or a task that
    reached runtime by some other path, would otherwise be claimable and fail
    only at `verify` — after the worker had already changed the repository.
    Readiness is where that costs nothing.
    """
    if str(task.get("execution_kind") or "").strip() != "repo_local":
        return False
    ceiling = task.get("authorization_ceiling") or {}
    if not any(bool(ceiling.get(action)) for action in _MUTATING_AUTHORIZATIONS):
        return False
    mechanisms = task.get("verification_mechanisms") or []
    return not any(
        isinstance(item, dict) and str(item.get("method") or "") in _TERMINAL_VERIFICATION_METHODS
        for item in mechanisms
    )


def _gate_prerequisite_kind(gate: dict[str, Any] | None) -> str:
    """Classify an unsatisfied gate prerequisite (ADR-0023).

    A gate that has not yet been evaluated (result UNKNOWN) is an ordering
    condition: waiting. A missing gate, an authoritative FAIL/BLOCKED result,
    or an evaluated waiver that no longer holds is a real blocker.
    """
    if gate is None:
        return _BLOCKING
    result = str(gate.get("result") or "UNKNOWN")
    if result in {"FAIL", "BLOCKED", "NOT_APPLICABLE_WITH_REASON"}:
        return _BLOCKING
    return _WAITING


def task_readiness_detail(
    db: StateDB, task: dict[str, Any], workspace: Path | None = None
) -> dict[str, Any]:
    """One authoritative readiness evaluation, with classified reasons.

    Every check below is preserved from the pre-ADR-0023 evaluation; the only
    change is that each reason is classified as waiting (sequencing / setup
    not yet prepared), blocking (genuine inability to proceed), or state
    (runtime lifecycle position). Eligibility itself is unchanged: any reason
    at all refuses a claim.
    """
    entries: list[tuple[str, str]] = []
    adaptation: dict[str, Any] = {
        "dependency_overrides": {},
        "scoped_unknowns": [],
    }
    if workspace is not None:
        if not lock_trusted_for_task(workspace, str(task["id"])):
            entries.append((_BLOCKING, "program_lock_stale_or_invalid"))
        try:
            from .replan import plan_adaptation

            adaptation = plan_adaptation(workspace)
        except ControllerError:
            # Replan layer unavailable or plan revision not yet initialized;
            # readiness falls back to the locked plan alone.
            pass
    if db.get_meta("global_halt", False):
        entries.append((_BLOCKING, "global_halt"))
    if task["definition_status"] != "ready":
        entries.append((_BLOCKING, f"definition_not_ready:{task['definition_status']}"))
    if missing_terminal_verifier(task):
        entries.append((_BLOCKING, "missing_terminal_verifier"))
    if task["runtime_state"] in {
        "LEASED",
        "PREPARED",
        "CONTRACTED",
        "EXECUTING",
        "SUBMITTED",
        "VERIFYING",
        "PASSED_LOCAL",
        "COMPLETED",
        "CANCELLED",
    }:
        entries.append((_STATE, f"runtime_state_not_claimable:{task['runtime_state']}"))
    override = adaptation["dependency_overrides"].get(task["id"])
    effective_dependencies = list(task["dependencies"])
    if override:
        removed = set(override.get("remove") or [])
        effective_dependencies = [dep for dep in effective_dependencies if dep not in removed]
        for dep in override.get("add") or []:
            if dep not in effective_dependencies:
                effective_dependencies.append(dep)
    # Under a campaign integration branch a dependency's work reaches the
    # successor's base only at COMPLETED (fan-in). PASSED_LOCAL work is still
    # sitting on its task branch, so a successor claimed against it would base
    # on a lineage that lacks exactly the change it depends on.
    integrated_only = workspace is not None and _integration_branch_in_force(db, workspace, task)
    satisfied = {"COMPLETED"} if integrated_only else {"PASSED_LOCAL", "COMPLETED"}
    for dep in effective_dependencies:
        dependency = db.task(dep)
        if dependency is None or dependency["runtime_state"] not in satisfied:
            entries.append((_WAITING, f"dependency_not_complete:{dep}"))
    for decision_id in task["required_decisions"]:
        decision = db.decision(decision_id)
        if decision is None or decision["status"] != "accepted" or not decision["evidence_ids"]:
            entries.append((_BLOCKING, f"required_decision_not_accepted:{decision_id}"))
    for unknown_id in task["blocking_unknowns"]:
        item = db.unknown(unknown_id)
        if (
            item is None
            or item["status"] not in {"resolved", "accepted_risk", "superseded"}
            or not item["evidence_ids"]
        ):
            entries.append((_BLOCKING, f"blocking_unknown:{unknown_id}"))
    for scoped in adaptation["scoped_unknowns"]:
        if task["id"] in (scoped.get("blocked_task_ids") or []) and scoped.get("unknown_id"):
            entries.append((_BLOCKING, f"scoped_runtime_unknown:{scoped['unknown_id']}"))
    for evidence_id in task["required_evidence"]:
        if not _evidence_valid(db, evidence_id):
            entries.append((_BLOCKING, f"required_evidence_missing_or_invalid:{evidence_id}"))
    waves = {wave["id"]: wave for wave in db.get_meta("waves", [])}
    wave = waves.get(task["wave_id"])
    gates = {gate["id"]: gate for gate in db.gates()}
    if wave:
        for predecessor_id in wave.get("depends_on") or []:
            predecessor = waves.get(predecessor_id)
            if predecessor is None:
                entries.append((_BLOCKING, f"unknown_predecessor_wave:{predecessor_id}"))
                continue
            for predecessor_task_id in predecessor.get("task_ids") or []:
                predecessor_task = db.task(predecessor_task_id)
                if predecessor_task is None or predecessor_task["runtime_state"] != "COMPLETED":
                    entries.append(
                        (
                            _WAITING,
                            "predecessor_wave_task_not_completed:"
                            f"{predecessor_id}:{predecessor_task_id}",
                        )
                    )
            for gate_id in predecessor.get("exit_gate_ids") or []:
                gate = gates.get(gate_id)
                if gate is None or not _gate_satisfied(db, gate):
                    entries.append(
                        (
                            _gate_prerequisite_kind(gate),
                            f"predecessor_wave_exit_gate_not_satisfied:{predecessor_id}:{gate_id}",
                        )
                    )
        for gate_id in wave.get("entry_gate_ids") or []:
            gate = gates.get(gate_id)
            if gate is None or not _gate_satisfied(db, gate):
                entries.append(
                    (_gate_prerequisite_kind(gate), f"entry_gate_not_satisfied:{gate_id}")
                )
    repo = None
    requested_actions: list[str] = []
    if task["execution_kind"] == "repo_local":
        repo = db.repository(task["repository_id"])
        if repo is None or not repo.get("head_sha"):
            # Setup not prepared yet; `pec reconcile` deterministically clears it.
            entries.append((_WAITING, "repository_not_reconciled"))
        # `dirty` stays on the repository row as evidence. It does not block:
        # reconcile binds a clean execution worktree, and a task worktree is
        # created from the commit SHA, so parent porcelain is not the campaign.
        if task["scope_status"] != "exact" or not task.get("source_contract_path"):
            # Setup not prepared yet; draft/register-contract deterministically clears it.
            entries.append((_WAITING, "source_contract_incomplete"))
        else:
            try:
                contract = validate_source_contract(
                    load_json(Path(task["source_contract_path"])), task
                )
                requested_actions = contract["requested_actions"]
                if any(
                    action not in set(LOCALLY_EXECUTABLE_ACTIONS) for action in requested_actions
                ):
                    entries.append((_BLOCKING, "requested_action_requires_uninstalled_adapter"))
            except Exception as exc:
                entries.append((_BLOCKING, f"source_contract_invalid:{exc}"))
        if db.active_lease_for_task(task["id"]) is not None:
            entries.append((_STATE, "task_already_leased"))
    if not _approval_valid(db, task, repo, requested_actions):
        entries.append((_BLOCKING, "required_approval_missing_or_invalid"))
    return {
        "eligible": not entries,
        "waiting_reasons": [reason for kind, reason in entries if kind == _WAITING],
        "blocking_reasons": [reason for kind, reason in entries if kind == _BLOCKING],
        "state_reasons": [reason for kind, reason in entries if kind == _STATE],
        "reasons": [reason for _, reason in entries],
    }


def task_readiness(
    db: StateDB, task: dict[str, Any], workspace: Path | None = None
) -> tuple[bool, list[str]]:
    detail = task_readiness_detail(db, task, workspace)
    return detail["eligible"], detail["reasons"]


def _task_classification(task: dict[str, Any], detail: dict[str, Any]) -> str:
    """ready / waiting / blocked / in_progress / terminal (ADR-0023)."""
    state = str(task.get("runtime_state") or "")
    if state in ACTIVE_RUNTIME_STATES:
        return "in_progress"
    if state in {"COMPLETED", "CANCELLED"}:
        return "terminal"
    if detail["eligible"]:
        return "ready"
    if detail["blocking_reasons"]:
        return "blocked"
    return "waiting"


def status(workspace: Path) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        tasks = []
        for task in db.tasks():
            detail = task_readiness_detail(db, task, workspace)
            repo = db.repository(str(task.get("repository_id") or ""))
            latest = db.latest_attempt(str(task["id"]))
            consumed = max(
                int(task.get("attempts") or 0),
                int((latest or {}).get("attempt_number") or 0),
                db.next_execution_attempt_number(str(task["id"])) - 1,
            )
            try:
                max_attempts = _max_attempts(task)
            except ControllerError:
                max_attempts = None
            tasks.append(
                {
                    "id": task["id"],
                    "runtime_state": task["runtime_state"],
                    "definition_status": task["definition_status"],
                    "target_id": task["target_id"],
                    "repository_id": task.get("repository_id"),
                    "repository_local_path": (repo or {}).get("local_path"),
                    "consumed_attempts": consumed,
                    "max_attempts": max_attempts,
                    "eligible": detail["eligible"],
                    "classification": _task_classification(task, detail),
                    "waiting_reasons": detail["waiting_reasons"],
                    "blocking_reasons": detail["blocking_reasons"],
                    # Genuine blocking reasons only; sequencing lives in
                    # waiting_reasons and the full set in reasons (ADR-0023).
                    "blockers": detail["blocking_reasons"],
                    "reasons": detail["reasons"],
                    "execution_attempt": _attempt_summary(db.live_execution_attempt(task["id"])),
                }
            )
        ledger_ok, ledger_message = ledger.verify()
        program = db.get_meta("program") or {}
        admission_draft = bool(db.get_meta("admission_draft", False))
        definition_status = "draft" if admission_draft else program.get("definition_status")
        campaign_root = Path.home() / ".l9/autonomy/campaigns"
        plan_revision = None
        try:
            from .replan import current_plan_revision

            plan = current_plan_revision(workspace)
            plan_revision = {
                "plan_revision": plan["plan_revision"],
                "active_replan_revision_id": plan.get("active_replan_revision_id"),
            }
        except ControllerError:
            # Runtime predates the replan layer; durable plan revision is unavailable.
            plan_revision = None
        return {
            "program": program,
            "program_digest": db.get_meta("program_digest"),
            "global_halt": db.get_meta("global_halt", False),
            "plan_revision": plan_revision,
            "current": _current_work(tasks),
            "definition_status": definition_status,
            "admission_draft": admission_draft,
            "campaign_status": _canonical_campaign_status(db, workspace)
            or {
                "source_status": "operator_intake",
                "runtime_status": "operator_intake",
            },
            "autonomy_plane": {
                "authoritative": False,
                "note": (
                    "Program Controller is authoritative; autonomy campaign "
                    "packets are not a second scheduler"
                ),
                "campaign_packets_present": bool(
                    campaign_root.is_dir() and any(campaign_root.glob("*.json"))
                ),
            },
            "tasks": tasks,
            "repositories": db.repositories(),
            "gates": db.gates(),
            "decisions": db.decisions(),
            "unknowns": db.unknowns(),
            "active_leases": db.active_leases(),
            "live_execution_attempts": [
                _attempt_summary(item) for item in db.live_execution_attempts()
            ],
            "ledger": {"valid": ledger_ok, "message": ledger_message},
        }
    finally:
        db.close()


def _attempt_summary(attempt: dict[str, Any] | None) -> dict[str, Any] | None:
    if attempt is None:
        return None
    return {
        "attempt_id": attempt["attempt_id"],
        "task_id": attempt["task_id"],
        "attempt_number": attempt["attempt_number"],
        "lease_id": attempt["lease_id"],
        "state": attempt["state"],
        "fence_status": attempt["fence_status"],
        "provider_ref": attempt.get("provider_ref"),
        "provider_execution_id": attempt.get("provider_execution_id"),
        "baseline_digest": attempt["baseline_digest"],
        "started_at": attempt["started_at"],
    }


def _settle_live_attempt(
    db: StateDB,
    task_id: str,
    *,
    state: str,
    terminal_status: str | None = None,
    reason: str | None = None,
    fence: bool = False,
) -> dict[str, Any] | None:
    """Move the task's live attempt (if any) to a settled state. Idempotent."""
    attempt = db.live_execution_attempt(task_id)
    if attempt is None:
        return None
    fields: dict[str, Any] = {
        "state": state,
        "terminal_at": utc_now(),
        "terminal_status": terminal_status or state,
        "reason": reason,
    }
    if fence:
        fields["fence_status"] = FENCE_FENCED
        fields["fenced_at"] = fields["terminal_at"]
    db.update_execution_attempt(str(attempt["attempt_id"]), **fields)
    return db.execution_attempt(str(attempt["attempt_id"]))


def next_tasks(workspace: Path) -> dict[str, Any]:
    db, _ = open_runtime(workspace)
    try:
        ready: list[dict[str, Any]] = []
        waiting: list[dict[str, Any]] = []
        blocked: list[dict[str, Any]] = []
        in_progress: list[dict[str, Any]] = []
        terminal: list[dict[str, Any]] = []
        admission_draft = bool(db.get_meta("admission_draft", False))
        for task in db.tasks():
            detail = task_readiness_detail(db, task, workspace)
            classification = _task_classification(task, detail)
            item = {
                "id": task["id"],
                "title": task["title"],
                "wave_id": task["wave_id"],
                "target_id": task["target_id"],
                "repository_id": task.get("repository_id"),
                "waiting_reasons": detail["waiting_reasons"],
                "blocking_reasons": detail["blocking_reasons"],
                # Genuine blocking reasons only (ADR-0023); ordering waits are
                # never blockers. The full machine-readable set is `reasons`.
                "blockers": detail["blocking_reasons"],
                "reasons": detail["reasons"],
            }
            if admission_draft:
                # An unadmitted draft cannot execute anything: that is a
                # genuine blocker on every task, not sequencing.
                item["blocking_reasons"] = detail["blocking_reasons"] + ["admission_draft"]
                item["blockers"] = item["blocking_reasons"]
                item["reasons"] = detail["reasons"] + ["admission_draft"]
                blocked.append(item)
            elif classification == "in_progress":
                # Already claimed or executing: not claimable, but neither
                # waiting nor blocked (ADR-0023).
                item["runtime_state"] = task["runtime_state"]
                in_progress.append(item)
            elif classification == "terminal":
                # COMPLETED/CANCELLED work is done, not blocked.
                item["runtime_state"] = task["runtime_state"]
                terminal.append(item)
            elif classification == "ready":
                ready.append(item)
            elif classification == "blocked":
                blocked.append(item)
            else:
                waiting.append(item)
        children: list[dict[str, Any]] = []
        try:
            from .replan import plan_adaptation

            adaptation = plan_adaptation(workspace)
        except ControllerError:
            adaptation = {"runtime_child_tasks": {}, "scoped_unknowns": []}
        for parent_id, child_ids in adaptation["runtime_child_tasks"].items():
            parent = db.task(parent_id)
            if parent is None:
                continue
            for child_id in child_ids:
                children.append(
                    {
                        "id": child_id,
                        "title": f"{parent['title']} / {child_id}",
                        "runtime_only": True,
                        "parent_task_id": parent_id,
                        "parent_authority": parent.get("authorization_ceiling", {}),
                        "blockers": ["runtime_split_child_pending_admission"],
                    }
                )
        return {
            "ready": ready,
            "waiting": waiting,
            "blocked": blocked,
            "in_progress": in_progress,
            "terminal": terminal,
            "current": _current_work(db.tasks()),
            "runtime_split_children": children,
            "definition_status": "draft" if admission_draft else None,
            "admission_draft": admission_draft,
        }
    finally:
        db.close()


def _claim_autonomy_projection(
    task: dict[str, Any], lease: dict[str, Any]
) -> dict[str, Any] | None:
    """Emit autonomy_action_id + packet skeleton. No autonomy-side mutation.

    Returns None rather than raising. The caller invokes this *after* the task
    has durably transitioned to LEASED and the ledger event is on disk, so any
    exception escaping here would abandon a lease no worker ever received:
    the task reads in_progress while the caller sees a failed claim. This is a
    projection, never an authority -- ``contract_mapper.require_coherent_actions``
    deliberately raises ContractActionError on an incoherent action set, and that
    is a fact about the contract, not a reason to lose the claim.
    """

    path = task.get("source_contract_path")
    if not path or not Path(path).is_file():
        return None
    pe_root = Path(__file__).resolve().parents[4]
    mapper = pe_root / "integrations" / "autonomy-control-plane"
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    if str(mapper) not in sys.path:
        sys.path.insert(0, str(mapper))
    try:
        from contract_mapper import map_program_contract

        contract = load_json(Path(path))
        mapped = map_program_contract(
            {
                **contract,
                "task_id": task["id"],
                "base_sha": lease.get("base_sha"),
                "branch": lease.get("branch"),
                "program_digest": contract.get("program_digest"),
            },
            adapter_id="controller",
            attempt_number=1,
        )
        ids = mapped["ids"]
    except Exception as exc:
        # Explicit, not silent: a broken mapper and "this task has no contract
        # to project" must not look identical to whoever reads the lease. The
        # claim still stands -- that is the whole point of the guard.
        return {"autonomy_projection_error": f"{type(exc).__name__}: {exc}"}
    return {
        "autonomy_action_id": ids["action_id"],
        "autonomy_packet_skeleton": {
            "campaign_id": ids["campaign_id"],
            "graph_id": ids["graph_id"],
            "action_id": ids["action_id"],
        },
    }


def claim_task(
    workspace: Path,
    task_id: str,
    holder: str,
    ttl_hours: int = 8,
    ttl_minutes: int | None = None,
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None:
            raise ControllerError(f"unknown task: {task_id}")
        ok, blockers = task_readiness(db, task, workspace)
        if not ok:
            raise ControllerError("task not eligible: " + ", ".join(blockers))
        ensure_campaign_active(workspace, holder, db, ledger)
        if task["execution_kind"] != "repo_local" or not task.get("repository_id"):
            raise ControllerError("only repo_local tasks use worker leases")
        if task["runtime_state"] != "ELIGIBLE":
            db.transition_task(task_id, "ELIGIBLE")
            ledger.append("TASK_BECAME_ELIGIBLE", "controller", {"task_id": task_id})
        repo = db.repository(task["repository_id"])
        assert repo is not None
        issued = dt.datetime.now(dt.UTC).replace(microsecond=0)
        minutes = ttl_minutes if ttl_minutes is not None else ttl_hours * 60
        if minutes <= 0:
            raise ControllerError(
                "lease TTL must be a positive number of minutes",
                error_code="LEASE_TTL_INVALID",
            )
        lease_id = f"lease-{uuid.uuid4().hex[:16]}"
        branch = f"pec/{task['wave_id'].lower()}/{task_id.lower()}"
        base_sha = _lease_base_sha(workspace, repo, task_id)
        lease = {
            "lease_id": lease_id,
            "task_id": task_id,
            "repository_id": task["repository_id"],
            "holder": holder,
            "base_sha": base_sha,
            "branch": branch,
            "worktree": None,
            "contract_digest": None,
            "issued_at": issued.isoformat(),
            "expires_at": (issued + dt.timedelta(minutes=minutes)).isoformat(),
        }
        with db.controller_transaction():
            try:
                db.create_lease(lease)
            except Exception as exc:
                # Same-repository tasks may hold concurrent leases: dependency,
                # resource, path, root-Autonomy claim, worktree, and provider
                # constraints decide parallelism. Only a duplicate active lease
                # for the *same task* is denied here.
                raise ControllerError(f"task already has an active lease: {task_id}") from exc
            db.update_task(
                task_id, base_sha=base_sha, branch=branch, lease_id=lease_id, last_error=None
            )
            db.transition_task(task_id, "LEASED")
            # A relayed (or direct) owner acceptance stays visible on every task it
            # unblocks: the claim record names the decision, its source and source_ref.
            provenance = decision_provenance(db, task)
            ledger.append("TASK_LEASED", holder, {**lease, "decision_provenance": provenance})
        lease = {**lease, "decision_provenance": provenance}
        projection = _claim_autonomy_projection(task, lease)
        if projection is not None:
            lease = {**lease, **projection}
        return lease
    finally:
        db.close()


def _require_active_unexpired_lease(
    db: StateDB,
    task_id: str,
    *,
    expected_lease_id: str | None = None,
    error_code: str = "STALE_LEASE_RESULT",
) -> dict[str, Any]:
    """Return the task lease only while it retains execution authority.

    Recovery owns expiry cleanup. Lifecycle commands must never treat an
    expired active row as a valid fencing token while waiting for recovery.
    """
    lease = db.active_lease_for_task(task_id)
    if lease is None or (
        expected_lease_id is not None and str(lease.get("lease_id")) != expected_lease_id
    ):
        raise ControllerError(
            f"{task_id}: no active lease bound to the task",
            error_code=error_code,
        )
    try:
        expires_at = parse_time(str(lease.get("expires_at") or ""))
    except ValueError as exc:
        raise ControllerError(
            f"{task_id}: lease {lease['lease_id']} has an invalid expiry; run `pec recover`",
            error_code="LEASE_EXPIRED",
        ) from exc
    if expires_at <= dt.datetime.now(dt.UTC):
        raise ControllerError(
            f"{task_id}: lease {lease['lease_id']} has expired; run `pec recover` before retrying",
            error_code="LEASE_EXPIRED",
        )
    return lease


def _add_task_worktree(
    repo_path: Path, worktree: Path, lease: dict[str, Any]
) -> subprocess.CompletedProcess[str]:
    return run_git(
        repo_path,
        "worktree",
        "add",
        "-b",
        lease["branch"],
        str(worktree),
        lease["base_sha"],
        check=False,
    )


def _proven_untracked(worktree: Path, path: Path) -> bool:
    """True only when git proves nothing under ``path`` is tracked in ``worktree``.

    Residue cleanup destroys, so provenance is decided by the index, not by the
    pathname: this repository itself tracks `.claude/settings.json`, and the
    same regular-file shape is what SessionStart writes into a consumer
    worktree. ``ls-files --error-unmatch`` exits 1 when the pathspec matches no
    tracked file (a directory pathspec matches every tracked file below it).
    Any other answer — tracked (0) or git unable to say (128) — keeps the path.
    """
    try:
        rel = path.relative_to(worktree)
    except ValueError:
        return False
    result = run_git(worktree, "ls-files", "--error-unmatch", "--", str(rel), check=False)
    return result.returncode == 1


def _strip_session_residue(worktree: Path) -> None:
    """Remove concurrent-SessionStart churn from an exclusive task worktree.

    A Claude worker sets L9_PE_WORKER so SessionStart skips its bootstrap, but a
    human session opened against the same directory still writes these. They are
    never task output, so removing them keeps the tree reusable without touching
    the attempt's own changes.

    Only paths git proves untracked are residue. A tracked `.claude/settings.json`
    is repository configuration: deleting it left an unrelated deletion in the
    task diff every time a Cursor-Governance worktree was prepared again.
    """
    claude = worktree / ".claude"
    if claude.is_dir():
        settings = claude / "settings.json"
        if (
            settings.is_file()
            and not settings.is_symlink()
            and _proven_untracked(worktree, settings)
        ):
            settings.unlink()
        for name in ("commands", "skills"):
            target = claude / name
            if target.is_dir() and not target.is_symlink() and _proven_untracked(worktree, target):
                shutil.rmtree(target)
    receipts = worktree / ".l9" / "memory" / "receipts"
    if receipts.is_dir():
        for path in receipts.glob("unknown-agent__*.json"):
            if _proven_untracked(worktree, path):
                path.unlink()


def prepare_worktree(workspace: Path, task_id: str) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None or task["runtime_state"] != "LEASED":
            raise ControllerError("task must be LEASED")
        lease = _require_active_unexpired_lease(
            db, task_id, expected_lease_id=str(task.get("lease_id") or "")
        )
        repo = db.repository(task["repository_id"])
        if repo is None:
            raise ControllerError("repository not reconciled")
        repo_path = Path(repo["local_path"])
        # Campaign lineage (an existing campaign/<id> integration branch) means
        # task bases come from that branch, not the checked-out HEAD — the
        # equality check below only applies to standalone runtimes. STACK.json
        # is publication topology and never decides execution lineage.
        integration_branch = _campaign_integration_branch(workspace)
        campaign_lineage = bool(
            integration_branch
            and run_git(
                repo_path, "rev-parse", "--verify", f"refs/heads/{integration_branch}", check=False
            ).returncode
            == 0
        )
        current_head = run_git(repo_path, "rev-parse", "HEAD").stdout.strip()
        has_base = run_git(repo_path, "cat-file", "-t", lease["base_sha"], check=False)
        if has_base.returncode != 0 or has_base.stdout.strip() != "commit":
            _stale_and_release(db, task_id, lease, "lease_base_missing")
            raise ControllerError("lease base_sha is not a commit in the repository")
        if not campaign_lineage and current_head != lease["base_sha"]:
            _stale_and_release(db, task_id, lease, "repository_state_changed")
            raise ControllerError("repository state changed after reconciliation")
        worktree = workspace / "worktrees" / task_id
        reused = False
        recovered = False
        if worktree.exists():
            if not _worktree_matches_lease(worktree, lease, repo_path):
                raise ControllerError(f"worktree already exists: {worktree}")
            # A leftover worktree is dirty for two very different reasons: the
            # attempt's own in-progress work, which a re-prepare must preserve,
            # or SessionStart churn from a concurrent agent. Strip only the
            # latter; recreating the tree here would discard the work the
            # verification receipt was issued against.
            _strip_session_residue(worktree)
            reused = True
        else:
            result = _add_task_worktree(repo_path, worktree, lease)
            if result.returncode != 0:
                # Residue from an interrupted attempt — the branch, the git
                # worktree registration, or the directory — is recoverable, and
                # recreating a task worktree must not depend on manual cleanup.
                clean_task_execution(workspace, repo_path, task_id, branch=lease["branch"])
                recovered = True
                result = _add_task_worktree(repo_path, worktree, lease)
            if result.returncode != 0:
                raise ControllerError(
                    "failed to create worktree for "
                    f"{task_id}: {result.stderr.strip() or result.stdout.strip()} "
                    f"(worktree={worktree}, branch={lease['branch']}, "
                    f"base_sha={lease['base_sha']}; residue cleanup already attempted — "
                    "run `pec fresh-workspace` to reset every task worktree)"
                )
            _strip_session_residue(worktree)
            if _porcelain(worktree).strip():
                raise ControllerError(
                    f"task worktree {worktree} was created dirty; a campaign starts clean"
                )
        db.update_lease(lease["lease_id"], worktree=str(worktree))
        db.update_task(task_id, worktree=str(worktree))
        db.transition_task(task_id, "PREPARED")
        ledger.append(
            "WORKTREE_PREPARED",
            "controller",
            {
                "task_id": task_id,
                "lease_id": lease["lease_id"],
                "worktree": str(worktree),
                "base_sha": lease["base_sha"],
                "reused": reused,
                "recovered": recovered,
            },
        )
        return {
            "task_id": task_id,
            "worktree": str(worktree),
            "branch": lease["branch"],
            "base_sha": lease["base_sha"],
            "reused": reused,
            "recovered": recovered,
        }
    finally:
        db.close()


def _stale_and_release(db: StateDB, task_id: str, lease: dict[str, Any], error: str) -> None:
    """STALE the task AND release its lease, so re-claiming is possible.

    A STALE transition that kept the lease made the task unclaimable until the
    lease TTL expired: `task_readiness` reported task_already_leased and
    `claim` collided, while `recover` only handles expired leases.
    """
    db.transition_task(task_id, "STALE", last_error=error)
    db.release_lease(str(lease["lease_id"]))


def _worktree_matches_lease(worktree: Path, lease: dict[str, Any], repo_path: Path) -> bool:
    """Reuse a leftover task worktree only while it still belongs to this lease.

    Belonging means the lease's branch is checked out AND the lease base is in
    the worktree's ancestry. The branch name alone is deterministic per task,
    so after STALE -> re-claim at a newer base the old worktree carried the
    right name on the wrong lineage and was reused as if it were current.
    """
    if not ((worktree / ".git").exists() or (worktree / ".git").is_file()):
        return False
    listed = run_git(repo_path, "worktree", "list", "--porcelain", check=False)
    if listed.returncode != 0:
        return False
    text = listed.stdout or ""
    if not any(candidate in text for candidate in {str(worktree), str(worktree.resolve())}):
        return False
    branch = run_git(worktree, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if branch.returncode != 0 or branch.stdout.strip() != str(lease.get("branch") or ""):
        return False
    ancestry = run_git(
        worktree,
        "merge-base",
        "--is-ancestor",
        str(lease.get("base_sha") or ""),
        "HEAD",
        check=False,
    )
    return ancestry.returncode == 0


def start_task(
    workspace: Path, task_id: str, actor: str, *, provider_ref: str | None = None
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None:
            raise ControllerError(f"unknown task: {task_id}")
        _require_not_halted(db, task_id)
        state = str(task["runtime_state"] or "")
        if state == "VERIFYING":
            # verify() is synchronous. VERIFYING after a crashed or abandoned
            # campaign process is residue, not an in-flight verifier. Land
            # FAILED so a new attempt can start (VERIFYING → EXECUTING is
            # not a legal edge).
            db.transition_task(task_id, "FAILED", last_error="verify_interrupted")
            task = db.task(task_id)
            if task is None:
                raise ControllerError(f"unknown task: {task_id}")
            state = "FAILED"
        retrying = state == "FAILED" and bool(task.get("rendered_contract_path"))
        if not retrying and state != "CONTRACTED":
            raise ControllerError("task must be CONTRACTED")
        if retrying and db.active_lease_for_task(task_id) is None:
            # fail_task released the writer lease. A retry that starts without
            # re-claiming reaches verify with no lease and is FAILED again on
            # the lease gate -- a guaranteed dead end, so refuse it here.
            raise ControllerError(
                "FAILED task has no active lease; run `pec claim` before `pec start` to retry"
            )
        latest = db.latest_attempt(task_id)
        consumed = max(
            int(task.get("attempts") or 0),
            int((latest or {}).get("attempt_number") or 0),
            db.next_execution_attempt_number(task_id) - 1,
        )
        # A DISPATCHED generation that never submitted still consumed its
        # number. Count execution_attempts as well as receipt rows, and apply
        # the budget on any successor start — including CONTRACTED re-entry
        # after KNOWN_TERMINAL recovery.
        budget = _max_attempts(task)
        if consumed >= budget:
            db.transition_task(task_id, "CANCELLED", last_error="RETRY_BUDGET_EXHAUSTED")
            lease = db.active_lease_for_task(task_id)
            if lease:
                db.release_lease(lease["lease_id"])
                db.update_task(task_id, lease_id=None)
            ledger.append(
                "TASK_CANCELLED",
                actor,
                {
                    "task_id": task_id,
                    "reason": "RETRY_BUDGET_EXHAUSTED",
                    "attempts": consumed,
                    "max_attempts": budget,
                },
            )
            raise ControllerError(
                f"retry budget exhausted for {task_id}: {consumed} attempt(s) recorded, "
                f"risk tier allows {budget}; task CANCELLED"
            )
        _require_stack_proof_reentry(workspace, str(task_id))
        _require_ledger_integrity(ledger)
        _refuse_operator_memo_cwd(workspace)
        ensure_campaign_active(workspace, actor, db, ledger)
        lease = _require_active_unexpired_lease(
            db,
            task_id,
            expected_lease_id=str(task.get("lease_id") or ""),
        )
        if db.live_execution_attempt(task_id) is not None:
            raise ControllerError(
                f"{task_id}: an execution attempt is still live; resolve, fence or abandon "
                "it through recovery before dispatching a successor",
                error_code="EXECUTION_ATTEMPT_STILL_LIVE",
            )
        worktree = Path(str(task.get("worktree") or ""))
        if not task.get("worktree") or not worktree.is_dir():
            raise ControllerError(
                f"{task_id}: worktree is not prepared; refuse to dispatch without a baseline",
                error_code="EXECUTION_BASELINE_MISSING",
            )
        # Durable attempt identity and immutable pre-effect baseline BEFORE any
        # provider may run (PEC-P0-003). The baseline is captured from the
        # worktree as it is right now, written atomically, and bound to this
        # attempt in the same transaction that moves the task to EXECUTING. A
        # crash before this commit leaves nothing to resume; a crash after it
        # leaves exactly one attempt to reconcile against exactly one baseline.
        # The Controller is the numbering authority. A rendered contract that
        # still names an earlier generation is the documented retry shape
        # (`start` on a FAILED task dispatches the successor against the
        # contract already on disk); the receipt target and the reservation
        # below come from this allocation, never from the contract's number.
        attempt_number = db.next_execution_attempt_number(task_id)
        attempt_id = f"attempt-{uuid.uuid4().hex[:16]}"
        receipt_target = (
            workspace
            / "attempts"
            / task_id
            / f"attempt-{attempt_number:03d}"
            / "attempt-receipt.json"
        )
        baseline = capture_baseline(worktree)
        baseline_path, baseline_digest = write_baseline_artifact(
            workspace,
            task_id=task_id,
            attempt_id=attempt_id,
            lease_id=str(lease["lease_id"]),
            program_digest=str(db.get_meta("program_digest")),
            contract_digest=str(task["rendered_contract_digest"]),
            base_sha=str(task.get("base_sha") or ""),
            worktree=worktree,
            baseline=baseline,
        )
        record = {
            "attempt_id": attempt_id,
            "task_id": task_id,
            "attempt_number": attempt_number,
            "lease_id": str(lease["lease_id"]),
            "program_digest": str(db.get_meta("program_digest")),
            "contract_digest": str(task["rendered_contract_digest"]),
            "base_sha": str(task.get("base_sha") or ""),
            "worktree": str(worktree.resolve()),
            "baseline_path": str(baseline_path),
            "baseline_digest": baseline_digest,
            "state": ATTEMPT_DISPATCHING,
            "provider_ref": provider_ref,
            "provider_execution_id": None,
            "started_at": utc_now(),
        }
        with db.controller_transaction():
            db.create_execution_attempt(record)
            # The generation is consumed the moment it is dispatched, not when
            # a receipt happens to be submitted. A provider that dies without
            # submitting still leaves this row, so the recovered successor is
            # attempt N+1 and an executed number is never re-issued.
            db.create_attempt(
                task_id,
                attempt_number,
                str(receipt_target),
                utc_now(),
                status="DISPATCHED",
            )
            db.transition_task(task_id, "EXECUTING")
            ledger.append(
                "TASK_EXECUTION_STARTED",
                actor,
                {
                    "task_id": task_id,
                    "contract_digest": task["rendered_contract_digest"],
                    "attempt_id": attempt_id,
                    "attempt_number": attempt_number,
                    "lease_id": str(lease["lease_id"]),
                    "baseline_digest": baseline_digest,
                    "baseline_paths": len(baseline),
                },
            )
        return {
            "status": "EXECUTING",
            "task_id": task_id,
            "attempt_id": attempt_id,
            "attempt_number": attempt_number,
            "lease_id": str(lease["lease_id"]),
            "baseline_digest": baseline_digest,
            "baseline_path": str(baseline_path),
        }
    finally:
        db.close()


def bind_dispatch(
    workspace: Path,
    task_id: str,
    *,
    provider_execution_id: str,
    provider_ref: str | None = None,
) -> dict[str, Any]:
    """Persist the provider's own execution/job identity on the live attempt.

    Correlation, never proof: a provider that offers no identifier falls into
    the stricter fencing path in recovery, and one that does lets recovery ask
    the provider whether the window is still running.
    """
    db, ledger = open_runtime(workspace)
    try:
        attempt = db.live_execution_attempt(task_id)
        if attempt is None:
            raise ControllerError(
                f"{task_id}: no live execution attempt to bind a dispatch to",
                error_code="STALE_ATTEMPT_RESULT",
            )
        fields: dict[str, Any] = {
            "provider_execution_id": provider_execution_id,
            "state": ATTEMPT_RUNNING,
        }
        if provider_ref:
            fields["provider_ref"] = provider_ref
        with db.controller_transaction():
            db.update_execution_attempt(str(attempt["attempt_id"]), **fields)
            ledger.append(
                "EXECUTION_DISPATCH_BOUND",
                "controller",
                {
                    "task_id": task_id,
                    "attempt_id": attempt["attempt_id"],
                    "provider_execution_id": provider_execution_id,
                    "provider_ref": provider_ref or attempt.get("provider_ref"),
                },
            )
        return _attempt_summary(db.execution_attempt(str(attempt["attempt_id"]))) or {}
    finally:
        db.close()


def record_attempt(workspace: Path, task_id: str, receipt_source: Path) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None or not task.get("rendered_contract_path"):
            raise ControllerError("Rendered Contract required")
        if task["runtime_state"] != "EXECUTING":
            raise ControllerError(
                f"task cannot submit from state {task['runtime_state']}; an attempt is "
                "recorded only for a task that `pec start` moved to EXECUTING"
            )
        _require_ledger_integrity(ledger)
        receipt = load_json(receipt_source)
        _validate_schema(workspace, "attempt-receipt.schema.json", receipt)
        if receipt["task_id"] != task_id:
            raise ControllerError("Attempt Receipt task mismatch")
        if receipt["contract_digest"] != task["rendered_contract_digest"]:
            raise ControllerError("Attempt Receipt contract mismatch")
        if receipt["program_digest"] != db.get_meta("program_digest"):
            raise ControllerError("Attempt Receipt Program Lock mismatch")
        if receipt["base_sha"] != task["base_sha"]:
            raise ControllerError("Attempt Receipt base SHA mismatch")
        live = db.live_execution_attempt(task_id)
        if live is None:
            # EXECUTING with no live attempt: a legacy runtime migrated mid-flight
            # or an attempt recovery already settled. Either way the effects in
            # the worktree cannot be attributed to a dispatch the Controller
            # witnessed, so they never become a Program attempt.
            raise ControllerError(
                f"{task_id} is EXECUTING with no live execution attempt; recovery is "
                "required before a result can be recorded",
                error_code="RUNTIME_RECONCILIATION_REQUIRED",
            )
        if live.get("fence_status") != "none":
            raise ControllerError(
                f"{task_id}: execution attempt {live['attempt_id']} is fenced; its result "
                "is refused",
                error_code="STALE_ATTEMPT_RESULT",
            )
        _require_active_unexpired_lease(
            db,
            task_id,
            expected_lease_id=str(live["lease_id"]),
        )
        if (
            receipt["contract_digest"] != live["contract_digest"]
            or receipt["base_sha"] != live["base_sha"]
            or receipt["program_digest"] != live["program_digest"]
        ):
            raise ControllerError(
                f"{task_id}: Attempt Receipt does not bind execution attempt {live['attempt_id']}",
                error_code="STALE_ATTEMPT_RESULT",
            )
        attempt = int(live["attempt_number"])
        target = (
            workspace / "attempts" / task_id / f"attempt-{attempt:03d}" / "attempt-receipt.json"
        )
        write_json(target, receipt)
        with db.controller_transaction():
            # Upgrades the DISPATCHED reservation start_task() made for this
            # generation; the row already exists, so this is an upsert.
            db.create_attempt(task_id, attempt, str(target), utc_now(), status="RECORDED")
            db.update_task(task_id, attempts=attempt)
            db.update_execution_attempt(
                str(live["attempt_id"]),
                state=ATTEMPT_TERMINAL,
                terminal_status="SUBMITTED",
                terminal_at=utc_now(),
            )
            db.transition_task(task_id, "SUBMITTED")
            ledger.append(
                "ATTEMPT_RECORDED",
                "worker",
                {
                    "task_id": task_id,
                    "attempt": attempt,
                    "attempt_id": live["attempt_id"],
                    "receipt": str(target),
                    "receipt_digest": digest_object(receipt),
                },
            )
        submitted = {
            "status": "SUBMITTED",
            "task_id": task_id,
            "attempt": attempt,
            "attempt_id": live["attempt_id"],
            "receipt": str(target),
        }
        from .signals import publish_controller_event

        submitted["signal"] = publish_controller_event(
            workspace, event="record-attempt", receipt=submitted
        )
        return submitted
    finally:
        db.close()


WIRING_PATHS = frozenset({".cursor-commands", ".cursor/plans"})
WIRING_PREFIXES = (
    ".cursor-commands/",
    ".cursor/plans/",
    ".cursor/governance/",
    ".cursor/rules/",
    ".claude/",
    ".vscode/",
)


def _is_wiring_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    if normalized.startswith("./"):
        normalized = normalized[2:]
    if normalized.rstrip("/") in WIRING_PATHS:
        return True
    return any(normalized.startswith(prefix) for prefix in WIRING_PREFIXES)


def _changed_paths(worktree: Path, base_sha: str | None = None) -> list[str]:
    """Union of dirty working-tree changes and committed work since the base.

    The worker contract allows both styles: leave the worktree dirty, or
    commit on the task branch. Either way every touched path must be declared
    in the Attempt Receipt and stay inside the Source Contract's writable
    paths. Governance wiring links created by ensure_workspace_wired are not
    worker mutations.
    """
    raw = run_git(worktree, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    paths: set[str] = set()
    parts = raw.split("\0")
    index = 0
    while index < len(parts):
        entry = parts[index]
        if not entry:
            index += 1
            continue
        status_code = entry[:2]
        path = entry[3:]
        paths.add(path.replace("\\", "/"))
        if status_code[0] in {"R", "C"} and index + 1 < len(parts):
            # `R  <new>\0<old>\0`: this entry names the NEW path; the next field
            # is the old one. Both are touched paths -- a rename INTO a
            # non-writable directory must fail the scope gate, and the old
            # path is a deletion the declared set must include.
            index += 1
            paths.add(parts[index].replace("\\", "/"))
        index += 1
    if base_sha:
        committed = run_git(
            worktree, "diff", "--name-only", f"{base_sha}..HEAD", check=False
        ).stdout
        for line in committed.splitlines():
            if line.strip():
                paths.add(line.strip().replace("\\", "/"))
    return sorted(path for path in paths if path and not _is_wiring_path(path))


def _observed_file_digests(worktree: Path, changed: list[str]) -> dict[str, str]:
    """Content identity of every observed change, as verified.

    The verdict is about these bytes. Recording them lets integration prove
    that what it lands is byte-identical to what was verified, instead of
    trusting that nothing touched the tree between the verdict and the commit.
    """
    digests: dict[str, str] = {}
    for path in changed:
        target = worktree / path
        if target.is_symlink():
            digests[path] = "symlink"
        elif target.is_dir():
            digests[path] = "directory"
        elif target.is_file():
            digests[path] = "sha256:" + hashlib.sha256(target.read_bytes()).hexdigest()
        else:
            digests[path] = "absent"
    return digests


def _blob_digest(repo_path: Path, revision: str, path: str) -> str:
    """Content identity of `path` at `revision`, in the same vocabulary."""
    exists = run_git(repo_path, "cat-file", "-e", f"{revision}:{path}", check=False)
    if exists.returncode != 0:
        return "absent"
    kind = run_git(repo_path, "cat-file", "-t", f"{revision}:{path}", check=False).stdout.strip()
    if kind == "tree":
        return "directory"
    mode = run_git(repo_path, "ls-tree", revision, "--", path, check=False).stdout.split(" ", 1)[0]
    if mode == "120000":
        return "symlink"
    completed = subprocess.run(
        ["git", "-C", str(repo_path), "show", f"{revision}:{path}"],
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        return "absent"
    return "sha256:" + hashlib.sha256(completed.stdout).hexdigest()


def _require_candidate_matches_verification(
    workspace: Path,
    task: dict[str, Any],
    attempt: dict[str, Any] | None,
    repo_path: Path,
    candidate_sha: str,
    db: StateDB | None = None,
) -> dict[str, Any]:
    """The integrated candidate must be the verified state, byte for byte.

    Verification ran against a working tree; the candidate is a commit made
    afterwards. Nothing else binds the two, so this does: every observed path
    must be committed, nothing else may be, and each committed blob must carry
    the digest the verdict recorded. A drift leaves the task PASSED_LOCAL with
    its candidate preserved for diagnosis rather than landing unverified bytes.
    """
    task_id = str(task["id"])
    verification = _verified_this_attempt(workspace, task, attempt, db)
    if not verification or verification.get("verdict") != "PASSED_LOCAL":
        raise ControllerError(
            f"{task_id}: no PASSED_LOCAL verification for the current attempt; refuse integration"
        )
    base_sha = str(task.get("base_sha") or "")
    committed = sorted(
        line.strip().replace("\\", "/")
        for line in run_git(
            repo_path, "diff", "--name-only", f"{base_sha}..{candidate_sha}", check=False
        ).stdout.splitlines()
        if line.strip() and not _is_wiring_path(line.strip())
    )
    observed = sorted(set(verification.get("observed_changed_files") or []))
    if committed != observed:
        raise ControllerError(
            f"{task_id}: integrated diff does not match the verified changes; "
            f"verified={observed} committed={committed}; task remains PASSED_LOCAL"
        )
    worktree = Path(str(task.get("worktree") or ""))
    if worktree.is_dir():
        pending = _changed_paths(worktree, None)
        if pending:
            raise ControllerError(
                f"{task_id}: verified worktree still carries uncommitted changes {pending}; "
                "refuse to integrate a candidate that is not the verified state"
            )
    digests = verification.get("observed_file_digests") or {}
    for path, expected in sorted(digests.items()):
        actual = _blob_digest(repo_path, candidate_sha, path)
        if actual != expected:
            raise ControllerError(
                f"{task_id}: {path} at candidate {candidate_sha[:12]} is {actual}, "
                f"verified as {expected}; refuse to integrate unverified bytes"
            )
    verified_sha = str(verification.get("candidate_sha") or "")
    if candidate_sha != verified_sha:
        # Same paths and bytes are not the same revision: publication consumes
        # exactly the commit the verdict named, or nothing (PE-HARDEN).
        raise ControllerError(
            f"{task_id}: candidate {candidate_sha[:12]} is not the verified revision "
            f"{verified_sha[:12] or '<none>'}; refuse to integrate; task remains PASSED_LOCAL"
        )
    return verification


def _run_validation(command: str, worktree: Path) -> dict[str, Any]:
    return run_validation_command(command, worktree, exec_env=resolve_exec_env(worktree))


# --------------------------------------------------------------------------- declared verify checks
# Lane PE-B (#1449, #1450, #1465, #1467). Each check is observational: it reads
# the worktree and git objects and never repairs them. A check that cannot
# resolve its input FAILs; nothing unresolved is skipped or read as success.

#: Digests and commit pins a change can introduce (#1465).
_SHA256_PIN = re.compile(r"sha256:([0-9a-f]{64})")
_USES_PIN = re.compile(r"""\buses:\s*['"]?[^\s'"@#]+@([0-9a-f]{40})\b""")

#: Scratch-named files (#1467): a scratch/tmp/temp/wip/untitled/junk stem, a
#: _scratch/_tmp/_bak/_old/_orig/_copy/_backup suffix on the stem, an editor or
#: patch leftover extension, or a scratch-named directory on the path.
_SCRATCH_STEM = re.compile(
    r"^(?:scratch(?:pad)?|tmp|temp|wip|untitled|junk)(?:$|[._\-\d])"
    r"|[._\-](?:scratch(?:pad)?|tmp|temp|wip|bak|old|orig|copy|backup)(?:$|\.)",
    re.IGNORECASE,
)
_SCRATCH_SUFFIX = (".tmp", ".bak", ".orig", ".rej", ".swp", ".swo", "~")
_SCRATCH_DIRS = frozenset({"scratch", "scratchpad", "tmp", "temp", "wip"})


def scratch_named(path: str) -> bool:
    """Whether `path` is named like scratch output rather than a deliverable."""
    parts = path.split("/")
    name = parts[-1]
    if any(part.lower() in _SCRATCH_DIRS for part in parts[:-1]):
        return True
    if name.lower().endswith(_SCRATCH_SUFFIX):
        return True
    return bool(_SCRATCH_STEM.search(name))


def _worktree_bytes(worktree: Path, rel: str) -> bytes | None:
    """The bytes of a regular file in the worktree, or None when it is not one."""
    target = worktree / rel
    if target.is_symlink() or not target.is_file():
        return None
    return target.read_bytes()


def _base_bytes(worktree: Path, base_sha: str, rel: str) -> bytes | None:
    """The bytes of `rel` as a regular file at `base_sha`, or None when it is not one."""
    listing = _git_text(worktree, "ls-tree", base_sha, "--", rel)
    parts = (listing or "").split(None, 3)
    if len(parts) != 4 or parts[1] != "blob" or parts[0] == "120000" or parts[3] != rel:
        return None
    blob = _git_bytes(worktree, "cat-file", "blob", parts[2])
    return blob.stdout if blob.returncode == 0 else None


def _invariant_findings(
    worktree: Path, contract: Mapping[str, Any], base_sha: str
) -> list[dict[str, str]]:
    """#1449: each declared invariant path is byte-identical to the task base."""
    findings: list[dict[str, str]] = []
    for rel in contract.get("invariant_paths") or []:
        base = _base_bytes(worktree, base_sha, rel)
        if base is None:
            findings.append(
                {
                    "gate": "invariant_paths",
                    "path": rel,
                    "detail": (
                        f"not a regular file at base {base_sha[:12]}; the invariant is unresolved"
                    ),
                }
            )
            continue
        current = _worktree_bytes(worktree, rel)
        if current is None:
            findings.append(
                {"gate": "invariant_paths", "path": rel, "detail": "missing from the worktree"}
            )
        elif current != base:
            findings.append(
                {
                    "gate": "invariant_paths",
                    "path": rel,
                    "detail": (
                        f"sha256 {_bytes_sha256(current)} differs from base "
                        f"sha256 {_bytes_sha256(base)}"
                    ),
                }
            )
    return findings


def _blob_equals_findings(
    worktree: Path,
    contract: Mapping[str, Any],
    source_checkouts: Mapping[str, Path] | None,
    base_sha: str,
) -> list[dict[str, str]]:
    """#1450: each declared file equals the git blob its source names.

    For the task's own repository the revision resolves in the task worktree,
    whose HEAD and branch refs the worker moves. A revision that is not already
    contained in the task base would let the candidate define its own expected
    blob (L9-CORRECTNESS-001), so it fails as unresolved.
    """
    findings: list[dict[str, str]] = []
    for item in contract.get("git_blob_equals") or []:
        rel, source = str(item.get("path") or ""), str(item.get("source") or "")

        def fail(detail: str, rel: str = rel) -> None:
            findings.append({"gate": "git_blob_equals", "path": rel, "detail": detail})

        match = _GIT_SOURCE_SPEC.match(source)
        if match is None:
            fail(f"source {source!r} is not git:<repository_id>@<rev>:<path>")
            continue
        repository_id = match.group("repo")
        try:
            checkout = _source_checkout(
                contract, worktree, repository_id, (source_checkouts or {}).get(repository_id)
            )
            rev_sha, blob_sha, mode = _resolve_git_object(
                checkout, match.group("rev"), match.group("path")
            )
        except ControllerError as exc:
            fail(f"source {source} does not resolve: {exc}")
            continue
        if repository_id == str(contract.get("repository_id") or ""):
            contained = _git_bytes(checkout, "merge-base", "--is-ancestor", rev_sha, base_sha)
            if contained.returncode != 0:
                fail(
                    f"source {source} does not resolve to a commit in the task base "
                    f"{base_sha[:12]}: revision {rev_sha[:12]} is the candidate's, not a "
                    "declared source"
                )
                continue
        if mode == "120000":
            fail(f"source {source} is a symlink, not a file blob")
            continue
        current = _worktree_bytes(worktree, rel)
        if current is None:
            fail("missing from the worktree or not a regular file")
            continue
        actual = _git_blob_id(checkout, current)
        if not actual:
            fail("git hash-object could not hash the worktree file")
        elif actual != blob_sha:
            fail(f"hashes to blob {actual}, source {source} is blob {blob_sha}")
    return findings


def _pins(content: bytes) -> set[str]:
    text = content.decode("latin-1")
    return {f"sha256:{value}" for value in _SHA256_PIN.findall(text)} | set(_USES_PIN.findall(text))


def _pin_in_base_tree(worktree: Path, base_sha: str, pin: str) -> bool | None:
    """Whether the base tree carries `pin`'s hex anywhere; None when git cannot say."""
    value = pin.split(":", 1)[-1]
    completed = _git_bytes(worktree, "grep", "-q", "-I", "-F", "-e", value, base_sha, "--")
    if completed.returncode == 0:
        return True
    if completed.returncode == 1:
        return False
    return None


def _pin_findings(
    worktree: Path,
    contract: Mapping[str, Any],
    base_sha: str,
    changed: list[str],
    *,
    reproduced: Mapping[str, Mapping[str, Any]] | None = None,
    attributions: list[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """#1465: every digest or uses:@sha pin the change adds resolves from a declared source.

    Declared sources are the base tree and the contract's `declared_pins`. A pin
    already present in the same file at the base is not an addition. [M-127] (d): a
    pin inside a declared generator's REPRODUCED output (``reproduced``, from
    ``_generator_replay``) is that generator's, not a hand-added one: it is appended to
    ``attributions`` (generator index, command, output path) instead of failing.
    """
    declared: set[str] = set()
    for pin in contract.get("declared_pins") or []:
        declared.add(pin.split(":", 1)[-1])
    findings: list[dict[str, str]] = []
    for rel in changed:
        current = _worktree_bytes(worktree, rel)
        if current is None:
            continue
        base = _base_bytes(worktree, base_sha, rel)
        added = sorted(_pins(current) - (_pins(base) if base is not None else set()))
        producer = (reproduced or {}).get(rel)
        attributed: list[str] = []
        for pin in added:
            if pin.split(":", 1)[-1] in declared:
                continue
            found = _pin_in_base_tree(worktree, base_sha, pin)
            if found is True:
                continue
            if producer is not None:
                attributed.append(pin)
                continue
            findings.append(
                {
                    "gate": "pins_resolvable",
                    "path": rel,
                    "detail": (
                        f"adds pin {pin}, which is neither in the base tree nor in declared_pins"
                        if found is False
                        else f"adds pin {pin}; the base tree could not be searched for it"
                    ),
                }
            )
        if attributed and attributions is not None:
            attributions.append(
                {
                    "generator_index": int(producer["generator_index"]),
                    "command": str(producer["command"]),
                    "path": rel,
                    "pins": attributed,
                }
            )
    return findings


def _scratch_findings(
    worktree: Path, contract: Mapping[str, Any], changed: list[str]
) -> list[dict[str, str]]:
    """#1467: a changed scratch-named file fails unless writable_paths names it exactly."""
    named = set()
    for raw in contract.get("writable_paths") or []:
        if isinstance(raw, str) and not any(ch in raw for ch in "*?["):
            named.add(raw.strip().strip("/"))
    findings: list[dict[str, str]] = []
    for rel in changed:
        if not scratch_named(rel) or rel in named:
            continue
        if not (worktree / rel).exists() and not (worktree / rel).is_symlink():
            continue  # deleting a scratch file is hygiene, not a scratch output
        findings.append(
            {
                "gate": "scratch_paths",
                "path": rel,
                "detail": "scratch-named file; writable_paths does not name it exactly",
            }
        )
    return findings


def _gate_from(findings: list[dict[str, str]], gate: str) -> str:
    return "FAIL" if any(item["gate"] == gate for item in findings) else "PASS"


#: The verify gates a contract that declares generators adds (lane PEC-GENERATORS).
GENERATOR_GATES = ("generators_reproducible", "generator_network")


def _clean_checkout_fingerprint(checkout: Path) -> dict[str, str | None]:
    """sha256 (or symlink target) of every tracked and untracked, non-ignored path."""
    import os

    listing = _git_bytes(checkout, "ls-files", "-z", "-co", "--exclude-standard")
    if listing.returncode != 0:
        raise OSError(listing.stderr.decode("utf-8", "replace").strip() or "git ls-files failed")
    fingerprint: dict[str, str | None] = {}
    for rel in sorted({item for item in listing.stdout.decode("utf-8").split("\0") if item}):
        path = checkout / rel
        if path.is_symlink():
            fingerprint[rel] = "symlink:" + os.readlink(path)
        elif path.is_file():
            fingerprint[rel] = _bytes_sha256(path.read_bytes())
        else:
            fingerprint[rel] = None
    return fingerprint


def _materialize_clean_checkout(
    worktree: Path,
    changed: list[str],
    target: Path,
    *,
    origin: tuple[str, str] | None = None,
) -> None:
    """The worker's result, alone: HEAD's tree plus the observed changed files.

    A fresh git directory borrows the task repository's objects (alternates) and
    checks out the worktree's HEAD detached; each changed path is then copied in,
    or removed when the worker deleted it. Nothing untracked, ignored or cached
    from the worker's window comes along, and the task worktree's own git metadata
    is never written.
    """
    import os

    from .common import isolated_git_env

    common = _git_text(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir")
    head = _git_text(worktree, "rev-parse", "--verify", "HEAD")
    if not common or not head:
        raise OSError(f"cannot resolve the repository or HEAD of {worktree}")
    env = isolated_git_env()
    subprocess.run(["git", "init", "-q", str(target)], check=True, capture_output=True, env=env)
    alternates = target / ".git" / "objects" / "info" / "alternates"
    alternates.write_text(str(Path(common) / "objects") + "\n", encoding="utf-8")
    checkout = subprocess.run(
        ["git", "-C", str(target), "-c", "advice.detachedHead=false", "checkout", "-q", head],
        capture_output=True,
        check=False,
        env=env,
    )
    if checkout.returncode != 0:
        raise OSError(checkout.stderr.decode("utf-8", "replace").strip() or "checkout failed")
    if origin is not None:
        # [M-127] (e): a generator that reads origin/<base> (promotion_canary.py's render)
        # sees the run's recorded base, read from the borrowed objects. Never fetched:
        # the live tip of the remote is not part of the result being judged.
        branch, base_sha = origin
        made = subprocess.run(
            ["git", "-C", str(target), "update-ref", f"refs/remotes/origin/{branch}", base_sha],
            capture_output=True,
            check=False,
            env=env,
        )
        if made.returncode != 0:
            raise OSError(
                f"origin/{branch} at {base_sha}: "
                + (made.stderr.decode("utf-8", "replace").strip() or "update-ref failed")
            )
    for rel in changed:
        source, dest = worktree / rel, target / rel
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        if source.is_symlink():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.symlink_to(os.readlink(source))
        elif source.is_file():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)


def _generator_findings(
    worktree: Path,
    contract: Mapping[str, Any],
    changed: list[str],
    *,
    origin: tuple[str, str] | None = None,
) -> list[dict[str, str]]:
    """The findings of ``_generator_replay`` (its reproduced outputs dropped)."""
    return _generator_replay(worktree, contract, changed, origin=origin)[0]


def _stat_key(path: Path) -> tuple[int, int, int] | None:
    try:
        info = path.lstat()
    except OSError:
        return None
    return (info.st_ctime_ns, info.st_mtime_ns, info.st_ino)


def _written(stat_before: Any, path: Path) -> bool:
    """True when ``path`` was (re)written since ``stat_before`` was taken (ctime moves)."""
    try:
        now = path.lstat()
    except OSError:
        return False
    return stat_before is None or (now.st_ctime_ns, now.st_mtime_ns, now.st_ino) != stat_before


def _generator_replay(
    worktree: Path,
    contract: Mapping[str, Any],
    changed: list[str],
    *,
    origin: tuple[str, str] | None = None,
) -> tuple[list[dict[str, str]], dict[str, dict[str, Any]]]:
    """Lane PEC-GENERATORS: every declared generator reproduces the worker's result.

    Returns ``(findings, reproduced)``. ``reproduced`` maps a changed path to the
    generator that rewrote it in the clean checkout with the worker's exact bytes
    ([M-127] (d)): the generator exited 0, asked for no undeclared host, its declared
    outputs match the path, it actually wrote the path (a hand-written file under the
    pattern is not its output), and no finding names the path.

    Each generator runs, in declaration order, in a clean checkout of the result.
    The checkout must be byte-identical afterwards: a path the generator creates,
    rewrites or deletes is a `generators_reproducible` finding, so a hand-edited
    generated file fails. A generator that exits non-zero or cannot run fails the
    same gate. A host the generator asked for that its `network` does not declare
    is a `generator_network` finding naming the generator and the host.
    """
    import shlex

    generators = [item for item in contract.get("generators") or [] if isinstance(item, dict)]
    findings: list[dict[str, str]] = []
    reproduced: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="pec-reproduce-") as raw:
        checkout = Path(raw) / "result"
        try:
            _materialize_clean_checkout(worktree, changed, checkout, origin=origin)
            current = _clean_checkout_fingerprint(checkout)
        except (OSError, subprocess.CalledProcessError) as exc:
            return [
                {
                    "gate": "generators_reproducible",
                    "path": str(item.get("command") or ""),
                    "detail": f"no clean checkout of the result to re-run it in: {exc}",
                }
                for item in generators
            ], {}
        try:
            replay_env = _replay_exec_env(resolve_exec_env(worktree), worktree, checkout)
        except ExecEnvError as exc:
            return [
                {
                    "gate": "generators_reproducible",
                    "path": str(item.get("command") or ""),
                    "detail": f"no target environment to re-run it in: {exc}",
                }
                for item in generators
            ], {}
        for index, item in enumerate(generators):
            command = str(item.get("command") or "")
            network = [str(host) for host in item.get("network") or []]
            patterns = [str(pattern) for pattern in item.get("outputs") or []]
            candidates = {
                rel: _stat_key(checkout / rel) for rel in changed if path_allowed(rel, patterns)
            }
            run = _run_declared_generator(
                shlex.split(command), checkout, network, exec_env=replay_env
            )
            if run["refused_hosts"]:
                findings.append(
                    {
                        "gate": "generator_network",
                        "path": command,
                        "detail": _undeclared_network_reason(command, run["refused_hosts"]),
                    }
                )
            if run["exit_code"] != 0:
                findings.append(
                    {
                        "gate": "generators_reproducible",
                        "path": command,
                        "detail": (
                            f"generator {command!r} exited {run['exit_code']} in a clean "
                            "checkout of the result"
                            if run["exit_code"] is not None
                            else f"generator {command!r} did not run: {run['failure']}"
                        ),
                    }
                )
            try:
                after = _clean_checkout_fingerprint(checkout)
            except OSError as exc:
                findings.append(
                    {
                        "gate": "generators_reproducible",
                        "path": command,
                        "detail": f"clean checkout unreadable after {command!r}: {exc}",
                    }
                )
                break
            for rel in sorted(set(current) | set(after)):
                if current.get(rel, _CLEAN) != after.get(rel, _CLEAN):
                    findings.append(
                        {
                            "gate": "generators_reproducible",
                            "path": rel,
                            "detail": (
                                f"generator {command!r} rewrote it in a clean checkout of the "
                                f"result: result {current.get(rel)} != regenerated "
                                f"{after.get(rel)}"
                            ),
                        }
                    )
            if run["exit_code"] == 0 and not run["refused_hosts"]:
                for rel, stat_before in candidates.items():
                    if current.get(rel, _CLEAN) == after.get(rel, _CLEAN) and _written(
                        stat_before, checkout / rel
                    ):
                        reproduced[rel] = {"generator_index": index, "command": command}
            current = after
    failed = {finding["path"] for finding in findings}
    return findings, {rel: who for rel, who in reproduced.items() if rel not in failed}


DOD_GATES = (
    "target_and_scope_verified",
    "implementation_complete",
    "no_scope_drift",
    "validation_honest",
    "mandatory_checks_green",
    "final_state_hygienic",
    "handoff_verified",
)


def _command_runnable(command: str) -> bool:
    token = command.strip().split(None, 1)[0] if command.strip() else ""
    if not token:
        return False
    if token in {"python3", "python", "make", "bash", "sh"}:
        return shutil.which(token) is not None or token in {"python3", "python"}
    return shutil.which(token) is not None or Path(token).exists()


def _preflight2_gates(commands: list[str], declared: list[str] | None = None) -> dict[str, str]:
    """Inventory, blocking and coverage of the contract's required commands.

    `inventory` and `coverage` used to be the literal "PASS" whenever any
    command existed. Inventory now means every required command is a
    well-formed, non-empty command line; coverage means every validation the
    contract declares is among the required commands (a declared validation
    with no command is uncovered).
    """
    if not commands:
        return {}
    well_formed = [
        bool(command.strip()) and not command.strip().startswith("#") for command in commands
    ]
    runnable = [_command_runnable(command) for command in commands]
    declared_commands = [str(item).strip() for item in (declared or []) if str(item).strip()]
    required = {command.strip() for command in commands}
    covered = all(item in required for item in declared_commands)
    return {
        "preflight2_inventory": "PASS" if all(well_formed) else "INCOMPLETE",
        "preflight2_blocking": "PASS" if runnable and all(runnable) else "INCOMPLETE",
        "preflight2_coverage": "PASS" if covered else "INCOMPLETE",
    }


def _unenforced_prohibitions(workspace: Path) -> list[dict[str, Any]]:
    """Prohibitions the do_not_build gate cannot evaluate.

    That gate matches file paths. A prohibition with no usable pattern - an
    architecture law such as "a second Program Execution runtime or Controller"
    - is enforced by review and conformance instead, and the gate is silent
    about it. Silence is what makes a PASS read wider than it is, so the
    verification receipt names them.

    Derived as the complement of the set the gate actually matches, rather than
    by reading `kind`, so a legacy entry carrying neither a kind nor a pattern
    is reported here too instead of vanishing between the two.
    """
    lock_path = workspace / "runtime" / "program-lock.json"
    if not lock_path.is_file():
        return []
    entries = (load_json(lock_path).get("do_not_build") or {}).get("prohibited_primary_paths") or []
    unenforced: list[dict[str, Any]] = []
    for item in entries:
        if not isinstance(item, dict) or item.get("path_or_pattern"):
            continue
        unenforced.append(
            {
                "id": str(item.get("id") or ""),
                "statement": str(item.get("statement") or ""),
                "enforced_by": str(item.get("detection") or "review_and_conformance"),
            }
        )
    return unenforced


def _wiring_gate(contract: dict[str, Any], task: dict[str, Any]) -> str:
    source: dict[str, Any] = task["source"] if isinstance(task.get("source"), dict) else {}
    consumers = contract.get("consumers") or source.get("consumers") or []
    entrypoints = contract.get("entrypoints") or source.get("entrypoints") or []
    if not consumers and not entrypoints:
        return "PASS"
    if consumers and entrypoints:
        return "PASS"
    return "INCOMPLETE"


_WIRING_SEGMENTS = (".cursor-commands", ".cursor", ".l9")


def _is_wiring_path(path: str) -> bool:
    """The pre-existing untracked wiring is not a repository change."""
    return path.split("/", 1)[0] in _WIRING_SEGMENTS


def _status_excluding_wiring(worktree: Path) -> str:
    """`git status --porcelain` minus the pre-existing untracked wiring.

    The runner links .cursor-commands / .cursor / .l9 into every task
    worktree; the rendered contract defines them as not changes, so the
    at-base judgment must not see them as dirt.
    """
    raw = run_git(worktree, "status", "--porcelain", "--untracked-files=all", check=False).stdout
    kept: list[str] = []
    for line in raw.splitlines():
        path = line[3:] if len(line) >= 4 else ""
        candidates = path.split(" -> ") if " -> " in path else [path]
        if path and all(_is_wiring_path(item) for item in candidates if item):
            continue
        if line.strip():
            kept.append(line)
    return "\n".join(kept)


def _acceptance_gate(
    acceptance_ids: list[str],
    lock_validations: list[Any],
    validations: list[dict[str, Any]],
) -> str | None:
    """``acceptance_bound``: every acceptance obligation is proven by a command that passed.

    PE-HARDEN W1-3 (witness REL20-NOTES): a run converged with every task
    verified while its spec's acceptance criteria were never checked -- the
    validation commands passed, but none of them tested what acceptance
    required. A validation entry may name the obligations it proves
    (``acceptance_ids``, emitted by the campaign compiler). Once any entry of
    the task does, an obligation no passing command validation names is
    INCOMPLETE: nothing proved it, so the verdict cannot claim it. A lock
    compiled before the field existed carries no binding and gets no gate
    (None), unchanged.
    """
    entries = [item for item in lock_validations if isinstance(item, dict)]
    if not any("acceptance_ids" in item for item in entries):
        return None
    passed = {str(item.get("command")) for item in validations if item.get("status") == "PASS"}
    proven: set[str] = set()
    for item in entries:
        if item.get("method") not in {"command", "command_and_inspection"}:
            continue
        if str(item.get("command_or_inspection") or "") in passed:
            proven |= {str(value) for value in item.get("acceptance_ids") or []}
    required = {str(value) for value in acceptance_ids if str(value)}
    return "PASS" if required <= proven else "INCOMPLETE"


def _verification_outcome(
    gates: dict[str, str], base_sha: str | None, candidate_sha: str | None
) -> str:
    """What the attempt did, judged by revisions rather than by a worktree.

    ``changed`` means the candidate is a commit other than the base. A
    candidate at the base is ``already_satisfied`` when the Controller proved
    the objective already holds, and ``no_change`` otherwise -- never
    ``changed``, whatever the working tree carried.
    """
    if gates.get("no_change_required") == "PASS":
        return "already_satisfied"
    if candidate_sha and base_sha and candidate_sha != str(base_sha):
        return "changed"
    return "no_change"


def _kernel_and_pec_verdict(gates: dict[str, str]) -> tuple[str, str]:
    values = list(gates.values())
    if "STALE" in values:
        return "FAIL", "STALE"
    if "INCOMPLETE" in values:
        return "INCOMPLETE", "FAILED"
    if values and all(value == "PASS" for value in values):
        return "PASS", "PASSED_LOCAL"
    return "FAIL", "FAILED"


def _dod_gates_from_verify(
    gates: dict[str, str],
    *,
    kernel_verdict: str,
    candidate_sha: str | None,
) -> dict[str, str]:
    def _and(*names: str) -> str:
        vals = [gates.get(name, "FAIL") for name in names]
        if "INCOMPLETE" in vals:
            return "INCOMPLETE"
        if all(value == "PASS" for value in vals):
            return "PASS"
        return "FAIL"

    honest = gates.get("validation", "FAIL")
    if honest == "INCOMPLETE":
        validation_honest = "INCOMPLETE"
        mandatory = "INCOMPLETE"
    elif honest == "PASS" and gates.get("worker_validation_claim") == "PASS":
        validation_honest = "PASS"
        mandatory = "PASS"
    else:
        validation_honest = "FAIL"
        mandatory = "FAIL"
    return {
        "target_and_scope_verified": _and("program_lock", "contract", "scope"),
        "implementation_complete": _and("changed_files_exact", "scope"),
        "no_scope_drift": _and("scope", "do_not_build"),
        "validation_honest": validation_honest,
        "mandatory_checks_green": mandatory,
        "final_state_hygienic": gates.get("symlink", "FAIL"),
        "handoff_verified": (
            "PASS"
            if gates.get("receipt_binding") == "PASS" and candidate_sha
            else ("INCOMPLETE" if kernel_verdict == "INCOMPLETE" else "FAIL")
        ),
    }


def _latest_verification(workspace: Path, task_id: str) -> dict[str, Any]:
    path = verification_receipt_path(workspace, task_id)
    if not path.is_file():
        return {}
    return load_json(path)


def _dod_complete(verification: dict[str, Any]) -> bool:
    if verification.get("kernel_verdict") != "PASS":
        return False
    dod = verification.get("dod_gates") or {}
    return all(dod.get(name) == "PASS" for name in DOD_GATES)


def _record_receipt(
    db: StateDB,
    *,
    receipt_id: str,
    receipt_type: str,
    entity_id: str,
    payload: dict[str, Any],
    artifact: Path,
) -> None:
    """Canonical receipt record now; the artifact file after the transaction commits.

    A crash between the two leaves a pending record that startup
    reconciliation rematerializes; a crash before the commit leaves nothing
    to believe. The file is therefore never evidence on its own.
    """
    db.record_receipt(
        receipt_id=receipt_id,
        receipt_type=receipt_type,
        entity_id=entity_id,
        payload=payload,
        artifact_path=str(artifact),
    )

    def materialize() -> None:
        write_json(artifact, payload)
        db.mark_receipt_projected(receipt_id)

    db.on_commit(materialize)


def _canonical_verification(
    db: StateDB | None, workspace: Path, task_id: str
) -> dict[str, Any] | None:
    """The verification receipt the runtime canonically records for this task."""
    path = verification_receipt_path(workspace, task_id)
    if db is not None:
        record = db.receipt_by_artifact(str(path))
        if record is not None:
            return dict(record["payload"])
        # No canonical record: a file alone (legacy or foreign) proves nothing.
        return None
    if not path.is_file():
        return None
    try:
        return load_json(path)
    except (json.JSONDecodeError, OSError):
        return None


def _verified_this_attempt(
    workspace: Path,
    task: dict[str, Any],
    attempt: dict[str, Any] | None,
    db: StateDB | None = None,
) -> dict[str, Any] | None:
    """Return the receipt already produced for the task's current attempt.

    An attempt gets exactly one controller verification. Re-invoking `verify`
    after that verdict changed the task state is a resumable duplicate, not a
    new verification, so the recorded verdict is replayed instead of a second
    run against a task the state machine no longer accepts.
    """
    receipt = _canonical_verification(db, workspace, str(task["id"]))
    if receipt is None:
        return None
    if str(receipt.get("task_id")) != str(task["id"]):
        return None
    digest = task.get("rendered_contract_digest")
    if digest and receipt.get("contract_digest") and receipt["contract_digest"] != digest:
        return None
    # The attempts table records no candidate_sha, so comparing against it was
    # dead: a receipt from an earlier attempt replayed as this one's verdict.
    # The receipt names the attempt it verified through its evidence id.
    if attempt is not None:
        expected = f"EVID-RUNTIME-{task['id']}-{int(attempt['attempt_number']):03d}"
        if str(receipt.get("evidence_id") or "") != expected:
            return None
    return dict(receipt)


def _verify_state_error(task: dict[str, Any] | None, task_id: str) -> ControllerError:
    """Explain how the task reached a state `verify` cannot act on."""
    if task is None:
        return ControllerError(
            f"cannot verify {task_id}: no such task in this runtime. "
            "Expected state SUBMITTED. Suggested next action: `pec status` to list "
            "task ids, then bootstrap or reconcile the correct blueprint. Retry is safe."
        )
    state = task["runtime_state"]
    guidance = {
        "WAITING": (
            "runtime prerequisites (dependencies, waves, gates) have not yet been "
            "satisfied; run `pec next` to see waiting reasons"
        ),
        "BLOCKED": "dependencies or definition readiness are unmet; run `pec next` to see blockers",
        "ELIGIBLE": "the task was never claimed; run `pec claim` then prepare/render/start",
        "LEASED": "the worktree is not prepared; run `pec prepare`",
        "PREPARED": "no contract is rendered; run `pec render-contract`",
        "CONTRACTED": "execution never started; run `pec start` then record an attempt",
        "EXECUTING": "the worker has not submitted an attempt; run `pec record-attempt`",
        "VERIFYING": "a verification is already in flight for this attempt; wait for it to finish",
        "PASSED_LOCAL": "this attempt already verified PASS; run `pec complete`",
        "FAILED": (
            "this attempt already verified FAIL and the receipt is preserved; "
            "repair the work and run `pec start` to retry, which submits a new attempt"
        ),
        "STALE": "the lease or repository moved; the lease was released, so re-claim the task",
        "CANCELLED": "the task is terminal and cannot be verified",
        "COMPLETED": "the task is already complete; verification is not repeated",
    }.get(state, "no transition to VERIFYING exists from this state")
    return ControllerError(
        f"cannot verify {task_id}: task is {state}, expected SUBMITTED. "
        f"Why: {guidance}. "
        f"Last error: {task.get('last_error') or 'none'}. "
        f"Attempts recorded: {task.get('attempts', 0)}. "
        f"Retry safe: {'yes' if state in {'FAILED', 'PASSED_LOCAL', 'COMPLETED'} else 'not as-is'}."
    )


def _evidence_causality_module() -> Any:
    path = Path(__file__).resolve().parents[4] / "scripts" / "evidence_causality.py"
    if not path.is_file():
        raise ControllerError(f"evidence causality checker missing: {path}")
    spec = importlib.util.spec_from_file_location("evidence_causality", path)
    if spec is None or spec.loader is None:
        raise ControllerError(f"cannot load evidence causality checker: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _satisfy_produced_catalog(
    db: StateDB,
    task_id: str,
    *,
    candidate_sha: str,
    receipt_path: Path,
    produced_at: str,
    digest: str | None,
) -> None:
    """A passing task records the catalog ids it produces, not only a new runtime id.

    Successors wait on the exact catalog id. ``EVID-RUNTIME-<task>-<attempt>``
    does not satisfy that wait.
    """
    module = _evidence_causality_module()
    updates = module.catalog_updates_for_passed_task(
        db.evidence_items(),
        task_id,
        db.tasks(),
        revision=candidate_sha,
        source=str(receipt_path),
        produced_at=produced_at,
        digest=digest,
    )
    for item in updates:
        db.upsert_evidence(item)


def verify_attempt(
    workspace: Path,
    task_id: str,
    *,
    source_checkouts: Mapping[str, Path] | None = None,
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None or task["runtime_state"] != "SUBMITTED":
            replay = (
                None
                if task is None
                else _verified_this_attempt(workspace, task, db.latest_attempt(task_id), db)
            )
            if replay is not None and task is not None:
                replay["replayed"] = True
                replay["runtime_state"] = task["runtime_state"]
                return replay
            raise _verify_state_error(task, task_id)
        lease = _require_active_unexpired_lease(
            db,
            task_id,
            expected_lease_id=str(task.get("lease_id") or ""),
        )
        attempt = db.latest_attempt(task_id)
        execution_attempt = next(
            (
                item
                for item in db.execution_attempts(task_id)
                if attempt is not None
                and int(item["attempt_number"]) == int(attempt["attempt_number"])
            ),
            None,
        )
        worktree = Path(task["worktree"]) if task.get("worktree") else None
        baseline: dict[str, str] = {}
        baseline_head: str | None = None
        if worktree is not None and worktree.is_dir():
            # Admit the attempt baseline BEFORE the SUBMITTED -> VERIFYING
            # transition. `transition_task` autocommits outside a controller
            # transaction, so a baseline fault raised after it used to strand
            # the task in VERIFYING: no receipt to replay, no transition back,
            # recovery required for what is only missing evidence
            # (PEC-P0-003). Refusing here leaves the task SUBMITTED, so the
            # evidence can be repaired and `verify` re-run on the same attempt.
            if execution_attempt is None:
                raise ControllerError(
                    f"{task_id}: verification requires an execution attempt baseline",
                    error_code="EXECUTION_BASELINE_MISSING",
                )
            raw_baseline_path = str(execution_attempt.get("baseline_path") or "")
            if not raw_baseline_path:
                # An empty reference would resolve to Path(".") and fail as
                # "unreadable baseline", hiding that the attempt row itself
                # records no baseline artifact.
                raise ControllerError(
                    f"{task_id}: execution attempt {execution_attempt.get('attempt_id')} "
                    "records no baseline_path",
                    error_code="EXECUTION_BASELINE_MISSING",
                )
            baseline_path = Path(raw_baseline_path)
            baseline = load_baseline_artifact(baseline_path, attempt=execution_attempt)
            baseline_head = load_baseline_head(baseline_path, attempt=execution_attempt)
        db.transition_task(task_id, "VERIFYING")
        gates: dict[str, str] = {}
        gates["program_lock"] = "PASS" if lock_trusted_for_task(workspace, task_id) else "STALE"
        ledger_ok, _ = ledger.verify()
        gates["ledger"] = "PASS" if ledger_ok else "FAIL"
        gates["lease"] = "PASS" if lease.get("lease_id") == task.get("lease_id") else "FAIL"
        contract: dict[str, Any] = {}
        if task.get("rendered_contract_path") and Path(task["rendered_contract_path"]).is_file():
            contract = load_json(Path(task["rendered_contract_path"]))
            # Deliberately broad and fail-CLOSED: schema violation, a missing
            # contract_digest, and a digest mismatch are all the same verdict
            # here -- the contract gate is FAIL. This runs inside gate
            # evaluation, where raising would abandon the whole verdict.
            # nosemgrep: l9.baseline.python.broad-except
            try:
                _validate_schema(workspace, "task-contract.schema.json", contract)
                claimed = contract["contract_digest"]
                body = dict(contract)
                body.pop("contract_digest", None)
                gates["contract"] = (
                    "PASS"
                    if digest_object(body) == claimed == task["rendered_contract_digest"]
                    else "FAIL"
                )
            except Exception:
                gates["contract"] = "FAIL"
        else:
            gates["contract"] = "FAIL"
        receipt = (
            load_json(Path(attempt["receipt_path"]))
            if attempt and Path(attempt["receipt_path"]).is_file()
            else {}
        )
        gates["receipt_binding"] = (
            "PASS"
            if receipt
            and receipt.get("task_id") == task_id
            and receipt.get("contract_digest") == task["rendered_contract_digest"]
            and receipt.get("program_digest") == db.get_meta("program_digest")
            and receipt.get("base_sha") == task["base_sha"]
            else "FAIL"
        )
        changed: list[str] = []
        observed_digests: dict[str, str] = {}
        validations: list[dict[str, Any]] = []
        check_findings: list[dict[str, str]] = []
        pin_attributions: list[dict[str, Any]] = []
        candidate_sha = None
        # What the do_not_build gate does NOT cover. Semantic prohibitions carry
        # no path to match (W8/S1), so a PASS from that gate means "the changed
        # paths are clean", never "no prohibition was violated". Saying which
        # rules it could not evaluate keeps the receipt from reading as the
        # broader claim. Derived from the lock, so it stands even when the
        # worktree is gone and every gate is FAIL.
        unenforced_prohibitions = _unenforced_prohibitions(workspace)
        if worktree is None or not worktree.is_dir():
            for name in [
                "base_sha",
                "candidate_committed",
                "changed_files_exact",
                "scope",
                "symlink",
                "invariant_paths",
                "git_blob_equals",
                "pins_resolvable",
                "scratch_paths",
                "worker_validation_claim",
                "validation",
                *(GENERATOR_GATES if contract.get("generators") else ()),
            ]:
                gates[name] = "FAIL"
        else:
            gates["base_sha"] = (
                "PASS"
                if run_git(
                    worktree, "merge-base", "--is-ancestor", task["base_sha"], "HEAD", check=False
                ).returncode
                == 0
                else "FAIL"
            )
            changed = [
                path
                for path in effected_paths(worktree, baseline, baseline_head=baseline_head)
                if not _is_wiring_path(path)
            ]
            observed_digests = _observed_file_digests(worktree, changed)
            declared = sorted(set(receipt.get("changed_files") or []))
            gates["changed_files_exact"] = "PASS" if declared == changed else "FAIL"
            patterns = contract.get("writable_paths") or []
            try:
                in_scope = changed and all(path_allowed(path, patterns) for path in changed)
            except ContractError:
                # A touched path the contract grammar refuses outright (git or
                # controller internals) is a scope FAIL, not a traceback that
                # leaves the task VERIFYING.
                in_scope = False
            gates["scope"] = "PASS" if in_scope else "FAIL"
            lock = load_json(workspace / "runtime" / "program-lock.json")
            prohibited = [
                item.get("path_or_pattern")
                for item in (lock.get("do_not_build") or {}).get("prohibited_primary_paths") or []
                if isinstance(item, dict) and item.get("path_or_pattern")
            ]
            dnb_hit = False
            for path in changed:
                for pattern in prohibited:
                    try:
                        if path_allowed(path, [str(pattern)]):
                            dnb_hit = True
                    except ContractError:
                        # An entry that will not parse as a repo path is not a
                        # path prohibition, and substring-matching it against a
                        # filename was never enforcement: a sentence does not
                        # appear inside a path, so the gate passed having
                        # matched nothing. Semantic prohibitions now travel in
                        # their own channel (compiler/prohibition_kind.py) and
                        # carry no path_or_pattern, so they never arrive here.
                        continue
            gates["do_not_build"] = "FAIL" if dnb_hit else "PASS"
            # A dangling symlink is still a symlink; Path.exists() follows the
            # link and reports False for one, which used to skip the check.
            gates["symlink"] = (
                "PASS" if not any((worktree / path).is_symlink() for path in changed) else "FAIL"
            )
            # Declared verify checks (PE-B). Invariants are byte comparisons against
            # the base, so they run before any validation command: a broken golden
            # is reported without waiting on the suite (#1449).
            base_sha = str(task["base_sha"])
            check_findings.extend(_invariant_findings(worktree, contract, base_sha))
            gates["invariant_paths"] = _gate_from(check_findings, "invariant_paths")
            check_findings.extend(
                _blob_equals_findings(worktree, contract, source_checkouts, base_sha)
            )
            gates["git_blob_equals"] = _gate_from(check_findings, "git_blob_equals")
            # Lane PEC-GENERATORS: the reproducibility proof runs before the pin check,
            # so a pin inside a REPRODUCED generator output is attributed to that
            # generator ([M-127] (d)). Only a contract that declares generators has
            # anything to prove here.
            reproduced: dict[str, dict[str, Any]] = {}
            generator_findings: list[dict[str, str]] = []
            if contract.get("generators"):
                repository = db.repository(str(task.get("repository_id") or "")) or {}
                branch = str(repository.get("current_branch") or "")
                generator_findings, reproduced = _generator_replay(
                    worktree,
                    contract,
                    changed,
                    origin=(branch, base_sha) if branch and base_sha else None,
                )
            check_findings.extend(
                _pin_findings(
                    worktree,
                    contract,
                    base_sha,
                    changed,
                    reproduced=reproduced,
                    attributions=pin_attributions,
                )
            )
            gates["pins_resolvable"] = _gate_from(check_findings, "pins_resolvable")
            check_findings.extend(_scratch_findings(worktree, contract, changed))
            gates["scratch_paths"] = _gate_from(check_findings, "scratch_paths")
            if contract.get("generators"):
                check_findings.extend(generator_findings)
                for name in GENERATOR_GATES:
                    gates[name] = _gate_from(check_findings, name)
            claimed_results = receipt.get("validation_results") or []
            claimed_commands = [item.get("command") for item in claimed_results]
            required_commands = contract.get("validation_commands") or []
            if not required_commands:
                # A claim gate that checked nothing must not report PASS. With no
                # commands both sides are empty, so the equality holds vacuously
                # and `all([])` is True - the gate would assert the worker's
                # validation claim on zero evidence. Today `validation` is
                # INCOMPLETE in the same breath so the verdict is already
                # refused, but that makes the safety a property of a sibling
                # gate rather than of this one. Say INCOMPLETE here too, so the
                # honest answer does not depend on which gate is read.
                gates["worker_validation_claim"] = "INCOMPLETE"
            else:
                gates["worker_validation_claim"] = (
                    "PASS"
                    if claimed_commands == required_commands
                    and all(item.get("status") == "PASS" for item in claimed_results)
                    else "FAIL"
                )
            if required_commands and gates["invariant_paths"] != "PASS":
                # The invariant precondition failed; the suite is not run against a
                # tree already known to be wrong. BLOCKED says it did not run.
                gates["validation"] = "BLOCKED"
            elif required_commands:
                lock_task: dict[str, Any] = next(
                    (item for item in lock.get("tasks") or [] if item.get("id") == task_id), {}
                )
                declared_validations = [
                    str(item.get("command_or_inspection") or "")
                    for item in lock_task.get("validation") or []
                    if isinstance(item, dict)
                    and item.get("method") in {"command", "command_and_inspection"}
                ]
                gates.update(
                    _preflight2_gates(
                        [str(command) for command in required_commands],
                        declared=declared_validations,
                    )
                )
                validations = [_run_validation(command, worktree) for command in required_commands]
                gates["validation"] = (
                    "PASS"
                    if validations and all(item["status"] == "PASS" for item in validations)
                    else "FAIL"
                )
            else:
                gates["validation"] = "INCOMPLETE"
            if not changed:
                # A writing task that changes nothing has normally not done its
                # work, so `scope` is FAIL above. The one exception is a task
                # whose objective already holds on its base (the change landed on
                # the target before the campaign ran): the Controller's own run
                # of the task's validation commands passes on the unchanged
                # worktree and the worker declared no changed files. That is
                # proof the change is unnecessary, not a claim, so it is the
                # in-scope outcome `already_satisfied`. With no commands, or a
                # failing one, a do-nothing attempt still FAILs.
                #
                # "Unchanged" must mean the base itself: HEAD is the task's base
                # and the tree carries nothing uncommitted. An earlier attempt's
                # leftover can make validation pass while this attempt changes
                # nothing against its own baseline; that work would integrate as
                # nothing and be lost, so it is not `already_satisfied`.
                at_base = (
                    run_git(worktree, "rev-parse", "HEAD", check=False).stdout.strip()
                    == str(task["base_sha"])
                    and not _status_excluding_wiring(worktree).strip()
                )
                satisfied = (
                    at_base
                    and bool(required_commands)
                    and gates.get("validation") == "PASS"
                    and gates.get("changed_files_exact") == "PASS"
                )
                gates["scope"] = "PASS" if satisfied else "FAIL"
                gates["no_change_required"] = "PASS" if satisfied else "FAIL"
            bound = _acceptance_gate(
                [str(item) for item in contract.get("acceptance_obligation_ids") or []],
                next(
                    (
                        item.get("validation") or []
                        for item in lock.get("tasks") or []
                        if isinstance(item, dict) and item.get("id") == task_id
                    ),
                    [],
                ),
                validations,
            )
            if bound is not None:
                gates["acceptance_bound"] = bound
            gates["wiring"] = _wiring_gate(contract, task)
            # Controller-owned candidate identity. The worker cannot git add or
            # git commit (permission_renderer denials) and must return
            # candidate_sha JSON null. HEAD after the attempt is the identity.
            candidate_sha = run_git(worktree, "rev-parse", "HEAD").stdout.strip()
            # The verdict is about a commit, never a working tree (PE-HARDEN).
            # Three live runs verified a dirty tree, named HEAD -- still the
            # base -- as the candidate, and reported PASSED_LOCAL "changed";
            # the bytes it judged were committed afterwards or not at all, so
            # publication found nothing or shipped the unchanged base. A tree
            # carrying anything uncommitted is not the candidate it names, and
            # observed work with the candidate still at the base was never
            # committed: both FAIL.
            dirty = bool(_status_excluding_wiring(worktree).strip())
            uncommitted_work = bool(changed) and candidate_sha == base_sha
            gates["candidate_committed"] = "FAIL" if dirty or uncommitted_work else "PASS"
        gates["residual_unknowns"] = (
            "PASS" if not (receipt.get("residual_unknowns") or []) else "BLOCKED"
        )
        kernel_verdict, verdict = _kernel_and_pec_verdict(gates)
        dod_gates = _dod_gates_from_verify(
            gates, kernel_verdict=kernel_verdict, candidate_sha=candidate_sha
        )
        attempt_number = attempt["attempt_number"] if attempt else task["attempts"]
        evidence_id = f"EVID-RUNTIME-{task_id}-{int(attempt_number):03d}"
        verification = {
            "schema": "program-execution-controller.verification-receipt.v2",
            "verification_id": f"VERIFY-{uuid.uuid4().hex[:16]}",
            "task_id": task_id,
            "execution_attempt_id": (
                str(execution_attempt["attempt_id"]) if execution_attempt else None
            ),
            "contract_digest": task.get("rendered_contract_digest"),
            "program_digest": db.get_meta("program_digest"),
            "base_sha": task.get("base_sha"),
            "candidate_sha": candidate_sha,
            "declared_changed_files": sorted(set(receipt.get("changed_files") or [])),
            "observed_changed_files": changed,
            "outcome": _verification_outcome(gates, task.get("base_sha"), candidate_sha),
            "observed_file_digests": observed_digests,
            "validations": validations,
            "declared_check_findings": check_findings,
            "pin_attributions": pin_attributions,
            "unenforced_prohibitions": unenforced_prohibitions,
            "gates": gates,
            "kernel_verdict": kernel_verdict,
            "dod_gates": dod_gates,
            "verdict": verdict,
            "evidence_id": evidence_id,
            "verified_at": utc_now(),
        }
        verification["receipt_digest"] = digest_object(verification)
        _validate_schema(workspace, "verification-receipt.schema.json", verification)
        target = verification_receipt_path(workspace, task_id)
        # One transaction: the canonical receipt record, the evidence it
        # backs, the task transition and the event become durable together
        # (PEC-P1-004). The receipt FILE is a projection materialized after
        # commit; a believable PASSED_LOCAL cannot exist without the record.
        with db.controller_transaction():
            _record_receipt(
                db,
                receipt_id=verification["verification_id"],
                receipt_type="verification",
                entity_id=task_id,
                payload=verification,
                artifact=target,
            )
            db.upsert_evidence(
                {
                    "id": evidence_id,
                    "type": "test_result",
                    "source": str(target),
                    "revision": candidate_sha or task.get("base_sha"),
                    "digest": verification["receipt_digest"],
                    "method": "independent_controller_verification",
                    "environment": "local_worktree",
                    "producer": "Program Execution Controller",
                    "produced_at": verification["verified_at"],
                    "expires_at": None,
                    "result": "PASS" if verdict == "PASSED_LOCAL" else "FAIL",
                    "status": "available",
                    "supports": [task_id],
                    "contradicts": [],
                    "notes": None,
                }
            )
            if verdict == "PASSED_LOCAL":
                _satisfy_produced_catalog(
                    db,
                    task_id,
                    candidate_sha=candidate_sha or "",
                    receipt_path=target,
                    produced_at=verification["verified_at"],
                    digest=verification["receipt_digest"],
                )
                # Declared requirements the task's own validation collects are
                # realized here, before any gate is evaluated against them.
                _realize_planned_evidence(db, workspace, task_id, candidate_sha, verification)
            db.transition_task(
                task_id,
                verdict,
                last_error=None if verdict == "PASSED_LOCAL" else json.dumps(gates, sort_keys=True),
            )
            if execution_attempt is not None:
                db.update_execution_attempt(
                    str(execution_attempt["attempt_id"]), terminal_status=verdict
                )
            ledger.append(
                "ATTEMPT_VERIFIED",
                "controller",
                {
                    "task_id": task_id,
                    "verdict": verdict,
                    "receipt": str(target),
                    "receipt_digest": verification["receipt_digest"],
                    "evidence_id": evidence_id,
                },
            )
        from .signals import publish_controller_event

        verification["signal"] = publish_controller_event(
            workspace, event="verify", receipt=verification
        )
        return verification
    finally:
        db.close()


FAILABLE_RUNTIME_STATES = {
    "LEASED",
    "PREPARED",
    "CONTRACTED",
    "EXECUTING",
    "SUBMITTED",
    "VERIFYING",
}


def fail_task(workspace: Path, task_id: str, reason: str, actor: str) -> dict[str, Any]:
    """Canonical failure path for a task that dies after claim.

    One operation, whatever stage the failure happened at (LEASED through
    VERIFYING): record the failure reason, append the ledger event, land the
    task in FAILED (retryable), and release the Controller writer lease.
    The task worktree and every attempt/grant receipt are preserved as
    evidence — nothing is cleaned up here. Root-Autonomy lease revocation is
    the caller's obligation through the task's grant receipt; the Controller
    owns program state only.
    """
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None:
            raise ControllerError(f"unknown task: {task_id}")
        state = str(task["runtime_state"] or "")
        transitioned = False
        if state not in FAILABLE_RUNTIME_STATES and state != "FAILED":
            raise ControllerError(
                f"task {task_id} is {state}; canonical failure applies only to "
                f"{sorted(FAILABLE_RUNTIME_STATES)} or an already-FAILED task"
            )
        with db.controller_transaction():
            if state in FAILABLE_RUNTIME_STATES:
                db.transition_task(task_id, "FAILED", last_error=reason)
                transitioned = True
            lease = db.active_lease_for_task(task_id)
            lease_id = None
            settled = _settle_live_attempt(
                db, task_id, state=ATTEMPT_TERMINAL, terminal_status="FAILED", reason=reason
            )
            if lease is not None:
                lease_id = str(lease["lease_id"])
                db.release_lease(lease_id)
                db.update_task(task_id, lease_id=None)
            ledger.append(
                "TASK_FAILED",
                actor,
                {
                    "task_id": task_id,
                    "reason": reason,
                    "previous_state": state,
                    "lease_id": lease_id,
                    "lease_released": lease_id is not None,
                    "worktree_preserved": task.get("worktree"),
                    "attempt_id": settled["attempt_id"] if settled else None,
                },
            )
        return {
            "status": "FAILED",
            "task_id": task_id,
            "reason": reason,
            "previous_state": state,
            "transitioned": transitioned,
            "lease_released": lease_id is not None,
            "lease_id": lease_id,
        }
    finally:
        db.close()


def release_lease(workspace: Path, task_id: str, reason: str, actor: str) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        lease = db.active_lease_for_task(task_id)
        if lease is None:
            raise ControllerError("no active lease")
        with db.controller_transaction():
            db.release_lease(lease["lease_id"])
            db.update_task(task_id, lease_id=None)
            ledger.append(
                "LEASE_RELEASED",
                actor,
                {"task_id": task_id, "lease_id": lease["lease_id"], "reason": reason},
            )
        return {"status": "RELEASED", "task_id": task_id, "lease_id": lease["lease_id"]}
    finally:
        db.close()


def recover(workspace: Path, actor: str) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    recovered: list[dict[str, Any]] = []
    try:
        now = dt.datetime.now(dt.UTC)
        for lease in db.active_leases():
            if parse_time(lease["expires_at"]) > now:
                continue
            task = db.task(lease["task_id"])
            recovery_root = workspace / "recovery" / lease["task_id"] / lease["lease_id"]
            recovery_root.mkdir(parents=True, exist_ok=True)
            metadata = {"lease": lease, "task": task, "recovered_at": utc_now(), "actor": actor}
            worktree = Path(lease["worktree"]) if lease.get("worktree") else None
            if worktree and worktree.is_dir():
                (recovery_root / "status.txt").write_text(
                    run_git(worktree, "status", "--porcelain=v1").stdout, encoding="utf-8"
                )
                patch = run_git(worktree, "diff", "--binary", check=False).stdout
                (recovery_root / "changes.patch").write_text(patch, encoding="utf-8")
                (recovery_root / "untracked.txt").write_text(
                    run_git(worktree, "ls-files", "--others", "--exclude-standard").stdout,
                    encoding="utf-8",
                )
            settled = _settle_live_attempt(
                db,
                lease["task_id"],
                state=ATTEMPT_ORPHANED,
                terminal_status="ORPHANED",
                reason="lease_expired",
                fence=True,
            )
            metadata["execution_attempt"] = _attempt_summary(settled)
            write_json(recovery_root / "metadata.json", metadata)
            evidence_id = f"EVID-RECOVERY-{lease['lease_id']}"
            db.upsert_evidence(
                {
                    "id": evidence_id,
                    "type": "recovery_artifact",
                    "source": str(recovery_root),
                    "revision": lease["base_sha"],
                    "digest": digest_object(metadata),
                    "method": "expired_lease_recovery",
                    "environment": "controller_runtime",
                    "producer": actor,
                    "produced_at": metadata["recovered_at"],
                    "expires_at": None,
                    "result": "INFORMATIONAL",
                    "status": "available",
                    "supports": [lease["task_id"]],
                    "contradicts": [],
                    "notes": "Expired lease evidence preserved.",
                }
            )
            db.release_lease(lease["lease_id"])
            db.update_task(lease["task_id"], lease_id=None)
            if task and task["runtime_state"] not in {"COMPLETED", "CANCELLED"}:
                try:
                    db.transition_task(lease["task_id"], "STALE", last_error="lease_expired")
                except ValueError:
                    # Task may already be outside the STALE-capable set after concurrent recovery.
                    pass
            ledger.append(
                "LEASE_RECOVERED",
                actor,
                {
                    "task_id": lease["task_id"],
                    "lease_id": lease["lease_id"],
                    "artifact": str(recovery_root),
                    "evidence_id": evidence_id,
                },
            )
            recovered.append(
                {
                    "task_id": lease["task_id"],
                    "lease_id": lease["lease_id"],
                    "artifact": str(recovery_root),
                    "evidence_id": evidence_id,
                }
            )
    finally:
        db.close()
    return {"status": "RECOVERED", "items": recovered}


RECOVERABLE_TASK_STATES = ACTIVE_RUNTIME_STATES | {"FAILED", "STALE"}


def _capture_recovery_evidence(recovery_root: Path, worktree: Path | None) -> dict[str, Any]:
    """Everything a recovery must preserve before anything is destroyed.

    Raises on any failure to read the worktree: destroying state whose
    evidence could not be captured is the one thing recovery may never do.
    """
    recovery_root.mkdir(parents=True, exist_ok=True)
    if worktree is None or not worktree.is_dir():
        return {"worktree": "absent"}
    inside = run_git(worktree, "rev-parse", "--is-inside-work-tree", check=False)
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        # A directory with no git metadata: nothing to diff, so preserve the
        # whole tree as it stands. Every file is "untracked" by definition.
        files = sorted(
            str(item.relative_to(worktree)).replace("\\", "/")
            for item in worktree.rglob("*")
            if item.is_file() and not item.is_symlink()
        )
        untracked_root = recovery_root / "untracked"
        for rel in files:
            target = untracked_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(worktree / rel, target)
        (recovery_root / "status.txt").write_text("", encoding="utf-8")
        (recovery_root / "changes.patch").write_text("", encoding="utf-8")
        (recovery_root / "untracked.txt").write_text(
            "".join(f"{rel}\n" for rel in files), encoding="utf-8"
        )
        return {"worktree": str(worktree), "git": "not_a_git_worktree", "dirty_paths": files}
    status = run_git(worktree, "status", "--porcelain=v1").stdout
    head = run_git(worktree, "rev-parse", "HEAD").stdout.strip()
    branch = run_git(worktree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    patch = run_git(worktree, "diff", "--binary").stdout
    untracked = run_git(worktree, "ls-files", "--others", "--exclude-standard").stdout
    (recovery_root / "status.txt").write_text(status, encoding="utf-8")
    (recovery_root / "changes.patch").write_text(patch, encoding="utf-8")
    (recovery_root / "untracked.txt").write_text(untracked, encoding="utf-8")
    untracked_root = recovery_root / "untracked"
    for line in untracked.splitlines():
        rel = line.strip()
        source = worktree / rel
        if rel and source.is_file() and not source.is_symlink():
            target = untracked_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    return {
        "worktree": str(worktree),
        "head": head,
        "branch": branch,
        "dirty": bool(status.strip()),
        "dirty_paths": sorted(line[3:].strip() for line in status.splitlines() if len(line) > 3),
    }


def recover_execution(
    workspace: Path,
    actor: str,
    *,
    reason: str,
    task_ids: list[str] | None = None,
    repository: Path | None = None,
    provider_terminated: bool = False,
    clean_worktrees: bool = True,
) -> dict[str, Any]:
    """The only authority for taking execution authority away from a task.

    For every affected task, in this order: load task, lease and live attempt;
    capture recovery evidence (branch, HEAD, dirty diff, untracked files,
    baseline identity, lease, attempt, provider correlation, reason); in one
    transaction re-check identity, fence the live attempt, release the lease
    and land the task on STALE; record the evidence; only then remove the
    worktree and task branch. Readiness is recomputed by the next claim --
    recovery never forces STALE -> ELIGIBLE (PEC-P0-001).

    Idempotent: an attempt already fenced, a lease already inactive, a
    worktree already gone and a task already STALE each produce no second
    transition, event or evidence record.
    """
    db, ledger = open_runtime(workspace)
    workspace = workspace.resolve()
    items: list[dict[str, Any]] = []
    try:
        _require_ledger_integrity(ledger)
        if task_ids is None:
            candidates = sorted(
                {str(item["task_id"]) for item in db.active_leases()}
                | {str(item["task_id"]) for item in db.live_execution_attempts()}
                | {
                    str(task["id"])
                    for task in db.tasks()
                    if (workspace / "worktrees" / str(task["id"])).is_dir()
                }
            )
        else:
            candidates = [_validated_task_id(workspace, task_id) for task_id in task_ids]
        for task_id in candidates:
            task = db.task(task_id)
            if task is None:
                raise ControllerError(f"unknown task: {task_id}")
            lease = db.active_lease_for_task(task_id)
            attempt = db.live_execution_attempt(task_id)
            worktree_path = workspace / "worktrees" / task_id
            repo_path: Path | None = repository
            if repo_path is None:
                repo = db.repository(str(task.get("repository_id") or ""))
                if repo and repo.get("local_path"):
                    repo_path = Path(str(repo["local_path"]))
            nothing_live = lease is None and attempt is None and not worktree_path.exists()
            if nothing_live and task["runtime_state"] not in ACTIVE_RUNTIME_STATES:
                items.append({"task_id": task_id, "status": "NOTHING_TO_RECOVER"})
                continue
            identity = (
                str(attempt["attempt_id"]) if attempt else None,
                str(lease["lease_id"]) if lease else None,
            )
            recovery_id = identity[0] or identity[1] or f"orphan-{uuid.uuid4().hex[:12]}"
            recovery_root = workspace / "recovery" / task_id / recovery_id
            if (recovery_root / "metadata.json").is_file():
                # Already recovered under this identity: verify and continue.
                evidence = {"worktree": "already_preserved"}
            else:
                evidence = _capture_recovery_evidence(
                    recovery_root, worktree_path if worktree_path.exists() else None
                )
            fence_proof = (
                "provider_terminated_confirmed" if provider_terminated else "identity_fence_only"
            )
            metadata = {
                "schema": "program-execution-controller.execution-recovery.v1",
                "task_id": task_id,
                "recovered_at": utc_now(),
                "actor": actor,
                "reason": reason,
                "previous_runtime_state": task["runtime_state"],
                "lease": lease,
                "execution_attempt": _attempt_summary(attempt),
                "baseline": {
                    "path": attempt["baseline_path"] if attempt else None,
                    "digest": attempt["baseline_digest"] if attempt else None,
                },
                "provider_correlation": {
                    "provider_ref": attempt.get("provider_ref") if attempt else None,
                    "provider_execution_id": (
                        attempt.get("provider_execution_id") if attempt else None
                    ),
                    "termination": "confirmed" if provider_terminated else "unknown",
                },
                "fence_proof": fence_proof,
                "worktree_evidence": evidence,
            }
            transitioned = False
            with db.controller_transaction():
                # Race defence: the identities inspected above must still be the
                # identities being mutated.
                now_attempt = db.live_execution_attempt(task_id)
                now_lease = db.active_lease_for_task(task_id)
                if (
                    (str(now_attempt["attempt_id"]) if now_attempt else None),
                    (str(now_lease["lease_id"]) if now_lease else None),
                ) != identity:
                    raise ControllerError(
                        f"{task_id}: lease or attempt identity changed during recovery; "
                        "re-run recovery",
                        error_code="RUNTIME_RECONCILIATION_REQUIRED",
                    )
                fenced = _settle_live_attempt(
                    db,
                    task_id,
                    state=ATTEMPT_FENCED,
                    terminal_status="ORPHANED",
                    reason=f"recovery:{reason}",
                    fence=True,
                )
                if lease is not None:
                    db.release_lease(str(lease["lease_id"]))
                    db.update_task(task_id, lease_id=None)
                current = db.task(task_id) or task
                if current["runtime_state"] in RECOVERABLE_TASK_STATES and (
                    current["runtime_state"] != "STALE"
                ):
                    db.transition_task(task_id, "STALE", last_error=f"recovery:{reason}")
                    transitioned = True
                if not (recovery_root / "metadata.json").is_file():
                    write_json(recovery_root / "metadata.json", metadata)
                    evidence_id = f"EVID-RECOVERY-{recovery_id}"
                    db.upsert_evidence(
                        {
                            "id": evidence_id,
                            "type": "recovery_artifact",
                            "source": str(recovery_root),
                            "revision": (lease or {}).get("base_sha") or task.get("base_sha"),
                            "digest": digest_object(metadata),
                            "method": "execution_recovery",
                            "environment": "controller_runtime",
                            "producer": actor,
                            "produced_at": metadata["recovered_at"],
                            "expires_at": None,
                            "result": "INFORMATIONAL",
                            "status": "available",
                            "supports": [task_id],
                            "contradicts": [],
                            "notes": f"Execution recovery evidence ({fence_proof}).",
                        }
                    )
                else:
                    evidence_id = f"EVID-RECOVERY-{recovery_id}"
            cleanup: list[dict[str, Any]] | None = None
            if clean_worktrees and repo_path is not None and repo_path.is_dir():
                branches: list[str | None] = list(task_branches(repo_path, task_id)) or [None]
                cleanup = [
                    clean_task_execution(
                        workspace,
                        repo_path,
                        task_id,
                        branch=branch or (lease or {}).get("branch"),
                    )
                    for branch in branches
                ]
            elif worktree_path.exists() and clean_worktrees:
                raise ControllerError(
                    f"{task_id}: worktree {worktree_path} exists but no repository is known "
                    "to detach it from; pass --repository",
                    error_code="RUNTIME_RECONCILIATION_REQUIRED",
                )
            item = {
                "task_id": task_id,
                "status": "RECOVERED",
                "attempt_fenced": fenced["attempt_id"] if fenced else None,
                "lease_released": str(lease["lease_id"]) if lease else None,
                "runtime_state": (db.task(task_id) or {}).get("runtime_state"),
                "transitioned": transitioned,
                "fence_proof": fence_proof,
                "evidence_id": evidence_id,
                "artifact": str(recovery_root),
                "cleanup": cleanup,
            }
            ledger.append("EXECUTION_RECOVERED", actor, item)
            items.append(item)
        return {"status": "RECOVERED", "reason": reason, "items": items}
    finally:
        db.close()


def fresh_workspace(
    workspace: Path,
    repository: Path,
    actor: str,
    *,
    reason: str,
    task_ids: list[str] | None = None,
    provider_terminated: bool = False,
) -> dict[str, Any]:
    """`pec fresh-workspace`: a presentation over Controller recovery.

    Recovery fences, preserves and releases first; only then are the
    filesystem mechanics (worktrees, registrations, `pec/*` branches, orphan
    directories) swept. Nothing here decides lease, task or attempt state.
    """
    recovered = recover_execution(
        workspace,
        actor,
        reason=reason,
        task_ids=task_ids,
        repository=repository,
        provider_terminated=provider_terminated,
        clean_worktrees=True,
    )
    mechanics = fresh_execution_workspace(workspace, repository, task_ids=task_ids or None)
    return {**mechanics, "recovery": recovered}


def add_approval(workspace: Path, approval_file: Path) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        approval = load_json(approval_file)
        _validate_schema(workspace, "approval.schema.json", approval)
        if approval["program_digest"] != db.get_meta("program_digest"):
            raise ControllerError("approval Program Lock mismatch")
        task = db.task(approval["task_id"])
        if (
            task is None
            or approval["target_id"] != task["target_id"]
            or approval["repository_id"] != task.get("repository_id")
        ):
            raise ControllerError("approval task or target mismatch")
        if set(approval["permits"]) & set(approval["forbids"]):
            raise ControllerError("approval permits and forbids overlap")
        if not all(db.evidence(item) is not None for item in approval["prerequisite_evidence_ids"]):
            raise ControllerError("approval references unknown prerequisite evidence")
        target = workspace / "receipts" / "approvals" / f"{approval['approval_id']}.json"
        with db.controller_transaction():
            db.add_approval(approval)
            ledger.append(
                "APPROVAL_RECORDED",
                approval["approved_by"],
                {
                    "approval_id": approval["approval_id"],
                    "task_id": approval["task_id"],
                    "receipt": str(target),
                },
            )
            db.on_commit(lambda: write_json(target, approval))
        return {
            "status": "RECORDED",
            "approval_id": approval["approval_id"],
            "receipt": str(target),
        }
    finally:
        db.close()


def set_decision(
    workspace: Path, decision_id: str, status_value: str, evidence_ids: list[str], actor: str
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        if db.decision(decision_id) is None:
            raise ControllerError(f"unknown decision: {decision_id}")
        corroboration: dict[str, Any] | None = None
        if status_value == "accepted":
            # Only the operator accepts, and only when a host prompt-hook receipt
            # corroborates it; no agent signs as the operator (owner decision D1 = C).
            if actor.strip().lower() != OPERATOR_ACTOR:
                raise ControllerError(
                    f"actor {actor!r} may set a decision pending or rejected, never accepted; "
                    "acceptance is the owner's (campaign-source owner_evidence, or "
                    "--actor operator corroborated by a host prompt-hook receipt)",
                    error_code="DECISION_ACCEPTANCE_REQUIRES_OPERATOR",
                )
            corroboration = _operator_receipt_verdict(workspace, decision_id)
            if not corroboration.get("ok"):
                raise ControllerError(
                    f"--actor operator accepting {decision_id} is not corroborated: "
                    f"{corroboration.get('reason')}",
                    error_code="DECISION_OPERATOR_UNCORROBORATED",
                )
        if status_value == "accepted" and not evidence_ids:
            raise ControllerError("accepted decision requires evidence")
        if not all(_evidence_valid(db, item) for item in evidence_ids):
            raise ControllerError("decision evidence is missing, stale, or invalid")
        if corroboration is not None:
            # Spend the receipt only once every other check has passed, so a
            # refused acceptance never burns the operator's statement.
            corroboration = _operator_receipt_verdict(workspace, decision_id, consume=True)
            if not corroboration.get("ok"):
                raise ControllerError(
                    f"--actor operator accepting {decision_id} is not corroborated: "
                    f"{corroboration.get('reason')}",
                    error_code="DECISION_OPERATOR_UNCORROBORATED",
                )
        with db.controller_transaction():
            db.set_decision(decision_id, status_value, evidence_ids)
            payload: dict[str, Any] = {
                "decision_id": decision_id,
                "status": status_value,
                "evidence_ids": evidence_ids,
            }
            if corroboration is not None:
                payload["operator_corroboration"] = corroboration
            ledger.append("DECISION_PROJECTION_UPDATED", actor, payload)
        return {"status": status_value, "decision_id": decision_id, "evidence_ids": evidence_ids}
    finally:
        db.close()


def set_unknown(
    workspace: Path, unknown_id: str, status_value: str, evidence_ids: list[str], actor: str
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        if db.unknown(unknown_id) is None:
            raise ControllerError(f"unknown Unknown: {unknown_id}")
        if status_value in {"resolved", "accepted_risk"} and not evidence_ids:
            raise ControllerError("resolved or accepted-risk Unknown requires evidence")
        if not all(_evidence_valid(db, item) for item in evidence_ids):
            raise ControllerError("Unknown resolution evidence is missing, stale, or invalid")
        with db.controller_transaction():
            db.set_unknown(unknown_id, status_value, evidence_ids)
            ledger.append(
                "UNKNOWN_PROJECTION_UPDATED",
                actor,
                {"unknown_id": unknown_id, "status": status_value, "evidence_ids": evidence_ids},
            )
        return {"status": status_value, "unknown_id": unknown_id, "evidence_ids": evidence_ids}
    finally:
        db.close()


def evaluate_gate(
    workspace: Path,
    gate_id: str,
    expected_result: str | None,
    evidence_ids: list[str],
    method: str | None,
    actor: str,
    waiver_id: str | None = None,
) -> dict[str, Any]:
    """Derive and record a gate verdict from evidence (PEC-P1-005).

    The caller supplies evidence references and, optionally, the result it
    EXPECTS. The Controller derives the result itself (`pec.gates`), records
    that derivation as the gate's state and receipt, and only then compares it
    with the expectation: a mismatch is reported as GATE_EXPECTATION_MISMATCH
    after the truthful record has been made. No supported input lets a caller
    promote a gate by supplying the word PASS.
    """
    db, ledger = open_runtime(workspace)
    try:
        gate = db.gate(gate_id)
        if gate is None:
            raise ControllerError(f"unknown gate: {gate_id}")
        _require_ledger_integrity(ledger)
        if waiver_id is None and not evidence_ids:
            raise ControllerError(
                "gate evaluation requires evidence references", error_code="GATE_EVIDENCE_MISSING"
            )
        if waiver_id is not None and expected_result not in {None, "NOT_APPLICABLE_WITH_REASON"}:
            raise ControllerError(
                "a waiver can only yield NOT_APPLICABLE_WITH_REASON",
                error_code=GATE_EXPECTATION_MISMATCH,
            )
        verdict = derive_gate_result(db, gate, list(evidence_ids), waiver_id=waiver_id)
        evaluated_at = utc_now()
        receipt = {
            "schema": "program-execution-controller.gate-evaluation.v2",
            "evaluation_id": f"GATE-EVAL-{uuid.uuid4().hex[:16]}",
            "gate_id": gate_id,
            "program_digest": db.get_meta("program_digest"),
            "gate_definition_digest": digest_object(gate["definition"]),
            "result": verdict.result,
            "evidence_ids": sorted(set(str(item) for item in evidence_ids))
            or sorted(set(verdict.evidence_used))
            or ["WAIVER:" + str(waiver_id)],
            "evaluated_by": actor,
            "evaluated_at": evaluated_at,
            "method": verdict.evaluator,
            "waiver_id": waiver_id,
            "evaluator_version": verdict.evaluator,
            "derived": True,
            "expected_result": expected_result,
            "caller_method": method,
            "reason_codes": sorted(set(verdict.reason_codes)),
            "unresolved": sorted(set(verdict.unresolved)),
        }
        receipt["receipt_digest"] = digest_object(receipt)
        _validate_schema(workspace, "gate-evaluation.schema.json", receipt)
        target = workspace / "receipts" / "gates" / gate_id / f"{receipt['evaluation_id']}.json"
        with db.controller_transaction():
            _record_receipt(
                db,
                receipt_id=receipt["evaluation_id"],
                receipt_type="gate_evaluation",
                entity_id=gate_id,
                payload=receipt,
                artifact=target,
            )
            db.set_gate(gate_id, verdict.result, receipt["evidence_ids"], str(target))
            ledger.append(
                "GATE_EVALUATED",
                actor,
                {
                    "gate_id": gate_id,
                    "result": verdict.result,
                    "expected_result": expected_result,
                    "reason_codes": receipt["reason_codes"],
                    "receipt": str(target),
                    "receipt_digest": receipt["receipt_digest"],
                },
            )
        from .signals import publish_controller_event

        receipt["signal"] = publish_controller_event(
            workspace, event="evaluate-gate", receipt=receipt
        )
        if expected_result is not None and expected_result != verdict.result:
            explained = "; ".join(
                f"{code}: {REASON_TEXT.get(code, code)}" for code in receipt["reason_codes"]
            )
            raise ControllerError(
                f"gate {gate_id}: caller expected {expected_result} but the Controller "
                f"derived {verdict.result} ({explained or 'no findings'}; "
                f"unresolved={receipt['unresolved']}); the derived result was recorded "
                f"in {target}",
                error_code=GATE_EXPECTATION_MISMATCH,
            )
        return receipt
    finally:
        db.close()


def _integration_receipt_path(workspace: Path, task_id: str) -> Path:
    return workspace / "receipts" / "integration" / f"{task_id}.json"


def _integration_checkout(workspace: Path, repo_path: Path, branch: str) -> tuple[Path, bool]:
    """A working tree whose HEAD is the campaign integration branch.

    When the primary checkout is already on the branch, integrate there.
    Otherwise use a dedicated integration worktree (a branch cannot be
    checked out twice), created once and reused.
    """
    current = run_git(repo_path, "branch", "--show-current", check=False).stdout.strip()
    if current == branch:
        return repo_path, False
    integration_root = workspace / "integration" / branch.replace("/", "__")
    if integration_root.is_dir() and (integration_root / ".git").exists():
        checked = run_git(integration_root, "rev-parse", "--abbrev-ref", "HEAD", check=False)
        if checked.returncode == 0 and checked.stdout.strip() == branch:
            return integration_root, True
        raise ControllerError(f"integration worktree is not on {branch}: {integration_root}")
    integration_root.parent.mkdir(parents=True, exist_ok=True)
    added = run_git(repo_path, "worktree", "add", str(integration_root), branch, check=False)
    if added.returncode != 0:
        raise ControllerError(
            f"cannot create integration worktree for {branch}: "
            f"{added.stderr.strip() or added.stdout.strip()}"
        )
    return integration_root, True


def _integrate_candidate(
    db: StateDB,
    ledger: EventLedger,
    workspace: Path,
    task: dict[str, Any],
) -> dict[str, Any] | None:
    """Integrate a verified candidate into the campaign integration branch.

    PASSED_LOCAL is not COMPLETED for repo_local work until the verified
    candidate commit range is part of campaign/<campaign_id>. Deterministic
    order (ancestry order of the candidate range), abort-on-conflict with the
    partial git operation rolled back, an idempotency receipt binding the
    candidate SHA to the resulting campaign SHA, and a Controller repository
    record that tracks the accumulated integration head.

    Returns the integration receipt, or ``None`` when no campaign integration
    branch is in force (standalone runtimes keep their existing semantics).
    """
    task_id = str(task["id"])
    branch = _campaign_integration_branch(workspace)
    if branch is None or not task.get("repository_id"):
        return None
    repo = db.repository(task["repository_id"])
    if repo is None:
        raise ControllerError("repository not reconciled")
    repo_path = Path(repo["local_path"])
    if (
        run_git(repo_path, "rev-parse", "--verify", f"refs/heads/{branch}", check=False).returncode
        != 0
    ):
        return None
    task_branch = str(task.get("branch") or "")
    base_sha = str(task.get("base_sha") or "")
    if not task_branch or not base_sha:
        raise ControllerError(f"task {task_id} has no branch/base lineage to integrate")
    candidate = run_git(
        repo_path, "rev-parse", "--verify", f"refs/heads/{task_branch}", check=False
    )
    if candidate.returncode != 0:
        raise ControllerError(f"verified candidate branch missing: {task_branch}")
    candidate_sha = candidate.stdout.strip()
    receipt_path = _integration_receipt_path(workspace, task_id)
    canonical = db.receipt_by_artifact(str(receipt_path))
    if canonical is not None:
        receipt = dict(canonical["payload"])
        if receipt.get("candidate_sha") == candidate_sha:
            campaign_head = run_git(repo_path, "rev-parse", f"refs/heads/{branch}").stdout.strip()
            recorded_campaign_sha = str(receipt.get("campaign_sha") or "")
            included = run_git(
                repo_path,
                "merge-base",
                "--is-ancestor",
                recorded_campaign_sha,
                campaign_head,
                check=False,
            )
            if included.returncode != 0:
                raise ControllerError(
                    f"canonical integration receipt for {task_id} is no longer present in "
                    f"{branch}; refuse completion until recovery reconciles branch lineage",
                    error_code="INTEGRATION_LINEAGE_MISMATCH",
                )
            # Already canonically integrated: replay safely without duplicating commits.
            return receipt
    descends = run_git(
        repo_path, "merge-base", "--is-ancestor", base_sha, candidate_sha, check=False
    )
    if descends.returncode != 0:
        raise ControllerError(
            f"candidate {candidate_sha} does not descend from task base {base_sha}"
        )
    _require_candidate_matches_verification(
        workspace, task, db.latest_attempt(task_id), repo_path, candidate_sha, db
    )
    tree, _ = _integration_checkout(workspace, repo_path, branch)
    if run_git(tree, "status", "--porcelain").stdout.strip():
        raise ControllerError(
            f"campaign integration worktree is dirty; refuse fan-in for {task_id}"
        )
    commits = [
        line.strip()
        for line in run_git(
            tree, "rev-list", "--reverse", f"{base_sha}..{candidate_sha}"
        ).stdout.splitlines()
        if line.strip()
    ]
    integrated: list[str] = []
    # Controller worktrees carry no committer identity and CI runners have no
    # global one; integration commits are Controller-owned, so bind the
    # Controller identity per invocation rather than inheriting ambient config.
    identity = (
        "-c",
        "user.name=Program Execution Controller",
        "-c",
        "user.email=pec-controller@l9.invalid",
    )
    for commit in commits:
        picked = run_git(
            tree, *identity, "cherry-pick", "--allow-empty-message", commit, check=False
        )
        if picked.returncode != 0:
            porcelain = run_git(tree, "status", "--porcelain", check=False).stdout.strip()
            if not porcelain:
                # The change is already present on the branch (a replay after a
                # crash between cherry-pick and receipt): skip, don't duplicate.
                skipped = run_git(tree, *identity, "cherry-pick", "--skip", check=False)
                if skipped.returncode == 0:
                    continue
            unmerged = any(
                line[:2] in {"UU", "AA", "DD", "AU", "UA", "DU", "UD"}
                for line in porcelain.splitlines()
            )
            run_git(tree, "cherry-pick", "--abort", check=False)
            git_error = (picked.stderr or picked.stdout).strip()[:2000]
            failure = {
                "task_id": task_id,
                "candidate_sha": candidate_sha,
                "base_sha": base_sha,
                "conflicting_commit": commit,
                "conflict": unmerged,
                "error": git_error,
            }
            ledger.append("TASK_INTEGRATION_FAILED", "controller", failure)
            kind = "integration conflict" if unmerged else "integration failure"
            first_line = git_error.splitlines()[0] if git_error else "no git output"
            raise ControllerError(
                f"{kind} for {task_id} at {commit} ({first_line}); "
                "candidate branch and worktree preserved, task remains PASSED_LOCAL"
            )
        integrated.append(commit)
    campaign_sha = run_git(tree, "rev-parse", "HEAD").stdout.strip()
    receipt = {
        "schema": "program-execution-controller.integration-receipt.v2",
        "integration_id": f"INTEGRATION-{task_id}-{candidate_sha[:16]}",
        "task_id": task_id,
        "integration_branch": branch,
        "base_sha": base_sha,
        "candidate_sha": candidate_sha,
        "integrated_commits": integrated,
        "campaign_sha": campaign_sha,
        "integrated_at": utc_now(),
    }
    receipt["receipt_digest"] = digest_object(receipt)
    return receipt


def complete_task(
    workspace: Path, task_id: str, actor: str, evidence_ids: list[str]
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        task = db.task(task_id)
        if task is None:
            raise ControllerError(f"unknown task: {task_id}")
        _require_ledger_integrity(ledger)
        if not evidence_ids or not all(_evidence_valid(db, item) for item in evidence_ids):
            raise ControllerError("task completion requires valid evidence")
        for gate_id in task["completion_gates"]:
            gate = db.gate(gate_id)
            if gate is None or not _gate_satisfied(db, gate):
                raise ControllerError(f"completion gate not satisfied: {gate_id}")
        integration: dict[str, Any] | None = None
        if task["execution_kind"] == "program_control":
            # New complete tasks initialize WAITING (ADR-0023); legacy
            # persisted runtimes may still hold BLOCKED. Both promote through
            # the same readiness check.
            if task["runtime_state"] in {"WAITING", "BLOCKED"}:
                ok, reasons = task_readiness(db, task, workspace)
                if not ok:
                    raise ControllerError(
                        "program-control task is not eligible: " + ", ".join(reasons)
                    )
                db.transition_task(task_id, "ELIGIBLE")
            if task["runtime_state"] != "ELIGIBLE":
                task = db.task(task_id)
                if task is None or task["runtime_state"] != "ELIGIBLE":
                    raise ControllerError("program-control task must be ELIGIBLE")
            db.transition_task(task_id, "COMPLETED")
        else:
            if task["runtime_state"] != "PASSED_LOCAL":
                raise ControllerError("repository task must be PASSED_LOCAL before completion")
            attempt = db.latest_attempt(task_id)
            verification = _verified_this_attempt(workspace, task, attempt, db) or {}
            if not verification:
                raise ControllerError(
                    "no verification receipt for the current attempt; refuse completion"
                )
            # The completing evidence is this attempt's own verification, not
            # any valid evidence that happens to exist: the evidence id the
            # receipt minted must be supplied, still name this task, and still
            # carry the receipt's digest.
            verification_evidence = str(verification.get("evidence_id") or "")
            if verification_evidence not in set(evidence_ids):
                raise ControllerError(
                    f"task completion requires this attempt's verification evidence "
                    f"{verification_evidence!r}; got {sorted(set(evidence_ids))}"
                )
            recorded = db.evidence(verification_evidence) or {}
            if task_id not in set(recorded.get("supports") or []) or str(
                recorded.get("digest") or ""
            ) != str(verification.get("receipt_digest") or ""):
                raise ControllerError(
                    "verification evidence does not bind this task's receipt; refuse completion"
                )
            if not _dod_complete(verification):
                raise ControllerError(
                    "PASSED_LOCAL is not Done; Definition of Done required before complete"
                )
            _require_active_unexpired_lease(
                db,
                task_id,
                expected_lease_id=str(task.get("lease_id") or ""),
            )
            # Verified fan-in first: a repo_local task is not COMPLETED until
            # its candidate range is integrated into the campaign integration
            # branch. An integration conflict raises here and leaves the task
            # PASSED_LOCAL with its candidate branch and worktree preserved.
            integration = _integrate_candidate(db, ledger, workspace, task)
            with db.controller_transaction():
                if integration is not None:
                    integration_path = _integration_receipt_path(workspace, task_id)
                    _record_receipt(
                        db,
                        receipt_id=str(integration["integration_id"]),
                        receipt_type="integration",
                        entity_id=task_id,
                        payload=integration,
                        artifact=integration_path,
                    )
                    repo = db.repository(str(task["repository_id"]))
                    if repo is None:
                        raise ControllerError("repository not reconciled")
                    db.upsert_repository(
                        str(task["repository_id"]),
                        str(repo["target_id"]),
                        head_sha=str(integration["campaign_sha"]),
                    )
                    ledger.append("TASK_INTEGRATED", "controller", integration)
                db.transition_task(task_id, "COMPLETED")
                lease = db.active_lease_for_task(task_id)
                if lease:
                    db.release_lease(lease["lease_id"])
                    db.update_task(task_id, lease_id=None)
                ledger.append(
                    "TASK_COMPLETED", actor, {"task_id": task_id, "evidence_ids": evidence_ids}
                )
        if task["execution_kind"] == "program_control":
            ledger.append(
                "TASK_COMPLETED", actor, {"task_id": task_id, "evidence_ids": evidence_ids}
            )
        result: dict[str, Any] = {
            "status": "COMPLETED",
            "task_id": task_id,
            "evidence_ids": evidence_ids,
        }
        if integration is not None:
            result["integration"] = integration
        return result
    finally:
        db.close()


def _require_not_halted(db: StateDB, task_id: str) -> None:
    """Refuse to start a task, or to write for it, unless its campaign is not halted."""
    if db.get_meta("global_halt", None) is not False:
        raise ControllerError(
            f"{task_id}: the campaign is halted; nothing runs until `pec resume`",
            error_code="PROGRAM_HALTED",
        )


def set_halt(workspace: Path, halted: bool, reason: str, actor: str) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        with db.controller_transaction():
            db.set_meta("global_halt", halted)
            ledger.append("GLOBAL_HALT_CHANGED", actor, {"halted": halted, "reason": reason})
        return {"global_halt": halted, "reason": reason}
    finally:
        db.close()


def _replan_contract_digest() -> str:
    import hashlib

    core = Path(__file__).resolve().parents[3]
    contract = core / "shared/REPLAN_CONTRACT.yaml"
    if not contract.is_file():
        raise ControllerError(f"Replan contract missing from core pair: {contract}")
    return hashlib.sha256(contract.read_bytes()).hexdigest()


def _peer_parity_section(repository_root: Path, workspace: Path) -> dict[str, Any]:
    import sys

    pe_root = Path(repository_root).resolve() / "environment/program-execution"
    if not pe_root.is_dir():
        raise ControllerError(f"program-execution seam not found under repository root: {pe_root}")
    # APPEND, never insert(0): `scripts` is a top-level name Program Execution
    # SHARES with the repository root, so a prepend hands PE's `scripts/` that
    # name process-wide. See peer_execution.imports.pe_script.
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    from peer_execution.golden_vectors import run_parity_gate

    report = run_parity_gate(str(repository_root), str(workspace))
    accounting_path = Path(workspace).resolve() / "runtime/projection/peer-accounting.json"
    semantic_digest = None
    coverage: list[str] = []
    if accounting_path.is_file():
        accounting = json.loads(accounting_path.read_text(encoding="utf-8"))
        semantic_digest = accounting.get("semantic_revision_digest")
        coverage = [record["peer_id"] for record in accounting.get("records") or []]
    return {
        "status": "PASS" if report["status"] == "PASS" else "BLOCKED",
        "semantic_revision_digest": semantic_digest,
        "peer_coverage": coverage,
        "failures": report.get("failures", []),
    }


def export_handoff(
    workspace: Path,
    actor: str,
    output: Path,
    repository_root: Path | None = None,
) -> dict[str, Any]:
    db, ledger = open_runtime(workspace)
    try:
        tasks = db.tasks()
        gates = db.gates()
        decisions = db.decisions()
        unknowns = db.unknowns()
        blocking_gates = [gate for gate in gates if gate["blocking"]]
        required_tasks = [
            task for task in tasks if task["definition_status"] not in {"cancelled", "superseded"}
        ]
        recommendation, facts = _program_recommendation(db, ledger)
        open_risks = facts["open_risks"]
        unresolved_decisions = facts["unresolved_decisions"]
        unresolved_unknowns = facts["unresolved_unknowns"]
        program = db.get_meta("program")
        receipt = {
            "schema": "program-execution-controller.handoff-receipt.v2",
            "handoff_id": f"HANDOFF-{uuid.uuid4().hex[:16]}",
            "program_id": program["id"],
            "program_digest": db.get_meta("program_digest"),
            "controller_id": _runtime_config(workspace)["controller_id"],
            "exported_at": utc_now(),
            "runtime_summary": {
                "global_halt": db.get_meta("global_halt", False),
                "ledger_valid": ledger.verify()[0],
                "completed_tasks": sum(1 for task in tasks if task["runtime_state"] == "COMPLETED"),
                "total_required_tasks": len(required_tasks),
                "blocking_gates_passed": sum(
                    1 for gate in blocking_gates if gate["result"] == "PASS"
                ),
                "total_blocking_gates": len(blocking_gates),
                "unresolved_decisions": len(unresolved_decisions),
                "unresolved_unknowns": len(unresolved_unknowns),
            },
            "tasks": [
                {
                    "id": t["id"],
                    "runtime_state": t["runtime_state"],
                    "target_id": t["target_id"],
                    "last_error": t["last_error"],
                }
                for t in tasks
            ],
            "gates": [
                {
                    "id": g["id"],
                    "result": g["result"],
                    "evidence_ids": g["evidence_ids"],
                    "evaluation_receipt": g["evaluation_receipt"],
                }
                for g in gates
            ],
            "decisions": [
                {"id": d["id"], "status": d["status"], "evidence_ids": d["evidence_ids"]}
                for d in decisions
            ],
            "unknowns": [
                {"id": u["id"], "status": u["status"], "evidence_ids": u["evidence_ids"]}
                for u in unknowns
            ],
            "approvals": [
                {
                    "approval_id": a["approval_id"],
                    "task_id": a["task_id"],
                    "expires_at": a["expires_at"],
                }
                for a in db.approvals()
            ],
            "residual_risks": open_risks,
            "recommended_program_verdict": recommendation,
        }
        # Replan section: contract revision, plan revision, and the full
        # revision history. Failed and stale revisions remain visible; the
        # Controller recommends but never declares terminal convergence.
        from .replan import current_plan_revision, list_revisions

        plan = current_plan_revision(workspace)
        revisions = list_revisions(workspace)
        receipt["replan"] = {
            "plan_revision": plan["plan_revision"],
            "active_replan_revision_id": plan.get("active_replan_revision_id"),
            "contract_digest": _replan_contract_digest(),
            "revisions": revisions,
            "failed_revisions_visible": [
                revision["revision_id"]
                for revision in revisions
                if revision["status"] in {"rejected", "stale"}
            ],
        }
        # Peer parity section: coverage and cross-peer results are required
        # whenever a repository root is supplied; a missing or blocked parity
        # proof caps the recommendation at INCONCLUSIVE.
        receipt["peer_parity"] = {
            "status": "NOT_RUN",
            "semantic_revision_digest": None,
            "peer_coverage": [],
            "failures": [],
        }
        if repository_root is not None:
            parity = _peer_parity_section(repository_root, workspace)
            receipt["peer_parity"] = parity
            if parity["status"] != "PASS" and recommendation in {
                "CONVERGED",
                "CONVERGED_WITH_NON_BLOCKING_RISKS",
            }:
                recommendation = "INCONCLUSIVE"
                receipt["recommended_program_verdict"] = recommendation
        receipt["rollback_state"] = {
            "strategy": "restore_source_worktree_from_program_lock_base",
            "program_lock_digest": db.get_meta("program_digest"),
            "blueprint_root": _runtime_config(workspace).get("blueprint_root"),
            "worktree_isolation": True,
        }
        receipt["receipt_digest"] = digest_object(receipt)
        _validate_schema(workspace, "handoff-receipt.schema.json", receipt)
        write_json(output, receipt)
        archive = workspace / "receipts" / "handoffs" / f"{receipt['handoff_id']}.json"
        write_json(archive, receipt)
        ledger.append(
            "HANDOFF_EXPORTED",
            actor,
            {
                "handoff_id": receipt["handoff_id"],
                "output": str(output),
                "archive": str(archive),
                "receipt_digest": receipt["receipt_digest"],
            },
        )
        completion_blockers = (
            _campaign_completion_blockers(db, recommendation)
            if recommendation in TERMINAL_VERDICTS
            else {}
        )
        if completion_blockers:
            receipt["completion_blockers"] = completion_blockers
        # HANDOFF_PROTOCOL: a recommendation is not terminal acceptance. The
        # handoff reports what the Controller would recommend and leaves the
        # runtime active; `pec close`, invoked by the program owner, is the one
        # path that accepts or refuses a terminal verdict.
        receipt["campaign_status"] = _canonical_campaign_status(db, workspace)
        from .signals import publish_controller_event

        receipt["signal"] = publish_controller_event(
            workspace, event="export-handoff", receipt=receipt
        )
        return receipt
    finally:
        db.close()


# --------------------------------------------------------------------------
# Mediated, attributed writes (lane P1-B, campaign pec-hardening-2026-12).
#
# A worker window writes through the effect hook, which authorizes each Write
# or Edit as it happens. A file produced by a shell command -- `cp`, `cat >`,
# or a script the worker ran -- carries no such authorization, so the campaign
# mediation gate refuses it. That protection stays. These two operations are
# the sanctioned ways to produce a file without retyping it:
#
# * `write-from-git` copies one git object byte-exactly into the task's write
#   scope, from the task's own repository or a repository the contract declares;
# * `run-generator` runs a generator the contract declares and attributes the
#   outputs it produced inside its declared patterns and the write scope.
#
# Each success is an attribution receipt on the Controller's hash-chained
# ledger, bound to the live attempt. `mediated_write_attributions` re-verifies
# every receipt against the files as they are now (and a git receipt against
# its source object) before the campaign gate counts any path as mediated.
# --------------------------------------------------------------------------

MEDIATED_WRITE_ATTRIBUTED_EVENT = "MEDIATED_WRITE_ATTRIBUTED"
MEDIATED_WRITE_REFUSED_EVENT = "MEDIATED_WRITE_REFUSED"
GENERATOR_TIMEOUT_ENV = "PEC_GENERATOR_TIMEOUT_SECONDS"
_GENERATOR_TIMEOUT_DEFAULT_S = 600
_GIT_SOURCE_SPEC = re.compile(r"^git:(?P<repo>[^@\s]+)@(?P<rev>[^:\s]+):(?P<path>\S+)$")
_GITHUB_ORIGIN = re.compile(
    r"^(?:(?:https?|ssh|git)://(?:[^@/]+@)?[^/]+/|(?:ssh://)?git@[^:/]+[:/])"
    r"(?P<repo>.+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
_SCRIPT_INTERPRETERS = frozenset({"python", "python3", "bash", "sh", "node"})


def _mediated_refusal(code: str, message: str) -> ControllerError:
    return ControllerError(f"{code}: {message}", error_code=code)


def _git_bytes(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    from .common import isolated_git_env

    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=False,
        timeout=120,
        env=isolated_git_env(),
    )


def _git_text(repo: Path, *args: str) -> str | None:
    completed = _git_bytes(repo, *args)
    if completed.returncode != 0:
        return None
    return completed.stdout.decode("utf-8", errors="replace").strip()


def _bytes_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _current_sha256(worktree: Path, rel: str) -> str | None:
    path = worktree / rel
    if path.is_symlink() or not path.is_file():
        return None
    return _bytes_sha256(path.read_bytes())


def _mediated_context(
    db: StateDB, task_id: str
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], Path]:
    """The live attempt, lease, rendered contract and worktree a write belongs to."""
    task = db.task(task_id)
    if task is None:
        raise _mediated_refusal("MEDIATED_WRITE_TASK_UNKNOWN", f"unknown task {task_id}")
    attempt = db.live_execution_attempt(task_id)
    lease = db.active_lease_for_task(task_id)
    if attempt is None or lease is None:
        raise _mediated_refusal(
            "MEDIATED_WRITE_NO_LIVE_ATTEMPT",
            f"{task_id} has no live execution attempt under an active lease; a mediated "
            "write belongs to a started task",
        )
    contract_path = task.get("rendered_contract_path")
    if not contract_path or not Path(str(contract_path)).is_file():
        raise _mediated_refusal(
            "MEDIATED_WRITE_NO_CONTRACT", f"{task_id} has no rendered contract to scope the write"
        )
    contract = load_json(Path(str(contract_path)))
    # Recompute, never trust the file's own claim: a contract edited on disk
    # that kept its `contract_digest` field must not widen the write scope.
    body = {key: value for key, value in contract.items() if key != "contract_digest"}
    claimed = contract.get("contract_digest")
    if (
        not claimed
        or digest_object(body) != claimed
        or claimed != task.get("rendered_contract_digest")
    ):
        raise _mediated_refusal(
            "MEDIATED_WRITE_CONTRACT_DRIFT",
            f"{task_id}: rendered contract digest does not match the registered one",
        )
    worktree = Path(str(lease["worktree"])).resolve()
    return attempt, lease, contract, worktree


def _scoped_dest(contract: Mapping[str, Any], dest: str) -> str:
    from .contracts import normalize_repo_path

    try:
        normalized = normalize_repo_path(dest, allow_glob=False)
    except ContractError as exc:
        raise _mediated_refusal("MEDIATED_WRITE_DEST_INVALID", str(exc)) from exc
    forbidden = forbidden_write_directory(normalized)
    if forbidden is not None:
        raise _mediated_refusal(
            "MEDIATED_WRITE_OUT_OF_SCOPE",
            f"destination {normalized!r} is under {forbidden}/, where no worker write may "
            "land whatever scope granted it",
        )
    if not path_allowed(normalized, list(contract.get("writable_paths") or [])):
        raise _mediated_refusal(
            "MEDIATED_WRITE_OUT_OF_SCOPE",
            f"destination {normalized!r} is outside the task write scope "
            f"{list(contract.get('writable_paths') or [])}",
        )
    return normalized


def _inside(worktree: Path, rel: str) -> Path:
    target = worktree / rel
    for parent in [target, *target.parents]:
        if parent == worktree:
            break
        if parent.is_symlink():
            raise _mediated_refusal(
                "MEDIATED_WRITE_SYMLINK", f"{rel!r} resolves through a symlink at {parent}"
            )
    if worktree not in target.resolve().parents and target.resolve() != worktree:
        raise _mediated_refusal("MEDIATED_WRITE_ESCAPE", f"{rel!r} escapes the worktree")
    return target


def _checkout_identity(checkout: Path) -> str | None:
    url = _git_text(checkout, "remote", "get-url", "origin")
    match = _GITHUB_ORIGIN.match(url or "")
    return match.group("repo").lower() if match else None


def _source_checkout(
    contract: Mapping[str, Any], worktree: Path, repository_id: str, source_checkout: Path | None
) -> Path:
    """Where the source object is read from; the repository must be declared."""
    own = str(contract.get("repository_id") or "")
    declared = {own} | {
        str(item.get("repository_id") or "")
        for item in contract.get("git_sources") or []
        if isinstance(item, Mapping)
    }
    if repository_id not in declared:
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_UNDECLARED",
            f"source repository {repository_id!r} is not declared by the task contract "
            f"(declared: {sorted(item for item in declared if item)})",
        )
    if repository_id == own:
        # The task worktree shares its repository's object store.
        return worktree
    if source_checkout is None:
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_CHECKOUT_REQUIRED",
            f"source repository {repository_id!r} needs --source-checkout: an existing local "
            "clone of it, read only",
        )
    checkout = Path(source_checkout).expanduser().resolve()
    if not checkout.is_dir():
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_CHECKOUT_MISSING", f"{checkout} is not a directory"
        )
    identity = _checkout_identity(checkout)
    if identity != repository_id.lower():
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_IDENTITY",
            f"{checkout} has origin {identity!r}, not the declared source {repository_id!r}",
        )
    return checkout


def _resolve_git_object(checkout: Path, rev: str, path: str) -> tuple[str, str, str]:
    """(rev_sha, blob_sha, mode) of `path` at `rev`, or a refusal naming what is missing."""
    rev_sha = _git_text(checkout, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    if not rev_sha:
        raise _mediated_refusal(
            "MEDIATED_WRITE_REV_UNKNOWN", f"revision {rev!r} does not resolve in {checkout}"
        )
    listing = _git_text(checkout, "ls-tree", rev_sha, "--", path)
    parts = (listing or "").split(None, 3)
    if len(parts) != 4 or parts[1] != "blob" or parts[3] != path:
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_PATH_UNKNOWN",
            f"{path!r} is not a file at {rev_sha} in {checkout}",
        )
    return rev_sha, parts[2], parts[0]


def _git_blob_id(checkout: Path, content: bytes) -> str:
    """The object id `content` has as a blob in `checkout`'s own object format."""
    hashed = subprocess.run(
        ["git", "-C", str(checkout), "hash-object", "-t", "blob", "--stdin"],
        input=content,
        capture_output=True,
        check=False,
    )
    return hashed.stdout.decode("ascii", "replace").strip() if hashed.returncode == 0 else ""


def _require_blob_identity(checkout: Path, blob_sha: str, content: bytes) -> None:
    """Refuse bytes that are not the object they were read as.

    `git cat-file` does not re-hash what it reads, so a checkout whose object
    store was altered serves any bytes under a trusted name. The origin URL
    proves nothing about the objects; the hash does.
    """
    if _git_blob_id(checkout, content) != blob_sha:
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_CORRUPT",
            f"the object read as blob {blob_sha} in {checkout} does not hash to {blob_sha}",
        )


def write_from_git(
    workspace: Path,
    task_id: str,
    *,
    source: str,
    dest: str,
    source_checkout: Path | None = None,
) -> dict[str, Any]:
    """Write one git object byte-exactly into the task's write scope, with a receipt."""
    match = _GIT_SOURCE_SPEC.match(source.strip())
    if not match:
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_INVALID",
            f"source {source!r} is not git:<repository_id>@<rev>:<path>",
        )
    repository_id, rev, source_path = match.group("repo"), match.group("rev"), match.group("path")
    if source_path.startswith("/") or ".." in source_path.split("/"):
        raise _mediated_refusal(
            "MEDIATED_WRITE_SOURCE_INVALID", f"source path {source_path!r} is not repo-relative"
        )
    db, ledger = open_runtime(workspace)
    try:
        _require_not_halted(db, task_id)
        attempt, lease, contract, worktree = _mediated_context(db, task_id)
        rel = _scoped_dest(contract, dest)
        checkout = _source_checkout(contract, worktree, repository_id, source_checkout)
        rev_sha, blob_sha, mode = _resolve_git_object(checkout, rev, source_path)
        blob = _git_bytes(checkout, "cat-file", "blob", blob_sha)
        if blob.returncode != 0:
            raise _mediated_refusal(
                "MEDIATED_WRITE_SOURCE_PATH_UNKNOWN", f"blob {blob_sha} is unreadable"
            )
        content = blob.stdout
        _require_blob_identity(checkout, blob_sha, content)
        target = _inside(worktree, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = target.with_name(f".{target.name}.pec-write-{uuid.uuid4().hex}")
        staging.write_bytes(content)
        staging.chmod(0o755 if mode == "100755" else 0o644)
        staging.replace(target)
        receipt = {
            "task_id": task_id,
            "attempt_id": attempt["attempt_id"],
            "lease_id": lease["lease_id"],
            "operation": "write-from-git",
            "dest": rel,
            "dest_sha256": _bytes_sha256(content),
            "source": {
                "repository_id": repository_id,
                "rev": rev,
                "rev_sha": rev_sha,
                "path": source_path,
                "blob_sha": blob_sha,
                "mode": mode,
                "checkout": str(checkout),
            },
            "written_at": utc_now(),
        }
        with db.controller_transaction():
            ledger.append(MEDIATED_WRITE_ATTRIBUTED_EVENT, "controller", receipt)
        return receipt
    finally:
        db.close()


#: A path missing from a worktree fingerprint: clean at that moment.
_CLEAN = object()


def _worktree_fingerprint(worktree: Path) -> dict[str, str | None]:
    """sha256 of every changed or untracked path (None when deleted)."""
    status = _git_bytes(worktree, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if status.returncode != 0:
        raise _mediated_refusal(
            "GENERATOR_WORKTREE_UNREADABLE", status.stderr.decode("utf-8", "replace").strip()
        )
    entries = status.stdout.decode("utf-8", "replace").split("\0")
    fingerprint: dict[str, str | None] = {}
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        code, rel = entry[:2], entry[3:]
        if "R" in code or "C" in code:
            index += 1  # the rename source follows; the destination is the change
        fingerprint[rel] = _current_sha256(worktree, rel)
    for rel, signature in _ignored_fingerprint(worktree).items():
        fingerprint.setdefault(rel, signature)
    return fingerprint


def _stat_signature(path: Path) -> str:
    """A change signature for an ignored file: ctime cannot be set back by the writer."""
    info = path.lstat()
    return f"stat:{info.st_mode}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


def _ignored_fingerprint(worktree: Path) -> dict[str, str]:
    """Every gitignored file in the worktree, by stat signature.

    `git status` reports none of these without `--ignored`, and collapses an
    ignored directory to one entry even then, so the directories are walked.
    Stat, not content: ignored trees (virtualenvs, caches) can be large.
    """
    import os

    status = _git_bytes(
        worktree,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--ignored=matching",
    )
    if status.returncode != 0:
        raise _mediated_refusal(
            "GENERATOR_WORKTREE_UNREADABLE", status.stderr.decode("utf-8", "replace").strip()
        )
    signatures: dict[str, str] = {}
    for entry in status.stdout.decode("utf-8", "replace").split("\0"):
        if not entry.startswith("!! "):
            continue
        rel = entry[3:].rstrip("/")
        path = worktree / rel
        if path.is_dir() and not path.is_symlink():
            for root, dirs, files in os.walk(path, followlinks=False):
                base = Path(root)
                for name in [*files, *(item for item in dirs if (base / item).is_symlink())]:
                    child = base / name
                    signatures[child.relative_to(worktree).as_posix()] = _stat_signature(child)
        elif path.exists() or path.is_symlink():
            signatures[rel] = _stat_signature(path)
    return signatures


#: Where a generator's HOME, TMPDIR and XDG directories point while it runs.
_GENERATOR_OUTSIDE_ROOTS = ("home", "tmp")
#: The sandbox's cache root, relative to its private HOME: XDG_CACHE_HOME, and the
#: PIP_CACHE_DIR / UV_CACHE_DIR beneath it (lane PEC-GENERATORS-2, [M-118]).
_GENERATOR_CACHE_ROOT = ".cache"


def _cache_residue(sandbox: Path) -> list[Path]:
    """Files a generator's tools cached under the sandbox's cache root.

    Lane PEC-GENERATORS-2 [M-118]: pip always leaves ``$HOME/.cache/pip/http-v2/...``
    behind, so counting it as an outside write refused every pip-backed generator. A
    cache is reproducible from its source by definition, and this one lives in the
    private sandbox that is deleted with the run, so it cannot carry an unattributed
    output out of it. It is discarded and counted (``cache_residue_discarded``); every
    other file under the private HOME or TMPDIR is still an outside write.
    """
    root = sandbox / "home" / _GENERATOR_CACHE_ROOT
    return [p for p in sorted(root.rglob("*")) if p.is_file() or p.is_symlink()]


def _outside_writes(sandbox: Path) -> list[str]:
    """Files a generator left under its private HOME or TMPDIR: writes outside the worktree.

    The sandbox's cache root is excluded (``_cache_residue``)."""
    cache = sandbox / "home" / _GENERATOR_CACHE_ROOT
    left: list[str] = []
    for label in _GENERATOR_OUTSIDE_ROOTS:
        root = sandbox / label
        for path in sorted(root.rglob("*")):
            if path == cache or cache in path.parents:
                continue
            if path.is_file() or path.is_symlink():
                left.append(f"${label.upper()}/{path.relative_to(root).as_posix()}")
    return left


def _worktree_directories(worktree: Path) -> set[str]:
    """Every directory in the worktree outside ``.git`` (names only, no file reads)."""
    import os

    found: set[str] = set()
    for root, dirs, _files in os.walk(worktree):
        dirs[:] = [d for d in dirs if not (root == str(worktree) and d == ".git")]
        for name in dirs:
            found.add(Path(root, name).relative_to(worktree).as_posix())
    return found


#: Key of the worktree's pre-run git index in a ``_snapshot_dirty`` result (NUL: never
#: a path git reports).
_INDEX_SNAPSHOT = "\0index"


def _index_path(worktree: Path) -> Path | None:
    found = _git_text(worktree, "rev-parse", "--path-format=absolute", "--git-path", "index")
    return Path(found) if found else None


def _snapshot_dirty(worktree: Path, fingerprint: Mapping[str, str | None]) -> dict[str, Any]:
    """Pre-run bytes of every changed or untracked path a refused run may need restored.

    Ignored files are fingerprinted by stat only (they can be large); they are not
    snapshotted, and a refused run that rewrote one names it as unrestorable. The
    worktree's git index is saved too (audit #1691): a refused generator that stages
    its edit changes the index, and a clean path is restored from the index.
    """
    import os

    saved: dict[str, Any] = {}
    index = _index_path(worktree)
    if index is not None:
        saved[_INDEX_SNAPSHOT] = (str(index), index.read_bytes() if index.is_file() else None)
    for rel, signature in fingerprint.items():
        if signature is not None and str(signature).startswith("stat:"):
            continue
        path = worktree / rel
        if path.is_symlink():
            saved[rel] = ("link", os.readlink(path))
        elif path.is_file():
            saved[rel] = ("file", path.read_bytes(), path.stat().st_mode)
        else:
            saved[rel] = ("absent",)
    return saved


#: Permission bits a restored file may keep: every bit (setuid, setgid, sticky, owner,
#: group, other read and execute) except other-write (0o002).
_RESTORE_MODE_MASK = 0o7775


def _restored_mode(captured: int) -> int:
    """The permission bits to restore from a captured ``st_mode``, never world-writable.

    The file-type bits are dropped (only the low 12 bits are permission bits) and the
    other-write bit is cleared, so a run that left a file world-writable cannot have that
    write restored (FIND-SEMGREP #2601, SEMGREP-FIX).
    """
    return captured & _RESTORE_MODE_MASK


def _restore_refused_run(
    worktree: Path,
    before: Mapping[str, str | None],
    saved: Mapping[str, Any],
    dirs_before: set[str],
    outputs: list[str],
) -> list[str]:
    """Put every path a refused generator run changed back to its pre-run state.

    Lane PEC-GENERATORS-2 [M-118]: the outputs of a refused run used to stay in the
    worktree and then failed the task as unmediated writes. A path that was dirty or
    untracked before comes back from its pre-run snapshot, a path that was clean comes
    back from git, and a path the run created is removed with the directories it made.
    Returns the paths that could not be restored (named in the refusal, never silent).
    """
    import os
    import shutil

    unrestorable: list[str] = []
    # The pre-run index first (audit #1691): a refused generator that `git add`ed its
    # edit would otherwise have its staged bytes restored back as the "clean" state,
    # and a new file it staged would look tracked.
    index = saved.get(_INDEX_SNAPSHOT)
    if index is not None:
        index_file = Path(index[0])
        try:
            if index[1] is None:
                index_file.unlink(missing_ok=True)
            else:
                index_file.write_bytes(index[1])
        except OSError:
            unrestorable.append(".git/index")
    for rel in outputs:
        path = worktree / rel
        prior = before.get(rel, _CLEAN)
        try:
            if prior is _CLEAN:
                tracked = _git_bytes(worktree, "ls-files", "--error-unmatch", "--", rel)
                if tracked.returncode == 0:
                    if path.is_dir() and not path.is_symlink():
                        shutil.rmtree(path)
                    restored = _git_bytes(worktree, "checkout", "--", rel)
                    if restored.returncode != 0:
                        unrestorable.append(rel)
                elif path.is_symlink() or path.is_file():
                    path.unlink()
                elif path.is_dir():
                    shutil.rmtree(path)
                continue
            snapshot = saved.get(rel)
            if snapshot is None:
                unrestorable.append(rel)  # an ignored file: stat-fingerprinted only
                continue
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            if snapshot[0] == "file":
                _kind, content, captured_mode = snapshot
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                # Restore the captured permission bits, never world-write (FIND-SEMGREP #2601).
                # The tuple is unpacked by name: the literal index `2` in `snapshot[2]`
                # evaluates to 0o002 and matched L9-PYTHON-WRITABLE-FILE-MODE (run 50667751036).
                os.chmod(path, _restored_mode(captured_mode))
            elif snapshot[0] == "link":
                path.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(snapshot[1], path)
        except OSError:
            unrestorable.append(rel)
    # Directories the run created, deepest first, once they are empty again.
    for rel in sorted(_worktree_directories(worktree) - dirs_before, key=len, reverse=True):
        try:
            (worktree / rel).rmdir()
        except OSError:
            pass
    return unrestorable


def _generator_script(argv: list[str]) -> str | None:
    """The repository script a generator command runs, when it runs one."""
    if not argv:
        return None
    token = argv[0]
    if Path(token).name in _SCRIPT_INTERPRETERS:
        token = next((item for item in argv[1:] if not item.startswith("-")), "")
    if not token or token.startswith("/") or ("/" not in token and "." not in token):
        return None
    return token[2:] if token.startswith("./") else token


def _script_provenance(
    worktree: Path,
    base_sha: str,
    script: str,
    attributed: Mapping[str, tuple[str | None, list[str]]],
) -> dict[str, Any]:
    current = _current_sha256(worktree, script)
    if current is None:
        raise _mediated_refusal(
            "GENERATOR_SCRIPT_MISSING", f"generator script {script!r} does not exist"
        )
    base_blob = _git_text(worktree, "rev-parse", "--verify", "--quiet", f"{base_sha}:{script}")
    if base_blob:
        base_content = _git_bytes(worktree, "cat-file", "blob", base_blob)
        if base_content.returncode == 0 and _bytes_sha256(base_content.stdout) == current:
            return {"path": script, "provenance": "base_tree", "sha256": current}
    if script in attributed and attributed[script][0] == current:
        # A script another declared generator produced inherits that
        # producer's mediation dependencies: an unmediated edit upstream stays
        # unmediated however many generators it passes through.
        return {
            "path": script,
            "provenance": "mediated_write",
            "sha256": current,
            "requires_mediation": list(attributed[script][1]),
        }
    # Written in this window. The campaign gate decides whether the effect hook
    # authorized it; an unmediated script makes its outputs unmediated too.
    return {"path": script, "provenance": "worktree_change", "sha256": current}


def _generator_timeout() -> int:
    import os

    try:
        return int(os.environ.get(GENERATOR_TIMEOUT_ENV) or _GENERATOR_TIMEOUT_DEFAULT_S)
    except ValueError:
        return _GENERATOR_TIMEOUT_DEFAULT_S


def _undeclared_network_reason(command: str, hosts: list[str]) -> str:
    return f"generator {command!r} needs network host(s) {hosts} it does not declare"


def _generator_argv(command: str) -> list[str]:
    import shlex

    return shlex.split(command)


def _generator_exec_env(worktree: Path) -> ExecEnv:
    """The target's own interpreter and environment for a generator ([M-123]).

    Resolved by ``pec.exec_env`` exactly as ``run_declared_validations`` resolves it,
    once from the task worktree, so the worker's run and the verify replay use the
    same interpreter and environment. Unresolvable is a named refusal, never a fall
    back to the controller's own environment.
    """
    try:
        return resolve_exec_env(worktree)
    except ExecEnvError as exc:
        raise _mediated_refusal(
            "GENERATOR_EXEC_ENV_UNRESOLVED",
            f"no target environment for the generator in {worktree}: {exc}",
        ) from exc


def _replay_exec_env(resolved: ExecEnv, worktree: Path, checkout: Path) -> ExecEnv:
    """The worker's resolved environment, re-anchored to the clean checkout.

    Import roots ``exec_env`` declared inside the task worktree (``PYTHONPATH`` from
    the target's own CI) point at the same relative roots of the checkout, so the
    replay imports the result it judges. Interpreter and PATH stay the worker's.
    """
    import os

    env = dict(resolved.env)
    roots = env.get("PYTHONPATH")
    if roots:
        base = str(worktree)
        rebased = []
        for root in roots.split(os.pathsep):
            if root == base or root.startswith(base + os.sep):
                root = str(checkout) + root[len(base) :]
            rebased.append(root)
        env["PYTHONPATH"] = os.pathsep.join(rebased)
    return ExecEnv(python=resolved.python, env=env)


def _run_declared_generator(
    argv: list[str], cwd: Path, network: list[str], *, exec_env: ExecEnv | None = None
) -> dict[str, Any]:
    """Run one declared generator in its sandbox, behind its network guard.

    The base environment is the target's resolved ``exec_env`` ([M-123]): its
    interpreter heads PATH, so ``python3`` is the target's, never the controller's.

    HOME, TMPDIR and the XDG directories point into a private directory for the
    run, so a write to any of them is seen and refused rather than landing
    outside the worktree unattributed. The proxy variables point at a loopback
    proxy that forwards only the generator's declared `network` hosts and
    records any other host it was asked for (lane PEC-GENERATORS).
    """
    import os

    from .generator_network import GeneratorNetwork

    failure = ""
    exit_code: int | None = None
    with tempfile.TemporaryDirectory(prefix="pec-generator-") as private:
        sandbox = Path(private)
        for label in _GENERATOR_OUTSIDE_ROOTS:
            (sandbox / label).mkdir()
        home, tmp = str(sandbox / "home"), str(sandbox / "tmp")
        base = (exec_env or resolve_exec_env(cwd)).env
        with GeneratorNetwork(network, os.environ) as guard:
            environment = {
                **base,
                "PYTHONDONTWRITEBYTECODE": "1",
                "HOME": home,
                "TMPDIR": tmp,
                "TEMP": tmp,
                "TMP": tmp,
                "XDG_CACHE_HOME": f"{home}/{_GENERATOR_CACHE_ROOT}",
                # pip and uv consult these before XDG (macOS pip otherwise uses
                # ~/Library/Caches), so their caches land in the discarded root too.
                "PIP_CACHE_DIR": f"{home}/{_GENERATOR_CACHE_ROOT}/pip",
                "UV_CACHE_DIR": f"{home}/{_GENERATOR_CACHE_ROOT}/uv",
                "XDG_CONFIG_HOME": f"{home}/.config",
                "XDG_DATA_HOME": f"{home}/.local/share",
                "XDG_STATE_HOME": f"{home}/.local/state",
                **guard.environment(),
            }
            try:
                completed = subprocess.run(
                    argv,
                    cwd=cwd,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=_generator_timeout(),
                    env=environment,
                )
                exit_code = completed.returncode
            except (OSError, subprocess.TimeoutExpired) as exc:
                failure = str(exc)
            refused_hosts = guard.refused
        outside = _outside_writes(sandbox)
        residue = len(_cache_residue(sandbox))
    return {
        "exit_code": exit_code,
        "failure": failure,
        "outside": outside,
        "cache_residue_discarded": residue,
        "refused_hosts": refused_hosts,
    }


def run_generator(workspace: Path, task_id: str, *, index: int) -> dict[str, Any]:
    """Run a declared generator and attribute the in-scope outputs it produced."""
    import shlex

    db, ledger = open_runtime(workspace)
    try:
        _require_not_halted(db, task_id)
        attempt, lease, contract, worktree = _mediated_context(db, task_id)
        generators = [item for item in contract.get("generators") or [] if isinstance(item, dict)]
        if not 0 <= index < len(generators):
            raise _mediated_refusal(
                "GENERATOR_UNDECLARED",
                f"{task_id} declares {len(generators)} generator(s); index {index} is not one",
            )
        generator = generators[index]
        command = str(generator.get("command") or "")
        patterns = [str(item) for item in generator.get("outputs") or []]
        argv = shlex.split(command)
        script = _generator_script(argv)
        attributed = _attributed_now(ledger, worktree, task_id, str(attempt["attempt_id"]))
        provenance = (
            _script_provenance(worktree, str(lease["base_sha"]), script, attributed)
            if script
            else {"path": None, "provenance": "declared_command", "sha256": None}
        )
        resolved = _generator_exec_env(worktree)
        before = _worktree_fingerprint(worktree)
        saved = _snapshot_dirty(worktree, before)
        dirs_before = _worktree_directories(worktree)
        network = [str(host) for host in generator.get("network") or []]
        run = _run_declared_generator(argv, worktree, network, exec_env=resolved)
        exit_code, failure, outside = run["exit_code"], run["failure"], run["outside"]
        after = _worktree_fingerprint(worktree)
        # A path absent from a fingerprint was clean then; a deleted path is
        # present with None. Compare entries, not `.get()` values, so a
        # generator that deletes a clean tracked file is seen as writing it.
        outputs = sorted(
            path
            for path in set(before) | set(after)
            if before.get(path, _CLEAN) != after.get(path, _CLEAN) and not _is_wiring_path(path)
        )
        writable = list(contract.get("writable_paths") or [])
        refused = [
            path
            for path in outputs
            if not (path_allowed(path, patterns) and path_allowed(path, writable))
        ] + outside
        record = {
            "task_id": task_id,
            "attempt_id": attempt["attempt_id"],
            "lease_id": lease["lease_id"],
            "operation": "run-generator",
            "generator_index": index,
            "command": command,
            "exit_code": exit_code,
            "network": network,
            "script": provenance,
            "outputs": [
                {"path": path, "sha256": _current_sha256(worktree, path)} for path in outputs
            ],
            "cache_residue_discarded": run["cache_residue_discarded"],
        }

        def _restore() -> None:
            # A refused run leaves nothing behind for the gate to count as unmediated.
            unrestorable = _restore_refused_run(worktree, before, saved, dirs_before, outputs)
            record["restored"] = [path for path in outputs if path not in unrestorable]
            if unrestorable:
                record["unrestorable"] = unrestorable

        if run["refused_hosts"]:
            # Named before the exit code: a generator refused its index usually
            # fails for that reason, and the reason is the undeclared host.
            record["refused_hosts"] = run["refused_hosts"]
            record["reason"] = _undeclared_network_reason(command, run["refused_hosts"])
            _restore()
            with db.controller_transaction():
                ledger.append(MEDIATED_WRITE_REFUSED_EVENT, "controller", record)
            raise _mediated_refusal("GENERATOR_NETWORK_UNDECLARED", record["reason"])
        if exit_code != 0 or refused:
            reason = (
                f"exited {exit_code}"
                if exit_code not in (0, None)
                else ("did not run: " + failure if exit_code is None else "")
            )
            record["refused_paths"] = refused or outputs
            record["reason"] = reason or "output outside its declared patterns or write scope"
            _restore()
            with db.controller_transaction():
                ledger.append(MEDIATED_WRITE_REFUSED_EVENT, "controller", record)
            unrestorable = (
                f"; NOT restored: {record['unrestorable']}" if record.get("unrestorable") else ""
            )
            raise _mediated_refusal(
                "GENERATOR_REFUSED",
                f"generator {command!r} {record['reason']}: {record['refused_paths']}"
                + unrestorable,
            )
        with db.controller_transaction():
            ledger.append(MEDIATED_WRITE_ATTRIBUTED_EVENT, "controller", record)
        return record
    finally:
        db.close()


def _mediated_events(ledger: EventLedger, task_id: str, attempt_id: str) -> list[dict[str, Any]]:
    return [
        event
        for event in ledger.events()
        if event.get("type") in (MEDIATED_WRITE_ATTRIBUTED_EVENT, MEDIATED_WRITE_REFUSED_EVENT)
        and (event.get("payload") or {}).get("task_id") == task_id
        and str((event.get("payload") or {}).get("attempt_id")) == attempt_id
    ]


def _generator_needs(payload: Mapping[str, Any]) -> list[str]:
    """Scripts that must be hook-mediated for a generator run's outputs to count."""
    script = payload.get("script") or {}
    needs = [str(script["path"])] if script.get("provenance") == "worktree_change" else []
    for item in script.get("requires_mediation") or []:
        if str(item) not in needs:
            needs.append(str(item))
    return needs


def _attributed_now(
    ledger: EventLedger, worktree: Path, task_id: str, attempt_id: str
) -> dict[str, tuple[str | None, list[str]]]:
    """Path -> (recorded sha256, mediation needs) of attributed writes matching the tree."""
    found: dict[str, tuple[str | None, list[str]]] = {}
    for event in _mediated_events(ledger, task_id, attempt_id):
        if event.get("type") != MEDIATED_WRITE_ATTRIBUTED_EVENT:
            continue
        payload = event["payload"]
        if payload.get("operation") == "write-from-git":
            needs: list[str] = []
            pairs = [(payload.get("dest"), payload.get("dest_sha256"))]
        else:
            needs = _generator_needs(payload)
            pairs = [
                (item.get("path"), item.get("sha256")) for item in payload.get("outputs") or []
            ]
        for path, digest in pairs:
            if path and _current_sha256(worktree, str(path)) == digest:
                found[str(path)] = (digest, needs)
    return found


def _git_receipt_holds(payload: Mapping[str, Any]) -> str | None:
    """Why a write-from-git receipt no longer proves its source, or None when it does."""
    source = payload.get("source") or {}
    checkout = Path(str(source.get("checkout") or ""))
    if not checkout.is_dir():
        return f"source checkout {checkout} is gone"
    resolved = _git_text(
        checkout,
        "rev-parse",
        "--verify",
        "--quiet",
        f"{source.get('rev_sha')}:{source.get('path')}",
    )
    if resolved != source.get("blob_sha"):
        return (
            f"{source.get('path')} at {source.get('rev_sha')} is not blob {source.get('blob_sha')}"
        )
    blob = _git_bytes(checkout, "cat-file", "blob", str(source.get("blob_sha")))
    if blob.returncode != 0 or _bytes_sha256(blob.stdout) != payload.get("dest_sha256"):
        return f"blob {source.get('blob_sha')} does not hash to the recorded dest_sha256"
    if _git_blob_id(checkout, blob.stdout) != source.get("blob_sha"):
        return f"the object read as blob {source.get('blob_sha')} does not hash to it"
    return None


def mediated_write_attributions(workspace: Path, task_id: str) -> dict[str, Any]:
    """Every attribution of the live attempt, re-verified against the files as they are now.

    `attributed` is what the campaign mediation gate may count as mediated.
    `requires_mediation` names generator scripts written in this window: their
    outputs count only if the effect hook authorized the script itself.
    `refused` names the writing process of every refused generator output.
    """
    db, ledger = open_runtime(workspace)
    try:
        attempt, lease, _contract, worktree = _mediated_context(db, task_id)
        attempt_id = str(attempt["attempt_id"])
        attributed: list[dict[str, Any]] = []
        stale: list[dict[str, Any]] = []
        refused: list[dict[str, Any]] = []
        for event in _mediated_events(ledger, task_id, attempt_id):
            payload = event["payload"]
            if event["type"] == MEDIATED_WRITE_REFUSED_EVENT:
                for path in payload.get("refused_paths") or []:
                    refused.append(
                        {
                            "path": path,
                            "writer": payload.get("command"),
                            "reason": payload.get("reason"),
                        }
                    )
                continue
            if payload.get("operation") == "write-from-git":
                source = payload.get("source") or {}
                writer = (
                    f"pec write-from-git git:{source.get('repository_id')}@{source.get('rev_sha')}"
                    f":{source.get('path')}"
                )
                path = str(payload.get("dest"))
                if _current_sha256(worktree, path) != payload.get("dest_sha256"):
                    stale.append(
                        {"path": path, "writer": writer, "reason": "changed since written"}
                    )
                    continue
                broken = _git_receipt_holds(payload)
                if broken:
                    stale.append({"path": path, "writer": writer, "reason": broken})
                    continue
                attributed.append({"path": path, "writer": writer, "requires_mediation": []})
                continue
            script = payload.get("script") or {}
            needs = _generator_needs(payload)
            if script.get("provenance") == "worktree_change" and _current_sha256(
                worktree, str(script["path"])
            ) != script.get("sha256"):
                for item in payload.get("outputs") or []:
                    stale.append(
                        {
                            "path": item.get("path"),
                            "writer": payload.get("command"),
                            "reason": f"generator script {script['path']} changed since the run",
                        }
                    )
                continue
            for item in payload.get("outputs") or []:
                path = str(item.get("path"))
                if _current_sha256(worktree, path) != item.get("sha256"):
                    stale.append(
                        {
                            "path": path,
                            "writer": payload.get("command"),
                            "reason": "changed since generated",
                        }
                    )
                    continue
                attributed.append(
                    {"path": path, "writer": payload.get("command"), "requires_mediation": needs}
                )
        latest: dict[str, dict[str, Any]] = {item["path"]: item for item in attributed}
        return {
            "task_id": task_id,
            "attempt_id": attempt_id,
            "lease_id": lease["lease_id"],
            "attributed": sorted(latest.values(), key=lambda item: item["path"]),
            "stale": stale,
            "refused": refused,
        }
    finally:
        db.close()
