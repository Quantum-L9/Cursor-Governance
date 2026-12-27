#!/usr/bin/env python3
"""The seven Planner views, computed from one verified Plan revision (campaign SPA-01, PR-4).

``governance/planner-mode/MODE.yaml`` ``views`` names exactly seven mode-local views and
``behavioral_scope.may`` lets the mode derive them "from plan relations and current evidence".
``render`` computes them from ONE Strategic Plan revision whose admission was verified in this
process. No view has a store of its own, nothing is written, and the same inputs give the same
output (everything is sorted; no clock is read).

**A file is never proof.** Two rules follow, and every path here keeps them.

1. *Admission.* Views render only when the revision's admission was verified in-process, by
   ``_verified_revision``. That function is the one seam: it calls
   ``strategic_plan.retrieve_verify_file`` on a Memory read bundle (``--bundle``) with the
   planner mode contract, and nothing else reaches the verifier. The operator events an
   admission is checked against come only from this host's own transcript, which the verifier
   reads itself. A retrieval document, a bare revision or a revision candidate written to a file
   is never accepted as admission evidence. ``render`` takes the verifier's result as a private
   type that only ``_verified_revision`` mints, and only when the retrieval is ``VERIFIED``; a
   caller-built status, revision and admission are refused (``VERIFIER_RESULT_NOT_MINTED``), and
   the ``in_process`` stamps are written only from that type. Every status but ``VERIFIED`` is
   its own refusal, carried verbatim with the retrieval's reasons: ``PROVEN_ABSENT`` says there
   is no authoritative Plan, never an empty-looking one.
2. *Evidence.* Only evidence fetched in-process from its authoritative publisher may carry a
   ranking ``rung``. Everything that arrives through ``--evidence FILE`` is a ``source_claim``:
   it is shown, with its source kind and locator beside every evidence ref, and it never changes
   a readiness, never moves a node between waiting, active and blocked, never creates an
   ``executive_focus`` candidate and never seeds a closure. With only file evidence every
   readiness is ``UNKNOWN``. ``render`` takes fetched items as ``proofs``; no fetcher exists
   here and the CLI passes none (a later ``--live`` will call the reconcile slice's fetch).
   A State snapshot file (``--state``) and a previous views document (``--previous``) are
   treated the same way: shown as stated, moving nothing. In particular what a previous
   document says was fetched before never makes a trigger, a closure seed or a focus item;
   changed evidence is what this run fetched that the revision does not cite. Absent evidence
   is not negative evidence: an empty bundle or an unavailable source leaves a dependency
   ``UNKNOWN`` and never blocks a node.

A ``VERIFIED`` retrieval may still say something the reader must know: the operator withdrew a
newer revision (``HEAD_ADMISSION_WITHDRAWN``), an ancestor's admission was withdrawn
(``REVOKED_ANCESTOR``), a record is a copy or junk. Every view and the document carry the
retrieval's ``withdrawn`` and ``warnings`` as emitted under ``plan_reading``. They are not
interpreted here: they move no node and hide nothing.

The retrieval is ``VERIFIED`` only when the bound projection declares what ``graph_digest``
covers and the reassembled content recomputes to it (``strategic_plan.admission_rule_reasons``
and ``check_graph``), so there is no second refusal for an undeclared rule here.
``GRAPH_DIGEST_MISMATCH`` remains as an internal consistency assertion: the revision about to
be rendered is the content of the digest the retrieval names.

Semantics stay owned by Quantum-L9/.github. The four node kinds and five relations are read at
run time from the projected ``strategic_plan_graph_schema``; a projection that no longer
declares exactly those is refused (``GRAPH_VOCABULARY_DRIFT``). The view list is read from MODE
and refused when it is not exactly the seven computed here (``MODE_VIEWS_DRIFT``).

How each view is derived (each view states its rule, cites ``revision_ref`` and
``graph_digest``, and says that its ordering is a presentation rule of this tool, not a Plan
field):

- ``mission_and_goals``: goal nodes, each with the target nodes whose ``advances`` relation
  points at it. The mission root is the one goal that advances no other local goal; when the
  graph has several, they are listed as top-level goals and no root is invented.
- ``executive_focus``: at most three items, ordered by structural class only, never by a number
  (MODE ``must_not: invent_numerical_priority_weights``): commitments, then targets other nodes
  depend on that have no undecided dependency of their own and that no fetched evidence
  satisfies, then targets whose fetched evidence changed. Inside a class the order is by ref and
  is reported as a tie. The class order is consumer-local.
- ``dependencies_and_unlocks``: per node its ``depends_on`` (satisfied, contested or contradicted
  by fetched evidence, else UNKNOWN) and what it ``enables``; blocked and waiting items with
  their wake trigger. An owner is shown only as a ``source_claim`` of the State snapshot.
- ``evidence_and_readiness``: per target the highest rung its fetched, observed evidence proves.
  Ordinal, tied to this revision, never a number. File evidence is listed as ``source_claim``.
- ``parallel_lanes``: connected components of the dependency relation among targets that are
  neither superseded nor blocked; lanes joined by ``conflicts_with`` are alternatives.
  "Startable" means only that no dependency among the Plan's relations is undecided. It is not
  a priority, a schedule or a recommendation to start, and a target that fetched evidence
  already proves a rung for is listed as already evidenced instead.
- ``portfolio_continuity``: active, waiting, blocked and superseded nodes, the State scopes cited
  by locator (a withdrawn scope is rendered as withdrawn), and what carried over, appeared or
  disappeared since ``--previous``.
- ``strategic_change_impact``: the affected strategic closure of the changed fetched evidence.

Fail-closed seams, each opened by a declaration or a merged dependency, not by a change here:

- Nothing reads ``VERIFIED``, so nothing renders, until Quantum-L9/.github declares the digest
  coverage rules, the resolution of ``strategic_authority_ref`` and the initial revision
  (``strategic_plan.admission_rule_reasons`` names each missing declaration in the refusal).
- ``closure_digest`` is not computed: the bound projection declares no coverage rule for it.
- The closure traversal is consumer-local: the projected ``affected_strategic_closure_schema``
  says ``closure_algorithm_is_not_defined_by_this_schema``. ``affected_closure`` is one small
  pure function so it can be replaced by ``strategic_reconcile.py``'s once both have merged.
- ``episodes`` needs MODE ``plan_access.retrieval_key`` and refuses without it.

``episodes`` prints the read-only continuity record the Meta-Planner mode needs
(``governance/meta-planner-mode/MODE.yaml`` ``analysis_scope.inputs``): the planning episodes
of one Memory read bundle (``l9.strategic-plan-memory-read/v1``) in order, each with the Plan
revision it bound, its decision question, assumptions, candidate paths and dispositions,
evaluations, material Unknowns, recommendation outcome and the later outcome-evidence records
that reference it. A reference is matched exactly, never by text, and a record never matches
itself; with none the outcome is ``UNKNOWN``. An invalid or unvalidatable record is kept and
marked, never dropped. It is a listing of what a bundle file holds
(``provenance: AS_STATED_BY_BUNDLE_DOCUMENT``): it verifies no record and no admission, repeats
the file's own words only under ``*_as_stated`` fields and ``as_stated`` objects, is not a
second reasoning engine and mutates nothing.

Every malformed input is a ``REFUSED`` envelope with a named reason, never a traceback. Every
document printed here carries ``authority_effect: "none"``.

Usage: strategic_views.py render --bundle MEMORY_READ.json [--evidence EVIDENCE.json]
           [--state STATE_SNAPSHOT.json] [--previous PREVIOUS_VIEWS.json] [--view NAME ...]
       strategic_views.py episodes --bundle MEMORY_READ.json
An option given twice is refused (``ARGUMENT_REPEATED``) and options cannot be abbreviated.

Exit codes:
  0   render: rendered, admission VERIFIED in-process only. episodes: listed.
  1   refused: a REFUSED envelope names every reason; for render the first is the retrieval's
      status when that status is not VERIFIED.
  2   a bound projection is unreadable (status UNRESOLVED).
  64  usage error (unknown, missing or abbreviated option); argparse prints usage to stderr.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(json.dumps({"status": "REFUSED", "reasons": ["INTERPRETER_UNRESOLVED: PyYAML"]}))
    sys.exit(1)

REPO = Path(__file__).resolve().parents[2]
for _entry in (str(REPO), str(REPO / "ops" / "autonomy")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import strategic_plan  # noqa: E402

from ops.memory.plan_write import semantic_digest  # noqa: E402

MODE_PATH = REPO / "governance/planner-mode/MODE.yaml"

SCHEMA = "l9.planner-views/v1"
EPISODES_SCHEMA = "l9.planner-episode-continuity/v1"
EVIDENCE_SCHEMA = "l9.planner-evidence/v1"
STATE_SCHEMA = "l9.planner-state-snapshot/v1"
MEMORY_READ_SCHEMA = "l9.strategic-plan-memory-read/v1"

VIEW_NAMES = (
    "mission_and_goals",
    "executive_focus",
    "dependencies_and_unlocks",
    "evidence_and_readiness",
    "parallel_lanes",
    "portfolio_continuity",
    "strategic_change_impact",
)
#: The four Plan primitives and five relations the views reason over. The exact strings are the
#: projected graph schema's; these names only say which declared string plays which part.
ROLES = ("goal", "target", "hypothesis", "commitment")
RELATIONS = ("advances", "enables", "depends_on", "conflicts_with", "supersedes")
#: The evidence bundle's rung names, lowest first (campaign interface ``l9.planner-evidence/v1``;
#: an operating-plane ladder, not Foundation semantics).
RUNGS = (
    "implemented",
    "qualified",
    "deployed",
    "operational",
    "consumed",
    "demonstrated_value",
)
CLAIMS = ("observed", "hypothesized", "contradicted")
UNKNOWN = "UNKNOWN"
FOCUS_LIMIT = 3
STATE_UNAVAILABLE = "STATE_UNAVAILABLE"

VERIFIED = "VERIFIED"
#: Every status a retrieval can have, as the verifier declares them. Only VERIFIED renders;
#: each other one is a refusal.
VERIFIER_STATUSES = tuple(strategic_plan.RETRIEVAL_EXIT)
#: The declared values of ``graph_digest_binding`` (``l9.strategic-plan-retrieval/v1``).
DIGEST_BINDINGS = (VERIFIED, strategic_plan.UNVERIFIED)
#: The provenance an evidence item carries when this process fetched it from its publisher.
FETCHED = "fetched_in_process"
CALLER_FILE = "caller_supplied_file"
AS_STATED_BY_PREVIOUS = "AS_STATED_BY_PREVIOUS_DOCUMENT"
AS_STATED_BY_STATE = "AS_STATED_BY_STATE_DOCUMENT"
AS_STATED_BY_BUNDLE = "AS_STATED_BY_BUNDLE_DOCUMENT"
#: argparse usage errors (EX_USAGE), so exit 2 means only an unreadable bound projection.
USAGE_EXIT = 64

PLAN_MODEL = "strategic_plan_model"
CLOSURE_SCHEMA = "affected_strategic_closure_schema"
EPISODE_SCHEMA = "strategic_planning_episode_schema"
ENABLES_RULE = "material_causal_enables_claims_remain_attributable_to_a_strategic_hypothesis"
CLOSURE_ALGORITHM_UNDECLARED = "closure_algorithm_is_not_defined_by_this_schema"

SATISFIED = "satisfied_by_fetched_evidence"
CONTESTED = "contested"
CONTRADICTED = "contradicted_by_fetched_evidence"

PLAN_READING_BASIS = (
    "verified_by, withdrawn and warnings of the verified Memory retrieval, as emitted; not "
    "interpreted here"
)
#: The retrieval did not say; never read as verified.
NOT_STATED = "NOT_STATED"
PRESENTATION = (
    "The ordering, grouping and classes in this view are presentation rules of this tool "
    "(strategic_views.py), not Plan fields."
)


class ViewsRefused(Exception):
    """No views can be derived; ``reasons`` names every reason."""

    def __init__(self, *reasons: str) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


def _order_free(value: Any) -> Any:
    """*value* with every list sorted, so a digest of it ignores the order a file used."""
    if isinstance(value, dict):
        return {key: _order_free(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return sorted(
            (_order_free(inner) for inner in value),
            key=lambda inner: json.dumps(inner, sort_keys=True),
        )
    return value


def _digest_or_none(value: Any, *, order_free: bool = False) -> str | None:
    """The digest of a supplied document, or None when it is not canonical JSON.

    With *order_free* the digest identifies the content whatever order its lists came in.
    """
    try:
        return semantic_digest(_order_free(value) if order_free else value)
    except (TypeError, ValueError, RecursionError):
        return None


def load_schemas() -> dict[str, dict[str, Any]]:
    """Every projected source the views read, from the bound Plan Keeper context."""
    return {
        "graph": strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        "candidate": strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
        "model": strategic_plan.load_payload(PLAN_MODEL),
        "closure": strategic_plan.load_schema(CLOSURE_SCHEMA),
    }


def load_mode(path: Path | None = None) -> dict[str, Any]:
    """The planner mode contract; refused when it cannot be read."""
    path = path or MODE_PATH
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ViewsRefused(f"MODE_CONTRACT_UNREADABLE: {exc.__class__.__name__}") from exc
    if not isinstance(doc, dict):
        raise ViewsRefused("MODE_CONTRACT_UNREADABLE: not a mapping")
    return doc


def mode_views(mode: dict[str, Any]) -> list[str]:
    """MODE ``views``; refused unless it is exactly the seven this module computes."""
    declared = mode.get("views") if isinstance(mode, dict) else None
    if (
        not isinstance(declared, list)
        or len(declared) != len(VIEW_NAMES)
        or not all(isinstance(item, str) for item in declared)
        or sorted(declared) != sorted(VIEW_NAMES)
    ):
        raise ViewsRefused(
            f"MODE_VIEWS_DRIFT: MODE.yaml views is {declared!r}; this module computes exactly "
            f"{list(VIEW_NAMES)}"
        )
    return list(declared)


def _vocabulary(graph: dict[str, Any]) -> dict[str, str]:
    """Role -> the node kind string the projected graph schema declares for it."""
    try:
        kinds = graph["properties"]["nodes"]["items"]["fields"]["kind"]["enum"]
        relations = graph["properties"]["relations"]["items"]["fields"]["relation"]["enum"]
    except (KeyError, TypeError) as exc:
        raise ViewsRefused(f"GRAPH_VOCABULARY_UNDECLARED: {exc!r}") from exc
    if not isinstance(kinds, list) or not isinstance(relations, list):
        raise ViewsRefused("GRAPH_VOCABULARY_UNDECLARED: kind and relation enums must be lists")
    by_role: dict[str, str] = {}
    for role in ROLES:
        hits = [k for k in kinds if isinstance(k, str) and (k == role or k.endswith("_" + role))]
        if len(hits) != 1:
            raise ViewsRefused(f"GRAPH_VOCABULARY_DRIFT: no single node kind for {role!r}: {kinds}")
        by_role[role] = hits[0]
    if len(kinds) != len(ROLES) or sorted(str(item) for item in relations) != sorted(RELATIONS):
        raise ViewsRefused(
            f"GRAPH_VOCABULARY_DRIFT: the projection declares kinds {kinds} and relations "
            f"{relations}; the views are defined over four kinds and {list(RELATIONS)}"
        )
    return by_role


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(_is_text(item) for item in value)


# --------------------------------------------------------------------------- admission


_SEAL = object()


@dataclass(frozen=True)
class _Verification:
    """A VERIFIED retrieval: ``status``, ``revision`` and ``admission``.

    Only :func:`_mint` builds one, and only :func:`_verified_revision` calls it. ``render``,
    ``require_verified`` and the handoff refuse anything else (``VERIFIER_RESULT_NOT_MINTED``),
    so a caller-built triple, a dict or a look-alike never reaches a derivation and never gets
    the ``in_process`` stamps. No CLI argument and no input file can produce one. The seal
    guards against passing the wrong thing, not against code in this process that sets out to
    forge one (``dataclasses.replace`` keeps it).
    """

    status: Any
    revision: Any
    admission: Any
    seal: Any = None


def _mint(status: Any, revision: Any, admission: Any) -> _Verification:
    """The module-private constructor of a verifier result. Tests import it by this name."""
    return _Verification(status, revision, admission, _SEAL)


def _text_or(value: Any, otherwise: str) -> str:
    return value if isinstance(value, str) and value else otherwise


def _minted(result: Any) -> bool:
    return type(result) is _Verification and result.seal is _SEAL


def claimed_revision(result: Any) -> Any:
    """The revision a verifier result carries, whatever its status; None for anything else.

    For naming structural reasons beside a refusal only. It is never evidence of admission.
    """
    return result.revision if _minted(result) else None


def _verified_revision(bundle_path: Path, mode_contract: Path) -> _Verification:
    """The VERIFIED Plan head of one Memory read bundle, or ViewsRefused saying why not.

    The one seam through which a revision and its admission reach the views and the handoff.
    It hands ``strategic_plan.retrieve_verify_file`` the path of the bundle and the path of the
    planner mode contract (which declares the retrieval key), and nothing else: no event, no
    instruction, no plan and no admission a caller supplied. The verifier reads the operator
    events from this host's own transcript.

    A result is minted only when the retrieval's status is ``VERIFIED``. Every other status
    raises ViewsRefused with that status and the retrieval's reasons, verbatim; a claimed or
    possibly stale revision the document carries is dropped. The admission object holds the
    retrieval's own fields: ``withdrawn`` and ``warnings`` travel with it so that no reader of
    a lower revision misses that a newer one was withdrawn. Raises
    ``strategic_plan.ProjectionUnreadable`` when the bound projection cannot be read.
    """
    try:
        document = strategic_plan.retrieve_verify_file(bundle_path, mode_contract=mode_contract)
    except (RecursionError, TypeError, ValueError) as exc:
        # JSON nested too deeply to walk, text that has no UTF-8 form, or a record field of a
        # type the verifier cannot walk: the bundle is unreadable, which proves nothing.
        raise ViewsRefused(f"UNREADABLE: bundle ({exc.__class__.__name__})") from exc
    if document["status"] != VERIFIED:
        raise ViewsRefused(_status_reason(document["status"]), *document["reasons"])
    return _mint(
        VERIFIED,
        document["revision"],
        {
            "status": document["admission"]["status"],
            "verified_by": document["admission"]["verified_by"],
            "manifest_record_id": document["manifest_record"]["record_id"],
            "lineage": document["lineage"],
            "graph_digest": document["graph_digest"],
            "graph_digest_binding": document["graph_digest_binding"],
            "withdrawn": document["withdrawn"],
            "warnings": document["warnings"],
        },
    )


#: The name other modules call (strategic_handoff.py).
verified_revision = _verified_revision

_STATUS_MEANING = {
    "PROVEN_ABSENT": (
        "retrieval proved absence (an empty, complete listing). There is no authoritative "
        "Plan, so nothing is derived from one; this is not an empty Plan"
    ),
    "ADMISSION_UNVERIFIED": (
        "a revision is claimed but its admission did not verify; a claim is not the Plan"
    ),
    "HEAD_UNCERTAIN": "a verified head exists but a possibly newer claim was left unchecked",
    "ADMISSION_REVOKED": "the admission of the head revision was withdrawn",
    "REJECTED": "the records under the key do not form an admitted revision",
    "PLAN_HEAD_AMBIGUOUS": "more than one admitted head; the current revision is not unique",
    "RETRIEVAL_FAILED": "the Memory read failed; this says nothing about the Plan",
    "PERMISSION_DENIED": "the Memory read was denied; this says nothing about the Plan",
    "SERVICE_UNAVAILABLE": "Memory was unavailable; this says nothing about the Plan",
}


def _status_reason(status: str) -> str:
    return f"{status}: {_STATUS_MEANING.get(status, 'only a VERIFIED revision is the Plan')}"


def check_structure(revision: Any, graph: dict[str, Any], candidate: dict[str, Any]) -> list[str]:
    """What ``strategic_plan.check_graph`` finds wrong with *revision* besides its digest.

    The digest is a separate question with its own reason (``GRAPH_DIGEST_MISMATCH``), so its
    coverage rule is left out of the schema handed to the structural check.
    """
    listed = graph.get("semantic_rules")
    rules = [rule for rule in listed if rule != strategic_plan.GRAPH_DIGEST_RULE] if listed else []
    verdict = strategic_plan.check_graph(revision, {**graph, "semantic_rules": rules}, candidate)
    return list(verdict["findings"])


def _digest_reasons(revision: dict[str, Any], named: Any, graph: dict[str, Any]) -> list[str]:
    """Internal consistency: *revision* is the content of the graph digest *named*.

    A VERIFIED retrieval already bound the content under the declared rule. This asserts that
    the revision about to be rendered is still that content, and never renders it otherwise.
    """
    binding = strategic_plan.digest_binding(revision, graph, "graph_digest")
    if binding == strategic_plan.MISMATCH:
        return [
            "GRAPH_DIGEST_MISMATCH: the revision content does not recompute to its graph_digest"
        ]
    if binding != VERIFIED:
        return [
            "GRAPH_DIGEST_MISMATCH: the retrieval bound the content under a declared coverage "
            f"rule ({strategic_plan.GRAPH_DIGEST_RULE}) that the projection read here does not "
            "declare, so they were not judged by the same projection"
        ]
    if revision["graph_digest"] != named:
        return [
            f"GRAPH_DIGEST_MISMATCH: the revision is the content of {revision['graph_digest']}, "
            f"not of the graph digest the retrieval names ({named!r})"
        ]
    return []


def require_verified(
    result: Any, schemas: dict[str, dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The revision and a checked admission summary of a VERIFIED verifier result.

    *result* must be what ``_verified_revision`` returned in this process. Raises ViewsRefused
    for anything else (``VERIFIER_RESULT_NOT_MINTED``), for every status but VERIFIED (the
    status is the reason, verbatim), for an admission object that is not VERIFIED or is
    malformed, for a revision that is not a structurally valid Plan graph and for one that is
    not the content of the graph digest the retrieval names.
    """
    if not _minted(result):
        raise ViewsRefused(
            "VERIFIER_RESULT_NOT_MINTED: a revision and its admission are accepted only as the "
            "result _verified_revision returned in this process; a caller-built status, "
            "revision and admission prove nothing"
        )
    status, revision, admission = result.status, result.revision, result.admission
    if status != VERIFIED:
        if isinstance(status, str) and status in VERIFIER_STATUSES:
            raise ViewsRefused(_status_reason(status))
        raise ViewsRefused(
            f"REVISION_NOT_VERIFIED: {status!r} is not a verifier status; views are derived "
            "only from a VERIFIED revision"
        )
    reasons: list[str] = []
    summary: dict[str, Any] = {"status": VERIFIED, "manifest_record_id": None, "lineage": []}
    named: Any = None
    if not isinstance(admission, dict) or admission.get("status") != VERIFIED:
        found = admission.get("status") if isinstance(admission, dict) else admission
        reasons.append(
            f"ADMISSION_UNVERIFIED: the admission object is {found!r}, not a VERIFIED admission"
        )
    else:
        record_id = admission.get("manifest_record_id")
        if record_id is not None and not _is_text(record_id):
            reasons.append("ADMISSION_OBJECT_INVALID: manifest_record_id must be a reference")
        summary["manifest_record_id"] = record_id if _is_text(record_id) else None
        lineage = admission.get("lineage", [])
        if not isinstance(lineage, list) or not all(
            isinstance(item, dict) and _is_text(item.get("revision_ref")) for item in lineage
        ):
            reasons.append(
                "ADMISSION_OBJECT_INVALID: lineage must list objects that name a revision_ref"
            )
        else:
            summary["lineage"] = [
                {
                    "revision_ref": item["revision_ref"],
                    "admission": _text_or(item.get("admission"), NOT_STATED),
                }
                for item in lineage
            ]
        stated = admission.get("graph_digest_binding")
        if stated is not None and not (isinstance(stated, str) and stated in DIGEST_BINDINGS):
            reasons.append(
                f"GRAPH_DIGEST_BINDING_INVALID: {stated!r} is not one of {list(DIGEST_BINDINGS)}"
            )
        withdrawn, warnings = admission.get("withdrawn"), admission.get("warnings")
        if (
            not isinstance(withdrawn, list)
            or not all(isinstance(item, dict) for item in withdrawn)
            or not isinstance(warnings, list)
            or not all(isinstance(item, str) for item in warnings)
        ):
            reasons.append(
                "ADMISSION_OBJECT_INVALID: withdrawn must list objects and warnings strings; "
                "without them a withdrawn newer revision could go unsaid"
            )
        else:
            summary["plan_reading"] = {
                "basis": PLAN_READING_BASIS,
                "verified_by": _text_or(admission.get("verified_by"), NOT_STATED),
                "withdrawn": copy.deepcopy(withdrawn),
                "warnings": list(warnings),
            }
        named = admission.get("graph_digest")
    findings = check_structure(revision, schemas["graph"], schemas["candidate"])
    if findings or not isinstance(revision, dict):
        reasons.append("REVISION_INVALID: " + "; ".join(findings))
    elif not reasons:
        reasons += _digest_reasons(revision, named, schemas["graph"])
    if reasons:
        raise ViewsRefused(*reasons)
    return revision, summary


