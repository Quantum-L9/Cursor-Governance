#!/usr/bin/env python3
"""What did the operator actually hand the campaign front door?

`run_campaign.py` used to answer that question implicitly, by trying
`load_activate_seed()` on everything and falling through to the brief compiler
when the shape did not match. A fully specified `campaign-source.v2` matched
neither: its `campaign_id` lives under `metadata`, not at the top level, so the
activate-seed heuristic rejected it and the brief compiler was handed YAML it
could not read. The front door refused a legitimate campaign input.

The failure mode that followed is the reason this module exists: a rejection
with no route and no remedy invites someone to import the runner's private
`default_*` stage functions and drive the pipeline by hand. So classification
happens once, up front, and produces exactly two outcomes — a route, or a
rejection that says why, how to fix it, and that nothing ran.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is a hard dependency of the gate
    yaml = None  # type: ignore[assignment]

CAMPAIGN_SOURCE_SCHEMA = "l9.program-execution.campaign-source.v2"
LEGACY_CAMPAIGN_SCHEMAS = frozenset(
    {
        "l9.quantum/campaign-source/v1",
        "l9.quantum/campaign-pack/v1",
    }
)
PROGRAM_INTENT_SCHEMA = "program-execution.intent.v1"
ARCHITECTURE_INTENT_SCHEMA = "l9.program-execution.architecture-intent.v1"
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.S)
#: The task run_campaign arms first (run_campaign.FIRST_TASK_ID). The runner
#: refuses a program lock that does not start with it, so a source without it
#: is refused here, before isolation, compile and bootstrap.
FIRST_TASK_ID = "TASK-001"

REJECTION_CODE = "PE_CAMPAIGN_INPUT_REJECTED"
BYPASS_DIAGNOSTIC = "PUBLIC_CAMPAIGN_FRONT_DOOR_REJECTED"

BYPASS_FORBIDDEN = (
    "Do not import and invoke `default_*` runner functions to bypass this "
    "failure. Fix the input or the front-door router."
)


class CampaignInputKind(Enum):
    BRIEF = "brief"
    PLAN = "plan"
    ACTIVATE = "activate"
    CAMPAIGN_SOURCE_V2 = "campaign-source.v2"
    LEGACY_CAMPAIGN_V1 = "campaign-source.v1"
    ARCHITECTURE_INTENT_V1 = "architecture-intent.v1"
    PROGRAM_INTENT_V1 = "program-execution.intent.v1"
    UNKNOWN = "unknown"


SUPPORTED_KINDS = (
    CampaignInputKind.CAMPAIGN_SOURCE_V2,
    CampaignInputKind.ARCHITECTURE_INTENT_V1,
    CampaignInputKind.ACTIVATE,
    CampaignInputKind.PLAN,
    CampaignInputKind.BRIEF,
)

ROUTES = {
    CampaignInputKind.CAMPAIGN_SOURCE_V2: "campaign_source -> blueprint -> PEC",
    CampaignInputKind.ARCHITECTURE_INTENT_V1: (
        "architecture -> campaign_source -> blueprint -> PEC"
    ),
    CampaignInputKind.ACTIVATE: "activate -> campaign_source -> blueprint -> PEC",
    CampaignInputKind.PLAN: "plan -> activate -> campaign_source -> blueprint -> PEC",
    CampaignInputKind.BRIEF: "brief -> activate -> campaign_source -> blueprint -> PEC",
    CampaignInputKind.PROGRAM_INTENT_V1: (
        "intent -> compiler -> blueprint (compile ingress; not campaign execute)"
    ),
}


@dataclass(frozen=True)
class Classification:
    kind: CampaignInputKind
    path: Path
    schema: str = ""
    document: dict[str, Any] | None = field(default=None, repr=False)
    #: Why an architecture representation is admitted: declared or classified.
    #: Empty for non-architecture kinds.
    admission: str = ""
    #: Deterministic classification evidence. Never prompt/model output.
    evidence: dict[str, Any] = field(default_factory=dict, repr=False)
    #: Non-binding observations about this routing decision. A diagnostic never
    #: changes `kind`: the router warns, it does not re-route. Silence here
    #: means the router saw nothing worth telling the operator.
    diagnostics: tuple[str, ...] = ()
    #: Why the document could not be parsed, when that is the whole story.
    reason: str | None = None

    @property
    def supported(self) -> bool:
        return self.kind in SUPPORTED_KINDS

    @property
    def route(self) -> str:
        return ROUTES.get(self.kind, "")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "schema": self.schema,
            "path": str(self.path),
            "supported": self.supported,
            "admission": self.admission,
            "evidence": self.evidence,
            "diagnostics": list(self.diagnostics),
            "reason": self.reason,
            "route": self.route,
        }


class CampaignInputRejected(Exception):
    """A terminal, self-explaining refusal. Nothing has executed when it raises.

    The message is written to be pasted to an operator verbatim, because that
    is what an agent is expected to do with it instead of finding a way around.
    """

    exit_code = 2

    def __init__(
        self,
        *,
        detected: CampaignInputKind,
        reason: str,
        fix: str,
        path: Path,
        schema: str = "",
    ) -> None:
        self.detected = detected
        self.reason = reason.strip()
        self.fix = fix.strip()
        self.path = path
        self.schema = schema
        super().__init__(self.render())

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": REJECTION_CODE,
            "detected_input_kind": self.detected.value,
            "schema": self.schema,
            "path": str(self.path),
            "reason": self.reason,
            "supported_input_kinds": [kind.value for kind in SUPPORTED_KINDS],
            "nothing_executed": True,
            "workspace_created": False,
            "tasks_started": 0,
            "manual_stage_bypass_permitted": False,
            "fix": self.fix,
        }

    def render(self) -> str:
        supported = "\n".join(f"  - {kind.value}" for kind in SUPPORTED_KINDS)
        return (
            f"{REJECTION_CODE}\n\n"
            f"input:\n"
            f"  kind: {self.detected.value}\n"
            f"  schema: {self.schema or '(none)'}\n"
            f"  path: {self.path}\n\n"
            f"reason:\n  {self.reason}\n\n"
            f"supported:\n{supported}\n\n"
            "nothing_executed: true\n"
            "workspace_created: false\n"
            "tasks_started: 0\n\n"
            f"fix:\n  {self.fix}\n\n"
            f"{BYPASS_DIAGNOSTIC}\n"
            "manual_stage_bypass_permitted: false\n"
            f"{BYPASS_FORBIDDEN}\n"
        )


def _normalize_text(raw: str) -> str:
    """LF line endings, no BOM, trailing newline: the compiler's source identity.

    The architecture route computes source identity on
    `compiler.architecture_intent.normalize_source`; routing reads the same
    normalized text so a byte-order mark or CRLF endings cannot change which
    route a document takes. The compiler's function is preferred when it is
    reachable; the fallback is the same three rules, not a second policy.
    """
    pe_root = Path(__file__).resolve().parents[1]
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        from compiler.architecture_intent import normalize_source
    except Exception:  # pragma: no cover - the compiler tree is part of this repo
        normalize_source = None  # type: ignore[assignment]
    if normalize_source is not None:
        return normalize_source(raw)
    text = raw.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    if text and not text.endswith("\n"):
        text += "\n"
    return text


def _read_document_text(path: Path) -> str:
    """The document as normalized UTF-8 text, or the terminal refusal.

    Bytes that are not UTF-8 text (a binary, an archive, a wrong-encoding
    export) used to escape as a raw `UnicodeDecodeError`, and an unreadable
    file as a raw `OSError`; neither said what was handed in or what to do.
    An empty document is refused here too: it would otherwise classify as a
    brief by extension alone, which is exactly what "never by extension" was
    written to stop.
    """
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise CampaignInputRejected(
            detected=CampaignInputKind.UNKNOWN,
            path=path,
            reason=f"cannot read campaign input: {type(exc).__name__}: {exc}",
            fix="Make the file readable by this user, or pass INTENT=<path> to a readable "
            "copy. Nothing was executed.",
        ) from exc
    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CampaignInputRejected(
            detected=CampaignInputKind.UNKNOWN,
            path=path,
            reason="not UTF-8 text; binary or archive input is not supported",
            fix="Supply a UTF-8 text document: a campaign-source.v2 YAML, an activate "
            "seed, an architecture-intent document, a plan, or a brief memo. Extract an "
            "archive first and point INTENT at the document inside it. Nothing was executed.",
        ) from exc
    text = _normalize_text(raw)
    if not text.strip():
        raise CampaignInputRejected(
            detected=CampaignInputKind.UNKNOWN,
            path=path,
            reason="empty document",
            fix="Write the campaign input before handing it in; an empty file matches no "
            "supported shape. Nothing was executed.",
        )
    return text


def _load_document(path: Path, text: str | None = None) -> tuple[dict[str, Any] | None, str | None]:
    """Parse YAML/JSON: (mapping or None, parse error or None).

    A parse error is reported, not swallowed: swallowing it made an unparsable
    `.yaml` read as "parsed but matched no shape", a false diagnosis, and an
    unparsable `.md` fall through to the brief route.

    `text` is the normalized document when the caller already read it; the
    file is read (and normalized, and refused when unreadable) otherwise.
    """
    if yaml is None:
        raise RuntimeError("PyYAML required to classify campaign input")
    if text is None:
        text = _read_document_text(path)
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return None, f"{type(exc).__name__}: {str(exc).strip()[:300]}"
    return (raw if isinstance(raw, dict) else None), None


def _is_activate_seed(doc: dict[str, Any]) -> bool:
    return bool(
        str(doc.get("campaign_id") or "").strip()
        and str(doc.get("title") or "").strip()
        and str(doc.get("objective") or "").strip()
        and isinstance(doc.get("tasks"), list)
        and doc.get("tasks")
    )


def _parse_frontmatter(text: str, *, path: Path | None = None) -> dict[str, Any] | None:
    match = FRONTMATTER_RE.match(text)
    if match is None or yaml is None:
        return None
    try:
        raw = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        # A document that declares frontmatter and cannot parse it must not be
        # silently reclassified as a plain brief: a declared architecture
        # intent with one YAML error would otherwise be rebuilt through the
        # weaker brief -> activate route with no error.
        raise CampaignInputRejected(
            detected=CampaignInputKind.UNKNOWN,
            path=path if path is not None else Path("<frontmatter>"),
            reason=f"frontmatter does not parse: {type(exc).__name__}: {str(exc).strip()[:300]}",
            fix="Fix the YAML frontmatter. Nothing was executed.",
        ) from exc
    return raw if isinstance(raw, dict) else None


def _is_plan_intent(doc: dict[str, Any] | None) -> bool:
    if not isinstance(doc, dict) or _is_activate_seed(doc):
        return False
    schema = str(doc.get("schema") or "").strip()
    if schema in {ARCHITECTURE_INTENT_SCHEMA, PROGRAM_INTENT_SCHEMA}:
        return False
    if schema == CAMPAIGN_SOURCE_SCHEMA or schema in LEGACY_CAMPAIGN_SCHEMAS:
        return False
    todos = doc.get("todos")
    if not isinstance(todos, list) or not todos:
        return False
    if str(doc.get("mode") or "").strip() == "plan" and (
        str(doc.get("title") or "").strip() or str(doc.get("objective") or "").strip()
    ):
        return True
    if str(doc.get("name") or "").strip() and str(doc.get("overview") or "").strip():
        return True
    if str(doc.get("title") or "").strip() and str(doc.get("objective") or "").strip():
        return True
    return False


#: Near-boundary diagnostic for prose that did not satisfy the canonical
#: architecture auto-promotion contract. This helper never owns routing: a
#: false positive costs one warning line, and a document that genuinely
#: qualifies was already promoted by `classify()` before this runs.
ROUTE_CONFUSION_MIN_SIGNALS = 3
ROUTE_CONFUSION_MIN_HEADINGS = 2

_HEADING_RE = re.compile(r"^#{1,6}\s+\S", re.M)


def _normative_signals(text: str) -> tuple[str, ...]:
    """The compiler's vocabulary, or nothing if it cannot be reached.

    Imported lazily and by the same route `program-execution.intent.v1`
    parsing already uses, so the front door stays dependency-light at import
    time. It must be *this* vocabulary and not a second regex of the router's
    own: one parser, one vocabulary, one semantic law.
    """
    pe_root = Path(__file__).resolve().parents[1]
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        from compiler.architecture_intent import normative_signals
    except Exception:  # pragma: no cover - diagnostics never block routing
        return ()
    # Broad by design; the handler below carries the reason.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        return tuple(normative_signals(text))
    except Exception:  # pragma: no cover - diagnostics never block routing
        return ()


def route_confusion_diagnostics(text: str) -> tuple[str, ...]:
    """Warn when a non-promoted brief still carries architecture-like structure.

    The brief compiler reads a memo. An architecture document states
    obligations, prohibitions and acceptance across sections, and the
    architecture route exists to compile exactly that with provenance. Pushing
    one through the brief route loses that structure silently, which is the
    failure this warns about.

    `classify()` already ran the stronger canonical architecture classifier, so
    this is only a diagnostic for near-boundary prose and cannot change the
    route. A source that needs architecture semantics may declare the
    architecture schema explicitly rather than using a representation override.
    """
    signals = _normative_signals(text)
    headings = len(_HEADING_RE.findall(text))
    if len(signals) < ROUTE_CONFUSION_MIN_SIGNALS or headings < ROUTE_CONFUSION_MIN_HEADINGS:
        return ()
    return (
        f"route_confusion: this brief carries {len(signals)} normative signal(s) "
        f"({', '.join(signals)}) across {headings} headings, which reads as an "
        "architecture-like source but did not satisfy the auto-promotion contract. "
        "The brief route still compiles it, but the brief compiler does not "
        "preserve obligation/prohibition provenance. Declare "
        f"`schema: {ARCHITECTURE_INTENT_SCHEMA}` in frontmatter. Routing is "
        "unchanged; this is a warning, not a redirect.",
    )


def _architecture_evidence(text: str) -> dict[str, Any]:
    pe_root = Path(__file__).resolve().parents[1]
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    from compiler.architecture_classification import architecture_prose_evidence

    return dict(architecture_prose_evidence(text))


def _architecture_promotion(text: str, path: Path) -> Classification | None:
    """Promote unchanged prose to architecture intent on deterministic evidence.

    This is the only way raw prose reaches the architecture representation:
    there is no operator-forced kind and no caller-supplied override. A
    document that does not satisfy the contract keeps its ordinary route.
    """
    evidence = _architecture_evidence(text)
    if not evidence.get("qualified"):
        return None
    from compiler.architecture_classification import classification_diagnostic

    return Classification(
        kind=CampaignInputKind.ARCHITECTURE_INTENT_V1,
        path=path,
        schema=ARCHITECTURE_INTENT_SCHEMA,
        admission="classified",
        evidence=evidence,
        diagnostics=(classification_diagnostic(evidence),),
    )


def classify(path: Path) -> Classification:
    """Classify by content and schema, never by file extension alone.

    A `.yaml` suffix says nothing about which of three YAML dialects this is,
    and the campaign source dialect is the one that was being misrouted.

    Explicit schemas outrank heuristics. Raw prose is promoted to architecture
    intent only by the deterministic architecture-classification contract, and
    no caller can force that representation around the decision.
    """
    path = Path(path)
    if not path.is_file():
        raise CampaignInputRejected(
            detected=CampaignInputKind.UNKNOWN,
            reason=f"no such campaign input file: {path}",
            fix="Pass INTENT=<path> pointing at an existing campaign source, "
            "activate YAML, or brief memo.",
            path=path,
        )
    text = _read_document_text(path)
    doc, parse_error = _load_document(path, text)
    frontmatter_doc = _parse_frontmatter(text, path=path) or {}
    declared = str(frontmatter_doc.get("schema") or "").strip()
    if declared == ARCHITECTURE_INTENT_SCHEMA:
        return Classification(
            kind=CampaignInputKind.ARCHITECTURE_INTENT_V1,
            path=path,
            schema=declared,
            document=frontmatter_doc or None,
            admission="declared",
        )
    if doc is None:
        frontmatter = frontmatter_doc or None
        if _is_plan_intent(frontmatter):
            return Classification(kind=CampaignInputKind.PLAN, path=path, document=frontmatter)
        if path.suffix.lower() in {".md", ".markdown", ".txt"}:
            promoted = _architecture_promotion(text, path)
            if promoted is not None:
                return promoted
            return Classification(
                kind=CampaignInputKind.BRIEF,
                path=path,
                diagnostics=route_confusion_diagnostics(text),
            )
        return Classification(kind=CampaignInputKind.UNKNOWN, path=path, reason=parse_error)
    schema = str(doc.get("schema") or "").strip()
    if schema in LEGACY_CAMPAIGN_SCHEMAS:
        return Classification(
            kind=CampaignInputKind.LEGACY_CAMPAIGN_V1,
            path=path,
            schema=schema,
            document=doc,
            reason="legacy campaign-source.v1 and campaign-pack.v1 inputs are retired",
        )
    if schema == ARCHITECTURE_INTENT_SCHEMA:
        return Classification(
            kind=CampaignInputKind.ARCHITECTURE_INTENT_V1,
            path=path,
            schema=schema,
            document=doc,
            admission="declared",
        )
    if schema == CAMPAIGN_SOURCE_SCHEMA:
        return Classification(
            kind=CampaignInputKind.CAMPAIGN_SOURCE_V2, path=path, schema=schema, document=doc
        )
    if schema.endswith("campaign-source.v2"):
        return Classification(
            kind=CampaignInputKind.UNKNOWN,
            path=path,
            schema=schema,
            document=doc,
            reason=(
                f"noncanonical campaign-source schema {schema!r}; only "
                f"{CAMPAIGN_SOURCE_SCHEMA!r} is accepted"
            ),
        )
    if schema == PROGRAM_INTENT_SCHEMA:
        return Classification(
            kind=CampaignInputKind.PROGRAM_INTENT_V1, path=path, schema=schema, document=doc
        )
    if _is_activate_seed(doc):
        if schema:
            return Classification(
                kind=CampaignInputKind.UNKNOWN,
                path=path,
                schema=schema,
                document=doc,
                reason=(
                    "activate seeds must not declare a schema; declared schemas are "
                    "routed only by their explicit contract"
                ),
            )
        return Classification(
            kind=CampaignInputKind.ACTIVATE, path=path, schema=schema, document=doc
        )
    if _is_plan_intent(doc):
        return Classification(kind=CampaignInputKind.PLAN, path=path, schema=schema, document=doc)
    if path.suffix.lower() in {".md", ".markdown", ".txt"}:
        frontmatter = _parse_frontmatter(text, path=path)
        if _is_plan_intent(frontmatter):
            return Classification(
                kind=CampaignInputKind.PLAN, path=path, schema=schema, document=frontmatter
            )
        promoted = _architecture_promotion(text, path)
        if promoted is not None:
            return promoted
        return Classification(
            kind=CampaignInputKind.BRIEF,
            path=path,
            schema=schema,
            document=doc,
            diagnostics=route_confusion_diagnostics(text),
        )
    return Classification(kind=CampaignInputKind.UNKNOWN, path=path, schema=schema, document=doc)


#: Owner evidence on a campaign-source decision (lane P1-E, owner decision D1 = C). The
#: controller's intake applies the same rule (pec/controller.py owner_evidence_errors); a
#: test holds the two in agreement.
OWNER_EVIDENCE_FIELDS = (
    "statement",
    "statement_sha256",
    "said_at",
    "source",
    "recorded_by",
    "source_ref",
)
OWNER_EVIDENCE_SOURCES = frozenset({"relayed", "direct"})


def owner_evidence_errors(evidence: Any) -> list[str]:
    """Why ``evidence`` is not a valid owner statement; empty when it is."""
    if not isinstance(evidence, dict):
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


def _require_owner_decisions(classification: Classification) -> None:
    """Refuse a decision that claims acceptance without the owner's statement.

    A decision marked ``accepted`` must carry valid ``owner_evidence``; present owner
    evidence must be valid whatever the status; and every decision still needs options.
    Nothing is created before this refusal.
    """
    if classification.kind is not CampaignInputKind.CAMPAIGN_SOURCE_V2:
        return
    document = classification.document
    decisions = document.get("decisions") if isinstance(document, dict) else None
    problems: list[str] = []
    for decision in decisions or []:
        if not isinstance(decision, dict):
            continue
        ident = decision.get("id")
        if not decision.get("options"):
            problems.append(f"decision {ident!r} has no options")
        accepted = decision.get("status") == "accepted"
        if accepted or "owner_evidence" in decision:
            errors = owner_evidence_errors(decision.get("owner_evidence"))
            if errors:
                lead = "is accepted without valid owner evidence" if accepted else "carries"
                problems.append(f"decision {ident!r} {lead}: {'; '.join(errors)}")
    if problems:
        raise CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason="; ".join(problems),
            fix=(
                "Give every decision options. Mark a decision accepted only with the owner's "
                "own statement in owner_evidence (statement, statement_sha256, said_at, "
                "source relayed|direct, recorded_by, source_ref); otherwise leave it pending. "
                "Nothing was executed."
            ),
        )


def _campaign_stack_module() -> Any:
    """Load campaign_stack, which owns the stack-base declaration (lane P2-C, #1485)."""
    import importlib.util

    path = Path(__file__).resolve().parent / "campaign_stack.py"
    # One module object per file, shared with run_campaign's loader, so both
    # callers see the same StackError class.
    cached = sys.modules.get("campaign_stack")
    if cached is not None and getattr(cached, "__file__", None) == str(path):
        return cached
    spec = importlib.util.spec_from_file_location("campaign_stack", path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def stack_base(
    document: dict[str, Any], *, stack_on: str | None = None, resolver: Any = None
) -> dict[str, Any] | None:
    """The declared stack base resolved to one commit, or None when not stacked.

    ``targets[].base_ref`` or ``STACK_ON`` declares it. The resolved base is
    the isolation base of the run: an ``expected_revision`` that names any
    other commit is refused here, naming both, because the run would isolate
    and bind admission evidence at the base, not at the revision the campaign
    names (ledger H3). Resolving ``pull/<N>/head`` reads that pull request
    from GitHub (REST GET); nothing else leaves the machine.
    """
    module = _campaign_stack_module()
    declaration = module.declared_stack(document, stack_on)
    if declaration is None:
        return None
    resolved = (resolver or module.resolve_stack)(declaration)
    module.require_agreement(declaration, resolved)
    return resolved


def _compile_module() -> Any:
    """Load the campaign-source compiler, which owns source preflight.

    Imported lazily so `classify()` stays a pure routing decision with no
    jsonschema/Blueprint dependency — a caller that only wants the route pays
    nothing for the preflight machinery.
    """
    import importlib.util

    path = Path(__file__).resolve().parent / "compile_campaign_source.py"
    spec = importlib.util.spec_from_file_location("pe_compile_campaign_source", path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise CampaignInputRejected(
            detected=CampaignInputKind.CAMPAIGN_SOURCE_V2,
            reason=f"cannot load the campaign-source compiler at {path}",
            fix="Restore environment/program-execution/scripts/compile_campaign_source.py.",
            path=path,
        )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _preflight_program_intent(classification: Classification) -> list[str]:
    """Feed program-execution.intent.v1 through the strict compiler parser.

    This is compile ingress, not campaign execution. intent.py stays strict.
    Nothing is written under ~/.l9/programs.
    """
    document = classification.document
    if not isinstance(document, dict):
        raise CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason="program-execution.intent.v1 document is not a mapping.",
            fix="Supply a YAML/JSON object with schema and objective.",
        )
    pe_root = Path(__file__).resolve().parents[1]
    # APPEND, never insert(0): `scripts` is a top-level name Program Execution
    # SHARES with the repository root, so a prepend hands PE's `scripts/` that
    # name process-wide. See peer_execution.imports.pe_script.
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    from compiler.intent import parse_intent

    try:
        intent = parse_intent(document)
    except ValueError as exc:
        raise CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason=str(exc),
            fix="Fix the intent against program-execution.intent.v1. Nothing was executed.",
        ) from exc
    return [f"intent_objective={intent.objective}"]


def compile_intent_ingress(path: Path) -> dict[str, Any]:
    """Classify and compile-check a program-execution.intent.v1 file.

    Used by the shadow harness and ``--check-input``. Does not execute a campaign.
    """
    found = classify(path)
    if found.kind is not CampaignInputKind.PROGRAM_INTENT_V1:
        return {
            "kind": found.kind.value,
            "route": found.route,
            "supported": found.supported,
            "compile_ok": False,
            "reason": "not program-execution.intent.v1",
        }
    warnings = _preflight_program_intent(found)
    return {
        "kind": found.kind.value,
        "route": ROUTES[CampaignInputKind.PROGRAM_INTENT_V1],
        "supported": True,
        "compile_ok": True,
        "warnings": warnings,
        "nothing_executed": True,
    }


_GITHUB_ORIGIN = re.compile(
    r"^(?:(?:https?|ssh|git)://(?:[^@/]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])"
    r"(?P<repo>[^/\s]+/[^/\s]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)


def _git_output(cwd: Path, *args: str) -> str | None:
    probe = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    return probe.stdout.strip() if probe.returncode == 0 else None


def _checkout_identity(checkout: Path) -> str | None:
    """`owner/name` of a checkout's GitHub origin, lower-cased, or None."""
    url = _git_output(checkout, "remote", "get-url", "origin")
    match = _GITHUB_ORIGIN.match(url or "")
    return match.group("repo").lower() if match else None


def target_trees(document: dict[str, Any], target_checkout: Path | None) -> dict[str, Path]:
    """Existing local checkouts the scope preflight may read, by target repository.

    Read-only resolution, never a clone or a fetch. An operator-named checkout
    (``--target-checkout`` / ``TARGET_CHECKOUT``, the same channel the campaign
    runner reads) stands for every declared target. Without one, the checkout
    this front door runs from stands for a target only when its own GitHub
    origin *is* that target's ``repository_id``; any other target has no tree
    here and its slash-less scope entries stay undecided, exactly as before.
    """
    repositories = {
        str(item.get("repository_id") or "").strip().lower()
        for item in document.get("targets") or []
        if isinstance(item, dict) and str(item.get("repository_id") or "").strip()
    }
    raw = str(target_checkout or os.environ.get("TARGET_CHECKOUT") or "").strip()
    if raw:
        checkout = Path(raw).expanduser()
        if not checkout.is_dir():
            raise CampaignInputRejected(
                detected=CampaignInputKind.CAMPAIGN_SOURCE_V2,
                reason=f"target checkout {raw!r} is not an existing directory",
                fix="Name an existing local clone of the target repository, or omit it.",
            )
        return {repository: checkout.resolve() for repository in repositories}
    host = _git_output(Path(__file__).resolve().parent, "rev-parse", "--show-toplevel")
    if not host:
        return {}
    identity = _checkout_identity(Path(host))
    if identity is None or identity not in repositories:
        return {}
    return {identity: Path(host)}


def _require_first_task(classification: Classification, document: dict[str, Any]) -> None:
    """Refuse a source whose lowest task id is not the one the runner arms first.

    run_campaign.locked_tasks sorts the program lock by id before it checks the
    first entry against FIRST_TASK_ID, so the source's list order is irrelevant
    (dependency_edges are the only ordering authority): only the lowest id is.
    """
    tasks = document.get("tasks")
    items = tasks if isinstance(tasks, list) else []
    ids = sorted(str(t.get("id")) for t in items if isinstance(t, dict))
    if ids and ids[0] == FIRST_TASK_ID:
        return
    found = ", ".join(ids[:5]) + (", ..." if len(ids) > 5 else "") if ids else "no tasks"
    raise CampaignInputRejected(
        detected=classification.kind,
        schema=classification.schema,
        reason=(
            f"the lowest task id must be {FIRST_TASK_ID}: the runner sorts the program lock "
            f"by id and refuses one that does not start with it; task ids sort as {found}"
        ),
        fix=f"Number the tasks from {FIRST_TASK_ID}. Nothing was executed and no workspace "
        "was created.",
        path=classification.path,
    )


#: Per-target validation families every task must honour for the paths it may
#: write (registry/TARGET_VALIDATION_DEFAULTS.yaml).
TARGET_VALIDATION_DEFAULTS = (
    Path(__file__).resolve().parents[1] / "registry" / "TARGET_VALIDATION_DEFAULTS.yaml"
)
TARGET_VALIDATION_SCHEMA = "l9.pe-target-validation-defaults/v2"
#: The families every registered target must declare (#1457-#1462). The registry
#: restates this list; the two must agree, so neither can drop a family alone.
TARGET_VALIDATION_FAMILIES = (
    "lint",
    "typecheck",
    "generated",
    "golden",
    "governance_tests",
    "static_analysis",
    "consumer_tests",
)


def _family_errors(target: str, name: str, family: Any) -> list[str]:
    """Why one family declaration is neither a mapped command set nor a waiver."""
    where = f"{target} family {name!r}"
    if not isinstance(family, dict):
        return [f"{where} is not a mapping"]
    waiver = family.get("waiver")
    if waiver is not None:
        if not isinstance(waiver, str) or not waiver.strip():
            return [f"{where} waiver has no reason"]
        if set(family) - {"waiver"}:
            return [f"{where} is both a waiver and a command declaration"]
        return []
    errors: list[str] = []
    check = family.get("required_check")
    if not isinstance(check, str) or not check.strip():
        errors.append(f"{where} names no required CI check and is not a waiver")
    stand_in = family.get("stand_in")
    if stand_in is not None and (not isinstance(stand_in, str) or not stand_in.strip()):
        errors.append(f"{where} stand_in is empty")
    rules = family.get("rules")
    if not isinstance(rules, list) or not rules:
        return [*errors, f"{where} declares no rules"]
    for index, rule in enumerate(rules):
        at = f"{where} rule {index}"
        if not isinstance(rule, dict):
            errors.append(f"{at} is not a mapping")
            continue
        if not [p for p in rule.get("paths") or [] if isinstance(p, str) and p.strip()]:
            errors.append(f"{at} has no paths")
        owed = [
            *(rule.get("commands") or []),
            *(rule.get("exact_path_commands") or []),
            *(rule.get("outputs") or []),
        ]
        if not [item for item in owed if isinstance(item, str) and item.strip()]:
            errors.append(f"{at} owes no command and no output")
    return errors


def _target_validation_defaults() -> dict[str, Any]:
    """The registry's per-target families. A missing or incomplete registry is refused.

    An absent file used to read as "no rules", so deleting it silently switched
    the lint gate off for every target (audit observation on #1550). A target
    that omits a family, or a family that neither maps commands to a required CI
    check nor waives them with a reason, is refused the same way: an incomplete
    registry would otherwise read as "nothing owed" for the family it dropped.
    """
    if yaml is None or not TARGET_VALIDATION_DEFAULTS.is_file():
        raise RuntimeError(f"target validation defaults unreadable: {TARGET_VALIDATION_DEFAULTS}")
    data = yaml.safe_load(TARGET_VALIDATION_DEFAULTS.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict) or data.get("schema") != TARGET_VALIDATION_SCHEMA:
        raise RuntimeError(
            f"target validation defaults are not {TARGET_VALIDATION_SCHEMA}: "
            f"{TARGET_VALIDATION_DEFAULTS}"
        )
    if tuple(data.get("families") or ()) != TARGET_VALIDATION_FAMILIES:
        raise RuntimeError(
            "target validation defaults declare families "
            f"{list(data.get('families') or [])}, expected {list(TARGET_VALIDATION_FAMILIES)}"
        )
    targets = data.get("targets")
    if not isinstance(targets, dict):
        raise RuntimeError(
            f"target validation defaults have no targets map: {TARGET_VALIDATION_DEFAULTS}"
        )
    errors: list[str] = []
    for target, rule in targets.items():
        families = rule.get("families") if isinstance(rule, dict) else None
        if not isinstance(families, dict):
            errors.append(f"{target} declares no families")
            continue
        for name in TARGET_VALIDATION_FAMILIES:
            if name not in families:
                errors.append(f"{target} omits family {name!r}")
            else:
                errors.extend(_family_errors(str(target), name, families[name]))
        errors.extend(
            f"{target} declares unknown family {name!r}"
            for name in families
            if name not in TARGET_VALIDATION_FAMILIES
        )
    if errors:
        raise RuntimeError(
            "target validation defaults are incomplete (every target declares every family "
            f"as commands mapped to a required CI check, or a waiver with a reason): "
            f"{'; '.join(errors)}"
        )
    return targets


_SCOPE_GLOB_CHARS = frozenset("*?[")


def _lint_target(entry: str, patterns: list[str]) -> str | None:
    """The path a required validation must cover for one writable-scope entry, or None.

    The Controller's scope gate reads a glob-less entry as one exact path and a
    glob as every path it matches. So an exact path owes the validations when it
    matches a registry pattern. A glob owes them unless its last segment pins a
    literal extension that no pattern can match (``docs/**/*.md``), or its
    literal directory prefix and every pattern's are disjoint (``docs/**`` vs
    ``rules/*``); its validations cover the glob's literal directory prefix
    (``src/pkg/**`` -> ``src/pkg``), which holds every file it can write.
    Decided from what the entry can match, not from how it is spelled.
    """
    import fnmatch

    text = entry.strip().replace("\\", "/")
    if not text:
        return None
    if not any(char in _SCOPE_GLOB_CHARS for char in text):
        name = text.rsplit("/", 1)[-1]
        matched = any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(text, p) for p in patterns)
        return text if matched else None
    tail = text.rsplit("/", 1)[-1]
    if "." in tail:
        extension = tail.rsplit(".", 1)[1]
        if extension and not any(char in _SCOPE_GLOB_CHARS for char in extension):
            if not any(fnmatch.fnmatch(f"x.{extension}", p) for p in patterns):
                return None
    prefix = _literal_prefix(text)
    if not any(_prefixes_overlap(prefix, _literal_prefix(p)) for p in patterns):
        return None
    root = prefix.rsplit("/", 1)[0] if "/" in prefix else ""
    return root or "."


def _literal_prefix(text: str) -> str:
    """The part of a pattern before its first glob character."""
    hits = [text.index(char) for char in _SCOPE_GLOB_CHARS if char in text]
    return text[: min(hits)] if hits else text


def _prefixes_overlap(left: str, right: str) -> bool:
    """True when a path could start with both literal prefixes."""
    return left.startswith(right) or right.startswith(left)


def _scope_covers(paths: list[str], output: str) -> bool:
    """True when the writable scope can write ``output`` (an exact entry or a glob)."""
    import fnmatch

    for entry in paths:
        text = entry.strip().replace("\\", "/")
        if text == output or (
            any(char in _SCOPE_GLOB_CHARS for char in text) and fnmatch.fnmatch(output, text)
        ):
            return True
    return False


def _wholly_excluded(entry: str, excluded: list[str]) -> bool:
    """True when everything ``entry`` can write lies under an ``exclude_paths`` pattern.

    An exact path is excluded when it matches a pattern; a glob only when its
    literal prefix sits inside a pattern's literal prefix, since a wider glob
    still writes outside the carve-out.
    """
    import fnmatch

    if not excluded:
        return False
    if not any(char in _SCOPE_GLOB_CHARS for char in entry):
        return any(fnmatch.fnmatch(entry, p) for p in excluded)
    prefix = _literal_prefix(entry)
    return any(prefix.startswith(_literal_prefix(p)) for p in excluded)


def _rule_obligations(rule: dict[str, Any], paths: list[str]) -> tuple[list[str], list[str]]:
    """The commands and derived outputs one family rule owes for a task's writable scope."""
    patterns = [str(p) for p in rule.get("paths") or []]
    excluded = [str(p) for p in rule.get("exclude_paths") or []]
    commands: list[str] = []
    outputs: list[str] = []
    for path in paths:
        text = str(path).strip().replace("\\", "/")
        target = _lint_target(text, patterns)
        if target is None:
            continue
        if _wholly_excluded(text, excluded):
            continue
        exact = target == text
        for template in [
            *(str(c) for c in rule.get("commands") or []),
            *((str(c) for c in rule.get("exact_path_commands") or []) if exact else ()),
        ]:
            command = template.format(path=target) if "{path}" in template else template
            if command not in commands:
                commands.append(command)
        for output in rule.get("outputs") or []:
            if str(output) not in outputs:
                outputs.append(str(output))
    return commands, outputs


#: Directory names a worker's writable scope may never enter (#1468): control
#: state (.l9, .git), the governance symlink plane (.cursor-commands), and tool
#: caches (.venv, node_modules, __pycache__). Formatters and linters ignore them,
#: so a worker output there is never checked, and some are not the repository's.
#: Restates pec.contracts.FORBIDDEN_WRITE_DIRECTORIES, which the Controller
#: enforces at write time; a test holds the two equal.
EXCLUDED_SCOPE_DIRECTORIES = (
    ".l9",
    ".cursor-commands",
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
)


def _excluded_directory_named_by(entry: str) -> str | None:
    """The excluded directory a scope entry can name, or None.

    The Controller reads a glob entry as every path ``fnmatchcase`` matches, so a
    segment is tested as the glob it is, not as literal text: ``?l9``, ``.g?t``
    and ``node_module?`` each name an excluded directory. A segment made only of
    ``*`` matches every name; such a broad entry (``**/*.md``) stays valid here,
    and the Controller's write-time check (pec.contracts.write_allowed) keeps its
    writes out of the excluded directories.
    """
    import fnmatch

    for segment in entry.split("/"):
        if segment in ("", ".") or set(segment) == {"*"}:
            continue
        if not any(char in _SCOPE_GLOB_CHARS for char in segment):
            if segment in EXCLUDED_SCOPE_DIRECTORIES:
                return segment
            continue
        for name in EXCLUDED_SCOPE_DIRECTORIES:
            if fnmatch.fnmatchcase(name, segment):
                return name
    return None


def _require_writable_scope_outside_control_directories(
    classification: Classification, document: dict[str, Any]
) -> None:
    """Refuse a writable-scope entry that lands under an excluded directory (#1468)."""
    hits: list[str] = []
    for task in document.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        for path in task.get("paths") or []:
            text = str(path).strip().replace("\\", "/")
            excluded = _excluded_directory_named_by(text)
            if excluded:
                hits.append(f"{task.get('id')}: {text} (under {excluded}/)")
    if not hits:
        return
    raise CampaignInputRejected(
        detected=classification.kind,
        schema=classification.schema,
        reason=(
            "writable scope enters a directory no worker output may land in "
            f"({', '.join(d + '/' for d in EXCLUDED_SCOPE_DIRECTORIES)}): {'; '.join(hits)}"
        ),
        fix="Move each listed path to a tracked, linted location. Nothing was executed and "
        "no workspace was created.",
        path=classification.path,
    )


def _require_target_validation_defaults(
    classification: Classification, document: dict[str, Any]
) -> None:
    """Refuse a task that omits what its target's validation families owe for its scope."""
    try:
        defaults = _target_validation_defaults()
    except RuntimeError as exc:
        raise CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            reason=str(exc),
            fix="Restore environment/program-execution/registry/TARGET_VALIDATION_DEFAULTS.yaml "
            "so every target declares every family. Nothing was executed and no workspace "
            "was created.",
            path=classification.path,
        ) from exc
    target_ids = {
        str(t.get("id")): str(t.get("repository_id") or "")
        for t in document.get("targets") or []
        if isinstance(t, dict)
    }
    missing: list[str] = []
    unscoped: list[str] = []
    for task in document.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        rule = defaults.get(target_ids.get(str(task.get("target_id")), ""))
        if not isinstance(rule, dict):
            continue
        paths = [str(p) for p in task.get("paths") or []]
        declared = {
            " ".join(str(v.get("command_or_inspection") or "").split())
            for v in task.get("validation") or []
            if isinstance(v, dict)
        }
        for name in TARGET_VALIDATION_FAMILIES:
            family = rule["families"][name]
            for family_rule in family.get("rules") or []:
                commands, outputs = _rule_obligations(family_rule, paths)
                missing.extend(
                    f"{task.get('id')}: {command} ({name}, {family['required_check']})"
                    for command in commands
                    if command not in declared
                )
                unscoped.extend(
                    f"{task.get('id')}: {output} ({name})"
                    for output in outputs
                    if not _scope_covers(paths, output)
                )
    if not missing and not unscoped:
        return
    reasons = []
    if missing:
        reasons.append(
            "tasks omit validations their target requires for the paths they write "
            f"(registry/TARGET_VALIDATION_DEFAULTS.yaml): {'; '.join(missing)}"
        )
    if unscoped:
        reasons.append(
            "task scopes omit derived artifacts a generator rewrites when their paths "
            f"change (registry/TARGET_VALIDATION_DEFAULTS.yaml): {'; '.join(unscoped)}"
        )
    raise CampaignInputRejected(
        detected=classification.kind,
        schema=classification.schema,
        reason="; and ".join(reasons),
        fix="Add each listed command as its own validation entry of that task, and each "
        "listed derived artifact to that task's paths. Nothing was executed and no "
        "workspace was created.",
        path=classification.path,
    )


