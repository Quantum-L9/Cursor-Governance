#!/usr/bin/env python3
"""Planner mode — opt-in, session-bound binding of the strategic-planning projections.

Binds the six required domain projections of l9.domain-consumer-binding/strategic-planner@2
(strategic-value, architecture, signals, governance, evidence-provenance,
capabilities-dependencies; Quantum-L9/.github v3.60.0, ADR-052; the set is unchanged from @1,
v3.36.0, ADR-033) plus the Plan Keeper context
role projection l9.projection/strategic-planning-context@2 (v3.35.0, ADR-032), read-only. A
sibling of architect mode and CTO mode; it drives skills/l9-strategic-plan and never confers
Strategic Authority over the Plan.

Contract: governance/planner-mode/MODE.yaml (`l9.cursor-governance.planner-mode/v1`).
State: <workspace>/.l9/planner-mode/session.json (`l9.planner-mode-session/v1`).
Entrypoint: commands/planner.md. Mode lifecycle is delegated to ops/autonomy/projection_mode.py;
read the bound callables from MODE (MODE.evaluate, MODE.request, MODE.release, ...).

Strategic Value appraisal (campaign scu-2026-12, lane V1a). The contract's
``strategic_value_appraisal`` is the admitted ``qualitative_strategic_value_screen`` under
L9-SVQ-001, at exactly one boundary: campaign allocation. ``load_contract`` refuses
(REJECTED, a named ``SV_APPRAISAL_*`` reason) a contract that makes it a global invariant, a
per-task preflight or a coding-agent duty, introduces a number, or cites a source that does not
resolve in the bound strategic-value@1 composed view. ``appraise`` normalizes one allocation
appraisal: a question with no evidence is the literal UNKNOWN, never a defaulted value.

Projection consumption receipt (FP-1 outcome 2). ``consume`` re-evaluates the mode and, only
when ACTIVE, reads every ``load[].composed_view``, requires each file's ``composition_digest``
to equal the verifier-attested digest, and writes
<workspace>/.l9/planner-mode/consumption.json (``l9.planner-mode-consumption/v1``). The receipt
attests that observation only (L9-EVIDENCE-001); it confers no Strategic Authority.

Conditional projections (strategic-planner@2 conditional domains and the retained role
projections). The contract's ``conditional_projections`` names the projections a task may need
beyond the required set. ``load-conditional`` loads one of them only when the mode is ACTIVE in
this session, the caller states the task requirement, and that binding's own verifier reports
ADMITTED_AND_CURRENT. Anything else is BLOCKED and a claim that depends on it stays a typed
Unknown. It writes nothing and confers nothing.

Commands: on | off | status | appraise --answers FILE | consume
          | load-conditional --ref REF --task-requirement TEXT.
Exit codes: 0 ACTIVE or OFF (appraise: normalized; consume: recorded; load-conditional: loaded),
3 BLOCKED, 1 REJECTED or STALE (appraise / consume / load-conditional: refused).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import projection_mode  # noqa: E402
from projection_mode import ContractError, ProjectionMode  # noqa: E402

APPRAISAL_KEY = "strategic_value_appraisal"
APPRAISAL_KIND = "qualitative_strategic_value_screen"
BOUNDARY = "campaign_allocation"
UNKNOWN = "UNKNOWN"
SOURCE_PROJECTION = "l9.projection/strategic-value@1"
QUESTIONS = (
    "objective",
    "beneficiary",
    "baseline",
    "future_work_eliminated",
    "capability_unlocked",
    "net_consequences",
    "uncertainty",
    "utilization",
)
#: Keys that would turn the qualitative screen into a scored one.
NUMERIC_KEYS = frozenset({"score", "scores", "weight", "weights", "value", "sv", "sfv", "rank"})
APPRAISAL_SCHEMA = "l9.planner-sv-appraisal/v1"


class AppraisalError(Exception):
    """An appraisal record the contract cannot accept: refused, never repaired."""


def _numbers(node: Any, path: str = "") -> list[str]:
    """Paths of every numeric value or score-like key under *node* (bools are not numbers)."""
    found: list[str] = []
    if isinstance(node, bool):
        return found
    if isinstance(node, (int, float)):
        return [path or "/"]
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in NUMERIC_KEYS:
                found.append(f"{path}/{key}")
            found += _numbers(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found += _numbers(value, f"{path}/{index}")
    return found


def _pointer(document: Any, pointer: str) -> Any:
    """RFC 6901 JSON pointer (``#/a/b/0``) into *document*; KeyError when it does not resolve."""
    node = document
    for raw in pointer.removeprefix("#").split("/")[1:]:
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            node = node[int(part)]
        elif isinstance(node, dict):
            node = node[part]
        else:
            raise KeyError(pointer)
    return node


def _resolves(composed: dict[str, Any], cite: str) -> bool:
    if cite.startswith("#/"):
        try:
            value = _pointer(composed, cite)
        except (KeyError, IndexError, ValueError):
            return False
        return value not in (None, "", [], {})
    invariants = ((composed.get("payload") or {}).get("invariants") or {}).get("invariants") or []
    return any(isinstance(i, dict) and i.get("id") == cite for i in invariants)


def check_appraisal(contract: dict[str, Any]) -> dict[str, Any]:
    """The contract's appraisal section, or ContractError with a named SV_APPRAISAL_* reason."""
    section = contract.get(APPRAISAL_KEY)
    if not isinstance(section, dict):
        raise ContractError("SV_APPRAISAL_ABSENT")
    if section.get("kind") != APPRAISAL_KIND:
        raise ContractError("SV_APPRAISAL_KIND_NOT_QUALITATIVE_SCREEN")
    numbers = _numbers(section)
    if numbers or section.get("numeric_score") is not False:
        raise ContractError(f"SV_APPRAISAL_NUMERIC_SCORE: {numbers or ['/numeric_score']}")
    if section.get("result_shape") != "qualitative_per_question":
        raise ContractError("SV_APPRAISAL_NUMERIC_SCORE: /result_shape")
    if section.get("boundary") != BOUNDARY:
        raise ContractError(f"SV_APPRAISAL_BOUNDARY: {section.get('boundary')!r}")
    scope = section.get("scope") if isinstance(section.get("scope"), dict) else {}
    for flag, reason in (
        ("global_invariant", "SV_APPRAISAL_GLOBAL_INVARIANT"),
        ("per_task_preflight", "SV_APPRAISAL_PER_TASK_PREFLIGHT"),
        ("coding_agent_duty", "SV_APPRAISAL_CODING_AGENT_DUTY"),
    ):
        if scope.get(flag) is not False:
            raise ContractError(reason)
    if section.get("unknown_literal") != UNKNOWN:
        raise ContractError("SV_APPRAISAL_UNKNOWN_LITERAL")
    if section.get("answer_requires_evidence") is not True:
        raise ContractError("SV_APPRAISAL_EVIDENCE_NOT_REQUIRED")

    source = section.get("source") if isinstance(section.get("source"), dict) else {}
    selected = {
        p.get("ref"): p.get("binding")
        for p in (contract.get("selection") or {}).get("projections") or []
        if isinstance(p, dict)
    }
    if source.get("projection") != SOURCE_PROJECTION or selected.get(
        SOURCE_PROJECTION
    ) != source.get("binding"):
        raise ContractError("SV_APPRAISAL_SOURCE_NOT_BOUND")
    path = projection_mode.REPO / str(source.get("path"))
    try:
        composed = json.loads(path.read_text(encoding="utf-8"))
        lock = json.loads((path.parent / "bundle.lock.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ContractError(f"SV_APPRAISAL_SOURCE_UNREADABLE: {source.get('path')}") from exc
    if (
        composed.get("composition_digest") != source.get("composition_digest")
        or (lock.get("authority") or {}).get("revision") != source.get("authority_revision")
        or (lock.get("projection_profile") or {}).get("ref") != SOURCE_PROJECTION
    ):
        raise ContractError("SV_APPRAISAL_SOURCE_STALE")
    if not _resolves(composed, f"#/payload/{str(source.get('term')).replace('.', '/')}"):
        raise ContractError("SV_APPRAISAL_TERM_UNRESOLVED")

    questions = section.get("questions")
    ids = [q.get("id") for q in questions] if isinstance(questions, list) else None
    if ids != list(QUESTIONS) or not all(isinstance(q, dict) for q in questions):
        raise ContractError(f"SV_APPRAISAL_QUESTIONS: {ids}")
    for question in questions:
        cites = question.get("cites")
        if not isinstance(question.get("asks"), str) or not question["asks"].strip():
            raise ContractError(f"SV_APPRAISAL_QUESTION_UNSTATED: {question['id']}")
        if question.get("interpretation", "mode_local") != "mode_local":
            raise ContractError(f"SV_APPRAISAL_QUESTION_UNSOURCED: {question['id']}")
        if not isinstance(cites, list) or not cites:
            raise ContractError(f"SV_APPRAISAL_QUESTION_UNSOURCED: {question['id']}")
        for cite in cites:
            if not isinstance(cite, str) or not _resolves(composed, cite):
                raise ContractError(f"SV_APPRAISAL_QUESTION_UNSOURCED: {question['id']}: {cite}")
    quantities = section.get("non_equivalent_quantities")
    if not isinstance(quantities, list) or len(set(quantities)) < 2:
        raise ContractError("SV_APPRAISAL_NON_EQUIVALENT_QUANTITIES_UNDECLARED")
    return section


def appraise(answers: Any, section: dict[str, Any]) -> dict[str, Any]:
    """Normalize one campaign-allocation appraisal against the contract's *section*.

    A question with no answer, an UNKNOWN answer, or an answer with no evidence is the literal
    UNKNOWN; nothing is defaulted. A number, an unknown question or status, or one answer that
    combines two non-equivalent quantities is refused (AppraisalError).
    """
    if not isinstance(answers, dict):
        raise AppraisalError("APPRAISAL_NOT_A_MAPPING")
    numbers = _numbers(answers)
    if numbers:
        raise AppraisalError(f"APPRAISAL_NUMERIC_VALUE: {numbers}")
    extra = sorted(set(answers) - set(QUESTIONS))
    if extra:
        raise AppraisalError(f"APPRAISAL_UNKNOWN_QUESTION: {extra}")
    statuses = set(section["claim_statuses"])
    non_equivalent = set(section["non_equivalent_quantities"])
    normalized: dict[str, Any] = {}
    downgraded: list[str] = []
    for qid in QUESTIONS:
        raw = answers.get(qid)
        if raw is None or raw == UNKNOWN:
            normalized[qid] = UNKNOWN
            continue
        if not isinstance(raw, dict):
            raise AppraisalError(f"APPRAISAL_ANSWER_MALFORMED: {qid}")
        unexpected = sorted(set(raw) - {"answer", "evidence", "status", "quantities"})
        if unexpected:
            raise AppraisalError(f"APPRAISAL_ANSWER_MALFORMED: {qid}: {unexpected}")
        for field in ("evidence", "quantities"):
            # A scalar would be iterated character by character; only a list of strings counts.
            value = raw.get(field)
            if value is not None and not (
                isinstance(value, list) and all(isinstance(item, str) for item in value)
            ):
                raise AppraisalError(f"APPRAISAL_ANSWER_MALFORMED: {qid}: {field} is not a list")
        if raw.get("answer") is not None and not isinstance(raw["answer"], str):
            raise AppraisalError(f"APPRAISAL_ANSWER_MALFORMED: {qid}: answer is not text")
        named = set(raw.get("quantities") or []) & non_equivalent
        if len(named) > 1:
            raise AppraisalError(f"APPRAISAL_NON_EQUIVALENT_QUANTITIES_COMBINED: {qid}")
        if raw.get("status") == UNKNOWN:
            normalized[qid] = UNKNOWN
            continue
        if raw.get("status") not in statuses:
            raise AppraisalError(f"APPRAISAL_STATUS_UNKNOWN: {qid}: {raw.get('status')!r}")
        text = raw.get("answer")
        evidence = [e for e in raw.get("evidence") or [] if isinstance(e, str) and e.strip()]
        if not isinstance(text, str) or not text.strip() or not evidence:
            normalized[qid] = UNKNOWN
            downgraded.append(qid)
            continue
        normalized[qid] = {"answer": text, "status": raw["status"], "evidence": evidence}
        if named:
            normalized[qid]["quantities"] = sorted(named)
    return {
        "schema": APPRAISAL_SCHEMA,
        "kind": APPRAISAL_KIND,
        "boundary": BOUNDARY,
        "source": section["source"],
        "answers": normalized,
        "unknown": [q for q in QUESTIONS if normalized[q] == UNKNOWN],
        "downgraded_for_missing_evidence": downgraded,
        "numeric": False,
        "action_permission": False,
    }


CONDITIONAL_KEY = "conditional_projections"
CONDITIONAL_ACTIVATION = "explicit_task_requirement"
CONDITIONAL_SCHEMA = "l9.planner-mode-conditional-load/v1"


def check_conditional(contract: dict[str, Any]) -> list[dict[str, str]]:
    """The contract's conditional projections, or a named ``CONDITIONAL_*`` refusal.

    A conditional projection is never a mode selection: it may not repeat a selected ref, and it
    loads per task only. A binding file that is not in this checkout yet is allowed here (the
    load reports BINDING_ABSENT), so the contract can name a projection before its bundle lands.
    """
    section = contract.get(CONDITIONAL_KEY)
    if section is None:
        return []
    if not isinstance(section, dict):
        raise ContractError("CONDITIONAL_SECTION_MALFORMED")
    if section.get("activation") != CONDITIONAL_ACTIVATION:
        raise ContractError("CONDITIONAL_ACTIVATION_MUST_BE_EXPLICIT_TASK_REQUIREMENT")
    entries = section.get("projections")
    if not isinstance(entries, list) or not entries:
        raise ContractError("CONDITIONAL_PROJECTIONS_EMPTY")
    key = (contract.get("plan_access") or {}).get("retrieval_key")
    if isinstance(key, dict) and "tag" in key:
        # The Plan's one key and the manifest kind are the same tag, stated twice; keep them so.
        if key["tag"] != (key.get("tags") or {}).get("revision_manifest"):
            raise ContractError("RETRIEVAL_KEY_TAG_DISAGREES_WITH_REVISION_MANIFEST")
    selected = {entry["ref"] for entry in contract["selection"]["projections"]}
    seen: set[str] = set()
    checked: list[dict[str, str]] = []
    for entry in entries:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(key), str) and entry[key] for key in ("ref", "binding")
        ):
            raise ContractError("CONDITIONAL_ENTRY_MALFORMED")
        ref = entry["ref"]
        binding = Path(entry["binding"])
        if binding.is_absolute() or ".." in binding.parts:
            raise ContractError(f"CONDITIONAL_BINDING_OUTSIDE_REPOSITORY: {ref}")
        if ref in selected:
            raise ContractError(f"CONDITIONAL_REPEATS_SELECTION: {ref}")
        if ref in seen:
            raise ContractError(f"CONDITIONAL_DUPLICATE: {ref}")
        seen.add(ref)
        checked.append({"ref": ref, "binding": entry["binding"]})
    return checked


@dataclass(frozen=True, eq=False)
class PlannerMode(ProjectionMode):
    """ProjectionMode("planner") whose contract must carry a well-formed SV appraisal."""

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ProjectionMode) and other.name == self.name

    def __hash__(self) -> int:
        return hash(("ProjectionMode", self.name))

    def load_contract(self, path: Path | None = None) -> dict[str, Any]:
        doc = super().load_contract(path)
        check_appraisal(doc)
        check_conditional(doc)
        return doc

    def appraisal_main(self, argv: list[str]) -> int:
        parser = argparse.ArgumentParser(prog="planner_mode.py appraise")
        parser.add_argument("--answers", type=Path, required=True)
        args = parser.parse_args(argv)
        try:
            section = check_appraisal(self.load_contract())
            answers = yaml.safe_load(args.answers.read_text(encoding="utf-8"))
            record = appraise(answers, section)
        except (ContractError, AppraisalError, OSError, yaml.YAMLError) as exc:
            print(json.dumps({"status": "REJECTED", "reason": str(exc)}, sort_keys=True))
            return 1
        print(json.dumps(record, indent=2, sort_keys=True))
        return 0