# --------------------------------------------------------------------------- inputs


@dataclass(frozen=True)
class _Plan:
    doc: dict[str, Any]
    nodes: dict[str, dict[str, Any]]
    roles: dict[str, str]
    relations: tuple[dict[str, Any], ...]
    superseded: dict[str, dict[str, Any]]
    reading: dict[str, Any]

    def of(self, relation: str) -> list[dict[str, Any]]:
        return [rel for rel in self.relations if rel["relation"] == relation]

    def by_role(self, role: str) -> list[str]:
        return sorted(ref for ref, found in self.roles.items() if found == role)

    def brief(self, ref: str) -> dict[str, Any]:
        node = self.nodes[ref]
        return {"ref": ref, "kind": node["kind"], "statement": node["statement"]}

    def cites(self) -> dict[str, Any]:
        return {
            "revision_ref": self.doc["revision_ref"],
            "graph_digest": self.doc["graph_digest"],
            "plan_reading": copy.deepcopy(self.reading),
            "ordering": PRESENTATION,
        }


def _plan(revision: dict[str, Any], kinds: dict[str, str], reading: dict[str, Any]) -> _Plan:
    role_of = {kind: role for role, kind in kinds.items()}
    nodes = {node["ref"]: node for node in revision["nodes"]}
    relations = tuple(sorted(revision["relations"], key=lambda rel: str(rel["ref"])))
    superseded = {
        rel["target_ref"]: rel
        for rel in relations
        if rel["relation"] == "supersedes"
        and rel["target_ref"] in nodes
        and rel["source_ref"] in nodes
    }
    return _Plan(
        doc=revision,
        nodes=nodes,
        roles={ref: role_of[node["kind"]] for ref, node in nodes.items()},
        relations=relations,
        superseded=superseded,
        reading=reading,
    )