def preflight(
    classification: Classification,
    *,
    target_checkout: Path | None = None,
    stack_on: str | None = None,
    stack_resolver: Any = None,
) -> list[str]:
    """Prove a direct campaign source is executable, not merely well-named.

    Classification answers "which route"; it does not answer "will this run".
    A source with `TASK-001A`, a local_write task that names no writable path,
    a composed validation command, or an unknown missing `owner` /
    `resolution_method` / `status` / `resolution_evidence_ids` used to classify
    as SUPPORTED and fail after isolation, compile and bootstrap. Those are
    deterministic source defects, so they are decided here, where nothing has
    been created yet.

    Read-only. Returns compile warnings for supported non-direct kinds (none)
    and for a clean direct source. Raises the terminal refusal otherwise.

    Routing diagnostics ride the same channel: they are warnings about the
    route that was chosen, and this is where the operator already reads them.
    """
    _require_owner_decisions(classification)
    if classification.kind is CampaignInputKind.PROGRAM_INTENT_V1:
        return [*classification.diagnostics, *_preflight_program_intent(classification)]
    if classification.kind is not CampaignInputKind.CAMPAIGN_SOURCE_V2:
        return list(classification.diagnostics)
    document = classification.document
    if not isinstance(document, dict):  # pragma: no cover - classify guarantees this
        return []
    _require_first_task(classification, document)
    _require_writable_scope_outside_control_directories(classification, document)
    _require_target_validation_defaults(classification, document)
    module = _compile_module()
    trees = target_trees(document, target_checkout)
    try:
        warnings = list(module.preflight_campaign_source_document(document, target_trees=trees))
        stack_base(document, stack_on=stack_on, resolver=stack_resolver)
        return warnings
    except Exception as exc:  # noqa: BLE001 - re-raised as the terminal refusal
        if isinstance(exc, CampaignInputRejected):
            raise
        raise CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            reason=str(exc),
            fix="Fix the campaign source at the identified task/gate/field. Nothing was "
            "executed and no workspace was created.",
            path=classification.path,
        ) from exc


