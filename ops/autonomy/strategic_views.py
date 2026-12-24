#!/usr/bin/env python3
"""The seven Planner views, computed from one verified Plan revision (campaign SPA-01, PR-4).

``governance/planner-mode/MODE.yaml`` ``views`` names exactly seven mode-local views and
``behavioral_scope.may`` lets the mode derive them "from plan relations and current evidence".
``render`` computes them. Every view derives from ONE verified Strategic Plan revision (the
``l9.strategic-plan-retrieval/v1`` document of ``strategic_plan.py retrieve-verify``) plus,
when supplied, one evidence bundle (``l9.planner-evidence/v1``) and one State snapshot
(``l9.planner-state-snapshot/v1``). No view has a store of its own, nothing is written, and the
same inputs give byte-identical output (everything is sorted; no clock is read).

Semantics stay owned by Quantum-L9/.github. The four node kinds and five relations are read at
run time from the projected ``strategic_plan_graph_schema``; a projection that no longer
declares exactly those is refused (``GRAPH_VOCABULARY_DRIFT``). The view list is read from MODE
and refused when it is not exactly the seven computed here (``MODE_VIEWS_DRIFT``).

Refusals (status ``REFUSED``, every reason named, no views):

- the retrieval status is not ``VERIFIED``. ``PROVEN_ABSENT`` is reported as
  ``NO_AUTHORITATIVE_PLAN``: there is no authoritative Plan, never an empty-looking one. A bare
  revision file or a revision candidate is not retrieval evidence;
- the revision inside it is not ``STRUCTURE_VALID`` or its identity differs from the document's;
- an evidence bundle, State snapshot or previous views document that is malformed.

How each view is derived (the rule is also stated inside the view):

- ``mission_and_goals``: goal nodes, each with the target nodes whose ``advances`` relation
  points at it. The mission root is the one goal that advances no other local goal; when the
  graph has several, they are listed as top-level goals and no root is invented.
- ``executive_focus``: at most three items, ordered by structural class only, never by a number
  (MODE ``must_not: invent_numerical_priority_weights``; ``references/priority.md`` forbids
  counting graph edges as benefit): commitments, then targets other nodes depend on that have no
  unmet dependency of their own and no observed evidence yet, then targets whose evidence
  changed. Inside a class the order is by ref and is reported as a tie.
- ``dependencies_and_unlocks``: per node its ``depends_on`` (each satisfied by observed evidence,
  unsatisfied, contested or UNKNOWN) and what it ``enables``; blocked and waiting items with
  owner and wake trigger where the State snapshot or the graph provides them, else UNKNOWN.
- ``evidence_and_readiness``: per target the highest rung its observed evidence proves, by the
  rung names the evidence bundle carries. Ordinal, tied to this revision, never a number.
- ``parallel_lanes``: connected components of the dependency relation among eligible targets;
  lanes joined by ``conflicts_with`` are alternatives, never parallel work.
- ``portfolio_continuity``: active, waiting, blocked and superseded nodes, the State scopes cited
  by locator, and what carried over, appeared or disappeared since ``--previous``.
- ``strategic_change_impact``: the affected strategic closure of the changed evidence.

Fail-closed seams, each opened by a declaration and not by a code change here:

- ``closure_digest`` is not computed: Quantum-L9/.github declares no digest coverage rule.
- The closure traversal is consumer-local: the projected ``affected_strategic_closure_schema``
  says ``closure_algorithm_is_not_defined_by_this_schema``. ``affected_closure`` is one small
  pure function so it can be replaced by ``strategic_reconcile.py``'s once both have merged.
- ``episodes`` needs MODE ``plan_access.retrieval_key`` and refuses without it.

``episodes`` prints the read-only continuity record the Meta-Planner mode needs
(``governance/meta-planner-mode/MODE.yaml`` ``analysis_scope.inputs``): the planning episodes
of one Memory read bundle (``l9.strategic-plan-memory-read/v1``) in order, each with the Plan
revision it bound, its decision question, assumptions, candidate paths and dispositions,
evaluations, material Unknowns, recommendation outcome and the later outcome-evidence records
that reference it. A reference is matched exactly, never by text; with none the outcome is
``UNKNOWN``. An invalid or unvalidatable record is kept and marked, never dropped. It is not a
second reasoning engine and it mutates nothing.

Every document printed here carries ``authority_effect: "none"``.

Usage: strategic_views.py render --revision VERIFIED_REVISION.json [--evidence EVIDENCE.json]
           [--state STATE_SNAPSHOT.json] [--previous PREVIOUS_VIEWS.json] [--view NAME ...]
       strategic_views.py episodes --bundle MEMORY_READ.json
Exit codes: 0 rendered, 1 refused, 2 a bound projection is unreadable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - interpreter without PyYAML
    print(json.dumps({"status": "REFUSED", "reasons": ["INTERPRETER_UNRESOLVED: PyYAML"]}))
    sys.exit(1)

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MODE_PATH = REPO / "governance/planner-mode/MODE.yaml"

SCHEMA = "l9.planner-views/v1"
EPISODES_SCHEMA = "l9.planner-episode-continuity/v1"
RETRIEVAL_SCHEMA = "l9.strategic-plan-retrieval/v1"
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

PLAN_MODEL = "strategic_plan_model"
CLOSURE_SCHEMA = "affected_strategic_closure_schema"
EPISODE_SCHEMA = "strategic_planning_episode_schema"
ENABLES_RULE = "material_causal_enables_claims_remain_attributable_to_a_strategic_hypothesis"
CLOSURE_ALGORITHM_UNDECLARED = "closure_algorithm_is_not_defined_by_this_schema"

SATISFIED = "satisfied_by_evidence"
UNSATISFIED = "unsatisfied"
CONTESTED = "contested"


class ViewsRefused(Exception):
    """No views can be derived; ``reasons`` names every reason."""

    def __init__(self, *reasons: str) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


def canonical_json(value: Any) -> str:
    """The org ``canonical_json`` form."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def semantic_digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _payload(name: str, root: Path | None = None) -> dict[str, Any]:
    """The ``payload`` of one projected source that is not a schema definition."""
    path = (root or strategic_plan.PROJECTIONS) / f"{name}.projection.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))["payload"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise strategic_plan.ProjectionUnreadable(f"{path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise strategic_plan.ProjectionUnreadable(f"{path}: payload is not an object")
    return payload


def load_schemas() -> dict[str, dict[str, Any]]:
    """Every projected source the views read, from the bound Plan Keeper context."""
    return {
        "graph": strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        "candidate": strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
        "model": _payload(PLAN_MODEL),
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
    declared = mode.get("views")
    if (
        not isinstance(declared, list)
        or len(declared) != len(VIEW_NAMES)
        or sorted(str(item) for item in declared) != sorted(VIEW_NAMES)
    ):
        raise ViewsRefused(
            f"MODE_VIEWS_DRIFT: MODE.yaml views is {declared!r}; this module computes exactly "
            f"{list(VIEW_NAMES)}"
        )
    return [str(item) for item in declared]


def _vocabulary(graph: dict[str, Any]) -> dict[str, str]:
    """Role -> the node kind string the projected graph schema declares for it."""
    try:
        kinds = graph["properties"]["nodes"]["items"]["fields"]["kind"]["enum"]
        relations = graph["properties"]["relations"]["items"]["fields"]["relation"]["enum"]
    except (KeyError, TypeError) as exc:
        raise ViewsRefused(f"GRAPH_VOCABULARY_UNDECLARED: {exc!r}") from exc
    by_role: dict[str, str] = {}
    for role in ROLES:
        hits = [k for k in kinds if isinstance(k, str) and (k == role or k.endswith("_" + role))]
        if len(hits) != 1:
            raise ViewsRefused(f"GRAPH_VOCABULARY_DRIFT: no single node kind for {role!r}: {kinds}")
        by_role[role] = hits[0]
    if len(kinds) != len(ROLES) or sorted(relations) != sorted(RELATIONS):
        raise ViewsRefused(
            f"GRAPH_VOCABULARY_DRIFT: the projection declares kinds {kinds} and relations "
            f"{relations}; the views are defined over four kinds and {list(RELATIONS)}"
        )
    return by_role


# --------------------------------------------------------------------------- inputs


@dataclass(frozen=True)
class _Plan:
    doc: dict[str, Any]
    nodes: dict[str, dict[str, Any]]
    roles: dict[str, str]
    relations: tuple[dict[str, Any], ...]
    superseded: dict[str, dict[str, Any]]

    def of(self, relation: str) -> list[dict[str, Any]]:
        return [rel for rel in self.relations if rel["relation"] == relation]

    def by_role(self, role: str) -> list[str]:
        return sorted(ref for ref, found in self.roles.items() if found == role)

    def brief(self, ref: str) -> dict[str, Any]:
        node = self.nodes[ref]
        return {"ref": ref, "kind": node["kind"], "statement": node["statement"]}


def _plan(revision: dict[str, Any], kinds: dict[str, str]) -> _Plan:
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
    )


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _verified_revision(retrieval: Any, schemas: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The revision of a VERIFIED retrieval document; refused otherwise."""
    if not isinstance(retrieval, dict) or retrieval.get("schema") != RETRIEVAL_SCHEMA:
        raise ViewsRefused(
            f"RETRIEVAL_DOCUMENT_INVALID: views are derived only from a {RETRIEVAL_SCHEMA} "
            "document (strategic_plan.py retrieve-verify); a bare revision or a revision "
            "candidate is not retrieval evidence"
        )
    status = retrieval.get("status")
    if status == "PROVEN_ABSENT":
        raise ViewsRefused(
            "NO_AUTHORITATIVE_PLAN: retrieval proved absence (an empty, complete listing). "
            "There is no authoritative Plan, so there are no views; this is not an empty Plan"
        )
    if status != "VERIFIED":
        raise ViewsRefused(
            f"REVISION_NOT_VERIFIED: retrieval status is {status!r}; views are derived only "
            "from a VERIFIED revision, and an unverified retrieval says nothing about the Plan"
        )
    revision = retrieval.get("revision")
    verdict = strategic_plan.check_graph(revision, schemas["graph"], schemas["candidate"])
    if verdict["status"] != "STRUCTURE_VALID" or not isinstance(revision, dict):
        raise ViewsRefused("REVISION_INVALID: " + "; ".join(verdict["findings"]))
    mismatched = [
        key
        for key in ("plan_ref", "revision_ref", "graph_digest")
        if retrieval.get(key) != revision.get(key)
    ]
    if mismatched:
        raise ViewsRefused(
            "RETRIEVAL_IDENTITY_MISMATCH: the document and its revision disagree on "
            + ", ".join(mismatched)
        )
    return revision


def _check_evidence(doc: Any) -> list[dict[str, Any]]:
    """The items of a well-formed evidence bundle, sorted by ref; refused otherwise."""
    findings: list[str] = []
    if not isinstance(doc, dict) or doc.get("schema") != EVIDENCE_SCHEMA:
        raise ViewsRefused(f"EVIDENCE_INVALID: not a {EVIDENCE_SCHEMA} document")
    items = doc.get("items")
    if not isinstance(items, list):
        raise ViewsRefused("EVIDENCE_INVALID: items must be a list")
    if not isinstance(doc.get("unavailable_sources", []), list):
        findings.append("unavailable_sources must be a list")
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
        subjects = item.get("subject_refs")
        if not isinstance(subjects, list) or not all(_is_text(ref) for ref in subjects):
            findings.append(f"{where}.subject_refs: must be a list of references")
        if item.get("rung") not in (*RUNGS, UNKNOWN):
            findings.append(f"{where}.rung: {item.get('rung')!r} is not a known rung")
        if item.get("claim_status") not in CLAIMS:
            findings.append(f"{where}.claim_status: {item.get('claim_status')!r} is not known")
    if findings:
        raise ViewsRefused("EVIDENCE_INVALID: " + "; ".join(findings))
    return sorted(items, key=lambda item: str(item["ref"]))


def _check_state(doc: Any) -> list[dict[str, Any]]:
    """The scopes of a well-formed State snapshot, sorted; refused otherwise."""
    if not isinstance(doc, dict) or doc.get("schema") != STATE_SCHEMA:
        raise ViewsRefused(f"STATE_SNAPSHOT_INVALID: not a {STATE_SCHEMA} document")
    if doc.get("status") not in ("OK", "PARTIAL", STATE_UNAVAILABLE):
        raise ViewsRefused(f"STATE_SNAPSHOT_INVALID: status {doc.get('status')!r} is not known")
    scopes = doc.get("scopes", [])
    changed = doc.get("changed_since", [])
    if (
        not isinstance(scopes, list)
        or not all(isinstance(item, dict) for item in scopes)
        or not isinstance(changed, list)
        or not all(isinstance(item, dict) for item in changed)
    ):
        raise ViewsRefused("STATE_SNAPSHOT_INVALID: scopes and changed_since must list objects")
    if not all(_is_text(pair.get("state_ref_now")) for pair in changed):
        raise ViewsRefused("STATE_SNAPSHOT_INVALID: every changed_since names state_ref_now")
    return sorted(scopes, key=lambda item: (str(item.get("state_ref")), str(item.get("scope"))))


def _check_previous(doc: Any, plan_ref: str) -> dict[str, Any]:
    if (
        not isinstance(doc, dict)
        or doc.get("schema") != SCHEMA
        or doc.get("status") != "RENDERED"
        or not isinstance(doc.get("basis"), dict)
        or not isinstance(doc.get("views"), dict)
    ):
        raise ViewsRefused(f"PREVIOUS_VIEWS_INVALID: not a rendered {SCHEMA} document")
    if doc.get("plan_ref") != plan_ref:
        raise ViewsRefused(
            f"PREVIOUS_VIEWS_OTHER_PLAN: previous views are of {doc.get('plan_ref')!r}, "
            f"not {plan_ref!r}"
        )
    return doc


@dataclass(frozen=True)
class _Evidence:
    present: bool
    items: tuple[dict[str, Any], ...]

    def linked(self, plan: _Plan, ref: str) -> list[dict[str, Any]]:
        """Items about *ref*: it is a subject, or the node itself cites the item."""
        cited = set(plan.nodes.get(ref, {}).get("evidence_refs") or [])
        return [item for item in self.items if ref in item["subject_refs"] or item["ref"] in cited]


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
    """The highest rung observed evidence proves for *ref*. Ordinal; never a number."""
    cited = sorted(plan.nodes.get(ref, {}).get("evidence_refs") or [])
    if not evidence.present:
        return {
            "readiness": UNKNOWN,
            "evidence_refs": [],
            "rungs_evidenced": {},
            "hypothesized_refs": [],
            "contradicted_by": [],
            "unresolved_evidence_refs": cited,
        }
    linked = evidence.linked(plan, ref)
    known = {item["ref"] for item in evidence.items}
    proven: dict[str, list[str]] = {}
    for item in linked:
        if item["claim_status"] == "observed" and item["rung"] in RUNGS:
            proven.setdefault(item["rung"], []).append(item["ref"])
    top = max(proven, key=RUNGS.index) if proven else UNKNOWN
    return {
        "readiness": top,
        "evidence_refs": proven.get(top, []),
        "rungs_evidenced": {rung: proven[rung] for rung in RUNGS if rung in proven},
        "hypothesized_refs": [i["ref"] for i in linked if i["claim_status"] == "hypothesized"],
        "contradicted_by": [i["ref"] for i in linked if i["claim_status"] == "contradicted"],
        "unresolved_evidence_refs": [ref for ref in cited if ref not in known],
    }


def _evidence_state(plan: _Plan, evidence: _Evidence, ref: str) -> str:
    """Whether observed evidence satisfies *ref*. No rung is a pass mark: none is declared."""
    if not evidence.present:
        return UNKNOWN
    found = _readiness(plan, evidence, ref)
    if found["readiness"] != UNKNOWN:
        return CONTESTED if found["contradicted_by"] else SATISFIED
    if ref not in plan.nodes and not found["contradicted_by"]:
        # reference_rules.unresolved_external_reference_result: unknown.
        return UNKNOWN
    return UNSATISFIED


def _node_status(plan: _Plan, evidence: _Evidence, ref: str) -> str:
    """superseded | blocked | waiting | eligible, from the node's own ``depends_on``."""
    if ref in plan.superseded:
        return "superseded"
    states = [
        _evidence_state(plan, evidence, rel["target_ref"])
        for rel in plan.of("depends_on")
        if rel["source_ref"] == ref
    ]
    if any(state in (UNSATISFIED, CONTESTED) for state in states):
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


def _triggers(
    plan: _Plan,
    evidence: _Evidence,
    state: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    unknowns: _Unknowns,
) -> tuple[str, list[dict[str, Any]]]:
    """The changed inputs: evidence against ``--previous`` (else against the revision), State."""
    view = "strategic_change_impact"
    triggers: list[dict[str, Any]] = []
    before = None
    if previous is not None and isinstance(previous["basis"].get("evidence_items"), list):
        before = {
            item["ref"]: item for item in previous["basis"]["evidence_items"] if "ref" in item
        }
    if not evidence.present:
        unknowns.add(view, "evidence", "no evidence bundle supplied: changed evidence is UNKNOWN")
        basis = "none"
    elif before is not None:
        basis = "previous_views"
        for item in evidence.items:
            old = before.get(item["ref"])
            if old is None or old.get("digest") != item["digest"]:
                change = "added" if old is None else "digest_changed"
                triggers.append(_trigger(item["ref"], item["digest"], change, item["subject_refs"]))
        current = {item["ref"] for item in evidence.items}
        for ref in sorted(set(before) - current):
            old = before[ref]
            triggers.append(
                _trigger(ref, old.get("digest", UNKNOWN), "withdrawn", old.get("subject_refs", []))
            )
    else:
        basis = "revision_evidence_refs"
        cited = {ref for node in plan.nodes.values() for ref in node.get("evidence_refs") or []}
        for item in evidence.items:
            if item["ref"] not in cited:
                triggers.append(
                    _trigger(
                        item["ref"], item["digest"], "not_cited_by_revision", item["subject_refs"]
                    )
                )
        unknowns.add(
            view,
            "evidence",
            "no previous views supplied: evidence the revision already cites cannot be "
            "compared with an earlier reading",
        )
    if state is not None and state.get("status") != STATE_UNAVAILABLE:
        digests = {scope.get("state_ref"): scope.get("digest") for scope in state["scopes"]}
        for pair in sorted(
            state.get("changed_since", []), key=lambda item: str(item.get("state_ref_now"))
        ):
            now, was = pair.get("state_ref_now"), pair.get("state_ref_before")
            subjects = sorted(
                {
                    ref
                    for item in evidence.items
                    if item["source"]["locator"] in (now, was)
                    for ref in item["subject_refs"]
                }
            )
            digest = digests.get(now)
            triggers.append(
                _trigger(
                    str(now), digest if isinstance(digest, str) else UNKNOWN, "state", subjects
                )
            )
            triggers[-1]["state_ref_before"] = was
    return basis, sorted(triggers, key=lambda item: (item["ref"], item["change"]))


def _trigger(ref: str, digest: str, change: str, subjects: list[str]) -> dict[str, Any]:
    return {"ref": ref, "digest": digest, "change": change, "subject_refs": sorted(subjects)}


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
    candidates: list[tuple[str, str, str]] = []
    for ref in plan.by_role("commitment"):
        if ref in plan.superseded:
            continue
        toward = sorted(rel["target_ref"] for rel in advances if rel["source_ref"] == ref)
        reason = "strategic commitment: a path chosen for pursuit under Strategic Authority"
        candidates.append(
            ("commitment", ref, reason + (f"; advances {', '.join(toward)}" if toward else ""))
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
                    f"{', '.join(dependents)} depend on it, it has no unmet dependency of its "
                    "own and no observed evidence satisfies it yet",
                )
            )
    for ref in targets:
        if ref in seeds:
            sources = sorted(t["ref"] for t in triggers if ref in t["subject_refs"])
            candidates.append(
                ("changed_evidence", ref, "its evidence changed: " + ", ".join(sources))
            )
    order = ("commitment", "unblocking_prerequisite", "changed_evidence")
    ranked: list[tuple[str, str, str]] = []
    for rule_class in order:
        for item in sorted(c for c in candidates if c[0] == rule_class):
            if item[1] not in {found[1] for found in ranked}:
                ranked.append(item)
    shown = ranked[:FOCUS_LIMIT]
    cut = ranked[FOCUS_LIMIT:]
    tied = {item[0] for item in shown} & {item[0] for item in cut}
    return {
        "rule": (
            "At most three items, ordered by structural class only: strategic commitments, "
            "then targets that other nodes depend on with no unmet dependency of their own and "
            "no observed evidence yet, then targets whose evidence changed. No number ranks "
            "them; inside a class the order is by ref and is reported as a tie."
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
                "tie_broken_by_ref": rule_class in tied,
            }
            for rule_class, ref, reason in shown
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


def _owners(plan: _Plan, evidence: _Evidence, state: dict[str, Any] | None) -> dict[str, Any]:
    """Node ref -> the blocker owner a State scope names for it, where one does."""
    found: dict[str, Any] = {}
    if state is None or state.get("status") == STATE_UNAVAILABLE:
        return found
    for scope in state["scopes"]:
        summary = scope.get("summary")
        blocker = summary.get("blocker") if isinstance(summary, dict) else None
        owner = blocker.get("owner") if isinstance(blocker, dict) else None
        if not _is_text(owner) or not _is_text(scope.get("state_ref")):
            continue
        for item in evidence.items:
            if item["source"]["locator"] == scope["state_ref"]:
                for ref in item["subject_refs"]:
                    if ref in plan.nodes:
                        found.setdefault(ref, {"owner": owner, "owner_source": scope["state_ref"]})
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
    owners = _owners(plan, evidence, state)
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
        if needs or unlocks or required_by:
            nodes.append(
                {
                    "ref": ref,
                    "kind": plan.nodes[ref]["kind"],
                    "status": _node_status(plan, evidence, ref),
                    "depends_on": needs,
                    "enables": unlocks,
                    "required_by": required_by,
                }
            )
        status = _node_status(plan, evidence, ref)
        if status not in ("blocked", "waiting"):
            continue
        unmet = sorted(n["target_ref"] for n in needs if n["state"] in (UNSATISFIED, CONTESTED))
        unknown = sorted(n["target_ref"] for n in needs if n["state"] == UNKNOWN)
        owner = owners.get(ref)
        if owner is None:
            unknowns.add(
                view, ref, "owner UNKNOWN: neither the graph nor the State snapshot names one"
            )
        for found in unknown:
            unknowns.add(view, ref, f"dependency {found} has no evidence to judge it by")
        entry = {
            **plan.brief(ref),
            "unmet_dependencies": unmet,
            "unknown_dependencies": unknown,
            "owner": owner["owner"] if owner else UNKNOWN,
            "owner_source": owner["owner_source"] if owner else UNKNOWN,
            "wake_trigger": {
                "kind": "dependency_evidence",
                "refs": unmet + unknown,
                "meaning": "observed evidence for these dependencies",
            },
        }
        (blocked if status == "blocked" else waiting).append(entry)
    untraced = _untraced_enables(plan, model)
    for item in untraced:
        unknowns.add(view, item["relation_ref"], "untraced enables: " + item["reason"])
    return {
        "rule": (
            "A dependency is satisfied_by_evidence when observed evidence proves any rung for "
            "it, contested when evidence also contradicts it, unsatisfied when the supplied "
            "bundle has none, UNKNOWN without a bundle or for an external reference. No rung "
            "is a pass mark: none is declared, so the rung reached is shown beside the state."
        ),
        "nodes": nodes,
        "blocked": blocked,
        "waiting": waiting,
        "untraced_enables": untraced,
    }


def _untraced_enables(plan: _Plan, model: dict[str, Any]) -> list[dict[str, Any]]:
    """``enables`` relations not attributable to a current Strategic Hypothesis node."""
    if not (model.get("relation_rules") or {}).get(ENABLES_RULE):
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
    plan: _Plan, evidence: _Evidence, evidence_doc: dict[str, Any] | None, unknowns: _Unknowns
) -> dict[str, Any]:
    view = "evidence_and_readiness"
    if not evidence.present:
        unknowns.add(view, "evidence", "no evidence bundle supplied: every readiness is UNKNOWN")
    unavailable = sorted(
        (
            {"kind": str(item.get("kind")), "reason": str(item.get("reason"))}
            for item in (evidence_doc or {}).get("unavailable_sources", [])
            if isinstance(item, dict)
        ),
        key=lambda item: (item["kind"], item["reason"]),
    )
    for item in unavailable:
        unknowns.add(view, item["kind"], f"evidence source unavailable: {item['reason']}")

    def entry(ref: str) -> dict[str, Any]:
        found = {"ref": ref, "kind": plan.nodes[ref]["kind"], **_readiness(plan, evidence, ref)}
        if found["readiness"] == UNKNOWN and evidence.present:
            unknowns.add(view, ref, "no observed evidence proves a rung for it")
        for missing in found["unresolved_evidence_refs"]:
            unknowns.add(view, ref, f"cited evidence {missing} is not in the supplied evidence")
        return found

    targets = [entry(ref) for ref in plan.by_role("target")]
    others = [
        entry(ref)
        for ref in sorted(plan.nodes)
        if plan.roles[ref] != "target" and (evidence.linked(plan, ref) if evidence.present else [])
    ]
    subjects = {ref for item in evidence.items for ref in item["subject_refs"]}
    return {
        "rule": (
            "Per target, the highest rung that observed evidence about it proves, with the "
            "evidence refs. Ordinal and tied to this revision; never a percentage or a number. "
            "Hypothesized evidence proves no rung; contradicting evidence is listed beside it."
        ),
        "ladder": list(RUNGS),
        "revision_ref": plan.doc["revision_ref"],
        "targets": targets,
        "other_nodes": others,
        "evidence_about_no_plan_node": [
            item["ref"]
            for item in evidence.items
            if not any(ref in plan.nodes for ref in item["subject_refs"])
        ],
        "external_subject_refs": sorted(ref for ref in subjects if ref not in plan.nodes),
        "unavailable_sources": unavailable,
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
    eligible = [ref for ref, found in status.items() if found == "eligible"]
    reach = {ref: upstream(ref) for ref in eligible}
    lane_of = {ref: ref for ref in eligible}

    def lead(ref: str) -> str:
        while lane_of[ref] != ref:
            ref = lane_of[ref]
        return ref

    for first in eligible:
        for second in eligible:
            if first < second and (second in reach[first] or first in reach[second]):
                low, high = sorted((lead(first), lead(second)))
                lane_of[high] = low
    lanes: dict[str, list[str]] = {}
    for ref in eligible:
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
    return {
        "rule": (
            "Eligible targets (not superseded, no unsatisfied or UNKNOWN dependency) grouped "
            "into connected components of the dependency relation (depends_on, and enables "
            "read from target to source, followed through any node). Two lanes joined by "
            "conflicts_with are alternatives, never parallel work; the Plan does not say which."
        ),
        "lanes": [
            {
                "lane": lane,
                "targets": sorted(members),
                "goals": sorted(
                    {
                        rel["target_ref"]
                        for rel in advances
                        if rel["source_ref"] in members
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
            for lane, members in sorted(lanes.items())
        ],
        "parallel_now": [lane for lane in sorted(lanes) if lane not in conflicted],
        "alternatives": alternatives,
        "conflicts_within_a_lane": within,
        "conflicts_outside_lanes": outside,
        "not_in_lanes": [
            {"ref": ref, "status": found}
            for ref, found in sorted(status.items())
            if found != "eligible"
        ],
    }


def _portfolio_continuity(
    plan: _Plan,
    evidence: _Evidence,
    state: dict[str, Any] | None,
    previous: dict[str, Any] | None,
    lineage: Any,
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
    if state is None:
        execution = UNKNOWN
        unknowns.add(view, "state", "no State snapshot supplied: execution state is UNKNOWN")
    elif state.get("status") == STATE_UNAVAILABLE:
        execution = STATE_UNAVAILABLE
        unknowns.add(
            view, "state", "State is unavailable: execution state is UNKNOWN, not 'nothing there'"
        )
    else:
        execution = []
        for scope in state["scopes"]:
            summary = scope.get("summary") if isinstance(scope.get("summary"), dict) else {}
            label = next(
                (summary[key] for key in ("status", "state") if _is_text(summary.get(key))),
                UNKNOWN,
            )
            execution.append(
                {
                    "state_ref": scope.get("state_ref") or UNKNOWN,
                    "scope": str(scope.get("scope")),
                    "object": str(scope.get("object")),
                    "digest": scope.get("digest") if _is_text(scope.get("digest")) else UNKNOWN,
                    "status": label,
                    "plan_refs": sorted(
                        {
                            ref
                            for item in evidence.items
                            if _is_text(scope.get("state_ref"))
                            and item["source"]["locator"] == scope["state_ref"]
                            for ref in item["subject_refs"]
                            if ref in nodes
                        }
                    ),
                }
            )
        if state.get("status") == "PARTIAL":
            reasons = "; ".join(str(item) for item in state.get("reasons") or [])
            unknowns.add(view, "state", f"State snapshot is PARTIAL: {reasons}")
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
        before = set(previous["basis"].get("node_refs") or [])
        was_focus = [
            item.get("ref")
            for item in (previous["views"].get("executive_focus") or {}).get("items", [])
            if isinstance(item, dict)
        ]
        before_state = set(previous["basis"].get("state_refs") or [])
        now_state = set(_state_refs(state))
        since = {
            "previous_revision_ref": previous.get("revision_ref"),
            "nodes": {
                "carried_over": sorted(before & nodes),
                "appeared": sorted(nodes - before),
                "disappeared": sorted(before - nodes),
            },
            "executive_focus": (
                {
                    "carried_over": sorted(set(was_focus) & set(focus)),
                    "appeared": sorted(set(focus) - set(was_focus)),
                    "dropped": sorted(set(was_focus) - set(focus)),
                }
                if "executive_focus" in previous["views"]
                else UNKNOWN
            ),
            "state_refs": {
                "carried_over": sorted(before_state & now_state),
                "appeared": sorted(now_state - before_state),
                "disappeared": sorted(before_state - now_state),
            },
        }
    return {
        "rule": (
            "Targets and commitments by dependency status, supersession from the graph, State "
            "scopes cited by locator (payloads are never copied), and the difference from the "
            "previous views document when one is supplied."
        ),
        "revision": {
            "revision_ref": plan.doc["revision_ref"],
            "predecessor_revision_ref": plan.doc.get("predecessor_revision_ref"),
            "lineage": [
                str(item.get("revision_ref")) for item in lineage or [] if isinstance(item, dict)
            ],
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
        "since_previous": since,
    }


def _state_refs(state: dict[str, Any] | None) -> list[str]:
    if state is None or state.get("status") == STATE_UNAVAILABLE:
        return []
    return sorted(str(s["state_ref"]) for s in state["scopes"] if _is_text(s.get("state_ref")))


def _strategic_change_impact(
    plan: _Plan,
    basis: str,
    triggers: list[dict[str, Any]],
    closure: dict[str, Any],
    unknowns: _Unknowns,
) -> dict[str, Any]:
    view = "strategic_change_impact"
    seeds = {ref for item in triggers for ref in item["subject_refs"] if ref in plan.nodes}
    unresolved = sorted(
        {ref for item in triggers for ref in item["subject_refs"] if ref not in plan.nodes}
        | {item["ref"] for item in triggers if not item["subject_refs"]}
    )
    affected = sorted(affected_closure(plan.relations, seeds) & set(plan.nodes))
    for ref in unresolved:
        unknowns.add(view, ref, "does not resolve to a Plan-owned claim of this revision")
    for item in triggers:
        if item["digest"] == UNKNOWN:
            unknowns.add(view, item["ref"], "the changed input's digest is UNKNOWN")
    declared = (closure.get("closure_rules") or {}).get(CLOSURE_ALGORITHM_UNDECLARED) is True
    if not declared:
        unknowns.add(
            view,
            "algorithm",
            "the projected closure schema no longer says the algorithm is undefined: this "
            "consumer-local traversal is UNVERIFIED against whatever it now declares",
        )
    hit = set(affected)
    return {
        "rule": (
            "Changed evidence seeds the Plan nodes it is about; the closure adds every node "
            "whose justification may depend on a seed: the source of a depends_on or advances "
            "relation into it, and the target of an enables relation from it or under it. A "
            "reconsideration frontier only: it decides nothing and marks nothing stale."
        ),
        "trigger_basis": basis,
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


def render(
    retrieval: Any,
    evidence: Any = None,
    state: Any = None,
    previous: Any = None,
    views: list[str] | None = None,
    *,
    schemas: dict[str, dict[str, Any]] | None = None,
    mode: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The views document for one VERIFIED retrieval. Pure: reads its arguments, writes nothing.

    Raises ViewsRefused with every reason, or strategic_plan.ProjectionUnreadable.
    """
    declared = mode_views(mode if mode is not None else load_mode())
    selected = list(views) if views else declared
    unknown_views = sorted(set(selected) - set(VIEW_NAMES))
    if unknown_views:
        raise ViewsRefused(f"VIEW_UNKNOWN: {', '.join(unknown_views)}")
    schemas = schemas or load_schemas()
    revision = _verified_revision(retrieval, schemas)
    plan = _plan(revision, _vocabulary(schemas["graph"]))
    found = _Evidence(
        present=evidence is not None,
        items=tuple(_check_evidence(evidence)) if evidence is not None else (),
    )
    state_digest = None
    if state is not None:
        scopes = _check_state(state)
        state_digest = semantic_digest(state)
        state = {**state, "scopes": scopes}
    if previous is not None:
        previous = _check_previous(previous, revision["plan_ref"])
    unknowns = _Unknowns()
    basis_name, triggers = _triggers(plan, found, state, previous, unknowns)
    seeds = {ref for item in triggers for ref in item["subject_refs"] if ref in plan.nodes}
    focus = _executive_focus(plan, found, seeds, triggers)
    focus_refs = [item["ref"] for item in focus["items"]]
    computed = {
        "mission_and_goals": _mission_and_goals(plan, unknowns),
        "executive_focus": focus,
        "dependencies_and_unlocks": _dependencies_and_unlocks(
            plan, found, state, schemas["model"], unknowns
        ),
        "evidence_and_readiness": _evidence_and_readiness(plan, found, evidence, unknowns),
        "parallel_lanes": _parallel_lanes(plan, found, unknowns),
        "portfolio_continuity": _portfolio_continuity(
            plan, found, state, previous, retrieval.get("lineage"), focus_refs, unknowns
        ),
        "strategic_change_impact": _strategic_change_impact(
            plan, basis_name, triggers, schemas["closure"], unknowns
        ),
    }
    admission = retrieval.get("admission")
    basis = {
        "revision_status": retrieval["status"],
        "admission_status": admission.get("status") if isinstance(admission, dict) else UNKNOWN,
        "evidence": "present" if evidence is not None else "absent",
        "evidence_digest": semantic_digest(evidence) if evidence is not None else None,
        "evidence_items": [
            {"ref": i["ref"], "digest": i["digest"], "subject_refs": sorted(i["subject_refs"])}
            for i in found.items
        ],
        "state": (
            "absent"
            if state is None
            else STATE_UNAVAILABLE
            if state.get("status") == STATE_UNAVAILABLE
            else "present"
        ),
        "state_digest": state_digest,
        "state_refs": _state_refs(state),
        "node_refs": sorted(plan.nodes),
    }
    document: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "RENDERED",
        "plan_ref": revision["plan_ref"],
        "revision_ref": revision["revision_ref"],
        "graph_digest": revision["graph_digest"],
        "graph_digest_binding": retrieval.get("graph_digest_binding", "UNVERIFIED"),
        "basis": basis,
        "views": {name: computed[name] for name in VIEW_NAMES if name in selected},
        "unknowns": unknowns.listing(selected),
        "refreshed_from": _refreshed_from(previous, revision, basis),
        "authority_effect": "none",
        "claim": (
            "Derived, disposable readings of one verified Plan revision and the supplied "
            "evidence and State snapshot. They change nothing in the Plan, rank nothing by "
            "number and confer no Strategic Authority."
        ),
    }
    return document


def _refreshed_from(
    previous: dict[str, Any] | None, revision: dict[str, Any], basis: dict[str, Any]
) -> dict[str, Any] | None:
    """Both identities when the previous views were derived from different inputs."""
    if previous is None:
        return None
    before = {
        "revision_ref": previous.get("revision_ref"),
        "graph_digest": previous.get("graph_digest"),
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
    return {"previous": before, "current": now, "changed": changed}


# --------------------------------------------------------------------------- episodes


def _retrieval_tags(mode: dict[str, Any]) -> dict[str, Any]:
    key = (mode.get("plan_access") or {}).get("retrieval_key")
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


def _episode_validation(doc: Any, schema: dict[str, Any]) -> tuple[str, list[str]]:
    """VALID | UNVALIDATABLE | INVALID under the projected episode schema."""
    findings: list[str] = []
    spec = {"fields": schema["properties"], "required": schema.get("required", [])}
    strategic_plan._check_record("episode", doc, spec, findings)
    if not findings:
        return "VALID", findings
    if all("is not understood" in item for item in findings):
        # The structural validator cannot judge a declared type: the record is not shown invalid.
        return "UNVALIDATABLE", findings
    return "INVALID", findings


def _content(record: dict[str, Any]) -> Any:
    try:
        return json.loads(record.get("content") or "")
    except (TypeError, ValueError, RecursionError):
        return None


def _listed(value: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [{key: item.get(key) for key in keys} for item in value if isinstance(item, dict)]


def episodes(
    bundle: Any, *, mode: dict[str, Any] | None = None, schema: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The Meta-Planner continuity record of one Memory read bundle. Reads only; advisory."""
    key = _retrieval_tags(mode if mode is not None else load_mode())
    episode_tag, outcome_tag = key["tags"]["planning_episode"], key["tags"]["outcome_evidence"]
    if not isinstance(bundle, dict) or bundle.get("schema") != MEMORY_READ_SCHEMA:
        raise ViewsRefused(f"MEMORY_READ_INVALID: not a {MEMORY_READ_SCHEMA} document")
    outcome = bundle.get("outcome")
    if outcome not in ("RECORDS", "EMPTY"):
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
    records = bundle.get("records")
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise ViewsRefused("MEMORY_READ_INVALID: records must be a list of objects")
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
            (r for r in records if tag in (r.get("tags") or [])),
            key=lambda r: (str(r.get("created_at") or "~"), str(r.get("record_id"))),
        )

    outcomes = [(record, _content(record)) for record in tagged(outcome_tag)]
    matched: set[str] = set()
    listed = []
    for record in tagged(episode_tag):
        content = _content(record)
        verdict, findings = (
            _episode_validation(content, schema)
            if isinstance(content, dict)
            else ("INVALID", ["content is not one JSON object"])
        )
        doc: dict[str, Any] = content if isinstance(content, dict) else {}
        workspace: dict[str, Any] = (
            doc["workspace"] if isinstance(doc.get("workspace"), dict) else {}
        )
        recommendation: dict[str, Any] = (
            doc["recommendation"] if isinstance(doc.get("recommendation"), dict) else {}
        )
        ref = doc.get("episode_ref") if _is_text(doc.get("episode_ref")) else None
        later = []
        for found, observed in outcomes:
            cited = observed.get("evidence") if isinstance(observed, dict) else None
            item: dict[str, Any] = cited if isinstance(cited, dict) else {}
            record_id = record.get("record_id")
            by = [
                name
                for name, hit in (
                    (
                        "record_reference",
                        record_id is not None and record_id in (found.get("references") or []),
                    ),
                    ("subject_ref", ref is not None and ref in (item.get("subject_refs") or [])),
                )
                if hit
            ]
            if by:
                matched.add(str(found.get("record_id")))
                later.append(
                    {
                        "record_id": found.get("record_id"),
                        "matched_by": by,
                        "evidence_ref": item.get("ref"),
                        "rung": item.get("rung", UNKNOWN),
                        "claim_status": item.get("claim_status", UNKNOWN),
                        "statement": item.get("statement"),
                    }
                )
        if verdict != "VALID":
            unknowns.append(
                {
                    "subject": str(record.get("record_id")),
                    "reason": f"episode record is {verdict}: " + "; ".join(findings),
                }
            )
        listed.append(
            {
                "episode_ref": ref,
                "record": {
                    "record_id": record.get("record_id"),
                    "original_digest": record.get("original_digest"),
                    "created_at": record.get("created_at"),
                    "status": record.get("status"),
                },
                "validation": verdict,
                "findings": findings,
                "plan": {
                    "plan_ref": doc.get("plan_ref"),
                    "plan_revision_ref": doc.get("plan_revision_ref"),
                    "plan_graph_digest": doc.get("plan_graph_digest"),
                },
                "episode_digest": doc.get("episode_digest"),
                "episode_digest_binding": "UNVERIFIED",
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
                "outcome": "RECORDED" if later else UNKNOWN,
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
            str(found.get("record_id"))
            for found, _ in outcomes
            if str(found.get("record_id")) not in matched
        ),
        "unknowns": unknowns,
        "consumer": "strategic_plan_metacognitive_reasoner",
        "authority_effect": "none",
        "claim": (
            "A read-only ordering of recorded planning episodes and the outcome evidence that "
            "references them. NO_EPISODES proves absence only when complete is true. It analyses "
            "nothing, ranks nothing and changes neither an episode nor the Plan."
        ),
    }


# --------------------------------------------------------------------------- cli


def _read(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        # RecursionError: JSON nested too deeply to decode is unreadable, not a crash.
        raise ViewsRefused(f"UNREADABLE: {label} ({exc.__class__.__name__})") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_views.py")
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("render", help="the seven Planner views of one verified revision")
    show.add_argument("--revision", type=Path, required=True)
    show.add_argument("--evidence", type=Path, default=None)
    show.add_argument("--state", type=Path, default=None)
    show.add_argument("--previous", type=Path, default=None)
    show.add_argument("--view", action="append", default=None)
    past = sub.add_parser("episodes", help="read-only episode continuity for the Meta-Planner")
    past.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "episodes":
            document = episodes(_read(args.bundle, "bundle"))
        else:
            optional = {
                name: _read(path, name) if path is not None else None
                for name, path in (
                    ("evidence", args.evidence),
                    ("state", args.state),
                    ("previous", args.previous),
                )
            }
            document = render(_read(args.revision, "revision"), views=args.view, **optional)
    except ViewsRefused as exc:
        refusal = {"schema": SCHEMA, "status": "REFUSED", "reasons": exc.reasons}
        if args.command == "episodes":
            refusal["schema"] = EPISODES_SCHEMA
        print(json.dumps({**refusal, "authority_effect": "none"}, indent=2, sort_keys=True))
        return 1
    except strategic_plan.ProjectionUnreadable as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    print(json.dumps(document, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