def _check_items(items: Any, label: str) -> list[dict[str, Any]]:
    """Well-formed evidence items, sorted by ref; refused otherwise. Every used field is typed."""
    if not isinstance(items, list):
        raise ViewsRefused(f"{label}: items must be a list")
    findings: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        where = f"items[{index}]"
        if not isinstance(item, dict):
            findings.append(f"{where}: must be an object")
            continue
        ref = item.get("ref")
        if not _is_text(ref):
            findings.append(f"{where}.ref: must be a non-empty reference")
        elif ref in seen:
            findings.append(f"{where}.ref: duplicate {ref!r}")
        else:
            seen.add(str(ref))
        digest = item.get("digest")
        if not (isinstance(digest, str) and strategic_plan.DIGEST.match(digest)):
            findings.append(f"{where}.digest: must be sha256:<64 hex>")
        source = item.get("source")
        if (
            not isinstance(source, dict)
            or not _is_text(source.get("kind"))
            or not _is_text(source.get("locator"))
        ):
            findings.append(f"{where}.source: needs a kind and a locator")
        if not _texts(item.get("subject_refs")):
            findings.append(f"{where}.subject_refs: must be a list of references")
        rung = item.get("rung")
        if not (isinstance(rung, str) and rung in (*RUNGS, UNKNOWN)):
            findings.append(f"{where}.rung: {rung!r} is not a known rung")
        claim = item.get("claim_status")
        if not (isinstance(claim, str) and claim in CLAIMS):
            findings.append(f"{where}.claim_status: {claim!r} is not known")
        stated = item.get("source_claim")
        if stated is not None and not isinstance(stated, dict):
            findings.append(f"{where}.source_claim: must be an object or null")
    if findings:
        raise ViewsRefused(f"{label}: " + "; ".join(findings))
    return sorted(items, key=lambda item: str(item["ref"]))


def _check_evidence(doc: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """``(claims, unavailable sources)`` of a well-formed evidence bundle file.

    Every item becomes a claim: the rung the file states is kept only as ``claimed_rung`` and
    ranks nothing, whatever provenance the file asserts for itself.
    """
    label = "EVIDENCE_INVALID"
    if not isinstance(doc, dict) or doc.get("schema") != EVIDENCE_SCHEMA:
        raise ViewsRefused(f"{label}: not a {EVIDENCE_SCHEMA} document")
    unavailable = doc.get("unavailable_sources", [])
    if not isinstance(unavailable, list) or not all(
        isinstance(item, dict) and _is_text(item.get("kind")) and _is_text(item.get("reason"))
        for item in unavailable
    ):
        raise ViewsRefused(f"{label}: unavailable_sources must list objects with kind and reason")
    claims = []
    for item in _check_items(doc.get("items"), label):
        stated, inner = item["rung"], item.get("source_claim")
        if (
            stated == UNKNOWN
            and isinstance(inner, dict)
            and isinstance(inner.get("rung"), str)
            and inner["rung"] in RUNGS
        ):
            stated = inner["rung"]
        claims.append(
            {
                "ref": item["ref"],
                "digest": item["digest"],
                "source": {"kind": item["source"]["kind"], "locator": item["source"]["locator"]},
                "subject_refs": sorted(set(item["subject_refs"])),
                "claimed_rung": stated,
                "claim_status": item["claim_status"],
            }
        )
    sources = sorted(
        ({"kind": item["kind"], "reason": item["reason"]} for item in unavailable),
        key=lambda item: (item["kind"], item["reason"]),
    )
    return claims, sources


def _check_proofs(items: Any) -> list[dict[str, Any]]:
    """Evidence this process fetched from its publisher: the only items that may rank."""
    label = "PROOF_INVALID"
    proofs = _check_items(items, label)
    stray = [item["ref"] for item in proofs if item.get("provenance") != FETCHED]
    if stray:
        raise ViewsRefused(
            f"{label}: {', '.join(stray)} do not carry provenance {FETCHED!r}; only evidence "
            "fetched in-process may rank"
        )
    return [{**item, "subject_refs": sorted(set(item["subject_refs"]))} for item in proofs]


def _check_state(doc: Any) -> dict[str, Any]:
    """A State snapshot as ``planner_state.py`` emits it, normalised and sorted; refused else."""
    label = "STATE_SNAPSHOT_INVALID"
    if not isinstance(doc, dict) or doc.get("schema") != STATE_SCHEMA:
        raise ViewsRefused(f"{label}: not a {STATE_SCHEMA} document")
    status = doc.get("status")
    if not (isinstance(status, str) and status in ("OK", "PARTIAL", STATE_UNAVAILABLE)):
        raise ViewsRefused(f"{label}: status {status!r} is not known")
    findings: list[str] = []
    reasons = doc.get("reasons", [])
    if not isinstance(reasons, list) or not all(isinstance(item, str) for item in reasons):
        findings.append("reasons must be a list of strings")
        reasons = []
    basis = doc.get("changed_since_basis")
    if basis is not None and not _is_text(basis):
        findings.append("changed_since_basis must be a string")
    scopes: list[dict[str, Any]] = []
    seen: set[str] = set()
    raw_scopes = doc.get("scopes", [])
    if not isinstance(raw_scopes, list):
        findings.append("scopes must be a list")
        raw_scopes = []
    for index, scope in enumerate(raw_scopes):
        where = f"scopes[{index}]"
        if not isinstance(scope, dict):
            findings.append(f"{where}: must be an object")
            continue
        ref, digest, summary = scope.get("state_ref"), scope.get("digest"), scope.get("summary")
        bad = [
            name
            for name, ok in (
                ("state_ref", ref is None or _is_text(ref)),
                ("scope", _is_text(scope.get("scope"))),
                ("object", _is_text(scope.get("object"))),
                ("digest", digest is None or _is_text(digest)),
                ("summary", summary is None or isinstance(summary, dict)),
            )
            if not ok
        ]
        if bad:
            findings.append(f"{where}: {', '.join(bad)} malformed")
            continue
        if ref is not None and ref in seen:
            findings.append(f"{where}.state_ref: {ref!r} appears more than once")
            continue
        if ref is not None:
            seen.add(ref)
        summary = summary or {}
        label_value = next(
            (summary[key] for key in ("status", "state") if _is_text(summary.get(key))), UNKNOWN
        )
        blocker = summary.get("blocker")
        owner = blocker.get("owner") if isinstance(blocker, dict) else None
        scopes.append(
            {
                "state_ref": ref,
                "scope": scope["scope"],
                "object": scope["object"],
                "digest": digest if digest is not None else UNKNOWN,
                "status": label_value,
                "owner": owner if _is_text(owner) else None,
            }
        )
    changes: list[dict[str, Any]] = []
    raw_changes = doc.get("changed_since", [])
    if not isinstance(raw_changes, list):
        findings.append("changed_since must be a list")
        raw_changes = []
    for index, pair in enumerate(raw_changes):
        where = f"changed_since[{index}]"
        if not isinstance(pair, dict):
            findings.append(f"{where}: must be an object")
            continue
        was, now = pair.get("state_ref_before"), pair.get("state_ref_now")
        extras = {key: pair.get(key) for key in ("outcome", "before_resolution")}
        if (
            not all(value is None or _is_text(value) for value in (was, now))
            or (was is None and now is None)
            or not all(value is None or _is_text(value) for value in extras.values())
        ):
            findings.append(
                f"{where}: needs a state_ref_before or a state_ref_now, each a string or null"
            )
            continue
        change = "appeared" if was is None else "withdrawn" if now is None else "changed"
        entry: dict[str, Any] = {
            "change": change,
            "state_ref_before": was,
            "state_ref_now": now,
        }
        entry.update({key: value for key, value in extras.items() if value is not None})
        changes.append(entry)
    absent: list[dict[str, str]] = []
    raw_absent = doc.get("absent", [])
    if not isinstance(raw_absent, list) or not all(
        isinstance(item, dict)
        and all(_is_text(item.get(key)) for key in ("scope", "object", "outcome"))
        for item in raw_absent
    ):
        findings.append("absent must list objects with scope, object and outcome")
    else:
        absent = sorted(
            (
                {"scope": item["scope"], "object": item["object"], "outcome": item["outcome"]}
                for item in raw_absent
            ),
            key=lambda item: (item["scope"], item["object"], item["outcome"]),
        )
    if findings:
        raise ViewsRefused(f"{label}: " + "; ".join(findings))
    return {
        "status": status,
        "reasons": list(reasons),
        "changed_since_basis": basis if _is_text(basis) else UNKNOWN,
        "scopes": sorted(
            scopes,
            key=lambda item: (
                item["scope"],
                item["object"],
                item["state_ref"] or "",
                item["digest"],
                item["status"],
            ),
        ),
        "changes": sorted(
            changes,
            key=lambda item: (
                item["state_ref_before"] or "",
                item["state_ref_now"] or "",
                item["change"],
                item.get("outcome", ""),
                item.get("before_resolution", ""),
            ),
        ),
        "absent": absent,
    }


def _check_previous(doc: Any) -> dict[str, Any]:
    """A previously rendered views document, every field this module reads typed; refused else."""
    label = "PREVIOUS_VIEWS_INVALID"
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != SCHEMA
        or doc.get("status") != "RENDERED"
        or not isinstance(doc.get("basis"), dict)
        or not isinstance(doc.get("views"), dict)
    ):
        raise ViewsRefused(f"{label}: not a rendered {SCHEMA} document")
    basis, findings = doc["basis"], []
    for key in ("plan_ref", "revision_ref", "graph_digest"):
        if not _is_text(doc.get(key)):
            findings.append(f"{key} must be a string")
    for key in ("evidence_digest", "state_digest"):
        if basis.get(key) is not None and not _is_text(basis.get(key)):
            findings.append(f"basis.{key} must be a string or null")
    for key in ("node_refs", "state_refs"):
        if not _texts(basis.get(key, [])):
            findings.append(f"basis.{key} must be a list of strings")
    for key in ("evidence_items", "proof_items"):
        items = basis.get(key, [])
        if not isinstance(items, list) or not all(
            isinstance(item, dict)
            and _is_text(item.get("ref"))
            and _is_text(item.get("digest"))
            and _is_text(item.get("source_kind"))
            and _is_text(item.get("locator"))
            and _texts(item.get("subject_refs"))
            for item in items
        ):
            findings.append(
                f"basis.{key} must list objects with ref, digest, source_kind, locator and "
                "subject_refs"
            )
    focus = doc["views"].get("executive_focus")
    if focus is not None and not (
        isinstance(focus, dict)
        and isinstance(focus.get("items"), list)
        and all(isinstance(item, dict) and _is_text(item.get("ref")) for item in focus["items"])
    ):
        findings.append("views.executive_focus.items must list objects that name a ref")
    if findings:
        raise ViewsRefused(f"{label}: " + "; ".join(findings))
    return doc