def reject(classification: Classification) -> CampaignInputRejected:
    """Build the terminal refusal for an unsupported classification."""
    if classification.kind is CampaignInputKind.LEGACY_CAMPAIGN_V1:
        return CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason=(
                f"{classification.schema} is retired and is never converted through the "
                "activate-seed route"
            ),
            fix=(
                "Author a complete canonical campaign source with "
                f"schema: {CAMPAIGN_SOURCE_SCHEMA} from "
                "environment/program-execution/templates/campaign-source-v2/"
                "CAMPAIGN_SOURCE.yaml, then run make campaign-check-input. "
                "Do not invoke private compiler or PEC stages to migrate a legacy pack."
            ),
        )
    if classification.kind is CampaignInputKind.PROGRAM_INTENT_V1:
        return CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason=(
                "The live campaign runner does not execute program-execution.intent.v1. "
                "Compile ingress is live: classify + compiler.intent.parse_intent "
                "(intent -> compiler -> blueprint). Conversion is not the only path."
            ),
            fix=(
                "Compile through the Program Execution compiler (shadow / "
                "--check-input). Campaign execution still uses campaign-source.v2 "
                "after compile:\n"
                '    make -C "$HOME/.cursor-governance" campaign '
                "INTENT=/path/to/CAMPAIGN_SOURCE.yaml"
            ),
        )
    if classification.reason:
        return CampaignInputRejected(
            detected=classification.kind,
            schema=classification.schema,
            path=classification.path,
            reason=f"The file does not parse: {classification.reason}",
            fix="Fix the document syntax. Nothing was executed.",
        )
    return CampaignInputRejected(
        detected=classification.kind,
        schema=classification.schema,
        path=classification.path,
        reason=(
            "The file parsed, but matched no supported campaign input shape: it "
            f"declares schema {classification.schema or '(none)'} and is not an "
            "activate seed (campaign_id, title, objective, tasks)."
        ),
        fix=(
            "Supply a campaign-source.v2 "
            f"(schema: {CAMPAIGN_SOURCE_SCHEMA}), an activate seed, or a brief memo."
        ),
    )


