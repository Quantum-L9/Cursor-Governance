#!/usr/bin/env python3
"""Evidence-driven Plan reconciliation: verified outcomes in, nothing authoritative out (FP-1 S6).

FP-1 outcome 6 (MC-A330, MC-A359). Evidence flows upward; authority does not
(founder-promotion 07:87). The reconciliation record is the
``l9.strategic-planning-episode/v1`` of ``strategic_planning_episode_schema``, projected into
``generated/governance/strategic_planning_context``: non-authoritative, ``authority_effect:
none``, and a ``propose_revision`` outcome still needs a separate revision candidate
(``strategic_plan.py candidate``), which never self-admits.

Every subcommand reads files the caller names and prints one JSON document. None opens the
network, and none writes a Plan, Memory or State. Every document says ``authority_effect: none``.
Rules are read from the bound projection and ``governance/planner-mode/MODE.yaml`` at run time.

**What is verified, and what cannot be.** Each input is a local file expected to be the
unmodified output of the tool named for it. This module verifies: a trigger's refs and digest
against the evidence record beside them; a Command Center snapshot's ``digest`` and
``integrity`` by the service's own rule; that a retrieval document says ``VERIFIED`` with a
verified graph digest binding and admission and agrees with the revision it carries; a
closure's digest under the declared rule and its binding to the episode's revision; and that
the Current Meta View is an entry of the workspace's own consumption receipt whose digests
equal the committed composed view that entry names. It cannot verify that a file was written
by the tool it claims to come from (none is signed), that a merged pull request, State revision
or Command Center record still stands at its source, that the consumption receipt was written
in this session, or the authority and intent refs of an inaugural episode, which no admitted
Plan carries yet.

``trigger`` turns one merged pull request, as returned by
``GET /repos/{owner}/{repo}/pulls/{number}``, into a ``trigger_sources`` item. It refuses a PR
that is not merged or lacks a full merge or head SHA. The item's ``digest`` is the sha256 of the
exact ``evidence`` record printed beside it (sorted keys, compact separators), so anyone can
reproduce it from those bytes.

``evidence`` builds the ``l9.planner-evidence/v1`` bundle from the existing readers' outputs:
accepted ``trigger`` files, a ``planner_state.py`` snapshot, the Executive Intelligence Brief
index (through ``ops/scripts/intelligence_index.py``) and Command Center snapshots. An item's
rung goes only as far as its source proves:

- a merged pull request proves ``implemented``;
- a Command Center ``health.deployments`` row whose l9-deploy run concluded ``success`` proves
  ``deployed``; an ``exec.conformance`` receipt row with verdict ``pass``, grade ``canonical``
  and Conformance's own verification proves ``qualified`` (``CC_RUNG_PROOFS``);
- nothing any reader here consumes proves ``operational``, ``consumed`` or
  ``demonstrated_value``. Those rungs are unreachable today and stay ``UNKNOWN``.

A Command Center document is used only when its digest and integrity recompute. That is the
full snapshot (``GET /api/snapshot``). The ``make cc-export`` hand-off carries the snapshot's
digest without the fields that digest covers, so it cannot be checked and is recorded as
``EXPORT_UNVERIFIABLE``. State records and briefs are written by agents and never raise a rung;
a State item carries its locator and a fixed statement, never State payload text. A source that
could not be read is listed in ``unavailable_sources``; it is never dropped. ``persistable`` is
the bundle without any statement: refs, digests, sources, rungs and claim statuses only.

``closure`` derives the Affected Strategic Closure (``affected_strategic_closure_schema``) of
one verified Plan revision for one set of triggers. The projection declares that it does not
define the closure algorithm, so the reachability used here is mode-local and is named in the
document's provenance. ``newly_eligible``, ``superseded`` and ``possibly_unnecessary`` are
derived from it and are not authoritative.

``classify`` labels one proposed item ADVANCE, PARK or ESCALATE by the definitions and the
``promotion_rule`` of MODE.yaml ``scope_discipline``. The labels are mode-local, never Plan node
kinds, and there is no score. A missing input is a refusal that names it.

``episode`` assembles a planning episode. Each refusal depends on its own input:

- ``NO_TRIGGER_SOURCES``: no supplied file is a valid ``trigger`` output.
- ``PLAN_REVISION_ABSENT``: no ``l9.strategic-plan-retrieval/v1`` document with status
  ``VERIFIED`` was supplied. A ``PROVEN_ABSENT`` one clears it only when the projection declares
  the inaugural case (Foundation obligation F-1, ``INAUGURAL_EPISODE_RULE``); the episode then
  binds the absent revision the graph schema declares.
- ``META_VIEW_SOURCE_UNDECLARED``: ``current_meta_view`` is required and the projection declares
  no source for it (F-3, ``META_VIEW_RULES``). Declared, the value is the composition profile
  ref and composition digest of one composed projection listed in the workspace's consumption
  receipt (``planner_mode.py consume``) and equal to the committed view that entry names;
  otherwise ``META_VIEW_NOT_RESOLVED``. There is no absent value.
- ``EPISODE_DIGEST_RULE_UNDECLARED``: ``episode_digest`` is required and the projection does not
  declare which content it binds (F-2, ``EPISODE_DIGEST_RULE``); this module will not invent
  that rule (L9-UNKNOWN-001).

On the projection bound today the last two always apply, so ``episode`` still refuses.

Usage: strategic_reconcile.py trigger --repo OWNER/NAME --evidence PR.json
       strategic_reconcile.py evidence [--trigger T.json ...] [--state SNAPSHOT.json]
           [--cc-snapshot SNAPSHOT.json ...] [--intel-index INDEX.json | --no-intel]
       strategic_reconcile.py closure --revision RETRIEVAL.json --evidence BUNDLE.json
           --satisfied-at RUNG [--affects TRIGGER_REF=PLAN_REF ...] [--trigger-ref REF ...]
           [--closure-ref REF] [--accept-recorded-admission]
       strategic_reconcile.py classify --file ITEM.json [--revision RETRIEVAL.json]
           [--accept-recorded-admission]
       strategic_reconcile.py episode --trigger TRIGGER.json [--revision RETRIEVAL.json]
           [--reasoning R.json] [--workspace DIR [--meta-view-ref REF]]
           [--evidence BUNDLE.json] [--state SNAPSHOT.json] [--closure CLOSURE.json]
           [--inaugural HEADER.json] [--accept-recorded-admission]
Exit codes: 0 recorded, built, derived, classified or assembled; 1 refused or rejected; 2 the
bound projection or MODE.yaml is unreadable; 3 closure derived but its digest is unbound.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import strategic_plan  # noqa: E402

SHA = re.compile(r"^[0-9a-f]{40}$")
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class Refused(Exception):
    """A reconciliation input cannot be accepted; the message names why."""


def _canonical(record: dict[str, Any]) -> bytes:
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")


def trigger_source(pull: Any, repo: str) -> dict[str, Any]:
    """One ``trigger_sources`` item for a merged PR, plus the evidence record it digests."""
    if not REPO_NAME.match(repo or ""):
        raise Refused(f"REPO_INVALID: {repo!r}")
    if not isinstance(pull, dict):
        raise Refused("EVIDENCE_NOT_AN_OBJECT")
    if pull.get("merged") is not True:
        raise Refused("NOT_MERGED: only a merged outcome is verified evidence")
    number = pull.get("number")
    merge_sha = pull.get("merge_commit_sha")
    head_sha = (pull.get("head") or {}).get("sha") if isinstance(pull.get("head"), dict) else None
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise Refused("PR_NUMBER_INVALID")
    if not (isinstance(merge_sha, str) and SHA.match(merge_sha)):
        raise Refused("MERGE_SHA_INVALID")
    if not (isinstance(head_sha, str) and SHA.match(head_sha)):
        raise Refused("HEAD_SHA_INVALID")
    evidence = {
        "repository": repo,
        "pull_request": number,
        "merged": True,
        "merged_at": pull.get("merged_at"),
        "head_sha": head_sha,
        "merge_commit_sha": merge_sha,
        "base_ref": (pull.get("base") or {}).get("ref")
        if isinstance(pull.get("base"), dict)
        else None,
    }
    return {
        "trigger_source": {
            "ref": f"pr:{repo}#{number}@{head_sha}",
            "change_ref": f"commit:{repo}@{merge_sha}",
            "digest": "sha256:" + hashlib.sha256(_canonical(evidence)).hexdigest(),
        },
        "evidence": evidence,
        "claim": (
            "The pull request was reported merged with these SHAs by the source it was read "
            "from. This is evidence for a planning episode; it changes no Plan and grants no "
            "authority."
        ),
    }


def trigger_is_valid(candidate: Any) -> bool:
    """True only for a ``trigger`` output whose refs and digest reproduce from its evidence.

    A file is counted as an accepted trigger source only when it has the shape ``trigger``
    prints (``trigger_source.{ref,change_ref,digest}`` and ``evidence``), its evidence is a
    merged PR with full SHAs, and the digest, ref and change_ref recompute from that evidence.
    Anything else is not evidence and is not counted (L9-UNKNOWN-001).
    """
    if not isinstance(candidate, dict):
        return False
    source = candidate.get("trigger_source")
    evidence = candidate.get("evidence")
    if not isinstance(source, dict) or not isinstance(evidence, dict):
        return False
    repo = evidence.get("repository")
    number = evidence.get("pull_request")
    head_sha = evidence.get("head_sha")
    merge_sha = evidence.get("merge_commit_sha")
    if not (isinstance(repo, str) and REPO_NAME.match(repo)):
        return False
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        return False
    if evidence.get("merged") is not True:
        return False
    if not (isinstance(head_sha, str) and SHA.match(head_sha)):
        return False
    if not (isinstance(merge_sha, str) and SHA.match(merge_sha)):
        return False
    return (
        source.get("ref") == f"pr:{repo}#{number}@{head_sha}"
        and source.get("change_ref") == f"commit:{repo}@{merge_sha}"
        and source.get("digest") == "sha256:" + hashlib.sha256(_canonical(evidence)).hexdigest()
    )


# --------------------------------------------------------------------------- shared seams

REPO = Path(__file__).resolve().parents[2]
EPISODE_SCHEMA = "strategic_planning_episode_schema"
CLOSURE_SCHEMA = "affected_strategic_closure_schema"
MODE_PATH = REPO / "governance/planner-mode/MODE.yaml"

EVIDENCE_SCHEMA_ID = "l9.planner-evidence/v1"
RETRIEVAL_SCHEMA_ID = "l9.strategic-plan-retrieval/v1"
STATE_SNAPSHOT_SCHEMA_ID = "l9.planner-state-snapshot/v1"
CLOSURE_RESULT_SCHEMA_ID = "l9.planner-closure/v1"
CLASSIFICATION_SCHEMA_ID = "l9.planner-scope-classification/v1"
ASSEMBLY_SCHEMA_ID = "l9.strategic-planning-episode-assembly/v1"

#: The Foundation rule ids below are proposed in Quantum-L9/.github and are not in the projection
#: bound today. Each is looked up in the projected schema at run time and acts only when it is
#: there; until then the named refusal stands. None is restated as behaviour here beyond the
#: one line its own id says.
SEMANTIC_RULES_KEY = "semantic_rules"

#: F-2 (digest coverage): an entry of ``payload.semantic_rules`` of the schema that owns the
#: digest field (strategic_planning_episode_schema, affected_strategic_closure_schema). The
#: digest is the semantic_digest of the document without that one field.
EPISODE_DIGEST_RULE = (
    "episode_digest_is_semantic_digest_of_this_document_without_its_episode_digest_field"
)
CLOSURE_DIGEST_RULE = (
    "closure_digest_is_semantic_digest_of_this_document_without_its_closure_digest_field"
)

#: F-1 (initialization): an entry of strategic_planning_episode_schema ``semantic_rules``. With
#: it, an episode over a lineage with no admitted revision binds the absent revision, whose
#: ``revision_ref`` and ``graph_digest`` are read from strategic_plan_graph_schema
#: ``payload.revision_rules.absent_revision``, never written here.
INAUGURAL_EPISODE_RULE = (
    "episode_over_plan_lineage_without_admitted_revision_binds_absent_revision_as_"
    "plan_revision_ref_and_plan_graph_digest"
)
REVISION_RULES_KEY = "revision_rules"
ABSENT_REVISION_KEY = "absent_revision"

#: F-3 (Current Meta View source): all three are entries of strategic_planning_episode_schema
#: ``semantic_rules``. The value is one composed projection's composition profile ref and
#: composition digest. There is no value for "no Meta View".
META_VIEW_RULES = (
    "current_meta_view_ref_is_the_composition_profile_ref_of_one_composed_projection_and_"
    "its_digest_is_that_composition_digest",
    "current_meta_view_is_never_a_strategic_plan_metacognitive_analysis_and_requires_no_"
    "metacognitive_reasoner",
    "episode_without_one_resolvable_composed_projection_as_current_meta_view_is_not_expressible",
)
#: Where a composed projection (l9.composed-projection/v1) carries the two values, and the
#: receipt ``planner_mode.py consume`` writes for the views a session actually read.
COMPOSITION_PROFILE_KEY = "composition_profile"
COMPOSITION_DIGEST_KEY = "composition_digest"
CONSUMPTION_SCHEMA_ID = "l9.planner-mode-consumption/v1"


def canonical_json(value: Any) -> str:
    """The org ``canonical_json`` (projection_engine_contract binding_conventions)."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def semantic_digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def load_projection(name: str) -> dict[str, Any]:
    """The payload of one bound schema projection. The one loader every subcommand uses."""
    return strategic_plan.load_schema(name)