def _cite(item: dict[str, Any]) -> dict[str, str]:
    """An evidence ref with its source kind and locator beside it."""
    return {
        "ref": item["ref"],
        "source_kind": item["source"]["kind"],
        "locator": item["source"]["locator"],
    }


@dataclass(frozen=True)
class _Evidence:
    """``proofs`` were fetched in-process and may rank; ``claims`` came from a file and may not."""

    supplied: bool
    claims: tuple[dict[str, Any], ...]
    proofs: tuple[dict[str, Any], ...]
    unavailable: tuple[dict[str, str], ...]

    @staticmethod
    def linked(plan: _Plan, ref: str, items: tuple[dict[str, Any], ...]) -> list[dict[str, Any]]:
        """Items about *ref*: it is a subject, or the node itself cites the item."""
        cited = set(plan.nodes.get(ref, {}).get("evidence_refs") or [])
        return [item for item in items if ref in item["subject_refs"] or item["ref"] in cited]


class _Unknowns:
    def __init__(self) -> None:
        self._seen: set[tuple[str, str, str]] = set()

    def add(self, view: str, subject: str, reason: str) -> None:
        self._seen.add((view, subject, reason))

    def listing(self, views: list[str]) -> list[dict[str, str]]:
        return [
            {"view": view, "subject": subject, "reason": reason}
            for view, subject, reason in sorted(self._seen)
            if view in views
        ]


# --------------------------------------------------------------------------- derivations


def _readiness(plan: _Plan, evidence: _Evidence, ref: str) -> dict[str, Any]:
    """The highest rung fetched, observed evidence proves for *ref*. Ordinal; never a number.

    Reads ``proofs`` only. What a file states is listed under ``source_claim`` and ranks nothing.
    """
    cited = sorted(plan.nodes.get(ref, {}).get("evidence_refs") or [])
    linked = evidence.linked(plan, ref, evidence.proofs)
    known = {item["ref"] for item in (*evidence.proofs, *evidence.claims)}
    proven: dict[str, list[dict[str, str]]] = {}
    for item in linked:
        if item["claim_status"] == "observed" and item["rung"] in RUNGS:
            proven.setdefault(item["rung"], []).append(_cite(item))
    top = max(proven, key=RUNGS.index) if proven else UNKNOWN
    return {
        "readiness": top,
        "evidence": proven.get(top, []),
        "rungs_evidenced": {rung: proven[rung] for rung in RUNGS if rung in proven},
        "hypothesized": [_cite(i) for i in linked if i["claim_status"] == "hypothesized"],
        "contradicted_by": [_cite(i) for i in linked if i["claim_status"] == "contradicted"],
        "source_claim": [
            {
                "evidence": _cite(item),
                "rung": item["claimed_rung"],
                "claim_status": item["claim_status"],
            }
            for item in evidence.linked(plan, ref, evidence.claims)
        ],
        "unresolved_evidence_refs": [found for found in cited if found not in known],
    }


def _evidence_state(plan: _Plan, evidence: _Evidence, ref: str) -> str:
    """What fetched evidence says about *ref*. Absent evidence is UNKNOWN, never negative.

    Consumer-local: any observed rung satisfies, because no rung is declared as a pass mark.
    """
    linked = evidence.linked(plan, ref, evidence.proofs)
    observed = any(i["claim_status"] == "observed" and i["rung"] in RUNGS for i in linked)
    contradicted = any(i["claim_status"] == "contradicted" for i in linked)
    if observed:
        return CONTESTED if contradicted else SATISFIED
    return CONTRADICTED if contradicted else UNKNOWN


def _node_status(plan: _Plan, evidence: _Evidence, ref: str) -> str:
    """superseded | blocked | waiting | eligible, from the node's own ``depends_on``."""
    if ref in plan.superseded:
        return "superseded"
    states = [
        _evidence_state(plan, evidence, rel["target_ref"])
        for rel in plan.of("depends_on")
        if rel["source_ref"] == ref
    ]
    if any(state in (CONTRADICTED, CONTESTED) for state in states):
        return "blocked"
    return "waiting" if UNKNOWN in states else "eligible"


def affected_closure(relations: tuple[dict[str, Any], ...], seeds: set[str]) -> set[str]:
    """Refs whose current justification may depend on a seed (seeds included).

    Consumer-local traversal: the projected closure schema declares that it does not define the
    algorithm. A claim's justification depends on what it ``depends_on``, on the goal it
    ``advances`` (why it exists) and on the source and hypothesis of an ``enables`` that
    targets it. ``conflicts_with`` and ``supersedes`` do not propagate. Kept as one pure
    function so it can be replaced by strategic_reconcile.py's closure after both merge.
    """
    dependents: dict[str, set[str]] = {}
    for rel in relations:
        source, target = rel["source_ref"], rel["target_ref"]
        if rel["relation"] in ("depends_on", "advances"):
            dependents.setdefault(target, set()).add(source)
        elif rel["relation"] == "enables":
            dependents.setdefault(source, set()).add(target)
            if "hypothesis_ref" in rel:
                dependents.setdefault(rel["hypothesis_ref"], set()).add(target)
    reached, frontier = set(seeds), sorted(seeds)
    while frontier:
        for found in sorted(dependents.get(frontier.pop(), ())):
            if found not in reached:
                reached.add(found)
                frontier.append(found)
    return reached


def _stored(item: dict[str, Any]) -> dict[str, Any]:
    """What ``basis`` keeps of one evidence item, for a later ``--previous`` comparison."""
    return {**_cite(item), "digest": item["digest"], "subject_refs": list(item["subject_refs"])}


def _changes(
    plan: _Plan, items: tuple[dict[str, Any], ...], before: list[dict[str, Any]] | None
) -> list[dict[str, Any]]:
    """What changed among *items*: against *before* when given, else against the revision."""
    found: list[dict[str, Any]] = []
    if before is None:
        cited = {ref for node in plan.nodes.values() for ref in node.get("evidence_refs") or []}
        found = [
            _change(_cite(item), item["digest"], "not_cited_by_revision", item["subject_refs"])
            for item in items
            if item["ref"] not in cited
        ]
    else:
        earlier = {item["ref"]: item for item in before}
        for item in items:
            old = earlier.get(item["ref"])
            if old is None or old["digest"] != item["digest"]:
                change = "added" if old is None else "digest_changed"
                found.append(_change(_cite(item), item["digest"], change, item["subject_refs"]))
        for ref in sorted(set(earlier) - {item["ref"] for item in items}):
            old = earlier[ref]
            cite = {"ref": ref, "source_kind": old["source_kind"], "locator": old["locator"]}
            found.append(_change(cite, old["digest"], "withdrawn", old["subject_refs"]))
    return sorted(found, key=lambda item: (item["evidence"]["ref"], item["change"]))


def _change(cite: dict[str, str], digest: str, change: str, subjects: list[str]) -> dict[str, Any]:
    return {"evidence": cite, "digest": digest, "change": change, "subject_refs": sorted(subjects)}


# --------------------------------------------------------------------------- the seven views


def _mission_and_goals(plan: _Plan, unknowns: _Unknowns) -> dict[str, Any]:
    goals = plan.by_role("goal")
    advances = plan.of("advances")
    goal_set = set(goals)
    top = [
        ref
        for ref in goals
        if not any(r["source_ref"] == ref and r["target_ref"] in goal_set for r in advances)
    ]
    listed = []
    for ref in goals:
        targets = sorted(
            {
                rel["source_ref"]
                for rel in advances
                if rel["target_ref"] == ref and plan.roles.get(rel["source_ref"]) == "target"
            }
        )
        others = sorted(
            {
                rel["source_ref"]
                for rel in advances
                if rel["target_ref"] == ref and plan.roles.get(rel["source_ref"]) != "target"
            }
        )
        entry = plan.brief(ref)
        entry["advances"] = sorted(r["target_ref"] for r in advances if r["source_ref"] == ref)
        entry["targets"] = [plan.brief(found) for found in targets]
        entry["also_advanced_by"] = [
            {
                "ref": found,
                "kind": plan.nodes[found]["kind"] if found in plan.nodes else "external_reference",
            }
            for found in others
        ]
        if not targets:
            unknowns.add("mission_and_goals", ref, "no target advances this goal in the revision")
        listed.append(entry)
    advancing = {rel["source_ref"] for rel in advances}
    return {
        **plan.cites(),
        "rule": (
            "Goals with the targets whose advances relation points at them. The mission root "
            "is the one goal that advances no other local goal; several such goals are listed "
            "as top-level goals and no root is invented."
        ),
        "strategic_intent_refs": sorted(plan.doc["strategic_intent_refs"]),
        "objective_refs": sorted(plan.doc["objective_refs"]),
        "scope": plan.doc["scope"],
        "mission_root": plan.brief(top[0]) if len(top) == 1 else None,
        "top_level_goals": top,
        "root_note": (
            "the graph expresses one root goal"
            if len(top) == 1
            else "the graph expresses no single root goal; its top-level goals are listed"
        ),
        "goals": listed,
        "targets_advancing_nothing": [
            ref for ref in plan.by_role("target") if ref not in advancing
        ],
    }