def seed_view(source: dict[str, Any]) -> dict[str, Any]:
    """Present a campaign-source.v2 through the small seed surface stages read.

    Stack proof, the resume path, and admission read a handful of activate-seed
    keys. This is a *view*, not a conversion: the canonical source still goes to
    `compile_source` untouched, so no task, dependency, validation, gate, or
    authority datum is flattened on the way in.
    """
    metadata = source.get("metadata") or {}
    program = source.get("program") or {}
    target = dict(source.get("target") or {})
    # `targets[]` owns execution target identity for a direct campaign source.
    # A pre-birth target deliberately carries a local workspace and a logical
    # identity rather than a fabricated GitHub repository id.
    compiler = _compile_module()
    # Retain the canonical alias-conflict gate before projecting richer local
    # target metadata into the runner seed.
    compiler.resolve_campaign_target_repository(source)
    resolved_target = compiler.resolve_campaign_target(source)
    target.update(resolved_target)
    return {
        "campaign_id": str(metadata.get("campaign_id") or program.get("id") or "").strip(),
        "title": str(metadata.get("title") or program.get("name") or "").strip(),
        "objective": str(program.get("objective") or "").strip(),
        "problem_statement": str(program.get("problem_statement") or "").strip(),
        "tasks": list(source.get("tasks") or []),
        "gates": list(source.get("gates") or []),
        "target": target,
        "stack_tools": list(source.get("stack_tools") or []),
        "plan_status": str(source.get("plan_status") or "").strip(),
    }