def schema_findings(doc: Any, schema: Mapping[str, Any], label: str) -> list[str]:
    """Every way ``doc`` departs from a projected schema. Observational: repairs nothing.

    This is this module's one dependency on ``strategic_plan``'s value checker. Until that
    checker understands ``semantic_ref_or_null`` and ``unknown_list`` (both used by the episode
    schema) an episode document is reported with those two types "not understood" and is
    therefore never reported valid.
    """
    if not isinstance(doc, dict):
        return [f"{label}: must be a JSON object"]
    findings: list[str] = []
    properties = schema["properties"]
    for key in schema.get("required", []):
        if key not in doc:
            findings.append(f"{label}: missing required {key!r}")
    for key, value in doc.items():
        if key not in properties:
            findings.append(f"{label}: {key!r} is not a declared field")
            continue
        strategic_plan._check_value(key, value, properties[key], findings)
    return findings


def rule_declared(schema: Mapping[str, Any], *rule_ids: str) -> bool:
    """Does the projected schema's ``semantic_rules`` carry every one of ``rule_ids``?"""
    rules = schema.get(SEMANTIC_RULES_KEY)
    return isinstance(rules, list) and all(rule in rules for rule in rule_ids)


def bound_digest(doc: Mapping[str, Any], field: str) -> str:
    """The semantic_digest of ``doc`` without ``field`` (the F-2 rules' one meaning)."""
    return semantic_digest({key: value for key, value in doc.items() if key != field})