def _executive_focus(
    plan: _Plan, evidence: _Evidence, seeds: set[str], triggers: list[dict[str, Any]]
) -> dict[str, Any]:
    depends = plan.of("depends_on")
    advances = plan.of("advances")
    candidates: list[tuple[str, str, str, list[dict[str, str]]]] = []
    for ref in plan.by_role("commitment"):
        if ref in plan.superseded:
            continue
        toward = sorted(rel["target_ref"] for rel in advances if rel["source_ref"] == ref)
        reason = "strategic commitment: a path chosen for pursuit under Strategic Authority"
        candidates.append(
            ("commitment", ref, reason + (f"; advances {', '.join(toward)}" if toward else ""), [])
        )
    targets = [ref for ref in plan.by_role("target") if ref not in plan.superseded]
    for ref in targets:
        dependents = sorted(
            rel["source_ref"]
            for rel in depends
            if rel["target_ref"] == ref and rel["source_ref"] not in plan.superseded
        )
        if (
            dependents
            and _node_status(plan, evidence, ref) == "eligible"
            and _evidence_state(plan, evidence, ref) != SATISFIED
        ):
            candidates.append(
                (
                    "unblocking_prerequisite",
                    ref,
                    f"{', '.join(dependents)} depend on it, it has no undecided dependency of "
                    "its own and no fetched evidence satisfies it",
                    [],
                )
            )
    for ref in targets:
        if ref in seeds:
            sources = [t["evidence"] for t in triggers if ref in t["subject_refs"]]
            candidates.append(
                (
                    "changed_evidence",
                    ref,
                    "fetched evidence about it is not cited by this revision",
                    sources,
                )
            )
    order = ("commitment", "unblocking_prerequisite", "changed_evidence")
    ranked: list[tuple[str, str, str, list[dict[str, str]]]] = []
    for rule_class in order:
        for item in sorted((c for c in candidates if c[0] == rule_class), key=lambda c: c[1]):
            if item[1] not in {found[1] for found in ranked}:
                ranked.append(item)
    shown = ranked[:FOCUS_LIMIT]
    cut = ranked[FOCUS_LIMIT:]
    tied = {item[0] for item in shown} & {item[0] for item in cut}
    return {
        **plan.cites(),
        "rule": (
            "At most three items, ordered by structural class only: strategic commitments, "
            "then targets that other nodes depend on with no undecided dependency of their own "
            "that no fetched evidence satisfies, then targets with fetched evidence this "
            "revision does not cite. No number ranks them; inside a class the order is by ref "
            "and is reported as a tie. The class order is this tool's own. Nothing read from a "
            "file creates an item: not an evidence file, a State snapshot or a previous views "
            "document."
        ),
        "protected_frontier_source": (
            "strategic_commitment nodes; the admitted Plan graph schema carries no separate "
            "protected-frontier field"
        ),
        "items": [
            {
                **plan.brief(ref),
                "rule_class": rule_class,
                "reason": reason,
                "evidence": sources,
                "tie_broken_by_ref": rule_class in tied,
            }
            for rule_class, ref, reason, sources in shown
        ],
        "ties": [
            {
                "rule_class": rule_class,
                "shown": [item[1] for item in shown if item[0] == rule_class],
                "not_shown": [item[1] for item in cut if item[0] == rule_class],
                "tie_broken_by_ref": True,
            }
            for rule_class in order
            if rule_class in tied
        ],
        "not_shown": [{"ref": item[1], "rule_class": item[0]} for item in cut],
    }


def _owner_claims(
    plan: _Plan, evidence: _Evidence, state: dict[str, Any] | None
) -> dict[str, dict[str, Any]]:
    """Node ref -> the blocker owner a State snapshot file states for it. A claim, never proof."""
    found: dict[str, dict[str, Any]] = {}
    if state is None or state["status"] == STATE_UNAVAILABLE:
        return found
    for scope in state["scopes"]:
        if scope["owner"] is None or scope["state_ref"] is None:
            continue
        for item in (*evidence.proofs, *evidence.claims):
            if item["source"]["locator"] != scope["state_ref"]:
                continue
            for ref in item["subject_refs"]:
                if ref in plan.nodes:
                    found.setdefault(
                        ref,
                        {
                            "owner": scope["owner"],
                            "state_ref": scope["state_ref"],
                            "linked_by": _cite(item),
                            "basis": "stated by a caller-supplied State snapshot file",
                        },
                    )
    return found


def _dependencies_and_unlocks(
    plan: _Plan,
    evidence: _Evidence,
    state: dict[str, Any] | None,
    model: dict[str, Any],
    unknowns: _Unknowns,
) -> dict[str, Any]:
    view = "dependencies_and_unlocks"
    depends, enables = plan.of("depends_on"), plan.of("enables")
    owners = _owner_claims(plan, evidence, state)
    nodes: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    waiting: list[dict[str, Any]] = []
    for ref in sorted(plan.nodes):
        needs = [
            {
                "relation_ref": rel["ref"],
                "target_ref": rel["target_ref"],
                "local": rel["target_ref"] in plan.nodes,
                "state": _evidence_state(plan, evidence, rel["target_ref"]),
                "readiness": _readiness(plan, evidence, rel["target_ref"])["readiness"],
            }
            for rel in depends
            if rel["source_ref"] == ref
        ]
        unlocks = [
            {
                "relation_ref": rel["ref"],
                "target_ref": rel["target_ref"],
                "hypothesis_ref": rel.get("hypothesis_ref"),
            }
            for rel in enables
            if rel["source_ref"] == ref
        ]
        required_by = sorted(rel["source_ref"] for rel in depends if rel["target_ref"] == ref)
        status = _node_status(plan, evidence, ref)
        if needs or unlocks or required_by:
            nodes.append(
                {
                    "ref": ref,
                    "kind": plan.nodes[ref]["kind"],
                    "status": status,
                    "depends_on": needs,
                    "enables": unlocks,
                    "required_by": required_by,
                }
            )
        if status not in ("blocked", "waiting"):
            continue
        against = sorted(n["target_ref"] for n in needs if n["state"] in (CONTRADICTED, CONTESTED))
        unknown = sorted(n["target_ref"] for n in needs if n["state"] == UNKNOWN)
        unknowns.add(view, ref, "owner UNKNOWN: the Plan graph names none")
        for found in unknown:
            unknowns.add(view, ref, f"dependency {found} has no fetched evidence to judge it by")
        entry = {
            **plan.brief(ref),
            "contradicted_dependencies": against,
            "unknown_dependencies": unknown,
            "owner": UNKNOWN,
            "owner_source_claim": owners.get(ref),
            "wake_trigger": {
                "kind": "dependency_evidence",
                "refs": against + unknown,
                "meaning": "fetched, observed evidence for these dependencies",
            },
        }
        (blocked if status == "blocked" else waiting).append(entry)
    untraced = _untraced_enables(plan, model)
    for item in untraced:
        unknowns.add(view, item["relation_ref"], "untraced enables: " + item["reason"])
    return {
        **plan.cites(),
        "rule": (
            "A dependency is satisfied_by_fetched_evidence when evidence this process fetched "
            "proves any rung for it, contested when fetched evidence also contradicts it, "
            "contradicted_by_fetched_evidence when it only contradicts it, and UNKNOWN "
            "otherwise. That any rung satisfies is this tool's own rule: no rung is declared "
            "as a pass mark. Absent evidence is UNKNOWN and blocks nothing; evidence read from "
            "a file decides nothing. A node is blocked only by contradicting fetched evidence "
            "and waiting while a dependency is UNKNOWN."
        ),
        "nodes": nodes,
        "blocked": blocked,
        "waiting": waiting,
        "untraced_enables": untraced,
    }


def _untraced_enables(plan: _Plan, model: dict[str, Any]) -> list[dict[str, Any]]:
    """``enables`` relations not attributable to a current Strategic Hypothesis node."""
    rules = model.get("relation_rules")
    if not isinstance(rules, dict) or not rules.get(ENABLES_RULE):
        return []
    found = []
    for rel in plan.of("enables"):
        ref = rel.get("hypothesis_ref")
        if ref is None:
            reason = "no hypothesis_ref"
        elif plan.roles.get(ref) != "hypothesis":
            reason = f"hypothesis_ref {ref} is not a Strategic Hypothesis node of this revision"
        elif ref in plan.superseded:
            reason = f"hypothesis {ref} is superseded by {plan.superseded[ref]['source_ref']}"
        else:
            continue
        found.append({"relation_ref": rel["ref"], "hypothesis_ref": ref, "reason": reason})
    return found


def _evidence_and_readiness(
    plan: _Plan, evidence: _Evidence, unknowns: _Unknowns
) -> dict[str, Any]:
    view = "evidence_and_readiness"
    if not evidence.proofs:
        unknowns.add(
            view,
            "evidence",
            "no evidence was fetched in-process: every readiness is UNKNOWN. A supplied file "
            "is a source_claim and proves no rung",
        )
    for source in evidence.unavailable:
        unknowns.add(view, source["kind"], f"evidence source unavailable: {source['reason']}")

    def entry(ref: str) -> dict[str, Any]:
        found = {"ref": ref, "kind": plan.nodes[ref]["kind"], **_readiness(plan, evidence, ref)}
        if found["readiness"] == UNKNOWN and evidence.proofs:
            unknowns.add(view, ref, "no fetched, observed evidence proves a rung for it")
        for missing in found["unresolved_evidence_refs"]:
            unknowns.add(view, ref, f"cited evidence {missing} is not in the supplied evidence")
        return found

    marked = [
        *((FETCHED, item) for item in evidence.proofs),
        *((CALLER_FILE, item) for item in evidence.claims),
    ]

    def named_by(ref: str) -> list[str]:
        """Which kind of evidence names *ref*: fetched in-process, a caller file, or both."""
        return sorted(
            {
                provenance
                for provenance, item in marked
                if evidence.linked(plan, ref, (item,)) or ref in item["subject_refs"]
            }
        )

    targets = [entry(ref) for ref in plan.by_role("target")]
    others = [
        {**entry(ref), "listed_because_named_by": named_by(ref)}
        for ref in sorted(plan.nodes)
        if plan.roles[ref] != "target" and named_by(ref)
    ]
    subjects = {ref for _, item in marked for ref in item["subject_refs"]}
    return {
        **plan.cites(),
        "rule": (
            "Per target, the highest rung that evidence fetched in-process and observed proves, "
            "with each evidence ref's source kind and locator. Ordinal and tied to this "
            "revision; never a percentage or a number. Hypothesized evidence proves no rung; "
            "contradicting evidence is listed beside it. What a supplied file states is listed "
            "under source_claim and changes no readiness. Every list that mixes the two marks "
            "each entry fetched_in_process or caller_supplied_file."
        ),
        "ladder": list(RUNGS),
        "ranking_evidence": "fetched_in_process" if evidence.proofs else "none",
        "targets": targets,
        "other_nodes": others,
        "evidence_about_no_plan_node": [
            {**_cite(item), "provenance": provenance}
            for provenance, item in sorted(marked, key=lambda pair: (pair[1]["ref"], pair[0]))
            if not any(ref in plan.nodes for ref in item["subject_refs"])
        ],
        "external_subject_refs": [
            {"ref": ref, "named_by": named_by(ref)}
            for ref in sorted(subjects)
            if ref not in plan.nodes
        ],
        "unavailable_sources": list(evidence.unavailable),
    }