MODE = PlannerMode("planner")

# ── Projection consumption receipt (FP-1 outcome 2, MC-A330) ─────────────────

CONSUMPTION_SCHEMA = "l9.planner-mode-consumption/v1"
CONSUMPTION_REL = Path(".l9/planner-mode/consumption.json")
CONSUMPTION_CLAIM = (
    "Each listed composed view was read in full at consumed_at, and its composition_digest "
    "equals the digest its verifier attested in the same ACTIVE evaluation. The receipt "
    "attests that observation only; it grants no Strategic Authority and admits nothing."
)


class ConsumptionRefused(Exception):
    """``consume`` cannot attest consumption; the message is a stable reason token."""


def _sha256(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _content_digest(document: dict[str, Any]) -> str:
    """The composition digest a composed view's bytes actually hash to.

    A composed view's ``composition_digest`` is the canonical sha256 of the document
    without that field (sorted keys, compact separators, UTF-8), the same encoding the
    projection producer uses. Recomputing it is what makes the receipt rest on bytes this
    run read rather than on the value the file declares about itself.
    """
    body = {key: value for key, value in document.items() if key != "composition_digest"}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return _sha256(encoded.encode("utf-8"))


def consumption_receipt(
    report: dict[str, Any], *, session_id: str, contract_digest: str, consumed_at: str
) -> dict[str, Any]:
    """The receipt for one ACTIVE evaluation's ``load[]``, built by reading every view.

    Refuses unless the evaluation is ACTIVE with a non-empty ``load``, and for any view that
    is missing, unreadable, or not a JSON object, whose own ``composition_digest`` differs
    from the verifier-attested ``provenance.composition_digest``, or whose content does not
    hash to that attested digest (a view whose payload changed while its declared field was
    left intact is refused). Writes nothing.
    """
    mode = report.get("mode")
    if mode != "ACTIVE":
        raise ConsumptionRefused(f"NOT_ACTIVE:{mode}")
    load = report.get("load") or []
    if not load:
        raise ConsumptionRefused("EMPTY_LOAD")
    views: list[dict[str, str]] = []
    for item in load:
        ref = item.get("ref")
        path = item.get("composed_view")
        attested = (item.get("provenance") or {}).get("composition_digest")
        if not isinstance(path, str) or not path:
            raise ConsumptionRefused(f"NO_COMPOSED_VIEW:{ref}")
        if not isinstance(attested, str) or not attested:
            raise ConsumptionRefused(f"ATTESTED_DIGEST_MISSING:{ref}")
        try:
            data = Path(path).read_bytes()
            document = json.loads(data)
        except (OSError, ValueError) as exc:
            raise ConsumptionRefused(f"VIEW_UNREADABLE:{ref}") from exc
        if not isinstance(document, dict) or document.get("composition_digest") != attested:
            raise ConsumptionRefused(f"VIEW_DIGEST_MISMATCH:{ref}")
        if _content_digest(document) != attested:
            raise ConsumptionRefused(f"VIEW_CONTENT_MISMATCH:{ref}")
        views.append(
            {
                "ref": ref,
                "composed_view": path,
                "composition_digest": attested,
                "file_sha256": _sha256(data),
            }
        )
    return {
        "schema": CONSUMPTION_SCHEMA,
        "mode": "ACTIVE",
        "session_id": session_id,
        "contract_digest": contract_digest,
        "consumed_at": consumed_at,
        "views": views,
        "claim": CONSUMPTION_CLAIM,
    }


def write_receipt(workspace: Path, receipt: dict[str, Any]) -> Path:
    """Write *receipt* atomically to ``<workspace>/.l9/planner-mode/consumption.json``."""
    path = workspace / CONSUMPTION_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def consume_main(argv: list[str]) -> int:
    """``consume``: evaluate now and, only when ACTIVE, write the consumption receipt."""
    parser = argparse.ArgumentParser(prog="planner_mode.py consume")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--authority-root", type=Path, default=None)
    parser.add_argument("--session-id", default=None)
    args = parser.parse_args(argv)
    workspace = args.workspace.resolve()
    # Same evaluation the CLI's `status` runs: concurrent verifiers, and the cross-run
    # verdict store answers a binding whose verifier already ran on byte-identical inputs.
    report = MODE.evaluate(
        workspace,
        authority_root=args.authority_root,
        session_id=args.session_id,
        verdict_store=projection_mode._verdict_store(),
        parallel=True,
    )
    try:
        state = json.loads(MODE.state_path(workspace).read_text(encoding="utf-8"))
        receipt = consumption_receipt(
            report,
            session_id=str(projection_mode.resolve_session_id(args.session_id)),
            contract_digest=str(state.get("contract_digest")),
            consumed_at=_dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    except ConsumptionRefused as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc)}, sort_keys=True))
        return 1
    except (OSError, ValueError):
        print(json.dumps({"status": "REFUSED", "reason": "STATE_UNREADABLE"}, sort_keys=True))
        return 1
    path = write_receipt(workspace, receipt)
    record = {"status": "RECORDED", "receipt": str(path), **receipt}
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