def _is_ref(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and bool(strategic_plan.DIGEST.match(value))


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _refs(value: Any) -> list[str]:
    return [item for item in value if _is_ref(item)] if isinstance(value, list) else []


def _short(value: Any, limit: int = 240) -> str:
    text = " ".join(str(value).split()) if value is not None else ""
    return text if len(text) <= limit else text[: limit - 1] + "…"


#: Admission statuses of a retrieval document. ``RECORDED`` (the manifest cites an operator
#: instruction this retrieval did not resolve) counts only when the caller says so.
ADMISSION_VERIFIED = "VERIFIED"
ADMISSION_RECORDED = "RECORDED"


def verified_revision(
    retrieval: Any, *, accept_recorded_admission: bool = False
) -> tuple[dict[str, Any] | None, str]:
    """``(graph, "")`` for a retrieval document that shows an admitted revision, else why not.

    The document is ``strategic_plan.py retrieve-verify``'s output. Its own verdicts are read,
    not re-derived: status ``VERIFIED``, graph digest binding ``VERIFIED``, admission
    ``VERIFIED`` (or ``RECORDED`` with ``accept_recorded_admission``), and the plan ref,
    revision ref and graph digest it states must be those of the revision it carries.
    """
    if retrieval is None:
        return None, "no retrieval document was supplied"
    if not isinstance(retrieval, dict) or retrieval.get("schema") != RETRIEVAL_SCHEMA_ID:
        return None, f"the supplied document is not a {RETRIEVAL_SCHEMA_ID}"
    if retrieval.get("status") != "VERIFIED":
        return None, f"retrieval status is {retrieval.get('status')!r}, not 'VERIFIED'"
    if retrieval.get("authority_effect") != "none":
        return None, "the retrieval document does not say authority_effect: none"
    if retrieval.get("graph_digest_binding") != "VERIFIED":
        return None, (
            f"graph_digest_binding is {retrieval.get('graph_digest_binding')!r}: the graph "
            "digest is not shown to bind the revision content"
        )
    admission = retrieval.get("admission")
    admitted = admission.get("status") if isinstance(admission, dict) else None
    if admitted == ADMISSION_RECORDED and not accept_recorded_admission:
        return None, (
            "admission is RECORDED, not re-verified; verify it or pass --accept-recorded-admission"
        )
    if admitted not in (ADMISSION_VERIFIED, ADMISSION_RECORDED):
        return None, f"admission status is {admitted!r}"
    graph = retrieval.get("revision")
    if not isinstance(graph, dict):
        return None, "the retrieval document carries no revision"
    for field in ("plan_ref", "revision_ref", "graph_digest"):
        if not _is_ref(retrieval.get(field)) or retrieval.get(field) != graph.get(field):
            return None, f"retrieval {field} does not match the revision it carries"
    return graph, ""


# --------------------------------------------------------------------------- evidence

#: The rung names of the shared campaign interface (l9.planner-evidence/v1), lowest first.
#: Foundation declares no readiness ladder (generated/governance/domain_evidence_provenance
#: carries none), so these are interface names, not admitted vocabulary.
RUNGS = ("implemented", "qualified", "deployed", "operational", "consumed", "demonstrated_value")
UNKNOWN_RUNG = "UNKNOWN"
CLAIM_STATUSES = ("observed", "hypothesized", "contradicted")
PERSISTABLE_EVIDENCE_SCHEMA_ID = "l9.planner-evidence-record/v1"

MERGED_PR = "merged_pull_request"
STATE_REVISION = "state_revision"
INTEL_BRIEF = "executive_intelligence_brief"
CC_SNAPSHOT = "command_center_snapshot"
CC_OBSERVATION = "command_center_observation"
CC_RECORD = "command_center_record"
#: l9-command-center snapshot.py SCHEMA_ID and export_brief.py:27.
CC_SNAPSHOT_ID = "l9.command-center-snapshot.v1"
CC_EXPORT_ID = "l9.command-center-export.v1"
INTEL_MODULE = REPO / "ops/scripts/intelligence_index.py"

#: Command Center observation state (model.py:21-27) -> claim status. ``unavailable`` is a
#: source that could not be read, and ``not_applicable`` says nothing: neither is an item.
_CC_CLAIM = {
    "available": "observed",
    "conflicting": "contradicted",
    "stale": "hypothesized",
    "partial": "hypothesized",
}

#: consumer-contract.yaml scope_ref prefix -> what a State record is about. Read from the
#: locator's own scope and object id (identity), never from the record's payload.
_STATE_SCOPES = (
    ("l9.cto.campaign/", "campaign"),
    ("l9.session/", "session"),
    ("l9.cto.repo/", "repo"),
)


def _item(
    ref: str,
    digest: str,
    kind: str,
    locator: str,
    statement: str,
    *,
    subject_refs: Sequence[str] = (),
    rung: str = UNKNOWN_RUNG,
    claim_status: str = "observed",
) -> dict[str, Any]:
    return {
        "ref": ref,
        "digest": digest,
        "source": {"kind": kind, "locator": locator},
        "subject_refs": sorted(set(subject_refs)),
        "rung": rung,
        "claim_status": claim_status,
        "statement": _short(statement),
    }


def _trigger_item(trigger: Mapping[str, Any]) -> dict[str, Any]:
    source, evidence = trigger["trigger_source"], trigger["evidence"]
    repo, number = evidence["repository"], evidence["pull_request"]
    return _item(
        source["ref"],
        source["digest"],
        MERGED_PR,
        source["change_ref"],
        f"Pull request {repo}#{number} was reported merged as {evidence['merge_commit_sha']} "
        f"(head {evidence['head_sha']}).",
        subject_refs=[f"repo:{repo}"],
        # A merged pull request proves that the change is in the base branch, and no more.
        rung="implemented",
    )


def _state_subjects(scope: str, object_id: str) -> list[str]:
    for prefix, subject in _STATE_SCOPES:
        if scope.startswith(prefix):
            name = scope.removeprefix(prefix)
            refs = [f"{subject}:{name}"]
            if subject == "campaign" and object_id.startswith("lane."):
                refs.append(f"lane:{name}/{object_id.removeprefix('lane.')}")
            return refs
    return []


def _state_statement(kind: str, summary: Mapping[str, Any]) -> str:
    """A fixed sentence about one State record. No payload text: only its kind and yes/no facts."""
    if kind == "lane":
        blocked = isinstance(summary.get("blocker"), dict)
        return f"State holds a lane record; it reports {'a' if blocked else 'no'} blocker."
    if kind == "campaign":
        decisions = summary.get("decisions")
        pending = decisions.get("pending") if isinstance(decisions, dict) else None
        waiting = isinstance(pending, int) and pending > 0
        return f"State holds a campaign record with {'' if waiting else 'no '}pending decisions."
    if kind == "ledger":
        count = summary.get("open_count")
        open_items = isinstance(count, int) and count > 0
        return f"State holds a ledger record with {'open' if open_items else 'no open'} items."
    if kind == "session":
        return "State holds a session record."
    if kind == "reservations":
        count = summary.get("reservation_count")
        live = isinstance(count, int) and count > 0
        return (
            f"State holds a reservations record with {'live' if live else 'no live'} reservations."
        )
    return "State holds this revision; its kind is not one the Planner summarises."


def _state_items(snapshot: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    if not isinstance(snapshot, dict) or snapshot.get("schema") != STATE_SNAPSHOT_SCHEMA_ID:
        return [], [
            {"kind": "state", "reason": f"NOT_A_STATE_SNAPSHOT: {STATE_SNAPSHOT_SCHEMA_ID}"}
        ]
    unavailable: list[dict[str, str]] = []
    if snapshot.get("status") != "OK":
        count = len(snapshot.get("reasons") or [])
        unavailable.append(
            {
                "kind": "state",
                "reason": f"{snapshot.get('status')}: {count} reason(s) in the snapshot",
            }
        )
    for row in _dicts(snapshot.get("absent")):
        if row.get("outcome") != "NOT_FOUND":
            unavailable.append(
                {
                    "kind": STATE_REVISION,
                    "locator": f"{row.get('scope')}|{row.get('object')}",
                    "reason": f"{row.get('outcome')}: {row.get('detail')}",
                }
            )
    items: list[dict[str, Any]] = []
    for scope in _dicts(snapshot.get("scopes")):
        locator, digest = scope.get("state_ref"), scope.get("digest")
        if not _is_ref(locator) or not isinstance(digest, str):
            unavailable.append(
                {
                    "kind": STATE_REVISION,
                    "locator": f"{scope.get('scope')}|{scope.get('object')}",
                    "reason": "STATE_REF_UNCITABLE",
                }
            )
            continue
        summary = scope.get("summary")
        # State is execution status written by agents. An item cites the revision and says
        # what kind of record it is; State's payload stays in State (Memory complements
        # State and never mirrors it), and nothing here raises a rung.
        items.append(
            _item(
                str(locator),
                f"sha256:{digest}",
                STATE_REVISION,
                str(locator),
                _state_statement(
                    str(scope.get("kind")), summary if isinstance(summary, dict) else {}
                ),
                subject_refs=_state_subjects(str(scope.get("scope")), str(scope.get("object"))),
            )
        )
    return items, unavailable


def _intel_reader() -> Any:
    spec = importlib.util.spec_from_file_location("l9_intelligence_index", INTEL_MODULE)
    if spec is None or spec.loader is None:
        raise ImportError(str(INTEL_MODULE))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _intel_items(index_path: Path | None) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    try:
        reader = _intel_reader()
        path = index_path if index_path is not None else REPO / reader.INDEX_REL
        index = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(index, dict) or index.get("schema") != reader.SCHEMA:
            raise ValueError("schema")
        rows = reader.latest(index)
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        return [], [{"kind": INTEL_BRIEF, "reason": f"INDEX_UNREADABLE: {exc.__class__.__name__}"}]
    items: list[dict[str, Any]] = []
    for row in _dicts(rows):
        locator = f"{row.get('path')}@{row.get('blob_sha')}"
        # A brief is advisory, non-admitted prose: a hypothesis to check, never a rung.
        items.append(
            _item(
                f"intel:{locator}",
                semantic_digest(row),
                INTEL_BRIEF,
                locator,
                f"{row.get('kind')} of {row.get('date')}: {len(row.get('sections') or [])} "
                f"section(s), {len(row.get('findings') or [])} finding(s), finding ids "
                f"{row.get('finding_ids')}.",
                claim_status="hypothesized",
            )
        )
        for finding in _dicts(row.get("findings")):
            items.append(
                _item(
                    f"intel-finding:{finding.get('id')}@{row.get('blob_sha')}",
                    semantic_digest(finding),
                    INTEL_BRIEF,
                    locator,
                    f"[{finding.get('classification')}] {finding.get('summary')}",
                    claim_status="hypothesized",
                )
            )
    return items, []


def cc_snapshot_sealed(snapshot: Mapping[str, Any]) -> bool:
    """Do ``digest`` and ``integrity`` recompute by the service's own rule?

    l9-command-center ``snapshot.py:71-85``: ``digest`` is the sha256 of the canonical JSON
    (``:65-68``: sorted keys, compact separators, UTF-8) of the snapshot without ``digest``,
    ``generated_at`` and ``integrity``; ``integrity`` is the same over everything but itself.
    """
    try:
        content = {
            k: v for k, v in snapshot.items() if k not in ("digest", "generated_at", "integrity")
        }
        envelope = {k: v for k, v in snapshot.items() if k != "integrity"}
        return snapshot.get("digest") == semantic_digest(content) and snapshot.get(
            "integrity"
        ) == semantic_digest(envelope)
    except (TypeError, ValueError):
        return False


def _deployment_record(row: Mapping[str, Any]) -> dict[str, Any] | None:
    names = [row.get(key) for key in ("project", "environment", "version", "commit", "repository")]
    if not all(_is_ref(name) for name in names):
        return None
    project, environment, version, commit, repository = names
    return {
        "key": f"{project}/{environment}",
        "subject_refs": [f"repo:{repository}", f"deployment:{project}/{environment}"],
        "locator": row.get("url"),
        "statement": f"l9-deploy run for {project} in {environment}: version {version} at "
        f"{commit}, outcome {row.get('outcome')}.",
        "proves": row.get("outcome") == "success",
    }


def _conformance_record(row: Mapping[str, Any]) -> dict[str, Any] | None:
    product, digest = row.get("product"), row.get("receipt_digest")
    if not _is_ref(product) or not _is_digest(digest):
        return None
    verdict, grade = row.get("overall_verdict"), row.get("evidence_grade")
    return {
        "key": f"{product}/{digest}",
        "subject_refs": [f"product:{product}"],
        "locator": row.get("link"),
        "statement": f"Conformance receipt for {product}: verdict {verdict}, grade {grade}, "
        f"{row.get('verification')}.",
        "proves": verdict == "pass"
        and grade == "canonical"
        and row.get("verification") == "verified",
    }


#: The only Command Center records that prove a rung: ``metric_id -> (rung, key of the rows
#: in the observation's detail, record reader)``. Every other observation, and every row
#: that does not meet its reader's ``proves``, is carried at ``UNKNOWN``. Citations are to
#: Quantum-L9/l9-command-center ``src/l9_command_center`` at 3a28c38.
#:
#: ``health.deployments`` -> deployed. The observation is derive_health.py:92-113 and its rows
#: are current_source.py:325-334 over the l9-deploy plan fields of :356-362 (project,
#: environment, version, commit, repository). ``outcome`` is GitHub's own conclusion of the
#: deploy run (:330); ``success`` for a named project, environment, version and commit is a
#: deployment record. The service's own limit applies: a rollback is not shown separately.
#:
#: ``exec.conformance`` -> qualified. The observation is derive_executive.py:271-294 and its
#: rows are receipts_source.py:109-123. Qualification needs Conformance's passing verdict
#: (l9-conformance receipt.py:52), the ``canonical`` grade (receipt.py:252; the service says
#: a rehearsal grade is not qualification, derive_progressive.py:447) and Conformance's own
#: verifier having run (receipts_source.py:92-106). The hosted service reads receipts over
#: GitHub without that verifier (:142), so its rows are "not verified" and prove nothing.
CC_RUNG_PROOFS: Mapping[str, tuple[str, str, Any]] = {
    "health.deployments": ("deployed", "rows", _deployment_record),
    "exec.conformance": ("qualified", "receipts", _conformance_record),
}


def _cc_document(document: Any) -> tuple[dict[str, Any] | None, bool, str]:
    """``(snapshot, stale, "")`` for a verifiable Command Center snapshot, else why not.

    Accepted: the snapshot itself, or the ``GET /api/snapshot`` payload ``{"snapshot",
    "freshness"}`` (server.py:135-146). The ``make cc-export`` hand-off (export_brief.py:25-37)
    quotes the snapshot's digest but omits fields that digest covers (schema, authority,
    derivation_version, permissions, collection, most of fleet), so it cannot be recomputed.
    """
    if not isinstance(document, dict):
        return (
            None,
            False,
            "EXPORT_UNREADABLE: not a JSON object (a Markdown export cannot be read)",
        )
    if document.get("export") == CC_EXPORT_ID:
        return (
            None,
            False,
            (
                f"EXPORT_UNVERIFIABLE: a {CC_EXPORT_ID} carries the snapshot digest without the "
                "fields it covers; supply the snapshot (GET /api/snapshot)"
            ),
        )
    freshness = document.get("freshness")
    inner = document.get("snapshot")
    snapshot: dict[str, Any] = inner if isinstance(inner, dict) else document
    if snapshot.get("schema") != CC_SNAPSHOT_ID or not isinstance(snapshot.get("views"), dict):
        return None, False, f"EXPORT_UNVERIFIABLE: not a {CC_SNAPSHOT_ID}"
    if not cc_snapshot_sealed(snapshot):
        return None, False, "EXPORT_UNVERIFIABLE: digest or integrity does not recompute"
    return snapshot, isinstance(freshness, dict) and freshness.get("stale") is True, ""


def _cc_items(document: Any, name: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    snapshot, stale, problem = _cc_document(document)
    if snapshot is None:
        return [], [{"kind": CC_SNAPSHOT, "locator": name, "reason": problem}]
    digest = snapshot["digest"]
    items: list[dict[str, Any]] = []
    unavailable: list[dict[str, str]] = []
    for view in sorted(snapshot["views"]):
        for observation in _dicts(snapshot["views"][view]):
            metric = observation.get("metric_id")
            ref = f"cc:{digest}#{view}/{metric}"
            state = observation.get("state")
            if state == "not_applicable":
                continue
            if state not in _CC_CLAIM or not _is_ref(metric):
                unavailable.append(
                    {
                        "kind": CC_OBSERVATION,
                        "locator": ref,
                        "reason": _short(f"{state}: {observation.get('reason')}"),
                    }
                )
                continue
            claim = "hypothesized" if stale and state == "available" else _CC_CLAIM[state]
            value = f"{observation.get('value')} {observation.get('unit') or ''}".strip()
            locator = str(observation.get("source_locator") or digest)
            items.append(
                _item(
                    ref,
                    semantic_digest(observation),
                    CC_OBSERVATION,
                    locator,
                    f"{observation.get('label')}: {value} ({state}"
                    f"{', stale snapshot' if stale else ''}).",
                    claim_status=claim,
                )
            )
            if str(metric) not in CC_RUNG_PROOFS:
                continue
            rung, rows_key, reader = CC_RUNG_PROOFS[str(metric)]
            detail = observation.get("detail")
            for row in _dicts(detail.get(rows_key) if isinstance(detail, dict) else None):
                record = reader(row)
                if record is None:
                    unavailable.append(
                        {"kind": CC_RECORD, "locator": ref, "reason": "RECORD_UNREADABLE"}
                    )
                    continue
                current = state in ("available", "partial") and not stale
                items.append(
                    _item(
                        f"{ref}/{record['key']}",
                        semantic_digest(row),
                        CC_RECORD,
                        str(record["locator"] or locator),
                        record["statement"],
                        subject_refs=record["subject_refs"],
                        rung=rung if record["proves"] and current else UNKNOWN_RUNG,
                        claim_status="observed" if current else "hypothesized",
                    )
                )
    return items, unavailable


def persistable_evidence(bundle: Mapping[str, Any]) -> dict[str, Any]:
    """The bundle without free text: what may be written to Memory, and nothing else."""
    return {
        "schema": PERSISTABLE_EVIDENCE_SCHEMA_ID,
        "items": [
            {
                key: item[key]
                for key in ("ref", "digest", "source", "subject_refs", "rung", "claim_status")
            }
            for item in bundle["items"]
        ],
        "unavailable_sources": [
            {
                **{key: row[key] for key in ("kind", "locator") if key in row},
                "reason": str(row.get("reason", "")).partition(":")[0],
            }
            for row in bundle["unavailable_sources"]
        ],
        "sources_not_supplied": list(bundle["sources_not_supplied"]),
        "authority_effect": "none",
    }


def evidence_bundle(
    *,
    triggers: Sequence[tuple[str, Any]] = (),
    state: Any = None,
    cc_snapshots: Sequence[tuple[str, Any]] = (),
    intel: bool = True,
    intel_index: Path | None = None,
) -> dict[str, Any]:
    """The ``l9.planner-evidence/v1`` bundle. ``triggers`` and ``cc_snapshots`` are
    ``(name, loaded document or None when the file was unreadable)`` pairs."""
    items: list[dict[str, Any]] = []
    unavailable: list[dict[str, str]] = []
    not_supplied: list[str] = []
    for name, trigger in triggers:
        if trigger_is_valid(trigger):
            items.append(_trigger_item(trigger))
        else:
            unavailable.append({"kind": MERGED_PR, "locator": name, "reason": "TRIGGER_INVALID"})
    if not triggers:
        not_supplied.append(MERGED_PR)
    if state is None:
        not_supplied.append(STATE_REVISION)
    else:
        found, missing = _state_items(state)
        items += found
        unavailable += missing
    if intel:
        found, missing = _intel_items(intel_index)
        items += found
        unavailable += missing
    else:
        not_supplied.append(INTEL_BRIEF)
    for name, document in cc_snapshots:
        found, missing = _cc_items(document, name)
        items += found
        unavailable += missing
    if not cc_snapshots:
        not_supplied.append(CC_SNAPSHOT)
    kept: dict[str, dict[str, Any]] = {}
    for item in items:
        earlier = kept.setdefault(item["ref"], item)
        if earlier is not item and earlier["digest"] != item["digest"]:
            unavailable.append(
                {
                    "kind": item["source"]["kind"],
                    "locator": item["ref"],
                    "reason": "CONFLICTING_DUPLICATE_REF: a second record with this ref is unused",
                }
            )
    bundle: dict[str, Any] = {
        "schema": EVIDENCE_SCHEMA_ID,
        "items": [kept[ref] for ref in sorted(kept)],
        "unavailable_sources": unavailable,
        "sources_not_supplied": not_supplied,
        "rungs": {
            "names": [*RUNGS],
            "unknown": UNKNOWN_RUNG,
            "reachable": {
                "implemented": MERGED_PR,
                **{
                    rung: f"{CC_RECORD}:{metric}"
                    for metric, (rung, _k, _r) in CC_RUNG_PROOFS.items()
                },
            },
            "unreachable": [
                rung
                for rung in RUNGS
                if rung != "implemented"
                and rung not in {r for r, _k, _f in CC_RUNG_PROOFS.values()}
            ],
        },
        "claim": (
            "A rung is assigned only as far as the cited source itself proves. UNKNOWN is not "
            "a low rung: it means no supplied source proves one."
        ),
        "authority_effect": "none",
    }
    bundle["persistable"] = persistable_evidence(bundle)
    return bundle


# --------------------------------------------------------------------------- closure

#: Whose justification depends on whom, by the relation meanings strategic_plan_model declares.
#: This is NOT a Foundation rule: affected_strategic_closure_schema says
#: ``closure_algorithm_is_not_defined_by_this_schema``. It is this mode's reachability, and
#: every closure document names it in its provenance.
#:   depends_on  the source's viability is contingent on the target      target -> source
#:   enables     the source is believed to make the target possible      source -> target
#:               the claim stays attributable to its hypothesis           hypothesis -> target
#:   advances    following it upward answers why the source exists       target -> source
CLOSURE_PROPAGATION: Mapping[str, tuple[tuple[str, str], ...]] = {
    "depends_on": (("target_ref", "source_ref"),),
    "enables": (("source_ref", "target_ref"), ("hypothesis_ref", "target_ref")),
    "advances": (("target_ref", "source_ref"),),
}
CLOSURE_ALGORITHM = "mode-local justification-dependence reachability (not a Foundation rule)"


def _rank(rung: Any) -> int:
    return RUNGS.index(rung) if rung in RUNGS else -1


def _linked(item: Mapping[str, Any], ref: str, nodes: Mapping[str, Mapping[str, Any]]) -> bool:
    """Does the source, or the Plan itself, tie this evidence item to ``ref``?"""
    if ref == item.get("ref") or ref in (item.get("subject_refs") or []):
        return True
    cited = set(_refs((nodes.get(ref) or {}).get("evidence_refs")))
    source = item.get("source")
    return bool(
        cited & {item.get("ref"), source.get("locator") if isinstance(source, dict) else None}
    )


def derive_closure(
    retrieval: Any,
    evidence: Any,
    *,
    affects: Sequence[tuple[str, str]] = (),
    trigger_refs: Sequence[str] = (),
    closure_ref: str | None = None,
    satisfied_at: str,
    accept_recorded_admission: bool = False,
) -> dict[str, Any]:
    """The Affected Strategic Closure of one verified revision for one set of triggers.

    ``satisfied_at`` is the rung the caller counts as satisfying a dependency. No rung is
    declared a pass mark anywhere, so there is no default.
    """
    closure_schema = load_projection(CLOSURE_SCHEMA)
    graph_schema = load_projection(strategic_plan.GRAPH_SCHEMA)
    candidate_schema = load_projection(strategic_plan.CANDIDATE_SCHEMA)
    reasons: list[str] = []
    graph, why = verified_revision(retrieval, accept_recorded_admission=accept_recorded_admission)
    if graph is None:
        reasons.append(f"PLAN_REVISION_ABSENT: {why}")
    elif strategic_plan.check_graph(graph, graph_schema, candidate_schema)["findings"]:
        reasons.append("REVISION_INVALID: the verified revision does not pass strategic_plan check")
    bundle_ok = isinstance(evidence, dict) and evidence.get("schema") == EVIDENCE_SCHEMA_ID
    if not bundle_ok:
        reasons.append(f"EVIDENCE_INVALID: not a {EVIDENCE_SCHEMA_ID} bundle")
    if satisfied_at not in RUNGS:
        reasons.append(f"RUNG_UNKNOWN: {satisfied_at!r}")
    items = _dicts(evidence.get("items")) if bundle_ok else []
    wanted = set(trigger_refs)
    named = [
        item
        for item in items
        if (
            item.get("ref") in wanted
            if wanted
            else (item.get("source") or {}).get("kind") == MERGED_PR
        )
        and _is_ref(item.get("ref"))
        and _is_digest(item.get("digest"))
    ]
    # A trigger is a changed input that was observed. A hypothesis or a contradicted claim
    # is not a change to reconcile against.
    triggers = [item for item in named if item.get("claim_status") == "observed"]
    for item in named:
        if item not in triggers:
            reasons.append(f"TRIGGER_REF_NOT_OBSERVED: {item['ref']} is {item.get('claim_status')}")
    for ref in sorted(wanted - {item["ref"] for item in named}):
        reasons.append(f"TRIGGER_REF_UNKNOWN: {ref}")
    if not triggers:
        reasons.append("NO_TRIGGER_SOURCES")
    trigger_by_ref = {item["ref"]: item for item in triggers}
    for item_ref, _plan_ref in affects:
        if item_ref not in trigger_by_ref:
            reasons.append(f"AFFECTS_UNKNOWN_TRIGGER: {item_ref}")
    if reasons or graph is None:
        return {
            "schema": CLOSURE_RESULT_SCHEMA_ID,
            "status": "REFUSED",
            "reasons": reasons,
            "authority_effect": "none",
        }

    nodes = {node["ref"]: node for node in graph["nodes"]}
    relations = graph["relations"]
    anchors: list[dict[str, str]] = []
    affected: dict[str, None] = {}
    unresolved: set[str] = set()

    def anchor(plan_ref: str, basis: str, trigger_ref: str, via: str | None = None) -> None:
        affected.setdefault(plan_ref)
        row = {"plan_ref": plan_ref, "basis": basis, "trigger_ref": trigger_ref}
        if via:
            row["via_relation_ref"] = via
        if row not in anchors:
            anchors.append(row)

    for trigger in triggers:
        source = trigger.get("source")
        changed = {trigger["ref"], *(trigger.get("subject_refs") or [])}
        if isinstance(source, dict) and _is_ref(source.get("locator")):
            changed.add(source["locator"])
        for ref, node in nodes.items():
            if ref in changed:
                anchor(ref, "trigger_names_plan_node", trigger["ref"])
            elif set(_refs(node.get("evidence_refs"))) & changed:
                anchor(ref, "plan_node_cites_trigger", trigger["ref"])
        for relation in relations:
            for origin, dependent in CLOSURE_PROPAGATION.get(relation["relation"], ()):
                upstream, downstream = relation.get(origin), relation.get(dependent)
                if upstream in changed and upstream not in nodes and downstream in nodes:
                    anchor(downstream, "external_endpoint_changed", trigger["ref"], relation["ref"])
    for item_ref, plan_ref in affects:
        if plan_ref in nodes:
            anchor(plan_ref, "planner_declared", item_ref)
        else:
            # closure_rules.unresolved_dependency_is_preserved_as_unknown
            unresolved.add(plan_ref)

    reached: list[dict[str, str]] = []
    frontier = list(affected)
    while frontier:
        current = frontier.pop(0)
        for relation in relations:
            for origin, dependent in CLOSURE_PROPAGATION.get(relation["relation"], ()):
                if relation.get(origin) != current:
                    continue
                downstream = relation.get(dependent)
                if downstream in nodes:
                    if downstream not in affected:
                        affected[downstream] = None
                        frontier.append(downstream)
                        reached.append(
                            {
                                "plan_ref": downstream,
                                "from_ref": current,
                                "via_relation_ref": relation["ref"],
                                "relation": relation["relation"],
                            }
                        )
                elif _is_ref(downstream):
                    # The dependent is externally owned: the effect on it is Unknown.
                    unresolved.add(downstream)

    affected_refs = sorted(affected)
    document: dict[str, Any] = {
        "schema": strategic_plan._const(closure_schema),
        "closure_ref": closure_ref
        or "closure:"
        + semantic_digest(
            {
                "revision": graph["revision_ref"],
                "graph_digest": graph["graph_digest"],
                "triggers": sorted([ref, item["digest"]] for ref, item in trigger_by_ref.items()),
                "affects": sorted([item_ref, plan_ref] for item_ref, plan_ref in affects),
            }
        ).removeprefix("sha256:")[:32],
        "plan_ref": graph["plan_ref"],
        "plan_revision_ref": graph["revision_ref"],
        "plan_graph_digest": graph["graph_digest"],
        "trigger_sources": [
            {
                "ref": item["ref"],
                "digest": item["digest"],
                **(
                    {"change_ref": item["source"]["locator"]}
                    if isinstance(item.get("source"), dict)
                    and _is_ref(item["source"].get("locator"))
                    else {}
                ),
            }
            for item in sorted(triggers, key=lambda item: item["ref"])
        ],
        "affected_plan_refs": affected_refs,
        "unresolved_refs": sorted(unresolved),
        "provenance": {
            "derived_by": "ops/autonomy/strategic_reconcile.py closure",
            "closure_algorithm": CLOSURE_ALGORITHM,
            "closure_algorithm_declared_by_projection": False,
            "propagation": {
                key: [list(pair) for pair in value] for key, value in CLOSURE_PROPAGATION.items()
            },
            "anchors": anchors,
            "reached": reached,
            "evidence_bundle_digest": semantic_digest(evidence),
            "plan_manifest_record": retrieval.get("manifest_record"),
            "plan_graph_digest_binding": retrieval.get("graph_digest_binding"),
        },
    }
    notes: list[str] = []
    if rule_declared(closure_schema, CLOSURE_DIGEST_RULE):
        document["closure_digest"] = bound_digest(document, "closure_digest")
        binding = "BOUND_BY_DECLARED_RULE"
    else:
        binding = "UNBOUND"
        notes.append("CLOSURE_DIGEST_RULE_UNDECLARED")
    findings = schema_findings(document, closure_schema, "closure")
    # Without a bound digest the document lacks a required field. That finding is reported,
    # and is the only one a DERIVED_DIGEST_UNBOUND result may carry.
    other_findings = [f for f in findings if f != "closure: missing required 'closure_digest'"]
    if not affected_refs:
        notes.append(
            "EMPTY_CLOSURE_UNPROVEN: no Plan node cites these triggers and none was declared "
            "affected; that is the absence of a recorded link, not proof that nothing depends "
            "on them"
        )

    superseded = [
        {
            "ref": relation["target_ref"],
            "superseded_by": relation["source_ref"],
            "relation_ref": relation["ref"],
            "target_is_local": relation["target_ref"] in nodes,
        }
        for relation in relations
        if relation["relation"] == "supersedes"
        and (relation["source_ref"] in affected or relation["target_ref"] in affected)
    ]
    gone = {row["ref"] for row in superseded}
    unnecessary: list[dict[str, Any]] = []
    for ref in nodes:
        contradicting = [
            item["ref"]
            for item in items
            if item.get("claim_status") == "contradicted" and _linked(item, ref, nodes)
        ]
        if contradicting:
            unnecessary.append(
                {"ref": ref, "reason": "contradicting_evidence", "evidence_refs": contradicting}
            )
            continue
        advanced = [
            r["target_ref"]
            for r in relations
            if r["relation"] == "advances" and r["source_ref"] == ref
        ]
        if advanced and ref not in gone and all(target in gone for target in advanced):
            unnecessary.append(
                {"ref": ref, "reason": "advances_only_superseded", "superseded_refs": advanced}
            )

    floor = _rank(satisfied_at)
    eligible: list[dict[str, Any]] = []
    for ref, node in nodes.items():
        needs = [
            r["target_ref"]
            for r in relations
            if r["relation"] == "depends_on" and r["source_ref"] == ref
        ]
        met: list[dict[str, Any]] = []
        for target in needs:
            linked = [item for item in items if _linked(item, target, nodes)]
            proof = [
                item
                for item in linked
                if item.get("claim_status") == "observed" and _rank(item.get("rung")) >= floor
            ]
            if not proof or any(item.get("claim_status") == "contradicted" for item in linked):
                break
            best = max(proof, key=lambda item: _rank(item.get("rung")))
            met.append({"target_ref": target, "evidence_ref": best["ref"], "rung": best["rung"]})
        if (
            needs
            and len(met) == len(needs)
            and any(m["evidence_ref"] in trigger_by_ref for m in met)
        ):
            eligible.append({"ref": ref, "kind": node["kind"], "satisfied_dependencies": met})

    if other_findings or (findings and binding != "UNBOUND"):
        status = "REJECTED"
    else:
        status = "DERIVED" if binding != "UNBOUND" else "DERIVED_DIGEST_UNBOUND"
    return {
        "schema": CLOSURE_RESULT_SCHEMA_ID,
        "status": status,
        "reasons": notes,
        "findings": findings,
        "closure": document,
        "closure_digest_binding": binding,
        "newly_eligible": eligible,
        "superseded": superseded,
        "possibly_unnecessary": unnecessary,
        "satisfied_at": satisfied_at,
        "claim": (
            "Derived reasoning for one revision and one trigger set. It decides no Strategy and "
            "marks no Plan claim false or stale. The three lists are not authoritative."
        ),
        "authority_effect": "none",
    }


# --------------------------------------------------------------------------- classify

LABELS = ("ADVANCE", "PARK", "ESCALATE")
#: The subjects MODE's ESCALATE definition names, and the lacks its PARK definition names.
ESCALATION_SUBJECTS = ("strategic_intent", "commitments", "hard_constraints", "authority")
PARK_LACKS = ("current_dependency", "accepted_priority", "authorization")


class ModeUnreadable(Exception):
    """MODE.yaml ``scope_discipline`` cannot be read; nothing can be classified against it."""


def load_scope_discipline(path: Path = MODE_PATH) -> dict[str, Any]:
    """``scope_discipline`` of the planner mode contract, read at run time."""
    import yaml  # noqa: PLC0415 - only classify needs it

    try:
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
        discipline = contract["scope_discipline"]
        labels = discipline["labels"]
    except (OSError, yaml.YAMLError, KeyError, TypeError) as exc:
        raise ModeUnreadable(f"{path}: {exc.__class__.__name__}") from exc
    if (
        not isinstance(labels, dict)
        or any(not _is_ref(labels.get(label)) for label in LABELS)
        or discipline.get("labels_are_mode_local") is not True
        or not _is_ref(discipline.get("promotion_rule"))
    ):
        raise ModeUnreadable(f"{path}: scope_discipline does not declare {', '.join(LABELS)}")
    return dict(discipline)


def classify(
    item: Any,
    discipline: Mapping[str, Any],
    retrieval: Any = None,
    *,
    accept_recorded_admission: bool = False,
) -> dict[str, Any]:
    """ADVANCE, PARK or ESCALATE for one proposed item, or the refusal naming what is missing.

    The caller states the facts; this decides the label from them and checks nothing it was
    not told. ``requires_material_change_in`` and ``lacks`` must both be stated, as lists
    (empty when there is none): an omitted answer is not "no". With a verified revision, the
    named goal and commitment must resolve in it.
    """
    base: dict[str, Any] = {
        "schema": CLASSIFICATION_SCHEMA_ID,
        "labels_are_mode_local": True,
        "plan_node_kind": None,
        "scoring": "none",
        "promotion_rule": " ".join(str(discipline["promotion_rule"]).split()),
        "authority_effect": "none",
    }

    def refused(*reasons: str) -> dict[str, Any]:
        return {**base, "status": "REFUSED", "reasons": list(reasons)}

    if not isinstance(item, dict):
        return refused("ITEM_NOT_AN_OBJECT")
    if not _is_ref(item.get("item")):
        return refused("ITEM_NOT_STATED: say what is proposed")
    unstated = [
        reason
        for key, reason in (
            (
                "requires_material_change_in",
                "MATERIAL_CHANGE_NOT_STATED: say requires_material_change_in ([] when none)",
            ),
            ("lacks", "LACKS_NOT_STATED: say lacks ([] when nothing is lacking)"),
        )
        if key not in item
    ]
    if unstated:
        return refused(*unstated)
    escalates, lacks = item["requires_material_change_in"], item["lacks"]
    if not isinstance(escalates, list) or any(s not in ESCALATION_SUBJECTS for s in escalates):
        return refused(f"ESCALATION_SUBJECT_UNKNOWN: use {', '.join(ESCALATION_SUBJECTS)}")
    if not isinstance(lacks, list) or any(s not in PARK_LACKS for s in lacks):
        return refused(f"PARK_LACK_UNKNOWN: use {', '.join(PARK_LACKS)}")

    def labelled(label: str, basis: dict[str, Any], **extra: Any) -> dict[str, Any]:
        return {
            **base,
            "status": "CLASSIFIED",
            "label": label,
            "definition": " ".join(str(discipline["labels"][label]).split()),
            "item": _short(item["item"]),
            "basis": basis,
            **extra,
        }

    if escalates:
        return labelled("ESCALATE", {"requires_material_change_in": escalates})
    if lacks:
        missing = [
            reason
            for key, reason in (
                ("hypothesis", "PARK_HYPOTHESIS_MISSING: record the hypothesis it preserves"),
                ("wake_condition", "PARK_WAKE_CONDITION_MISSING: record what would wake it"),
            )
            if not _is_ref(item.get(key))
        ]
        if missing:
            return refused(*missing)
        return labelled(
            "PARK",
            {"lacks": lacks},
            park={"hypothesis": item["hypothesis"], "wake_condition": item["wake_condition"]},
        )
    missing = [
        reason
        for key, reason in (
            ("advances_goal_ref", "GOAL_NOT_NAMED: name the goal it advances"),
            ("supported_by_ref", "SUPPORT_NOT_NAMED: name the commitment or obligation behind it"),
            ("next_proof", "NEXT_PROOF_NOT_NAMED: name the feasible next proof"),
            ("displaces", "DISPLACEMENT_NOT_NAMED: name the work it displaces"),
        )
        if not _is_ref(item.get(key))
    ]
    if missing:
        return refused(*missing)
    resolution = "NOT_CHECKED: no verified revision was supplied"
    if retrieval is not None:
        graph, why = verified_revision(
            retrieval, accept_recorded_admission=accept_recorded_admission
        )
        if graph is None:
            return refused(f"PLAN_REVISION_ABSENT: {why}")
        kinds = {node.get("ref"): node.get("kind") for node in _dicts(graph.get("nodes"))}
        if kinds.get(item["advances_goal_ref"]) != "strategic_goal":
            return refused("GOAL_REF_NOT_A_PLAN_GOAL: it is not a strategic_goal of the revision")
        support = kinds.get(item["supported_by_ref"])
        if support not in (None, "strategic_commitment"):
            return refused("SUPPORT_REF_NOT_A_COMMITMENT: it is a Plan node of another kind")
        resolution = (
            "goal and commitment resolve in the verified revision"
            if support
            else "goal resolves in the verified revision; the supporting obligation is external "
            "to the Plan and was not checked"
        )
    return labelled(
        "ADVANCE",
        {
            "advances_goal_ref": item["advances_goal_ref"],
            "supported_by_ref": item["supported_by_ref"],
            "next_proof": _short(item["next_proof"]),
            "displaces": _short(item["displaces"]),
            "plan_resolution": resolution,
        },
    )


# --------------------------------------------------------------------------- episode

PROPOSE_REVISION = "propose_revision"
RECOMMENDED_FOR_CANDIDATE = "recommended_for_candidate"
_WORKSPACE_LISTS = ("observations", "assumptions", "candidate_paths", "evaluations")
#: Everything the reasoning input may carry. Any other key is refused, never ignored.
_REASONING_FIELDS = frozenset(
    {
        "episode_ref",
        "decision_question",
        *_WORKSPACE_LISTS,
        "material_unknowns",
        "recommendation",
        "hypotheses",
        "expected_outcomes",
    }
)
_RECOMMENDATION_FIELDS = frozenset(
    {"outcome", "candidate_path_ref", "rationale_refs", "authority_effect"}
)


def absent_revision(graph_schema: Mapping[str, Any]) -> dict[str, str] | None:
    """The absent revision the graph schema declares (F-1), or None when it declares none."""
    rules = graph_schema.get(REVISION_RULES_KEY)
    declared = rules.get(ABSENT_REVISION_KEY) if isinstance(rules, dict) else None
    if (
        isinstance(declared, dict)
        and _is_ref(declared.get("revision_ref"))
        and _is_digest(declared.get("graph_digest"))
    ):
        return {"revision_ref": declared["revision_ref"], "graph_digest": declared["graph_digest"]}
    return None


def _inaugural(revision: Any, schema: Mapping[str, Any]) -> tuple[dict[str, str] | None, str]:
    """``(absent revision, "")`` when an inaugural episode is expressible, else ``(None, why)``."""
    if not (
        isinstance(revision, dict)
        and revision.get("schema") == RETRIEVAL_SCHEMA_ID
        and revision.get("status") == "PROVEN_ABSENT"
    ):
        return None, ""
    if not rule_declared(schema, INAUGURAL_EPISODE_RULE):
        return None, "the projection does not declare the inaugural case (INAUGURAL_EPISODE_RULE)"
    try:
        absent = absent_revision(load_projection(strategic_plan.GRAPH_SCHEMA))
    except strategic_plan.ProjectionUnreadable:
        absent = None
    if absent is None:
        return None, "the graph schema declares no revision_rules.absent_revision to bind"
    return absent, ""


#: ``planner_mode.CONSUMPTION_REL``: where ``planner_mode.py consume`` writes its receipt.
CONSUMPTION_REL = Path(".l9/planner-mode/consumption.json")
#: Composed views are committed under this directory of the governance checkout.
GOVERNANCE_VIEWS = "generated/governance/"


def _consumed_view(row: Mapping[str, Any]) -> tuple[dict[str, str] | None, str]:
    """One receipt entry checked against the committed composed view it names.

    Recomputed the way ``planner_mode.consumption_receipt`` built the entry: the file's
    sha256, the view's own ``composition_digest`` and the digest its content hashes to must
    all equal what the receipt recorded. The view is read from this checkout's
    ``generated/governance``, whatever clone the receipt's absolute path points into.
    """
    recorded = str(row.get("composed_view") or "").replace("\\", "/")
    _head, found, tail = recorded.rpartition(GOVERNANCE_VIEWS)
    root = (REPO / GOVERNANCE_VIEWS).resolve()
    path = (root / tail).resolve()
    if not found or not tail or not path.is_relative_to(root):
        return None, "the receipt entry names no composed view under generated/governance/"
    try:
        data = path.read_bytes()
        view = json.loads(data)
    except (OSError, ValueError):
        return None, "the committed composed view the receipt names is unreadable"
    digest = view.get(COMPOSITION_DIGEST_KEY) if isinstance(view, dict) else None
    profile = view.get(COMPOSITION_PROFILE_KEY) if isinstance(view, dict) else None
    ref = profile.get("ref") if isinstance(profile, dict) else None
    if not _is_ref(ref) or not _is_digest(digest):
        return None, "the committed view has no composition profile ref and digest"
    if (
        row.get(COMPOSITION_DIGEST_KEY) != digest
        or row.get("file_sha256") != "sha256:" + hashlib.sha256(data).hexdigest()
        or bound_digest(view, COMPOSITION_DIGEST_KEY) != digest
    ):
        return None, "the committed composed view is not the one the receipt recorded"
    return {"ref": str(ref), "digest": str(digest)}, ""


def current_meta_view(
    workspace: Path | None, view_ref: str | None = None
) -> tuple[dict[str, str] | None, str]:
    """``({ref, digest}, "")`` for one composed projection the workspace consumed, else why not.

    Read from the workspace's own consumption receipt, never from a file the caller picks.
    ``view_ref`` names the entry by its projection ref or by the view's composition profile
    ref; it may be omitted only when the receipt lists exactly one view.
    """
    if workspace is None:
        return None, "no workspace was named, so no consumption receipt was read"
    try:
        receipt = json.loads((workspace / CONSUMPTION_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, f"the workspace holds no readable {CONSUMPTION_REL} (planner_mode.py consume)"
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") != CONSUMPTION_SCHEMA_ID
        or receipt.get("mode") != "ACTIVE"
    ):
        return None, f"the receipt is not a {CONSUMPTION_SCHEMA_ID} of an ACTIVE session"
    rows = _dicts(receipt.get("views"))
    if view_ref is None:
        if len(rows) != 1:
            return None, f"the receipt lists {len(rows)} views; name one with --meta-view-ref"
        return _consumed_view(rows[0])
    for row in rows:
        value, problem = _consumed_view(row)
        if row.get("ref") == view_ref or (value is not None and value["ref"] == view_ref):
            return value, problem
    return None, f"the receipt lists no view named {view_ref}"


def _episode_gate(
    revision: Any,
    triggers: Sequence[Any],
    schema: Mapping[str, Any],
    workspace: Path | None,
    meta_view_ref: str | None,
    accept_recorded_admission: bool,
) -> tuple[list[str], dict[str, str], list[Any]]:
    """``(reasons, details, accepted triggers)``: each reason depends on its own input."""
    accepted = [item for item in triggers if trigger_is_valid(item)]
    reasons: list[str] = []
    details: dict[str, str] = {}
    if not accepted:
        reasons.append("NO_TRIGGER_SOURCES")
    graph, why = verified_revision(revision, accept_recorded_admission=accept_recorded_admission)
    if graph is None:
        absent, inaugural_why = _inaugural(revision, schema)
        if absent is None:
            reasons.append("PLAN_REVISION_ABSENT")
            details["PLAN_REVISION_ABSENT"] = "; ".join(p for p in (why, inaugural_why) if p)
    if not rule_declared(schema, *META_VIEW_RULES):
        reasons.append("META_VIEW_SOURCE_UNDECLARED")
    else:
        _value, problem = current_meta_view(workspace, meta_view_ref)
        if problem:
            reasons.append("META_VIEW_NOT_RESOLVED")
            details["META_VIEW_NOT_RESOLVED"] = problem
    if not rule_declared(schema, EPISODE_DIGEST_RULE):
        reasons.append("EPISODE_DIGEST_RULE_UNDECLARED")
    return reasons, details, accepted


def episode_refusal(
    revision: Any,
    triggers: list[Any],
    *,
    schema: Mapping[str, Any] | None = None,
    workspace: Path | None = None,
    meta_view_ref: str | None = None,
    accept_recorded_admission: bool = False,
) -> dict[str, Any]:
    """Every reason an episode cannot be assembled from the given inputs.

    Only inputs that pass ``trigger_is_valid`` are counted as accepted trigger sources.
    ``revision`` clears ``PLAN_REVISION_ABSENT`` only as a retrieval document
    :func:`verified_revision` accepts. With no reason left the status is ``INPUTS_ACCEPTED``:
    the gate is open, nothing is assembled yet.
    """
    details: dict[str, str] = {}
    try:
        bound = schema if schema is not None else load_projection(EPISODE_SCHEMA)
    except strategic_plan.ProjectionUnreadable:
        reasons, accepted = ["PROJECTION_UNRESOLVED"], [t for t in triggers if trigger_is_valid(t)]
    else:
        reasons, details, accepted = _episode_gate(
            revision, triggers, bound, workspace, meta_view_ref, accept_recorded_admission
        )
    verdict: dict[str, Any] = {
        "schema": ASSEMBLY_SCHEMA_ID,
        "status": "REFUSED" if reasons else "INPUTS_ACCEPTED",
        "reasons": reasons,
        "authority_effect": "none",
        "trigger_sources_accepted": len(accepted),
    }
    if details:
        verdict["details"] = details
    return verdict


def _bound_closure(closure: Any, header: Mapping[str, Any]) -> tuple[dict[str, str] | None, str]:
    """``({ref, digest}, "")`` for a closure bound to this episode's revision, else why not.

    The closure must be of the same plan, revision and graph digest, conform to the projected
    schema, and its ``closure_digest`` must recompute under the declared rule.
    """
    inner = closure.get("closure") if isinstance(closure, dict) else None
    if not isinstance(inner, dict):
        return None, "not a closure result"
    for field in ("plan_ref", "plan_revision_ref", "plan_graph_digest"):
        if inner.get(field) != header[field]:
            return None, f"its {field} is not this episode's"
    schema = load_projection(CLOSURE_SCHEMA)
    if not rule_declared(schema, CLOSURE_DIGEST_RULE):
        return None, "the projection declares no closure digest rule (CLOSURE_DIGEST_RULE)"
    if schema_findings(inner, schema, "closure"):
        return None, "it does not conform to affected_strategic_closure_schema"
    if bound_digest(inner, "closure_digest") != inner.get("closure_digest"):
        return None, "its closure_digest does not recompute"
    return {"ref": inner["closure_ref"], "digest": inner["closure_digest"]}, ""


def _known_refs(
    graph: Mapping[str, Any] | None,
    header: Mapping[str, Any],
    accepted: Sequence[Mapping[str, Any]],
    evidence: Any,
    state: Any,
    meta_view: Mapping[str, str],
    closure: Mapping[str, str] | None,
) -> set[str]:
    """Every ref an observation may cite: the inputs this episode is actually bound to."""
    known = {header["plan_ref"], header["plan_revision_ref"], meta_view["ref"]}
    for trigger in accepted:
        known |= {trigger["trigger_source"]["ref"], trigger["trigger_source"]["change_ref"]}
    if graph is not None:
        known |= {node.get("ref") for node in _dicts(graph.get("nodes"))}
    if isinstance(evidence, dict):
        known |= {item.get("ref") for item in _dicts(evidence.get("items"))}
    if isinstance(state, dict):
        known |= {scope.get("state_ref") for scope in _dicts(state.get("scopes"))}
    if closure is not None:
        known.add(closure["ref"])
    return {ref for ref in known if _is_ref(ref)}


def assemble_episode(
    *,
    revision: Any,
    triggers: Sequence[Any],
    reasoning: Any,
    workspace: Path | None = None,
    meta_view_ref: str | None = None,
    evidence: Any = None,
    state: Any = None,
    closure: Any = None,
    inaugural: Any = None,
    accept_recorded_admission: bool = False,
) -> dict[str, Any]:
    """One ``l9.strategic-planning-episode/v1`` document, or the refusal naming every reason.

    Assembles; writes nothing. The workspace is the caller's reasoning, carried as supplied:
    no observation is added, no Unknown is resolved, and at most one candidate path may be
    recommended for a revision candidate.
    """
    schema = load_projection(EPISODE_SCHEMA)
    reasons, details, accepted = _episode_gate(
        revision, triggers, schema, workspace, meta_view_ref, accept_recorded_admission
    )

    def refused(status: str = "REFUSED", **extra: Any) -> dict[str, Any]:
        return {
            "schema": ASSEMBLY_SCHEMA_ID,
            "status": status,
            "reasons": reasons,
            **({"details": details} if details else {}),
            **extra,
            "authority_effect": "none",
            "trigger_sources_accepted": len(accepted),
        }

    if reasons:
        return refused()

    graph, _why = verified_revision(revision, accept_recorded_admission=accept_recorded_admission)
    if graph is not None:
        header: dict[str, Any] = {
            "plan_ref": graph["plan_ref"],
            "plan_revision_ref": graph["revision_ref"],
            "plan_graph_digest": graph["graph_digest"],
            "strategic_authority_ref": graph.get("strategic_authority_ref"),
            "strategic_intent_refs": graph.get("strategic_intent_refs"),
            "objective_refs": graph.get("objective_refs"),
        }
        plan_provenance: dict[str, Any] = {
            "manifest_record": revision.get("manifest_record"),
            "graph_digest_binding": revision.get("graph_digest_binding"),
            "admission_status": revision["admission"]["status"],
        }
    else:
        absent, _inaugural_why = _inaugural(revision, schema)
        keys = ("plan_ref", "strategic_authority_ref", "strategic_intent_refs", "objective_refs")
        if not isinstance(inaugural, dict) or any(key not in inaugural for key in keys):
            reasons.append(f"INAUGURAL_HEADER_MISSING: supply {', '.join(keys)}")
            return refused()
        assert absent is not None  # the gate admitted the inaugural case only when declared
        if (
            not _is_ref(revision.get("plan_ref"))
            or revision.get("plan_ref") != inaugural["plan_ref"]
        ):
            # The retrieval proved absence for one plan lineage: the episode is about that one.
            reasons.append(
                "PLAN_REF_MISMATCH: the inaugural header's plan_ref is not the plan the "
                "retrieval document proved absent"
            )
            return refused()
        header = {
            "plan_ref": inaugural["plan_ref"],
            "plan_revision_ref": absent["revision_ref"],
            "plan_graph_digest": absent["graph_digest"],
            **{key: inaugural[key] for key in keys[1:]},
        }
        plan_provenance = {"initialization": "absent_revision", "plan_revision": "PROVEN_ABSENT"}

    view, _problem = current_meta_view(workspace, meta_view_ref)
    assert view is not None  # the gate returned no reason

    closure_ref: dict[str, str] | None = None
    if closure is not None:
        closure_ref, problem = _bound_closure(closure, header)
        if closure_ref is None:
            reasons.append(f"CLOSURE_NOT_BOUND: {problem}")

    if not isinstance(reasoning, dict):
        reasons.append("REASONING_ABSENT: supply the episode's reasoning workspace")
        return refused()
    for key in sorted(set(reasoning) - _REASONING_FIELDS):
        # Nothing the caller wrote is dropped without saying so.
        reasons.append(f"REASONING_FIELD_UNKNOWN: {key}")
    if not _is_ref(reasoning.get("episode_ref")):
        reasons.append("EPISODE_REF_MISSING")
    if not _is_ref(reasoning.get("decision_question")):
        reasons.append("DECISION_QUESTION_MISSING")
    for key in (*_WORKSPACE_LISTS, "material_unknowns"):
        if not isinstance(reasoning.get(key), list):
            # An omitted list is not an empty one: "no unknowns" must be said, not assumed.
            reasons.append(f"WORKSPACE_FIELD_MISSING: {key}")
    recommendation = reasoning.get("recommendation")
    outcomes = schema["properties"]["recommendation"]["fields"]["outcome"]["enum"]
    dispositions = schema["properties"]["workspace"]["fields"]["candidate_paths"]["items"][
        "fields"
    ]["disposition"]["enum"]
    if PROPOSE_REVISION not in outcomes or RECOMMENDED_FOR_CANDIDATE not in dispositions:
        reasons.append(
            "SCHEMA_VOCABULARY_CHANGED: the projected enums no longer carry these values"
        )
    if not isinstance(recommendation, dict) or recommendation.get("outcome") not in outcomes:
        reasons.append(f"RECOMMENDATION_OUTCOME_INVALID: use one of {outcomes}")
    elif set(recommendation) - _RECOMMENDATION_FIELDS:
        unknown = ", ".join(sorted(set(recommendation) - _RECOMMENDATION_FIELDS))
        reasons.append(f"REASONING_FIELD_UNKNOWN: recommendation.{unknown}")
    elif recommendation.get("authority_effect", "none") != "none":
        reasons.append(
            "RECOMMENDATION_AUTHORITY_EFFECT: a recommendation has authority_effect none"
        )
    if reasons:
        return refused()

    carried: dict[str, list[str]] = {}
    assumptions = list(reasoning["assumptions"])
    for key, prefix in (("hypotheses", "Hypothesis"), ("expected_outcomes", "Expected outcome")):
        extra = reasoning.get(key, [])
        if not isinstance(extra, list) or any(
            not isinstance(row, dict)
            or not _is_ref(row.get("ref"))
            or not _is_ref(row.get("statement"))
            for row in extra
        ):
            reasons.append(f"WORKSPACE_FIELD_INVALID: {key} needs ref and statement on every row")
            continue
        for row in extra:
            assumption = {
                "ref": row["ref"],
                "statement": f"{prefix}: {row['statement']}",
                "status": "provisional",
            }
            if "basis_refs" in row:
                assumption["basis_refs"] = row["basis_refs"]
            assumptions.append(assumption)
        if extra:
            carried[key] = [row["ref"] for row in extra]

    assert isinstance(recommendation, dict)  # checked above; a failure already returned
    paths = _dicts(reasoning["candidate_paths"])
    recommended = [p.get("ref") for p in paths if p.get("disposition") == RECOMMENDED_FOR_CANDIDATE]
    proposes = recommendation["outcome"] == PROPOSE_REVISION
    chosen = recommendation.get("candidate_path_ref")
    if len(recommended) > 1:
        reasons.append("MULTIPLE_REVISION_CANDIDATES: an episode recommends at most one path")
    elif proposes and (len(recommended) != 1 or chosen != recommended[0]):
        reasons.append(
            "RECOMMENDATION_INCONSISTENT: propose_revision names exactly the one path "
            f"marked {RECOMMENDED_FOR_CANDIDATE}"
        )
    elif not proposes and (recommended or chosen is not None):
        reasons.append("RECOMMENDATION_INCONSISTENT: only propose_revision recommends a path")

    known = _known_refs(graph, header, accepted, evidence, state, view, closure_ref)
    for observation in _dicts(reasoning["observations"]):
        for cited in observation.get("source_refs") or []:
            if cited not in known:
                reasons.append(
                    f"OBSERVATION_SOURCE_UNKNOWN: {observation.get('ref')} cites {cited}"
                )
    if reasons:
        return refused()

    document: dict[str, Any] = {
        "schema": strategic_plan._const(schema),
        "episode_ref": reasoning["episode_ref"],
        **header,
        "current_meta_view": view,
        "trigger_sources": sorted(
            (dict(trigger["trigger_source"]) for trigger in accepted), key=lambda s: s["ref"]
        ),
        "workspace": {
            "decision_question": reasoning["decision_question"],
            "observations": reasoning["observations"],
            "assumptions": assumptions,
            "candidate_paths": reasoning["candidate_paths"],
            "evaluations": reasoning["evaluations"],
            "material_unknowns": reasoning["material_unknowns"],
        },
        "recommendation": {
            "outcome": recommendation["outcome"],
            **({"candidate_path_ref": chosen} if chosen is not None else {}),
            **(
                {"rationale_refs": recommendation["rationale_refs"]}
                if "rationale_refs" in recommendation
                else {}
            ),
            "authority_effect": "none",
        },
        "provenance": {
            "assembled_by": "ops/autonomy/strategic_reconcile.py episode",
            "producer_role": (schema.get("instance_semantics") or {}).get("producer_role"),
            "schema_artifact_id": schema.get("artifact_id"),
            "plan": plan_provenance,
            "evidence_bundle_digest": semantic_digest(evidence) if evidence is not None else None,
            "state_refs": sorted(
                scope["state_ref"]
                for scope in _dicts(state.get("scopes") if isinstance(state, dict) else None)
                if _is_ref(scope.get("state_ref"))
            ),
            "carried_as_assumptions": carried,
            "authority_effect": "none",
        },
    }
    if closure_ref is not None:
        document["affected_closure"] = closure_ref
    document["episode_digest"] = bound_digest(document, "episode_digest")
    findings = schema_findings(document, schema, "episode")
    if findings:
        reasons.append("EPISODE_SCHEMA_INVALID")
        return refused("REJECTED", findings=findings)
    gaps = [
        f"{key}: strategic_planning_episode_schema has no field for it; carried as "
        "workspace.assumptions"
        for key in carried
    ]
    return {
        "schema": ASSEMBLY_SCHEMA_ID,
        "status": "ASSEMBLED",
        "reasons": [],
        "episode": document,
        "episode_digest_binding": "BOUND_BY_DECLARED_RULE",
        "schema_gaps": gaps,
        "revision_candidate": (
            "propose_revision: emit one separate revision candidate (strategic_plan.py "
            "candidate) citing this episode's ref and digest"
            if proposes
            else None
        ),
        "writes": "none",
        "authority_effect": "none",
        "trigger_sources_accepted": len(accepted),
    }


# --------------------------------------------------------------------------- CLI


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _source(path: Path) -> tuple[str, Any]:
    """``(name, document)``; an unreadable evidence source is ``None``, reported not raised."""
    try:
        return path.name, _read(path)
    except (OSError, ValueError):
        return path.name, None


def _affects(values: Sequence[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for value in values:
        item_ref, sep, plan_ref = value.rpartition("=")
        if not sep or not item_ref.strip() or not plan_ref.strip():
            raise Refused(f"AFFECTS_INVALID: {value!r} is not TRIGGER_REF=PLAN_REF")
        pairs.append((item_ref, plan_ref))
    return pairs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_reconcile.py")
    sub = parser.add_subparsers(dest="command", required=True)
    trig = sub.add_parser("trigger", help="one merged PR -> one trigger_sources item")
    trig.add_argument("--repo", required=True)
    trig.add_argument("--evidence", type=Path, required=True)
    evid = sub.add_parser("evidence", help="evidence bundle from the existing readers' outputs")
    evid.add_argument("--trigger", type=Path, action="append", default=[])
    evid.add_argument("--state", type=Path, default=None)
    evid.add_argument(
        "--cc-snapshot", "--cc-export", dest="cc_snapshot", type=Path, action="append", default=[]
    )
    evid.add_argument("--intel-index", type=Path, default=None)
    evid.add_argument("--no-intel", action="store_true")
    clos = sub.add_parser("closure", help="affected strategic closure of one verified revision")
    clos.add_argument("--revision", type=Path, required=True)
    clos.add_argument("--evidence", type=Path, required=True)
    clos.add_argument("--affects", action="append", default=[], metavar="TRIGGER_REF=PLAN_REF")
    clos.add_argument("--trigger-ref", action="append", default=[])
    clos.add_argument("--closure-ref", default=None)
    clos.add_argument("--satisfied-at", required=True, choices=RUNGS)
    clos.add_argument("--accept-recorded-admission", action="store_true")
    clas = sub.add_parser("classify", help="ADVANCE / PARK / ESCALATE for one proposed item")
    clas.add_argument("--file", type=Path, required=True)
    clas.add_argument("--revision", type=Path, default=None)
    clas.add_argument("--accept-recorded-admission", action="store_true")
    epi = sub.add_parser("episode", help="assemble a planning episode (refuses per input)")
    epi.add_argument("--trigger", type=Path, action="append", default=[])
    epi.add_argument("--revision", type=Path, default=None)
    epi.add_argument("--reasoning", type=Path, default=None)
    epi.add_argument("--workspace", type=Path, default=None, help="holds the consume receipt")
    epi.add_argument("--meta-view-ref", default=None, help="which consumed view")
    epi.add_argument("--accept-recorded-admission", action="store_true")
    epi.add_argument("--evidence", type=Path, default=None)
    epi.add_argument("--state", type=Path, default=None)
    epi.add_argument("--closure", type=Path, default=None)
    epi.add_argument("--inaugural", type=Path, default=None)
    args = parser.parse_args(argv)

    def optional(path: Path | None) -> Any:
        return _read(path) if path is not None else None

    try:
        if args.command == "trigger":
            out = trigger_source(_read(args.evidence), args.repo)
            print(json.dumps({"status": "RECORDED", **out}, indent=2, sort_keys=True))
            return 0
        if args.command == "evidence":
            state = _source(args.state)[1] if args.state is not None else None
            if args.state is not None and state is None:
                state = {"schema": "unreadable"}
            bundle = evidence_bundle(
                triggers=[_source(path) for path in args.trigger],
                state=state,
                cc_snapshots=[_source(path) for path in args.cc_snapshot],
                intel=not args.no_intel,
                intel_index=args.intel_index,
            )
            print(json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=False))
            return 0
        if args.command == "closure":
            result = derive_closure(
                _read(args.revision),
                _read(args.evidence),
                affects=_affects(args.affects),
                trigger_refs=args.trigger_ref,
                closure_ref=args.closure_ref,
                satisfied_at=args.satisfied_at,
                accept_recorded_admission=args.accept_recorded_admission,
            )
            print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
            return {"DERIVED": 0, "DERIVED_DIGEST_UNBOUND": 3}.get(result["status"], 1)
        if args.command == "classify":
            verdict = classify(
                _read(args.file),
                load_scope_discipline(),
                optional(args.revision),
                accept_recorded_admission=args.accept_recorded_admission,
            )
            print(json.dumps(verdict, indent=2, sort_keys=True, ensure_ascii=False))
            return 0 if verdict["status"] == "CLASSIFIED" else 1
        result = assemble_episode(
            revision=optional(args.revision),
            triggers=[_read(path) for path in args.trigger],
            reasoning=optional(args.reasoning),
            workspace=args.workspace,
            meta_view_ref=args.meta_view_ref,
            evidence=optional(args.evidence),
            state=optional(args.state),
            closure=optional(args.closure),
            inaugural=optional(args.inaugural),
            accept_recorded_admission=args.accept_recorded_admission,
        )
    except Refused as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc)}, sort_keys=True))
        return 1
    except (strategic_plan.ProjectionUnreadable, ModeUnreadable) as exc:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(exc)}, sort_keys=True))
        return 2
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": f"UNREADABLE: {exc.__class__.__name__}"}))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if result["status"] == "ASSEMBLED" else 1


if __name__ == "__main__":
    sys.exit(main())