def _parallel_lanes(plan: _Plan, evidence: _Evidence, unknowns: _Unknowns) -> dict[str, Any]:
    view = "parallel_lanes"
    needs: dict[str, set[str]] = {}
    for rel in plan.relations:
        if rel["relation"] == "depends_on":
            needs.setdefault(rel["source_ref"], set()).add(rel["target_ref"])
        elif rel["relation"] == "enables":
            needs.setdefault(rel["target_ref"], set()).add(rel["source_ref"])

    def upstream(ref: str) -> set[str]:
        reached: set[str] = set()
        frontier = [ref]
        while frontier:
            for found in needs.get(frontier.pop(), ()):
                if found not in reached:
                    reached.add(found)
                    frontier.append(found)
        return reached

    status = {ref: _node_status(plan, evidence, ref) for ref in plan.by_role("target")}
    members = sorted(ref for ref, found in status.items() if found in ("eligible", "waiting"))
    reach = {ref: upstream(ref) for ref in members}
    lane_of = {ref: ref for ref in members}

    def lead(ref: str) -> str:
        while lane_of[ref] != ref:
            ref = lane_of[ref]
        return ref

    for first in members:
        for second in members:
            if first < second and (second in reach[first] or first in reach[second]):
                low, high = sorted((lead(first), lead(second)))
                lane_of[high] = low
    lanes: dict[str, list[str]] = {}
    for ref in members:
        lanes.setdefault(lead(ref), []).append(ref)
    alternatives: list[dict[str, Any]] = []
    within: list[dict[str, Any]] = []
    outside: list[dict[str, Any]] = []
    for rel in plan.of("conflicts_with"):
        ends = (rel["source_ref"], rel["target_ref"])
        item = {"relation_ref": rel["ref"], "source_ref": ends[0], "target_ref": ends[1]}
        if all(end in lane_of for end in ends):
            leads = sorted({lead(end) for end in ends})
            (alternatives if len(leads) > 1 else within).append({**item, "lanes": leads})
        else:
            outside.append(item)
    conflicted = {found for item in alternatives for found in item["lanes"]}
    advances = plan.of("advances")
    unknowns.add(
        view,
        "resources",
        "shared workers, runtimes, approvals and operator attention are not Plan graph content; "
        "lane independence here is dependency and conflict independence only",
    )
    rung = {ref: _readiness(plan, evidence, ref)["readiness"] for ref in members}
    startable = {
        lane: sorted(ref for ref in found if status[ref] == "eligible" and rung[ref] == UNKNOWN)
        for lane, found in lanes.items()
    }
    return {
        **plan.cites(),
        "rule": (
            "Targets that are neither superseded nor blocked, grouped into connected components "
            "of the dependency relation (depends_on, and enables read from target to source, "
            "followed through any node). Startable means only that no dependency among the "
            "Plan's relations is undecided: it is not a priority, a schedule or a "
            "recommendation to start. A target for which fetched evidence already proves a "
            "rung is listed under already_evidenced_targets with that rung, never as "
            "startable; the others wait inside the lane. Two lanes joined by conflicts_with "
            "are alternatives, never parallel work; the Plan does not say which."
        ),
        "lanes": [
            {
                "lane": lane,
                "targets": sorted(found),
                "startable_targets": startable[lane],
                "waiting_targets": sorted(
                    ref for ref in found if status[ref] == "waiting" and rung[ref] == UNKNOWN
                ),
                "already_evidenced_targets": [
                    {"ref": ref, "readiness": rung[ref], "status": status[ref]}
                    for ref in sorted(found)
                    if rung[ref] != UNKNOWN
                ],
                "goals": sorted(
                    {
                        rel["target_ref"]
                        for rel in advances
                        if rel["source_ref"] in found
                        and plan.roles.get(rel["target_ref"]) == "goal"
                    }
                ),
                "conflicts_with_lanes": sorted(
                    {
                        other
                        for item in alternatives
                        if lane in item["lanes"]
                        for other in item["lanes"]
                        if other != lane
                    }
                ),
            }
            for lane, found in sorted(lanes.items())
        ],
        "no_undecided_dependency": [
            lane for lane in sorted(lanes) if lane not in conflicted and startable[lane]
        ],
        "alternatives": alternatives,
        "conflicts_within_a_lane": within,
        "conflicts_outside_lanes": outside,
        "not_in_lanes": [
            {"ref": ref, "status": found}
            for ref, found in sorted(status.items())
            if found not in ("eligible", "waiting")
        ],
    }


def _state_refs(state: dict[str, Any] | None) -> list[str]:
    if state is None or state["status"] == STATE_UNAVAILABLE:
        return []
    return sorted(scope["state_ref"] for scope in state["scopes"] if scope["state_ref"])


def _portfolio_continuity(
    plan: _Plan,
    evidence: _Evidence,
    state: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    lineage: list[dict[str, str]],
    focus: list[str],
    unknowns: _Unknowns,
) -> dict[str, Any]:
    view = "portfolio_continuity"
    by_status: dict[str, list[str]] = {
        "eligible": [],
        "waiting": [],
        "blocked": [],
        "superseded": [],
    }
    for ref in sorted(plan.nodes):
        if plan.roles[ref] in ("target", "commitment"):
            by_status[_node_status(plan, evidence, ref)].append(ref)
    nodes = set(plan.nodes)
    execution: Any
    withdrawn: list[dict[str, Any]] = []
    absent: list[dict[str, str]] = []
    if state is None:
        execution = UNKNOWN
        unknowns.add(view, "state", "no State snapshot supplied: execution state is UNKNOWN")
    elif state["status"] == STATE_UNAVAILABLE:
        execution = STATE_UNAVAILABLE
        unknowns.add(
            view, "state", "State is unavailable: execution state is UNKNOWN, not 'nothing there'"
        )
    else:
        execution = [
            {
                "state_ref": scope["state_ref"] or UNKNOWN,
                "scope": scope["scope"],
                "object": scope["object"],
                "digest": scope["digest"],
                "status": scope["status"],
                "source_claim_plan_refs": sorted(
                    {
                        ref
                        for item in (*evidence.proofs, *evidence.claims)
                        if scope["state_ref"] and item["source"]["locator"] == scope["state_ref"]
                        for ref in item["subject_refs"]
                        if ref in nodes
                    }
                ),
            }
            for scope in state["scopes"]
        ]
        withdrawn = [item for item in state["changes"] if item["change"] == "withdrawn"]
        absent = state["absent"]
        for item in withdrawn:
            unknowns.add(
                view,
                item["state_ref_before"],
                f"this State scope is withdrawn ({item.get('outcome', UNKNOWN)}): what it "
                "recorded is no longer held, which is not evidence that the work is done",
            )
        if state["status"] == "PARTIAL":
            reasons = "; ".join(state["reasons"])
            unknowns.add(view, "state", f"State snapshot is PARTIAL: {reasons}")
        if any(scope["state_ref"] is None for scope in state["scopes"]):
            unknowns.add(view, "state", "a State scope has no citable locator (state_ref null)")
    unknowns.add(
        view,
        "parked",
        "the Plan graph admits no parked field; parked work and its wake condition are recorded "
        "by planning episodes, not derivable from the revision",
    )
    since: Any = UNKNOWN
    if previous is None:
        unknowns.add(view, "previous", "no previous views supplied: carry-over is UNKNOWN")
    else:
        before = set(previous["basis"].get("node_refs", []))
        focus_before = previous["views"].get("executive_focus")
        was_focus = {item["ref"] for item in focus_before["items"]} if focus_before else set()
        before_state = set(previous["basis"].get("state_refs", []))
        now_state = set(_state_refs(state))
        since = {
            "previous_basis": AS_STATED_BY_PREVIOUS,
            "previous_revision_ref": previous["revision_ref"],
            "nodes": {
                "carried_over": sorted(before & nodes),
                "appeared": sorted(nodes - before),
                "disappeared": sorted(before - nodes),
            },
            "executive_focus": (
                {
                    "carried_over": sorted(was_focus & set(focus)),
                    "appeared": sorted(set(focus) - was_focus),
                    "dropped": sorted(was_focus - set(focus)),
                }
                if focus_before is not None
                else UNKNOWN
            ),
            "state_refs": {
                "carried_over": sorted(before_state & now_state),
                "appeared": sorted(now_state - before_state),
                "disappeared": sorted(before_state - now_state),
            },
        }
    return {
        **plan.cites(),
        "rule": (
            "Targets and commitments by dependency status, supersession from the graph, State "
            "scopes cited by locator as a supplied snapshot file states them (payloads are "
            "never copied, and a file moves no Plan node), and the difference from the "
            "previous views document when one is supplied. That document is a file too: the "
            "difference is shown as stated by it and moves nothing."
        ),
        "revision": {
            "revision_ref": plan.doc["revision_ref"],
            "predecessor_revision_ref": plan.doc.get("predecessor_revision_ref"),
            "lineage": lineage,
        },
        "active": by_status["eligible"],
        "waiting": by_status["waiting"],
        "blocked": by_status["blocked"],
        "parked": UNKNOWN,
        "superseded": [
            {"ref": ref, "superseded_by": rel["source_ref"], "relation_ref": rel["ref"]}
            for ref, rel in sorted(plan.superseded.items())
        ],
        "supersedes_outside_this_revision": [
            {"ref": rel["source_ref"], "supersedes": rel["target_ref"], "relation_ref": rel["ref"]}
            for rel in plan.of("supersedes")
            if rel["target_ref"] not in plan.nodes
        ],
        "execution_state": execution,
        "execution_state_basis": CALLER_FILE if isinstance(execution, list) else UNKNOWN,
        "withdrawn_state_scopes": withdrawn,
        "state_not_found": absent,
        "since_previous": since,
    }