def conditional_load(
    workspace: Path,
    ref: str,
    task_requirement: str,
    *,
    authority_root: Path | None = None,
    session_id: str | None = None,
    contract_path: Path | None = None,
    verify: projection_mode.Verify = projection_mode.run_verifier,
) -> dict[str, Any]:
    """One conditional projection for one stated task requirement. Reads; never writes.

    ``status`` is LOADED only when the mode is ACTIVE in this session and the binding's own
    verifier admits it (now, or at the release before the newest one, which ``load`` then
    names in ``rebind_pending``); REFUSED when the request itself is not admissible
    (mode not active, no stated requirement, ref not declared conditional); BLOCKED when the
    projection cannot be read (binding absent or malformed, verifier does not admit it).
    The task requirement is echoed in the report and recorded nowhere: this is a read gate, not
    an audit trail, and ``consume`` does not cover conditional views.
    """
    report: dict[str, Any] = {
        "schema": CONDITIONAL_SCHEMA,
        "ref": ref,
        "task_requirement": task_requirement.strip(),
        "authority_effect": "none",
    }
    if not report["task_requirement"]:
        return {**report, "status": "REFUSED", "reason": "TASK_REQUIREMENT_MISSING"}
    # A property of the contract alone, so it is answered before any verifier runs. An
    # unreadable or malformed contract is a refusal like any other, never an exception.
    try:
        declared = {
            entry["ref"]: entry["binding"]
            for entry in check_conditional(MODE.load_contract(contract_path))
        }
    except ContractError as exc:
        return {
            **report,
            "status": "REFUSED",
            "reason": "NOT_ACTIVE",
            "mode": "REJECTED",
            "mode_reason": str(exc),
        }
    if ref not in declared:
        return {**report, "status": "REFUSED", "reason": "NOT_A_CONDITIONAL_PROJECTION"}
    status = MODE.evaluate(
        workspace,
        authority_root=authority_root,
        session_id=session_id,
        contract_path=contract_path,
        verify=verify,
    )
    if status.get("mode") != "ACTIVE":
        return {
            **report,
            "status": "REFUSED",
            "reason": "NOT_ACTIVE",
            "mode": status.get("mode"),
            "mode_reason": status.get("reason"),
        }
    binding_path = projection_mode.REPO / declared[ref]
    if not binding_path.is_file():
        return {
            **report,
            "status": "BLOCKED",
            "reason": "BINDING_ABSENT",
            "binding": declared[ref],
        }
    try:
        binding = yaml.safe_load(binding_path.read_text(encoding="utf-8"))
        if not isinstance(binding, dict):
            raise TypeError("binding is not a mapping")
        bound_ref, _verifier = projection_mode.binding_profile(binding)
        views = [str(path) for path in projection_mode.binding_views(binding)]
    except (OSError, yaml.YAMLError, KeyError, TypeError, AttributeError):
        return {**report, "status": "BLOCKED", "reason": "BINDING_MALFORMED"}
    if bound_ref != ref:
        return {**report, "status": "BLOCKED", "reason": "BINDING_REF_MISMATCH"}
    if not views:
        return {**report, "status": "BLOCKED", "reason": "BINDING_DECLARES_NO_VIEW"}
    root = projection_mode.resolve_authority(authority_root, workspace)
    verdict = projection_mode.loadable_verdict(binding_path, root, verify)
    if verdict.get("status") not in projection_mode.LOADABLE:
        return {
            **report,
            "status": "BLOCKED",
            "reason": verdict.get("reason") or verdict.get("status"),
            "verifier_status": verdict.get("status"),
        }
    return {
        **report,
        "status": "LOADED",
        "load": {
            "ref": ref,
            "views": views,
            "composed_view": views[0],
            "provenance": verdict.get("architecture_intelligence"),
            **(
                {"rebind_pending": verdict["rebind_pending"]}
                if verdict.get("rebind_pending")
                else {}
            ),
        },
    }