def main(argv: list[str] | None = None) -> int:
    """`--check-input`: classify and print the route. Executes no campaign stage."""
    import argparse

    parser = argparse.ArgumentParser(description="classify a PE campaign input")
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--target-checkout",
        type=Path,
        default=None,
        help=(
            "Existing local clone of the target repository, read only to tell a "
            "directory scope entry from a file (also TARGET_CHECKOUT=)"
        ),
    )
    parser.add_argument(
        "--stack-on",
        default=os.environ.get("STACK_ON") or None,
        help="Open pull request the campaign stacks on (also STACK_ON=); see targets[].base_ref",
    )
    args = parser.parse_args(argv)
    try:
        found = classify(args.path)
    except CampaignInputRejected as exc:
        print(json.dumps(exc.to_dict(), indent=2) if args.json else exc.render())
        return exc.exit_code
    compile_ingress = found.kind is CampaignInputKind.PROGRAM_INTENT_V1
    if not found.supported and not compile_ingress:
        exc = reject(found)
        print(json.dumps(exc.to_dict(), indent=2) if args.json else exc.render())
        return exc.exit_code
    try:
        warnings = preflight(found, target_checkout=args.target_checkout, stack_on=args.stack_on)
    except CampaignInputRejected as exc:
        print(json.dumps(exc.to_dict(), indent=2) if args.json else exc.render())
        return exc.exit_code
    if args.json:
        payload = found.to_dict()
        payload["preflight"] = {"passed": True, "warnings": warnings}
        print(json.dumps(payload, indent=2))
    else:
        print(f"SUPPORTED\nkind: {found.kind.value}\nroute: {found.route}")
        for warning in warnings:
            print(f"warning: {warning}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