def _strategic_change_impact(
    plan: _Plan,
    evidence: _Evidence,
    state: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    triggers: list[dict[str, Any]],
    closure: dict[str, Any],
    unknowns: _Unknowns,
) -> dict[str, Any]:
    view = "strategic_change_impact"
    if not evidence.proofs:
        unknowns.add(
            view,
            "evidence",
            "no evidence was fetched in-process: changed evidence is UNKNOWN. A supplied file "
            "is a source_claim and seeds no closure",
        )
    else:
        unknowns.add(
            view,
            "earlier_reading",
            "a fetched item the revision already cites is not listed as changed: no trusted "
            "earlier reading exists to compare it with (a previous views document is a file)",
        )
    seeds = {ref for item in triggers for ref in item["subject_refs"] if ref in plan.nodes}
    unresolved = sorted(
        {ref for item in triggers for ref in item["subject_refs"] if ref not in plan.nodes}
        | {item["evidence"]["ref"] for item in triggers if not item["subject_refs"]}
    )
    affected = sorted(affected_closure(plan.relations, seeds) & set(plan.nodes))
    for ref in unresolved:
        unknowns.add(view, ref, "does not resolve to a Plan-owned claim of this revision")
    rules = closure.get("closure_rules")
    declared = isinstance(rules, dict) and rules.get(CLOSURE_ALGORITHM_UNDECLARED) is True
    if not declared:
        unknowns.add(
            view,
            "algorithm",
            "the projected closure schema no longer says the algorithm is undefined: this "
            "consumer-local traversal is UNVERIFIED against whatever it now declares",
        )
    state_changes: list[dict[str, Any]] = []
    state_basis = stated_basis = UNKNOWN
    if state is not None and state["status"] != STATE_UNAVAILABLE:
        state_basis = AS_STATED_BY_STATE
        stated_basis = state["changed_since_basis"]
        digests = {s["state_ref"]: s["digest"] for s in state["scopes"] if s["state_ref"]}
        for change in state["changes"]:
            refs = {change["state_ref_before"], change["state_ref_now"]} - {None}
            state_changes.append(
                {
                    **change,
                    "digest_now": digests.get(change["state_ref_now"], UNKNOWN),
                    "source_claim_plan_refs": sorted(
                        {
                            ref
                            for item in (*evidence.proofs, *evidence.claims)
                            if item["source"]["locator"] in refs
                            for ref in item["subject_refs"]
                            if ref in plan.nodes
                        }
                    ),
                }
            )
        if stated_basis != "SINCE":
            unknowns.add(
                view,
                "state",
                f"the State snapshot states its changed-since basis as {stated_basis}: no "
                "earlier snapshot was compared, so no State change is known",
            )
    stated: list[dict[str, Any]] = [
        {**row, "seeds_closure": False, "about": "file_evidence", "stated_by": CALLER_FILE}
        for row in _changes(plan, evidence.claims, None)
    ]
    if previous is not None:
        for about, items, key in (
            ("fetched_evidence", evidence.proofs, "proof_items"),
            ("file_evidence", evidence.claims, "evidence_items"),
        ):
            stated += [
                {**row, "seeds_closure": False, "about": about, "stated_by": AS_STATED_BY_PREVIOUS}
                for row in _changes(plan, items, previous["basis"].get(key, []))
            ]
    hit = set(affected)
    return {
        **plan.cites(),
        "rule": (
            "Changed evidence that this process fetched seeds the Plan nodes it is about; the "
            "closure adds every node whose justification may depend on a seed: the source of a "
            "depends_on or advances relation into it, and the target of an enables relation "
            "from it or under it. A reconsideration frontier only: it decides nothing and "
            "marks nothing stale. Changed means fetched in this run and not cited by the "
            "revision. Evidence and State read from a file are listed under source_claim and "
            "state_changes and seed nothing; so is every comparison with a previous views "
            "document, which is a file and is shown only as stated by it."
        ),
        "trigger_basis": "revision_evidence_refs" if evidence.proofs else "none",
        "previous_basis": AS_STATED_BY_PREVIOUS if previous is not None else None,
        "trigger_sources": triggers,
        "seed_refs": sorted(seeds),
        "affected_plan_refs": affected,
        "affected": [plan.brief(ref) for ref in affected],
        "conflict_frontier": sorted(
            {
                end
                for rel in plan.of("conflicts_with")
                for end, other in (
                    (rel["source_ref"], rel["target_ref"]),
                    (rel["target_ref"], rel["source_ref"]),
                )
                if other in hit and end not in hit and end in plan.nodes
            }
        ),
        "unresolved_refs": unresolved,
        "source_claim": stated,
        "state_changes": state_changes,
        "state_changes_basis": state_basis,
        "changed_since_basis_as_stated": stated_basis,
        "closure": {
            "plan_ref": plan.doc["plan_ref"],
            "plan_revision_ref": plan.doc["revision_ref"],
            "plan_graph_digest": plan.doc["graph_digest"],
            "closure_digest": "NOT_COMPUTED: no digest coverage rule is declared",
            "algorithm": (
                "consumer_local" if declared else "consumer_local_UNVERIFIED_AGAINST_DECLARATION"
            ),
        },
    }


# --------------------------------------------------------------------------- render


def select_views(views: list[str] | None, mode: dict[str, Any]) -> list[str]:
    """The views to print: the ones named, or every one MODE declares. Refused when unknown."""
    declared = mode_views(mode)
    if views is not None and not (
        isinstance(views, list) and all(isinstance(name, str) for name in views)
    ):
        raise ViewsRefused("VIEW_UNKNOWN: view names must be a list of strings")
    selected = list(views) if views else declared
    unknown_views = sorted(set(selected) - set(VIEW_NAMES))
    if unknown_views:
        raise ViewsRefused(f"VIEW_UNKNOWN: {', '.join(unknown_views)}")
    return selected


def input_reasons(*, evidence: Any = None, state: Any = None, previous: Any = None) -> list[str]:
    """Every reason the supplied files are malformed, named beside a verifier refusal."""
    reasons: list[str] = []
    checks: tuple[tuple[Callable[[Any], Any], Any], ...] = (
        (_check_evidence, evidence),
        (_check_state, state),
        (_check_previous, previous),
    )
    for check, doc in checks:
        if doc is None:
            continue
        try:
            check(doc)
        except ViewsRefused as exc:
            reasons.extend(exc.reasons)
    return reasons