def conditional_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="planner_mode.py load-conditional")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--ref", required=True, help="a ref under conditional_projections")
    parser.add_argument(
        "--task-requirement",
        required=True,
        help="why this task needs the projection (the binding's activation condition)",
    )
    parser.add_argument("--authority-root", type=Path, default=None)
    parser.add_argument("--session-id", default=None)
    args = parser.parse_args(argv)
    try:
        report = conditional_load(
            args.workspace.resolve(),
            args.ref,
            args.task_requirement,
            authority_root=args.authority_root,
            session_id=args.session_id,
        )
    except (ContractError, OSError, yaml.YAMLError) as exc:
        report = {"schema": CONDITIONAL_SCHEMA, "status": "REFUSED", "reason": str(exc)}
    print(json.dumps(report, indent=2, sort_keys=True))
    return {"LOADED": 0, "BLOCKED": 3}.get(str(report.get("status")), 1)


PLANNER_COMMANDS = """planner mode adds these commands to the mode lifecycle below:
  appraise --answers FILE                       qualitative Strategic Value screen
  consume [--workspace DIR]                     projection consumption receipt
  load-conditional --ref REF --task-requirement TEXT
                                                one conditional projection for one task
"""


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["appraise"]:
        return MODE.appraisal_main(argv[1:])
    if argv[:1] == ["consume"]:
        return consume_main(argv[1:])
    if argv[:1] == ["load-conditional"]:
        return conditional_main(argv[1:])
    if argv[:1] in (["-h"], ["--help"]):
        # The shared engine's parser cannot list the planner-only commands.
        print(PLANNER_COMMANDS)
    return MODE.main(argv)


if __name__ == "__main__":
    sys.exit(main())