def render(
    result: Any,
    *,
    evidence: Any = None,
    proofs: Any = None,
    state: Any = None,
    previous: Any = None,
    views: list[str] | None = None,
    schemas: dict[str, dict[str, Any]] | None = None,
    mode: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The views document for one verifier result. Pure: reads its arguments, writes nothing.

    *result* is what ``_verified_revision`` returned in this process (a caller-built status,
    revision and admission are refused). *evidence*, *state* and *previous* are caller-supplied
    files: claims that rank nothing, seed nothing and move nothing. *proofs* are evidence items
    this process fetched from their publisher, the only ranking evidence; no caller of this
    module supplies them yet.

    Raises ViewsRefused with every reason, or strategic_plan.ProjectionUnreadable.
    """
    selected = select_views(views, mode if mode is not None else load_mode())
    schemas = schemas or load_schemas()
    reasons: list[str] = []

    def attempt(check: Callable[..., Any], *args: Any) -> Any:
        """One input judged on its own, so every malformed input is named together."""
        try:
            return check(*args)
        except ViewsRefused as exc:
            reasons.extend(exc.reasons)
            return None

    verified = attempt(require_verified, result, schemas)
    kinds = attempt(_vocabulary, schemas["graph"])
    checked = attempt(_check_evidence, evidence) if evidence is not None else ([], [])
    fetched = attempt(_check_proofs, proofs) if proofs is not None else []
    snapshot = attempt(_check_state, state) if state is not None else None
    previous = attempt(_check_previous, previous) if previous is not None else None
    if (
        verified is not None
        and previous is not None
        and previous["plan_ref"] != verified[0]["plan_ref"]
    ):
        reasons.append(
            f"PREVIOUS_VIEWS_OTHER_PLAN: previous views are of {previous['plan_ref']!r}, "
            f"not {verified[0]['plan_ref']!r}"
        )
    if reasons or verified is None or kinds is None or checked is None or fetched is None:
        raise ViewsRefused(*reasons)
    revision, admitted = verified
    plan = _plan(revision, kinds, admitted["plan_reading"])
    found = _Evidence(
        supplied=evidence is not None,
        claims=tuple(checked[0]),
        proofs=tuple(fetched),
        unavailable=tuple(checked[1]),
    )
    unknowns = _Unknowns()
    # Triggers come from this run's fetched evidence against the revision alone. A previous
    # views document is a file: what it says was fetched before never makes or removes one.
    triggers = _changes(plan, found.proofs, None)
    seeds = {ref for item in triggers for ref in item["subject_refs"] if ref in plan.nodes}
    focus = _executive_focus(plan, found, seeds, triggers)
    focus_refs = [item["ref"] for item in focus["items"]]
    computed = {
        "mission_and_goals": _mission_and_goals(plan, unknowns),
        "executive_focus": focus,
        "dependencies_and_unlocks": _dependencies_and_unlocks(
            plan, found, snapshot, schemas["model"], unknowns
        ),
        "evidence_and_readiness": _evidence_and_readiness(plan, found, unknowns),
        "parallel_lanes": _parallel_lanes(plan, found, unknowns),
        "portfolio_continuity": _portfolio_continuity(
            plan, found, snapshot, previous, admitted["lineage"], focus_refs, unknowns
        ),
        "strategic_change_impact": _strategic_change_impact(
            plan, found, snapshot, previous, triggers, schemas["closure"], unknowns
        ),
    }
    basis = {
        "revision_status": VERIFIED,
        "admission_status": VERIFIED,
        "admission_verified": "in_process",
        "manifest_record_id": admitted["manifest_record_id"],
        "evidence": "present" if found.supplied else "absent",
        "evidence_provenance": CALLER_FILE if found.supplied else None,
        "evidence_digest": _digest_or_none(evidence, order_free=True) if found.supplied else None,
        "evidence_items": [_stored(item) for item in found.claims],
        "ranking_evidence": "present" if found.proofs else "absent",
        "proof_items": [_stored(item) for item in found.proofs],
        "state": (
            "absent"
            if snapshot is None
            else STATE_UNAVAILABLE
            if snapshot["status"] == STATE_UNAVAILABLE
            else "present"
        ),
        "state_provenance": CALLER_FILE if snapshot is not None else None,
        "state_digest": (_digest_or_none(state, order_free=True) if snapshot is not None else None),
        "state_refs": _state_refs(snapshot),
        "node_refs": sorted(plan.nodes),
    }
    return {
        "schema": SCHEMA,
        "status": "RENDERED",
        "plan_ref": revision["plan_ref"],
        "revision_ref": revision["revision_ref"],
        "graph_digest": revision["graph_digest"],
        "graph_digest_binding": VERIFIED,
        "plan_reading": copy.deepcopy(admitted["plan_reading"]),
        "basis": basis,
        "views": {name: computed[name] for name in VIEW_NAMES if name in selected},
        "unknowns": unknowns.listing(selected),
        "refreshed_from": _refreshed_from(previous, revision, basis),
        "authority_effect": "none",
        "claim": (
            "Derived, disposable readings of one Plan revision whose admission and graph "
            "digest were verified in this process. Only evidence fetched in-process ranks; a "
            "supplied file is a source_claim. They change nothing in the Plan, rank nothing by "
            "number and confer no Strategic Authority."
        ),
    }


def _refreshed_from(
    previous: dict[str, Any] | None, revision: dict[str, Any], basis: dict[str, Any]
) -> dict[str, Any] | None:
    """Both identities when the previous views were derived from different inputs."""
    if previous is None:
        return None
    before = {
        "revision_ref": previous["revision_ref"],
        "graph_digest": previous["graph_digest"],
        "evidence_digest": previous["basis"].get("evidence_digest"),
        "state_digest": previous["basis"].get("state_digest"),
    }
    now = {
        "revision_ref": revision["revision_ref"],
        "graph_digest": revision["graph_digest"],
        "evidence_digest": basis["evidence_digest"],
        "state_digest": basis["state_digest"],
    }
    changed = sorted(key for key in now if now[key] != before[key])
    if not changed:
        return None
    return {
        "previous": before,
        "previous_basis": AS_STATED_BY_PREVIOUS,
        "current": now,
        "changed": changed,
    }


# --------------------------------------------------------------------------- episodes


def _retrieval_tags(mode: dict[str, Any]) -> dict[str, Any]:
    access = mode.get("plan_access") if isinstance(mode, dict) else None
    key = access.get("retrieval_key") if isinstance(access, dict) else None
    tags = key.get("tags") if isinstance(key, dict) else None
    if (
        not isinstance(key, dict)
        or not isinstance(tags, dict)
        or not _is_text(tags.get("planning_episode"))
        or not _is_text(tags.get("outcome_evidence"))
    ):
        raise ViewsRefused(
            "RETRIEVAL_KEY_UNDECLARED: MODE.yaml plan_access.retrieval_key does not declare the "
            "planning_episode and outcome_evidence tags; this module will not assume them"
        )
    return key


def _episode_validation(doc: Any, schema: dict[str, Any]) -> tuple[str, list[str], str]:
    """``(VALID | UNVALIDATABLE | INVALID, findings, episode_digest_binding)`` of one episode.

    Judged by ``strategic_plan.check_episode`` under the projected episode schema. The binding
    says only that the content recomputes to its own digest under a declared rule: it verifies
    no record and no admission.
    """
    check = strategic_plan.check_episode(doc, schema)
    findings, binding = check["findings"], check["episode_digest_binding"]
    if not findings:
        return "VALID", findings, binding
    if all("is not understood" in item for item in findings):
        # The structural validator cannot judge a declared type: the record is not shown invalid.
        return "UNVALIDATABLE", findings, binding
    return "INVALID", findings, binding


def _content(record: dict[str, Any]) -> Any:
    try:
        return json.loads(record.get("content") or "")
    except (TypeError, ValueError, RecursionError):
        return None


def _listed(value: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [{key: item.get(key) for key in keys} for item in value if isinstance(item, dict)]


def _check_records(records: Any) -> list[dict[str, Any]]:
    """Memory records with every field this module reads typed; refused otherwise."""
    label = "MEMORY_READ_INVALID"
    if not isinstance(records, list):
        raise ViewsRefused(f"{label}: records must be a list of objects")
    findings: list[str] = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        where = f"records[{index}]"
        if not isinstance(record, dict):
            findings.append(f"{where}: must be an object")
            continue
        record_id = record.get("record_id")
        if not _is_text(record_id):
            findings.append(f"{where}.record_id: must be a non-empty string")
        elif record_id in seen:
            findings.append(f"{where}.record_id: duplicate {record_id!r}")
        else:
            seen.add(str(record_id))
        if not _texts(record.get("tags")):
            findings.append(f"{where}.tags: must be a list of strings")
        references = record.get("references")
        if references is not None and not _texts(references):
            findings.append(f"{where}.references: must be a list of strings")
        for field in ("created_at", "status", "original_digest"):
            if record.get(field) is not None and not isinstance(record[field], str):
                findings.append(f"{where}.{field}: must be a string or null")
    if findings:
        raise ViewsRefused(f"{label}: " + "; ".join(findings))
    return records


def episodes(
    bundle: Any, *, mode: dict[str, Any] | None = None, schema: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The Meta-Planner continuity record of one Memory read bundle. Reads only; advisory."""
    key = _retrieval_tags(mode if mode is not None else load_mode())
    episode_tag, outcome_tag = key["tags"]["planning_episode"], key["tags"]["outcome_evidence"]
    if not isinstance(bundle, dict) or bundle.get("schema") != MEMORY_READ_SCHEMA:
        raise ViewsRefused(f"MEMORY_READ_INVALID: not a {MEMORY_READ_SCHEMA} document")
    outcome = bundle.get("outcome")
    if not (isinstance(outcome, str) and outcome in ("RECORDS", "EMPTY")):
        raise ViewsRefused(
            f"MEMORY_READ_{outcome}: the read did not succeed ({bundle.get('error')!r}); this "
            "says nothing about which episodes exist"
        )
    query: dict[str, Any] = bundle["query"] if isinstance(bundle.get("query"), dict) else {}
    for field in ("namespace", "repository"):
        if field in key and query.get(field) != key[field]:
            raise ViewsRefused(
                f"MEMORY_READ_OTHER_KEY: the bundle was read with {field} "
                f"{query.get(field)!r}, not the declared {key[field]!r}"
            )
    records = _check_records(bundle.get("records"))
    schema = schema or strategic_plan.load_schema(EPISODE_SCHEMA)
    complete = bundle.get("complete") is True
    unknowns: list[dict[str, str]] = []
    if not complete:
        unknowns.append(
            {
                "subject": "listing",
                "reason": "the read is not complete: more episodes or outcome evidence may exist",
            }
        )

    def tagged(tag: str) -> list[dict[str, Any]]:
        return sorted(
            (r for r in records if tag in r["tags"]),
            key=lambda r: (r.get("created_at") or "~", r["record_id"]),
        )

    outcomes = [(record, _content(record)) for record in tagged(outcome_tag)]
    matched: set[str] = set()
    listed = []
    for record in tagged(episode_tag):
        content = _content(record)
        verdict, findings, binding = (
            _episode_validation(content, schema)
            if isinstance(content, dict)
            else ("INVALID", ["content is not one JSON object"], strategic_plan.UNVERIFIED)
        )
        doc: dict[str, Any] = content if isinstance(content, dict) else {}
        workspace: dict[str, Any] = (
            doc["workspace"] if isinstance(doc.get("workspace"), dict) else {}
        )
        recommendation: dict[str, Any] = (
            doc["recommendation"] if isinstance(doc.get("recommendation"), dict) else {}
        )
        ref = doc.get("episode_ref") if _is_text(doc.get("episode_ref")) else None
        record_id = record["record_id"]
        later = []
        for found, observed in outcomes:
            if found["record_id"] == record_id:
                continue  # a record carrying both tags never matches itself
            cited = observed.get("evidence") if isinstance(observed, dict) else None
            item: dict[str, Any] = cited if isinstance(cited, dict) else {}
            subjects = item.get("subject_refs")
            by = [
                name
                for name, hit in (
                    ("record_reference", record_id in (found.get("references") or [])),
                    (
                        "subject_ref",
                        ref is not None and isinstance(subjects, list) and ref in subjects,
                    ),
                )
                if hit
            ]
            if by:
                matched.add(found["record_id"])
                later.append(
                    {
                        "record_id": found["record_id"],
                        "matched_by": by,
                        "as_stated": {
                            "evidence_ref": item.get("ref"),
                            "rung": item.get("rung", UNKNOWN),
                            "claim_status": item.get("claim_status", UNKNOWN),
                            "statement": item.get("statement"),
                        },
                    }
                )
        if verdict != "VALID":
            unknowns.append(
                {
                    "subject": record_id,
                    "reason": f"episode record is {verdict}: " + "; ".join(findings),
                }
            )
        listed.append(
            {
                "episode_ref": ref,
                "record": {
                    "record_id": record_id,
                    "original_digest_as_stated": record.get("original_digest"),
                    "created_at_as_stated": record.get("created_at"),
                    "status_as_stated": record.get("state", record.get("status")),
                },
                "validation": verdict,
                "findings": findings,
                "episode_digest_binding": binding,
                # Everything below is the record's own content, repeated and not judged.
                "as_stated": {
                    "plan": {
                        "plan_ref": doc.get("plan_ref"),
                        "plan_revision_ref": doc.get("plan_revision_ref"),
                        "plan_graph_digest": doc.get("plan_graph_digest"),
                    },
                    "episode_digest": doc.get("episode_digest"),
                    "decision_question": workspace.get("decision_question"),
                    "assumptions": _listed(
                        workspace.get("assumptions"), ("ref", "statement", "status")
                    ),
                    "candidate_paths": _listed(
                        workspace.get("candidate_paths"), ("ref", "statement", "disposition")
                    ),
                    "evaluations": _listed(
                        workspace.get("evaluations"), ("ref", "subject_ref", "result")
                    ),
                    "material_unknowns": workspace.get("material_unknowns"),
                    "recommendation": {
                        "outcome": recommendation.get("outcome"),
                        "candidate_path_ref": recommendation.get("candidate_path_ref"),
                    },
                },
                "outcome": "OUTCOME_RECORD_PRESENT" if later else UNKNOWN,
                "outcome_evidence": later,
            }
        )
    return {
        "schema": EPISODES_SCHEMA,
        "status": "RECORD" if listed else "NO_EPISODES",
        "query": {
            "namespace": query.get("namespace"),
            "repository": query.get("repository"),
            "tags": [episode_tag, outcome_tag],
        },
        "complete": complete,
        "order": "Memory created_at, then record_id",
        "episodes": listed,
        "outcome_evidence_matching_no_episode": sorted(
            found["record_id"] for found, _ in outcomes if found["record_id"] not in matched
        ),
        "unknowns": unknowns,
        "consumer": "strategic_plan_metacognitive_reasoner",
        "provenance": AS_STATED_BY_BUNDLE,
        "authority_effect": "none",
        "claim": (
            "A read-only ordering of the planning episodes one bundle file holds and the "
            "outcome evidence that references them. It verifies no record and no admission: "
            "every *_as_stated field and every as_stated object repeats what the file says. "
            "NO_EPISODES proves absence only when complete is true. It analyses nothing, ranks "
            "nothing and changes neither an episode nor the Plan."
        ),
    }


# --------------------------------------------------------------------------- cli


def _read(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested too deeply to decode is unreadable, not a crash.
        raise ViewsRefused(f"UNREADABLE: {label} ({exc.__class__.__name__})") from exc


class UsageParser(argparse.ArgumentParser):
    """A parser whose usage errors exit :data:`USAGE_EXIT`, with no option abbreviations."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(USAGE_EXIT, f"{self.prog}: error: {message}\n")


def given_once(values: list[Any] | None, flag: str) -> list[str]:
    """A refusal when *flag* was given more than once: the last one never wins silently."""
    if values is None or len(values) == 1:
        return []
    return [f"ARGUMENT_REPEATED: {flag} was given {len(values)} times; give it once"]


def main(argv: list[str] | None = None) -> int:
    parser = UsageParser(prog="strategic_views.py")
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("render", help="the seven Planner views of the verified Plan head")
    show.add_argument(
        "--bundle",
        type=Path,
        action="append",
        required=True,
        help="Memory read bundle; admission is verified in-process",
    )
    show.add_argument("--evidence", type=Path, action="append", help="claims only: never ranks")
    show.add_argument("--state", type=Path, action="append", help="State snapshot, cited as stated")
    show.add_argument(
        "--previous", type=Path, action="append", help="previous views, compared as stated"
    )
    show.add_argument("--view", action="append", default=None)
    past = sub.add_parser("episodes", help="read-only episode continuity for the Meta-Planner")
    past.add_argument("--bundle", type=Path, action="append", required=True)
    args = parser.parse_args(argv)
    schema = EPISODES_SCHEMA if args.command == "episodes" else SCHEMA
    try:
        if args.command == "episodes":
            repeated = given_once(args.bundle, "--bundle")
            if repeated:
                raise ViewsRefused(*repeated)
            document = episodes(_read(args.bundle[0], "bundle"))
        else:
            files = {"evidence": args.evidence, "state": args.state, "previous": args.previous}
            repeated = [
                *given_once(args.bundle, "--bundle"),
                *(
                    reason
                    for name, paths in files.items()
                    for reason in given_once(paths, f"--{name}")
                ),
            ]
            if repeated:
                raise ViewsRefused(*repeated)
            optional = {
                name: _read(paths[0], name) if paths else None for name, paths in files.items()
            }
            mode = load_mode()
            select_views(args.view, mode)
            try:
                verified = _verified_revision(args.bundle[0], MODE_PATH)
            except ViewsRefused as exc:
                raise ViewsRefused(*exc.reasons, *input_reasons(**optional)) from exc
            document = render(verified, views=args.view, mode=mode, **optional)
    except ViewsRefused as exc:
        refusal = {"schema": schema, "status": "REFUSED", "reasons": exc.reasons}
        print(json.dumps({**refusal, "authority_effect": "none"}, indent=2, sort_keys=True))
        return 1
    except strategic_plan.ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    except RecursionError:
        # A document nested too deeply to walk is malformed input, not a crash.
        refusal = {
            "schema": schema,
            "status": "REFUSED",
            "reasons": ["UNREADABLE: nested too deep"],
        }
        print(json.dumps({**refusal, "authority_effect": "none"}, indent=2, sort_keys=True))
        return 1
    print(json.dumps(document, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
