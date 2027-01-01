#!/usr/bin/env python3
"""Evidence-driven Plan reconciliation: verified outcomes in, nothing authoritative out (FP-1 S6).

FP-1 outcome 6 (MC-A330, MC-A359). Evidence flows upward; authority does not
(founder-promotion 07:87). The reconciliation record is the
``l9.strategic-planning-episode/v1`` of ``strategic_planning_episode_schema``, projected into
``generated/governance/strategic_planning_context``: non-authoritative, ``authority_effect:
none``, and a ``propose_revision`` outcome still needs a separate revision candidate
(``strategic_plan.py candidate``), which never self-admits.

Every subcommand reads files the caller names (and, with ``--bundle``, this host session's own
transcript, for the operator events the Plan's admissions cite) and prints one JSON document.
None writes a Plan, Memory or State, and none opens the network unless ``--live`` is given. A
record that has to be stored goes through the builders of ``ops/memory/plan_write.py``
(``python -m ops.memory.plan_write episode``); this module builds no Memory argument. Every
document says ``authority_effect: none``. Rules are read from the bound projection and
``governance/planner-mode/MODE.yaml`` at run time.

**Claims and proofs.** A file a caller hands in is a claim. It is carried, cited and checked
for self-consistency, and it never proves a readiness rung: nothing in a file is signed, and a
self-consistent file can be written by hand. A rung is assigned only from what this module
fetched itself, in the same process, from the publisher: a pull request from GitHub's REST
API, a snapshot from the Command Center through ``ops/command_center_client.py``. That client
names three readers (``status``, ``read``, ``export``) and none of them returns the full
snapshot, so this module calls the client's own ``fetch`` with ``/api/snapshot``. A named
snapshot reader is an obligation for the client's owner; no second HTTP client is added here.
A live fetch trusts this host's ``gh`` binary (asked for ``github.com`` only, its path recorded
beside every answer) and this host's network, so it is evidence fetched by this process, not
proof against the machine it runs on. So:

- claims: trigger files, a ``planner_state.py`` snapshot, the brief index, a Command Center
  snapshot or export file, and an evidence bundle read back from a file. Each item keeps what
  its file asserts in ``source_claim`` (a rung, a claim status) and is ``rung: UNKNOWN``,
  ``claim_status: hypothesized``. A claim ranks nothing, contradicts nothing and seeds no
  closure, whether or not ``--trigger-ref`` names it.
- proofs: only items with ``provenance: fetched_in_process``, made by ``evidence --live`` or
  ``closure --live``. Ranking (``--satisfied-at``, ``newly_eligible``) reads ``rung`` only,
  and a contradiction counts only when a check made in this process found it. What a trigger
  file says never contradicts a Plan node: only GitHub answering that a pull request is not
  merged does, and only for a node that cites that pull request, or a commit GitHub says is
  its head or merge commit.

A verified Plan revision has one source, ``_verified_revision``: the admission verifier
(``strategic_plan.retrieve_verify_file``, ADR-0064) run in this process on a Memory read bundle
(``--bundle``, ``l9.strategic-plan-memory-read/v1``, ``ops/memory/PLAN_WRITE_CONTRACT.md``). It
is handed the bundle path and the mode contract and nothing else; operator events come only
from the host's own transcript. No subcommand reads a retrieval verdict or a bare revision
from a file: given as ``--bundle``, either is ``RETRIEVAL_FAILED``. Only ``VERIFIED`` is a
revision. Every other status is a refusal that carries that status and the reader's reasons
verbatim: ``PLAN_REVISION_ABSENT`` when no bundle was given or absence was proven,
``PLAN_REVISION_NOT_VERIFIED`` for the rest, because a failed or doubtful read is not "no
Plan". On the projection bound today no admission can verify (its digest and authority
resolution rules are not declared), so ``closure``, ``classify --bundle`` and ``episode`` refuse.

Whenever a bundle was read, the output has a ``plan_reading`` block: the reader's own
``status``, ``reasons``, ``revision_ref``, ``withdrawn`` and ``warnings`` (such as
``HEAD_ADMISSION_WITHDRAWN``, ``REVOKED_ANCESTOR``, ``DUPLICATE_MANIFEST``), repeated and not
interpreted. A revision can be VERIFIED because the one stored over it was withdrawn; the
block is where that is said. It is kept when another input is then refused or unreadable, and
an episode carries it in its own ``provenance``.

Other inputs are checked as far as they can be and are otherwise trusted as the unmodified
output of their tool: a closure is derived again by the episode itself, and a supplied closure
file must equal that; an evidence bundle or State snapshot an episode cites must have the
shape its tool writes; the Current Meta View must be an entry of the workspace's consumption
receipt whose digests equal the committed composed view it names. This module cannot verify
that those files came from their tools, that the consumption receipt was written in this
session, or the authority and intent refs of an inaugural episode, which no admitted Plan
carries yet.

``trigger`` turns one merged pull request, as returned by
``GET /repos/{owner}/{repo}/pulls/{number}``, into a ``trigger_sources`` item. It refuses a PR
that is not merged or lacks a full merge or head SHA. The item's ``digest`` is the org
``semantic_digest`` of the ``evidence`` record printed beside it, so anyone can reproduce it.

``evidence`` builds the ``l9.planner-evidence/v1`` bundle from the existing readers' outputs:
``trigger`` files, a ``planner_state.py`` snapshot, a ``planner_ceg.py frontier`` reading, the
Executive Intelligence Brief index
(through ``ops/scripts/intelligence_index.py``) and Command Center snapshot files. Without
``--live`` it makes no network call and every item has ``rung: UNKNOWN``. With ``--live``:

- ``implemented``: GitHub REST ``GET repos/{o}/{r}/pulls/{n}`` (``gh api``, REST only) answers
  merged, with the head and merge commit SHAs the trigger file names, into the branch
  ``GET repos/{o}/{r}`` names as the default. Every compared value is GitHub's: a file that
  differs is reported ``FILE_DISAGREES_WITH_PUBLISHER`` (and ``contradicted`` when it differs
  on the merge or its commits), and a merge into another branch is ``UNKNOWN`` with
  ``MERGED_TO_NON_DEFAULT_BASE``.
- ``deployed``: a fetched Command Center ``health.deployments`` row whose l9-deploy run
  concluded ``success`` in the ``production`` environment and whose commit is, or by GitHub's
  compare contains, the merge commit of a pull request verified above. The same repository
  alone is never enough.
- ``qualified``: a fetched ``exec.conformance`` receipt row with verdict ``pass``, grade
  ``canonical`` and Conformance's own verification, whose ``source_revision`` is, or by
  GitHub's compare contains, such a merge commit. Otherwise the row stays ``UNKNOWN`` with
  ``CONFORMANCE_ROW_NOT_BOUND_TO_SUBJECT``.
- ``operational``, ``consumed``, ``demonstrated_value``: no publisher record proves them.
  They are unreachable and stay ``UNKNOWN``.

A fetched snapshot is used only when its digest and integrity recompute by the service's rule
and it is not stale by its own sealed ``generated_at``. State records and briefs are written by
agents and never raise a rung; a State item carries its locator and a fixed statement, never
State payload text, and names in ``context_refs`` the Plan node its campaign recorded. A CEG
item carries the counts CEG computed for one Plan node of the projected revision. It is a claim
(``hypothesized``): a graph of what the Plan states and Topology observed proves neither
readiness nor value. A frontier that is not ``CURRENT`` against the verified Plan gives no item,
and an episode refuses one read from another revision (``CEG_FRONTIER_NOT_THIS_REVISION``).
A source that could not be read or fetched is listed in ``unavailable_sources``; it is never
dropped. ``persistable`` is the bundle without any statement.

``closure`` derives the Affected Strategic Closure (``affected_strategic_closure_schema``) of
one verified Plan revision for one set of triggers. The projection declares that it does not
define the closure algorithm, so the reachability used here is mode-local and is named in the
document's provenance. ``newly_eligible``, ``superseded`` and ``possibly_unnecessary`` are
derived from it and are not authoritative. A bundle read from ``--evidence FILE`` is claims
only, so nothing becomes ``newly_eligible`` from it; ``--live --trigger`` builds the evidence
in-process instead.

``classify`` labels one proposed item ADVANCE, PARK or ESCALATE by the definitions and the
``promotion_rule`` of MODE.yaml ``scope_discipline``. The labels are mode-local, never Plan node
kinds, and there is no score. A missing input is a refusal that names it. Without ``--bundle``
nothing is checked against the Plan, and ``basis.plan_resolution`` of every label says
``NOT_CHECKED``. With it, that field says how each named ref resolves in the verified revision,
and a ref that does not resolve as what it is named for refuses the classification, as does a
``--bundle`` that gives no verified revision, whatever the label would be.

``episode`` assembles a planning episode. Each refusal depends on its own input:

- ``NO_TRIGGER_SOURCES``: no supplied file is a valid ``trigger`` output, or with ``--live``
  none could be confirmed (the details say why).
- ``TRIGGER_CONTRADICTED``: with ``--live``, GitHub's answer contradicts a trigger file.
- ``PLAN_REVISION_ABSENT``: no ``--bundle``, or the reader proved absence. ``PROVEN_ABSENT``
  clears it only when the projection declares the inaugural case (Foundation obligation F-1,
  ``INAUGURAL_EPISODE_RULE``); the episode then binds the absent revision the graph schema
  declares.
- ``PLAN_REVISION_NOT_VERIFIED``: the reader answered any other status but ``VERIFIED``.
- ``META_VIEW_SOURCE_UNDECLARED``: ``current_meta_view`` is required and the projection declares
  no source for it (F-3, ``META_VIEW_RULES``). Declared, the value is the composition profile
  ref and composition digest of one composed projection listed in the workspace's consumption
  receipt (``planner_mode.py consume``) and equal to the committed view that entry names;
  otherwise ``META_VIEW_NOT_RESOLVED``. There is no absent value.
- ``EPISODE_DIGEST_RULE_UNDECLARED``: ``episode_digest`` is required and the projection does not
  declare which content it binds (F-2, ``strategic_plan.EPISODE_DIGEST_RULE``); this module
  will not invent that rule (L9-UNKNOWN-001).

On the projection bound today the last two always apply, so ``episode`` still refuses.

With ``--live`` a trigger counts, and is cited, only when GitHub confirmed it in this run. One
that could not be confirmed (a failed fetch, a merge into another branch) is listed under
``unconfirmed_triggers`` with the reason, in the output and in the episode's provenance, and
is not among its trigger sources. Without ``--live`` the triggers are the files' claims.

The episode derives the affected closure itself from the verified revision and the triggers
GitHub confirmed, and cites that; without ``--live`` it cites no closure. ``--closure FILE`` is
a cross-check only: it must equal the closure derived here (``--affects`` and
``--closure-ref`` as they were given to ``closure``), or the episode refuses with
``CLOSURE_NOT_BOUND``. ``--evidence`` and ``--state`` bundles are shape-checked before use
(``EVIDENCE_INVALID``, ``STATE_SNAPSHOT_INVALID``).

Usage: strategic_reconcile.py trigger --repo OWNER/NAME --evidence PR.json
       strategic_reconcile.py evidence [--trigger T.json ...] [--state SNAPSHOT.json]
           [--ceg FRONTIER.json] [--cc-snapshot SNAPSHOT.json ...]
           [--intel-index INDEX.json | --no-intel]
           [--live [--cc-window WINDOW ...]]
       strategic_reconcile.py closure --bundle MEMORY_READ.json --satisfied-at RUNG
           (--evidence EVIDENCE.json | --live --trigger T.json ... [--cc-window WINDOW ...])
           [--affects TRIGGER_REF=PLAN_REF ...] [--trigger-ref REF ...]
           [--closure-ref REF]
       strategic_reconcile.py classify --file ITEM.json [--bundle MEMORY_READ.json]
       strategic_reconcile.py episode --trigger TRIGGER.json [--bundle MEMORY_READ.json]
           [--reasoning R.json] [--workspace DIR [--meta-view-ref REF]]
           [--evidence EVIDENCE.json] [--state SNAPSHOT.json] [--live]
           [--closure CLOSURE.json] [--affects TRIGGER_REF=PLAN_REF ...] [--closure-ref REF]
           [--inaugural HEADER.json]
Before ``--bundle``, call ``get_event`` in this session for every event the bundle's manifests
and revocations cite (``strategic_plan.py retrieve-verify`` names them).
Exit codes: 0 recorded, built, derived, classified or assembled; 1 refused or rejected (every
retrieval status but VERIFIED is one refusal; ``plan_reading.status`` says which); 2 the bound
projection or MODE.yaml is unreadable; 3 closure derived but its digest is unbound.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _path in (str(_HERE.parents[1]), str(_HERE)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import strategic_plan  # noqa: E402

from ops.memory.plan_write import canonical_json, semantic_digest  # noqa: E402

SHA = re.compile(r"^[0-9a-f]{40}$")
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class Refused(Exception):
    """A reconciliation input cannot be accepted; the message names why."""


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
            "digest": semantic_digest(evidence),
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
    try:
        digest = semantic_digest(evidence)
    except ValueError:
        return False  # a value canonical JSON cannot carry (NaN, a lone surrogate)
    return (
        source.get("ref") == f"pr:{repo}#{number}@{head_sha}"
        and source.get("change_ref") == f"commit:{repo}@{merge_sha}"
        and source.get("digest") == digest
    )


# --------------------------------------------------------------------------- shared seams

REPO = Path(__file__).resolve().parents[2]
CLOSURE_SCHEMA = "affected_strategic_closure_schema"
MODE_PATH = REPO / "governance/planner-mode/MODE.yaml"

EVIDENCE_SCHEMA_ID = "l9.planner-evidence/v1"
STATE_SNAPSHOT_SCHEMA_ID = "l9.planner-state-snapshot/v1"
CEG_FRONTIER_SCHEMA_ID = "l9.planner-ceg-frontier/v1"
CLOSURE_RESULT_SCHEMA_ID = "l9.planner-closure/v1"
CLASSIFICATION_SCHEMA_ID = "l9.planner-scope-classification/v1"
ASSEMBLY_SCHEMA_ID = "l9.strategic-planning-episode-assembly/v1"

#: The Foundation rule ids below were admitted in Quantum-L9/.github v3.64.0. A committed bundle
#: that predates it lacks them. Each is looked up in the projected schema at run time and acts
#: only when it is there; until then the named refusal stands. The digest rules (F-2) and
#: the absent revision (F-1) are named once, in strategic_plan.py. The two below concern
#: episodes only and strategic_plan.py does not name them.

#: F-1 (initialization): an entry of strategic_planning_episode_schema ``semantic_rules``. With
#: it, an episode over a lineage with no admitted revision binds the absent revision, whose
#: ``revision_ref`` and ``graph_digest`` are read from strategic_plan_graph_schema
#: ``payload.revision_rules.absent_revision``, never written here.
INAUGURAL_EPISODE_RULE = (
    "episode_over_plan_lineage_without_admitted_revision_binds_absent_revision_as_"
    "plan_revision_ref_and_plan_graph_digest"
)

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


def closure_findings(doc: Any, schema: Mapping[str, Any]) -> list[str]:
    """Every way ``doc`` departs from the projected closure schema. Repairs nothing.

    ``strategic_plan`` has a public checker for a graph, a candidate and an episode and none
    for a closure, so this hands the closure schema to the record checker those three share.
    """
    findings: list[str] = []
    spec = {"fields": schema["properties"], "required": schema.get("required", [])}
    strategic_plan._check_record("closure", doc, spec, findings)
    return findings


def rules_listed(schema: dict[str, Any], *rule_ids: str) -> bool:
    """Does the projected schema's ``semantic_rules`` carry every one of ``rule_ids``?"""
    return all(strategic_plan.rule_listed(schema, rule) for rule in rule_ids)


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


#: Minted only inside this module. Whatever carries it was produced in this process: it was
#: not read back from a file, and a caller cannot construct it from a document.
_MINT = object()


class _Retrieval:
    """A ``VERIFIED`` retrieval verdict the admission verifier produced in this process.

    Only :func:`_verified_revision` mints one. Every function that needs a verified revision
    accepts exactly this type: a document that merely says ``VERIFIED``, from a file or from a
    caller, is a claim and is refused, and so is a subclass, which could skip the token.
    """

    __slots__ = ("document",)

    def __init__(self, document: Mapping[str, Any], token: object) -> None:
        if token is not _MINT:
            raise TypeError("only _verified_revision mints a retrieval verdict")
        self.document = dict(document)


class RevisionRefused:
    """A retrieval verdict of any other status: there is no revision to reason over.

    Minted by :func:`_verified_revision` only, because one of these statuses,
    ``PROVEN_ABSENT``, is itself a proof an inaugural episode rests on.
    """

    __slots__ = ("document",)

    def __init__(self, document: Mapping[str, Any], token: object) -> None:
        if token is not _MINT:
            raise TypeError("only _verified_revision mints a retrieval refusal")
        self.document = dict(document)

    @property
    def reason(self) -> str:
        """The reader's status and its reasons, verbatim."""
        status, reasons = self.document["status"], self.document["reasons"]
        return f"{status}: {'; '.join(reasons)}" if reasons else str(status)


class _InProcessEvidence(dict[str, Any]):
    """An evidence bundle built by :func:`evidence_bundle` in this process.

    Only that function mints one. A plain mapping, such as a bundle read back from a file, is
    a set of claims whatever its items say about themselves, and ranks and seeds nothing.
    """

    def __init__(self, document: Mapping[str, Any], token: object) -> None:
        if token is not _MINT:
            raise TypeError("only evidence_bundle mints an in-process evidence bundle")
        super().__init__(document)


NOT_VERIFIED_HERE = (
    "a verified Plan revision comes only from the admission verifier run in this process on a "
    "Memory read bundle; a document passed by a caller is a claim"
)
PLAN_REVISION_ABSENT = "PLAN_REVISION_ABSENT"
PLAN_REVISION_NOT_VERIFIED = "PLAN_REVISION_NOT_VERIFIED"
PROVEN_ABSENT = "PROVEN_ABSENT"


def _verified_revision(
    bundle_path: Path | None, mode_contract: Path | None
) -> _Retrieval | RevisionRefused | None:
    """The one source of a verified Plan revision (or of a proven absence).

    Runs ``strategic_plan.retrieve_verify_file`` here, in-process, on the Memory read bundle at
    ``bundle_path`` under the retrieval key of ``mode_contract``. Those two paths are all it is
    given: the verifier takes operator events only from the host's own transcript, never from
    a file and never from a CLI argument. ``VERIFIED`` alone is minted as a :class:`_Retrieval`;
    every other status is a :class:`RevisionRefused`. None means no bundle was named.

    Raises ``strategic_plan.ProjectionUnreadable`` when the bound projection cannot be read.
    """
    if bundle_path is None:
        return None
    document = strategic_plan.retrieve_verify_file(bundle_path, mode_contract=mode_contract)
    if document["status"] != strategic_plan.VERIFIED:
        return RevisionRefused(document, _MINT)
    return _Retrieval(document, _MINT)


def verified_revision(retrieval: Any) -> tuple[dict[str, Any] | None, str]:
    """``(graph, "")`` for a minted ``VERIFIED`` verdict, else ``(None, why not)``.

    Accepts only a :class:`_Retrieval`. Its verdicts are then read, not re-derived: status,
    graph digest binding and admission all ``VERIFIED``, and the plan ref, revision ref and
    graph digest it states must be those of the revision it carries.
    """
    if retrieval is None:
        return None, "no Memory read bundle was supplied (--bundle)"
    if type(retrieval) is RevisionRefused:
        return None, retrieval.reason
    if type(retrieval) is not _Retrieval:
        return None, NOT_VERIFIED_HERE
    document = retrieval.document
    if document.get("schema") != strategic_plan.RETRIEVAL_SCHEMA:
        return None, f"the verdict is not a {strategic_plan.RETRIEVAL_SCHEMA}"
    if document.get("status") != strategic_plan.VERIFIED:
        return None, f"retrieval status is {document.get('status')!r}, not 'VERIFIED'"
    if document.get("authority_effect") != "none":
        return None, "the retrieval document does not say authority_effect: none"
    if document.get("graph_digest_binding") != strategic_plan.VERIFIED:
        return None, (
            f"graph_digest_binding is {document.get('graph_digest_binding')!r}: the graph "
            "digest is not shown to bind the revision content"
        )
    admission = document.get("admission")
    admitted = admission.get("status") if isinstance(admission, dict) else None
    if admitted != strategic_plan.VERIFIED:
        return None, f"admission status is {admitted!r}"
    graph = document.get("revision")
    if not isinstance(graph, dict):
        return None, "the retrieval document carries no revision"
    for field in ("plan_ref", "revision_ref", "graph_digest"):
        if not _is_ref(document.get(field)) or document.get(field) != graph.get(field):
            return None, f"retrieval {field} does not match the revision it carries"
    return graph, ""


def _refusal_code(retrieval: Any) -> str:
    """The reason code of a missing revision. Only "none was given" and a proven absence are
    absence; a read that failed, or proved less than VERIFIED, is never reported as "no Plan"."""
    if retrieval is None:
        return PLAN_REVISION_ABSENT
    if type(retrieval) is RevisionRefused and retrieval.document["status"] == PROVEN_ABSENT:
        return PLAN_REVISION_ABSENT
    return PLAN_REVISION_NOT_VERIFIED


#: What an output repeats of the reader's verdict.
_READING_KEYS = ("status", "reasons", "revision_ref", "withdrawn", "warnings")


def plan_reading(retrieval: Any) -> dict[str, Any]:
    """``{"plan_reading": ...}`` for an output whose Plan was read in this process, else ``{}``.

    The reader's own fields as it emitted them. Nothing here interprets them: a withdrawal
    over the head changes no label, closure or episode, and is never left out.
    """
    if type(retrieval) not in (_Retrieval, RevisionRefused):
        return {}
    return {"plan_reading": {key: retrieval.document[key] for key in _READING_KEYS}}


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
CEG_FRONTIER = "ceg_strategic_frontier"
EIE_FIELD_EVIDENCE = "eie_field_evidence"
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


#: Where an item's content came from. Only FETCHED may carry a rung above UNKNOWN.
CALLER_FILE = "caller_supplied_file"
FETCHED = "fetched_in_process"

#: The existing Command Center client, and the reason recorded when it offers no way to
#: fetch the full snapshot.
CC_CLIENT = REPO / "ops/command_center_client.py"
CC_SNAPSHOT_PATH = "/api/snapshot"
SNAPSHOT_FETCH_NOT_AVAILABLE = "SNAPSHOT_FETCH_NOT_AVAILABLE_IN_CLIENT"
#: Said beside every Command Center fetch that did not give a usable snapshot.
CC_FETCH_NOTE = (
    "fetched with ops/command_center_client.py fetch('/api/snapshot'), which is not one of "
    "that client's named readers (status, read, export); a named snapshot reader is an "
    "obligation for the client's owner"
)
#: Windows fetched in live mode: ``now`` carries the health view (deployments) and ``today``
#: the executive view (conformance) (l9-command-center agent_api.py CURRENT_VIEWS/REPORT_VIEWS).
CC_LIVE_WINDOWS = ("now", "today")
#: When the service itself calls a snapshot stale, by window kind (snapshot.py:39-46, :239).
CC_STALE_AFTER = {
    "now": timedelta(minutes=35),
    "1h": timedelta(minutes=130),
    "today": timedelta(hours=26),
    "7d": timedelta(days=2),
    "30d": timedelta(days=3),
}
#: The environment the service treats as production (derive_actions.py:135).
CC_PRODUCTION = "production"
#: The only GitHub REST paths live mode asks for: a repository, one of its pull requests,
#: and a comparison of two full commit SHAs.
_REST_PATH = re.compile(
    r"^repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
    r"(|/pulls/[1-9][0-9]*|/compare/[0-9a-f]{40}\.\.\.[0-9a-f]{40})$"
)
#: The one host live mode asks, whatever this machine's ``gh`` is configured for.
GITHUB_HOST = "github.com"
#: Environment that would send ``gh`` to another host or hand it another host's token.
GH_HOST_OVERRIDES = ("GH_HOST", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_REPO")


class FetchFailed(Exception):
    """A live fetch did not return the publisher's answer; the message names why."""


def gh_binary() -> str | None:
    """The ``gh`` executable this process would run, resolved on ``PATH``."""
    return shutil.which("gh")


def github_rest(path: str) -> Any:
    """One GitHub REST GET through ``gh api``. REST only: never GraphQL, never ``gh pr``.

    Always asks ``github.com``: the host is named on the command line and the environment's
    host overrides are removed from the child process. The binary is whatever ``gh`` this
    machine resolves, so the answer is fetched by this process, not proven against the machine.
    """
    import subprocess  # noqa: PLC0415 - only live mode starts a process

    if not _REST_PATH.match(path):
        raise FetchFailed("REST_PATH_REFUSED")
    binary = gh_binary()
    if binary is None:
        raise FetchFailed("gh is not installed")
    environment = {k: v for k, v in os.environ.items() if k not in GH_HOST_OVERRIDES}
    try:
        done = subprocess.run(  # noqa: S603 - a fixed argv; the path matched _REST_PATH
            [binary, "api", "--hostname", GITHUB_HOST, "--method", "GET", path],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
            env=environment,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise FetchFailed(f"gh api: {exc.__class__.__name__}") from exc
    if done.returncode != 0:
        raise FetchFailed(f"gh api exited {done.returncode}")
    try:
        return json.loads(done.stdout)
    except ValueError as exc:
        raise FetchFailed("gh api answered non-JSON") from exc


def _cc_client() -> Any:
    """``ops/command_center_client.py``, loaded only in live mode."""
    spec = importlib.util.spec_from_file_location("l9_command_center_client", CC_CLIENT)
    if spec is None or spec.loader is None:
        raise FetchFailed(SNAPSHOT_FETCH_NOT_AVAILABLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def command_center_snapshot(window: str) -> Any:
    """The ``GET /api/snapshot`` document, through the existing client's own GET and token.

    No HTTP client is added here. If the client stops offering ``fetch``, Command Center
    rungs become unreachable and the reason says so.
    """
    try:
        client = _cc_client()
    except (OSError, ImportError) as exc:
        raise FetchFailed(SNAPSHOT_FETCH_NOT_AVAILABLE) from exc
    fetch = getattr(client, "fetch", None)
    if not callable(fetch):
        raise FetchFailed(SNAPSHOT_FETCH_NOT_AVAILABLE)
    refusals: tuple[type[BaseException], ...] = tuple(
        kind
        for kind in (getattr(client, "Unavailable", None), getattr(client, "RequestRefused", None))
        if isinstance(kind, type) and issubclass(kind, BaseException)
    )
    try:
        return json.loads(fetch(CC_SNAPSHOT_PATH, {"window": window}))
    except refusals as exc:
        raise FetchFailed(f"{exc.__class__.__name__}: {_short(exc, 120)}") from exc
    except (OSError, ValueError, TypeError) as exc:
        raise FetchFailed(exc.__class__.__name__) from exc


class LiveFetchers:
    """What live mode asks the publishers, in-process. Tests replace these; nothing else does.

    A plain class, not a dataclass: this module is also loaded by file path without being
    registered in ``sys.modules``, which a dataclass with postponed annotations cannot survive.
    """

    def __init__(
        self,
        github: Callable[[str], Any] = github_rest,
        command_center: Callable[[str], Any] = command_center_snapshot,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        cc_windows: tuple[str, ...] = CC_LIVE_WINDOWS,
        github_fetched_with: str | None = None,
    ) -> None:
        self.github = github
        self.command_center = command_center
        self.now = now
        self.cc_windows = cc_windows
        #: What answered for GitHub: the resolved ``gh`` binary, recorded beside every answer.
        self.github_fetched_with = github_fetched_with or (
            f"{gh_binary() or 'gh (not found)'} api --hostname {GITHUB_HOST}"
        )


def _stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _item(
    ref: str,
    digest: str,
    kind: str,
    locator: str,
    statement: str,
    *,
    subject_refs: Sequence[str] = (),
    context_refs: Sequence[str] = (),
    claim_status: str = "observed",
    source_claim: dict[str, str] | None = None,
) -> dict[str, Any]:
    """One evidence item as a claim: ``rung`` is UNKNOWN until a live fetch proves one.

    ``subject_refs`` name exactly what the item is about (a pull request, a commit).
    ``context_refs`` name containers it sits in (a repository, a product, a campaign) and
    never tie it to a Plan dependency.
    """
    return {
        "ref": ref,
        "digest": digest,
        "source": {"kind": kind, "locator": locator},
        "subject_refs": sorted(set(subject_refs)),
        "context_refs": sorted(set(context_refs)),
        "rung": UNKNOWN_RUNG,
        "source_claim": source_claim,
        "provenance": CALLER_FILE,
        "claim_status": claim_status,
        "statement": _short(statement),
    }


def _proved(item: dict[str, Any], rung: str, moment: datetime, publisher: dict[str, Any]) -> None:
    """The one place a rung is assigned: the content was fetched in this process."""
    item.update(rung=rung, provenance=FETCHED, fetched_at=_stamp(moment), publisher=publisher)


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
        context_refs=[f"repo:{repo}"],
        source_claim={
            "rung": "implemented",
            "basis": "the trigger file states the pull request merged with these SHAs",
        },
    )


def _verify_trigger(
    item: dict[str, Any],
    trigger: Mapping[str, Any],
    live: LiveFetchers,
    unavailable: list[dict[str, str]],
) -> bool:
    """Ask GitHub about the pull request. True when GitHub's own answer proves ``implemented``.

    The rung is decided from what GitHub returned, never from the file: merged, with the head
    and merge commit the file names, into the repository's default branch. A file that states
    anything else is reported ``FILE_DISAGREES_WITH_PUBLISHER`` and GitHub's value is kept.
    """
    evidence = trigger["evidence"]
    repo = evidence["repository"]
    path = f"repos/{repo}/pulls/{evidence['pull_request']}"
    try:
        pull = live.github(path)
        repository = live.github(f"repos/{repo}")
        if not isinstance(pull, dict) or not isinstance(repository, dict):
            raise FetchFailed("GitHub answered no object")
        default_branch = repository.get("default_branch")
        if not _is_ref(default_branch):
            raise FetchFailed("GitHub named no default branch")
    except FetchFailed as exc:
        unavailable.append(
            {"kind": MERGED_PR, "locator": item["ref"], "reason": f"LIVE_FETCH_FAILED: {exc}"}
        )
        return False
    head, base = pull.get("head"), pull.get("base")
    fetched = {
        "merged": pull.get("merged") is True,
        "head_sha": head.get("sha") if isinstance(head, dict) else None,
        "merge_commit_sha": pull.get("merge_commit_sha"),
        "base_ref": base.get("ref") if isinstance(base, dict) else None,
        "merged_at": pull.get("merged_at"),
    }
    publisher = {
        "source": "GitHub REST",
        "fetched_with": live.github_fetched_with,
        "request": f"GET {path}",
        "repository": repo,
        "pull_request": evidence["pull_request"],
        **{key: fetched[key] for key in ("head_sha", "merge_commit_sha", "base_ref", "merged_at")},
        "default_branch": default_branch,
    }
    differs = [key for key, value in fetched.items() if value != evidence.get(key)]
    if differs:
        item["live_check"] = {
            "outcome": "FILE_DISAGREES_WITH_PUBLISHER",
            "fields": differs,
            "merged": pull.get("merged"),
            "publisher": publisher,
        }
    if {"merged", "head_sha", "merge_commit_sha"} & set(differs):
        # GitHub does not have this pull request merged with these commits: the file's
        # claim is contradicted by a check made in this process. That says the FILE is wrong;
        # whether it says anything about a Plan node is :func:`_contradicts`.
        item["claim_status"] = "contradicted"
        item["rung_reason"] = "FILE_DISAGREES_WITH_PUBLISHER"
        return False
    if fetched["base_ref"] != default_branch:
        # Merged, but into a branch that is not the repository's default: not in the product.
        item["rung_reason"] = "MERGED_TO_NON_DEFAULT_BASE"
        item.setdefault(
            "live_check", {"outcome": "MERGED_TO_NON_DEFAULT_BASE", "publisher": publisher}
        )
        return False
    _proved(item, "implemented", live.now(), publisher)
    return True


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
    if kind == "work":
        return "State holds a campaign's work record."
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
        served = _dicts(summary.get("plan_refs")) if isinstance(summary, dict) else []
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
                context_refs=[
                    *_state_subjects(str(scope.get("scope")), str(scope.get("object"))),
                    *(f"{row.get('plan_revision_ref')}#{row.get('node_ref')}" for row in served),
                ],
            )
        )
    return items, unavailable


def _ceg_items(reading: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """One claim per Plan node of a ``planner_ceg.py frontier`` reading that is CURRENT."""
    if not isinstance(reading, dict) or reading.get("schema") != CEG_FRONTIER_SCHEMA_ID:
        return [], [
            {"kind": CEG_FRONTIER, "reason": f"NOT_A_CEG_FRONTIER: {CEG_FRONTIER_SCHEMA_ID}"}
        ]
    projection, source = reading.get("projection"), reading.get("source")
    current = projection.get("status") if isinstance(projection, dict) else None
    revision = source.get("plan_revision_ref") if isinstance(source, dict) else None
    digest = reading.get("frontier_digest")
    if reading.get("status") != "OK" or current != "CURRENT":
        reason = f"{reading.get('status')}: projection {current}"
        return [], [{"kind": CEG_FRONTIER, "locator": str(revision), "reason": reason}]
    # The digest planner_ceg.py seals its reading with: an edited count is not what CEG answered.
    sealed = {key: reading.get(key) for key in ("source", "nodes", "projection")}
    if not _is_ref(revision) or digest != semantic_digest(sealed):
        return [], [{"kind": CEG_FRONTIER, "reason": "CEG_FRONTIER_DIGEST_MISMATCH"}]
    items: list[dict[str, Any]] = []
    for node in _dicts(reading.get("nodes")):
        ref, dimensions = node.get("node_ref"), node.get("dimensions")
        if not _is_ref(ref) or not isinstance(dimensions, dict):
            continue
        counts = ", ".join(
            f"{name} {'not recorded' if value is None else value}"
            for name, value in sorted(dimensions.items())
        )
        items.append(
            _item(
                f"ceg:{revision}#{ref}@{digest}",
                semantic_digest(node),
                CEG_FRONTIER,
                f"ceg:{reading.get('tenant')}/{reading.get('match_direction')}@{digest}",
                f"CEG computed over the projected Plan revision: {counts}.",
                subject_refs=[str(ref)],
                context_refs=[str(revision)],
                claim_status="hypothesized",
            )
        )
    return items, []


def _intel_reader() -> Any:
    spec = importlib.util.spec_from_file_location("l9_intelligence_index", INTEL_MODULE)
    if spec is None or spec.loader is None:
        raise ImportError(str(INTEL_MODULE))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _eie_items(reading: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """One claim per known field of an ``eie_intelligence.py`` reading, via that module.

    Imported lazily: ``eie_intelligence`` builds items through this module's
    ``_item``, so a top-level import here would be a cycle. EIE evidence is
    intelligence to check -- hypothesized, never a rung.
    """
    import eie_intelligence  # noqa: PLC0415

    return eie_intelligence.eie_items(reading)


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
        "context_refs": [f"repo:{repository}", f"deployment:{project}/{environment}"],
        "locator": row.get("url"),
        "statement": f"l9-deploy run for {project} in {environment}: version {version} at "
        f"{commit}, outcome {row.get('outcome')}.",
        "states": row.get("outcome") == "success" and environment == CC_PRODUCTION,
        "basis": "a successful l9-deploy run in production",
        "repository": repository,
        "commit": commit,
        "identifiers": {
            key: row.get(key) for key in ("project", "environment", "version", "commit")
        },
    }


def _conformance_record(row: Mapping[str, Any]) -> dict[str, Any] | None:
    product, digest = row.get("product"), row.get("receipt_digest")
    if not _is_ref(product) or not _is_digest(digest):
        return None
    verdict, grade = row.get("overall_verdict"), row.get("evidence_grade")
    return {
        "key": f"{product}/{digest}",
        "context_refs": [f"product:{product}"],
        "locator": row.get("link"),
        "statement": f"Conformance receipt for {product}: verdict {verdict}, grade {grade}, "
        f"{row.get('verification')}.",
        "states": verdict == "pass"
        and grade == "canonical"
        and row.get("verification") == "verified",
        "basis": "a canonical conformance pass verified by Conformance's own verifier",
        "repository": None,
        "commit": row.get("source_revision"),
        "identifiers": {
            key: row.get(key) for key in ("product", "receipt_digest", "source_revision")
        },
    }


#: The only Command Center records that can state a rung: ``metric_id -> (rung, key of the
#: rows in the observation's detail, record reader)``. A row states its rung when its
#: reader's ``states`` holds; whether that is a claim or a proof depends on where the snapshot
#: came from (a file: claim; a live fetch: proof, and ``deployed`` also needs the row tied to
#: a verified merge commit). Every other observation is carried at ``UNKNOWN``. Citations are
#: to Quantum-L9/l9-command-center ``src/l9_command_center`` at 3a28c38.
#:
#: ``health.deployments`` -> deployed. The observation is derive_health.py:92-113 and its rows
#: are current_source.py:325-334 over the l9-deploy plan fields of :356-362 (project,
#: environment, version, commit, repository). ``outcome`` is GitHub's own conclusion of the
#: deploy run (:330); the service names the production environment ``production``
#: (derive_actions.py:135). Its own limit applies: a rollback is not shown separately.
#:
#: ``exec.conformance`` -> qualified. The observation is derive_executive.py:271-294 and its
#: rows are receipts_source.py:109-123. Qualification needs Conformance's passing verdict
#: (l9-conformance receipt.py:52), the ``canonical`` grade (receipt.py:252; the service says
#: a rehearsal grade is not qualification, derive_progressive.py:447) and Conformance's own
#: verifier having run (receipts_source.py:92-106). The hosted service reads receipts over
#: GitHub without that verifier (:142), so its rows are "not verified" and state nothing.
CC_RUNG_PROOFS: Mapping[str, tuple[str, str, Any]] = {
    "health.deployments": ("deployed", "rows", _deployment_record),
    "exec.conformance": ("qualified", "receipts", _conformance_record),
}


def _cc_document(document: Any) -> tuple[dict[str, Any] | None, str]:
    """``(snapshot, "")`` for a sealed Command Center snapshot, else why not.

    Accepted: the snapshot itself, or the ``GET /api/snapshot`` payload ``{"snapshot",
    "freshness"}`` (server.py:135-146); the wrapper's ``freshness`` is outside the seal and is
    never read. The ``make cc-export`` hand-off (export_brief.py:25-37) quotes the snapshot's
    digest but omits fields that digest covers, so it cannot be recomputed. A sealed snapshot
    is self-consistent, not authentic: the seal is an unkeyed sha256 anyone can compute.
    """
    if not isinstance(document, dict):
        return None, "EXPORT_UNREADABLE: not a JSON object (a Markdown export cannot be read)"
    if document.get("export") == CC_EXPORT_ID:
        return None, (
            f"EXPORT_UNVERIFIABLE: a {CC_EXPORT_ID} carries the snapshot digest without the "
            "fields it covers; supply the snapshot (GET /api/snapshot)"
        )
    inner = document.get("snapshot")
    snapshot: dict[str, Any] = inner if isinstance(inner, dict) else document
    if snapshot.get("schema") != CC_SNAPSHOT_ID or not isinstance(snapshot.get("views"), dict):
        return None, f"EXPORT_UNVERIFIABLE: not a {CC_SNAPSHOT_ID}"
    if not cc_snapshot_sealed(snapshot):
        return None, "EXPORT_UNVERIFIABLE: digest or integrity does not recompute"
    for view, observations in snapshot["views"].items():
        for observation in _dicts(observations):
            # The service's own content rules (snapshot.py:102-110); its JSON Schema is not
            # available to a consumer.
            coverage = observation.get("coverage")
            if (
                observation.get("state") in ("unavailable", "not_applicable")
                and observation.get("value") is not None
            ) or (
                observation.get("state") == "available"
                and isinstance(coverage, dict)
                and not coverage.get("complete")
            ):
                return None, f"EXPORT_UNVERIFIABLE: {view} breaks the service's content rules"
    return snapshot, ""


def _cc_stale(snapshot: Mapping[str, Any], window: str, moment: datetime) -> bool:
    """Stale by the snapshot's own sealed ``generated_at``; unreadable counts as stale."""
    try:
        generated = datetime.fromisoformat(str(snapshot["generated_at"]).replace("Z", "+00:00"))
        return moment - generated > CC_STALE_AFTER[window]
    except (KeyError, ValueError, TypeError):
        return True


#: Held-back reason of a row that states its rung but is tied to no verified pull request.
NOT_BOUND = {
    "deployed": "DEPLOYMENT_ROW_NOT_BOUND_TO_SUBJECT",
    "qualified": "CONFORMANCE_ROW_NOT_BOUND_TO_SUBJECT",
}


def _contains(
    record: Mapping[str, Any],
    verified: Sequence[Mapping[str, Any]],
    live: LiveFetchers,
    unavailable: list[dict[str, str]],
    locator: str,
) -> list[dict[str, Any]]:
    """The verified pull requests whose merge commit the record's commit is or contains.

    A deployment row is compared within its own repository. A conformance row names no
    repository, so its ``source_revision`` is compared in each verified pull request's.
    """
    tied: list[dict[str, Any]] = []
    commit = record.get("commit")
    if not (isinstance(commit, str) and SHA.match(commit)):
        return tied
    for trigger in verified:
        evidence = trigger["evidence"]
        merge_sha = evidence["merge_commit_sha"]
        if record.get("repository") not in (None, evidence["repository"]):
            continue
        basis = "its commit is the merge commit"
        if commit != merge_sha:
            path = f"repos/{evidence['repository']}/compare/{merge_sha}...{commit}"
            try:
                compared = live.github(path)
            except FetchFailed as exc:
                unavailable.append(
                    {
                        "kind": CC_RECORD,
                        "locator": locator,
                        "reason": f"LINKAGE_FETCH_FAILED: {exc}",
                    }
                )
                continue
            # base...head: "ahead" or "identical" means the head contains the base.
            status = compared.get("status") if isinstance(compared, dict) else None
            if status not in ("ahead", "identical"):
                continue
            basis = f"GitHub compare says its commit is {status} of the merge commit"
        tied.append({"trigger": trigger["trigger_source"], "basis": basis})
    return tied


def _cc_items(
    snapshot: Mapping[str, Any],
    unavailable: list[dict[str, str]],
    *,
    live: LiveFetchers | None = None,
    stale: bool = False,
    verified: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Items of one sealed snapshot. ``live`` set means this process fetched it."""
    digest = snapshot["digest"]
    items: list[dict[str, Any]] = []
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
            item = _item(
                ref,
                semantic_digest(observation),
                CC_OBSERVATION,
                locator,
                f"{observation.get('label')}: {value} ({state}"
                f"{', stale snapshot' if stale else ''}).",
                claim_status=claim,
            )
            if live is not None:
                item["provenance"] = FETCHED
            items.append(item)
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
                row_item = _item(
                    f"{ref}/{record['key']}",
                    semantic_digest(row),
                    CC_RECORD,
                    str(record["locator"] or locator),
                    record["statement"],
                    context_refs=record["context_refs"],
                    claim_status="observed" if current else "hypothesized",
                    source_claim=(
                        {"rung": rung, "basis": record["basis"]} if record["states"] else None
                    ),
                )
                items.append(row_item)
                if live is None:
                    continue
                row_item["provenance"] = FETCHED
                if not (record["states"] and current):
                    continue
                publisher: dict[str, Any] = {
                    "source": "L9 Command Center",
                    "request": f"GET {CC_SNAPSHOT_PATH}",
                    "snapshot_digest": digest,
                    "generated_at": snapshot.get("generated_at"),
                    "metric_id": metric,
                    **record["identifiers"],
                }
                # The same repository or product is not the same change: the row's commit
                # must be, or contain, a merge commit GitHub confirmed in this run.
                tied = _contains(record, verified, live, unavailable, row_item["ref"])
                if not tied:
                    row_item["rung_reason"] = NOT_BOUND[rung]
                    continue
                row_item["subject_refs"] = sorted(
                    {
                        ref_
                        for t in tied
                        for ref_ in (t["trigger"]["ref"], t["trigger"]["change_ref"])
                    }
                )
                publisher["linkage"] = [
                    {"pull_request": t["trigger"]["ref"], "basis": t["basis"]} for t in tied
                ]
                publisher["linkage_fetched_with"] = live.github_fetched_with
                _proved(row_item, rung, live.now(), publisher)
    return items


def _live_command_center(
    live: LiveFetchers,
    verified: Sequence[Mapping[str, Any]],
    unavailable: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """The Command Center snapshots this process fetched, as items. A failure is recorded."""
    items: list[dict[str, Any]] = []
    for window in live.cc_windows:
        try:
            document = live.command_center(window)
        except FetchFailed as exc:
            reason = str(exc)
            if reason != SNAPSHOT_FETCH_NOT_AVAILABLE:
                reason = f"LIVE_FETCH_FAILED: {reason}"
            unavailable.append(
                {
                    "kind": "command_center",
                    "locator": window,
                    "reason": reason,
                    "note": CC_FETCH_NOTE,
                }
            )
            continue
        snapshot, problem = _cc_document(document)
        kind = (snapshot or {}).get("window")
        if snapshot is not None and (not isinstance(kind, dict) or kind.get("kind") != window):
            snapshot, problem = None, "EXPORT_UNVERIFIABLE: not the window that was asked for"
        if snapshot is None:
            unavailable.append(
                {
                    "kind": "command_center",
                    "locator": window,
                    "reason": problem,
                    "note": CC_FETCH_NOTE,
                }
            )
            continue
        # Stale by the sealed generated_at, never by anything outside the seal.
        stale = _cc_stale(snapshot, window, live.now())
        if stale:
            unavailable.append(
                {
                    "kind": "command_center",
                    "locator": window,
                    "reason": "SNAPSHOT_STALE",
                    "note": CC_FETCH_NOTE,
                }
            )
        items += _cc_items(snapshot, unavailable, live=live, stale=stale, verified=verified)
    return items


_PERSISTABLE_ITEM_KEYS = (
    "ref",
    "digest",
    "source",
    "subject_refs",
    "context_refs",
    "rung",
    "source_claim",
    "provenance",
    "claim_status",
    "rung_reason",
    "live_check",
    "fetched_at",
    "publisher",
)


def persistable_evidence(bundle: Mapping[str, Any]) -> dict[str, Any]:
    """The bundle without free text: what may be written to Memory, and nothing else."""
    return {
        "schema": PERSISTABLE_EVIDENCE_SCHEMA_ID,
        "items": [
            {key: item[key] for key in _PERSISTABLE_ITEM_KEYS if key in item}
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


EVIDENCE_CLAIM = (
    "rung is assigned only from what this run fetched itself from the publisher. "
    "source_claim is what a supplied file asserts and proves nothing. UNKNOWN is not a "
    "low rung: it means nothing fetched proves one."
)


def _rung_legend() -> dict[str, Any]:
    """The fixed ``rungs`` block of every bundle: which rung a live run can reach, and how."""
    return {
        "names": [*RUNGS],
        "unknown": UNKNOWN_RUNG,
        "reachable_only_live": {
            "implemented": "GitHub REST: the pull request merged into the default branch",
            "deployed": "Command Center health.deployments row in production that is or "
            "contains a verified merge commit (" + CC_FETCH_NOTE + ")",
            "qualified": "Command Center exec.conformance row: pass, canonical, verified, "
            "whose source revision is or contains a verified merge commit",
        },
        "unreachable": [
            rung
            for rung in RUNGS
            if rung != "implemented" and rung not in {r for r, _k, _f in CC_RUNG_PROOFS.values()}
        ],
    }


def evidence_bundle(
    *,
    triggers: Sequence[tuple[str, Any]] = (),
    state: Any = None,
    ceg: Any = None,
    eie: Any = None,
    cc_snapshots: Sequence[tuple[str, Any]] = (),
    intel: bool = True,
    intel_index: Path | None = None,
    live: LiveFetchers | None = None,
) -> _InProcessEvidence:
    """The ``l9.planner-evidence/v1`` bundle. ``triggers`` and ``cc_snapshots`` are
    ``(name, loaded document or None when the file was unreadable)`` pairs.

    Without ``live`` nothing is fetched and every rung is UNKNOWN. With it, the pull requests
    the trigger files name and the Command Center snapshot are fetched in this process, and
    only what those answers prove gets a rung.
    """
    items: list[dict[str, Any]] = []
    unavailable: list[dict[str, str]] = []
    not_supplied: list[str] = []
    verified: list[Mapping[str, Any]] = []
    for name, trigger in triggers:
        if not trigger_is_valid(trigger):
            unavailable.append({"kind": MERGED_PR, "locator": name, "reason": "TRIGGER_INVALID"})
            continue
        item = _trigger_item(trigger)
        items.append(item)
        if live is not None and _verify_trigger(item, trigger, live, unavailable):
            verified.append(trigger)
    if not triggers:
        not_supplied.append(MERGED_PR)
    if state is None:
        not_supplied.append(STATE_REVISION)
    else:
        found, missing = _state_items(state)
        items += found
        unavailable += missing
    if ceg is None:
        not_supplied.append(CEG_FRONTIER)
    else:
        found, missing = _ceg_items(ceg)
        items += found
        unavailable += missing
    if eie is None:
        not_supplied.append(EIE_FIELD_EVIDENCE)
    else:
        found, missing = _eie_items(eie)
        items += found
        unavailable += missing
    if intel:
        found, missing = _intel_items(intel_index)
        items += found
        unavailable += missing
    else:
        not_supplied.append(INTEL_BRIEF)
    for name, document in cc_snapshots:
        snapshot, problem = _cc_document(document)
        if snapshot is None:
            unavailable.append({"kind": CC_SNAPSHOT, "locator": name, "reason": problem})
        else:
            items += _cc_items(snapshot, unavailable)
    if not cc_snapshots and live is None:
        not_supplied.append(CC_SNAPSHOT)
    if live is not None:
        items += _live_command_center(live, verified, unavailable)
    kept: dict[str, dict[str, Any]] = {}
    for item in items:
        earlier = kept.setdefault(item["ref"], item)
        if item.get("provenance") == FETCHED and earlier.get("provenance") != FETCHED:
            # What the publisher confirmed is the proof, whatever order the files came in: a
            # wrong file about the same pull request never displaces it.
            kept[item["ref"]] = item
        if earlier is item or earlier["digest"] == item["digest"]:
            continue
        unavailable.append(
            {
                "kind": item["source"]["kind"],
                "locator": item["ref"],
                "reason": "CONFLICTING_DUPLICATE_REF: a second record with this ref is unused",
            }
        )
    bundle: dict[str, Any] = {
        "schema": EVIDENCE_SCHEMA_ID,
        "mode": "live" if live is not None else "files_only",
        "items": [kept[ref] for ref in sorted(kept)],
        "unavailable_sources": unavailable,
        "sources_not_supplied": not_supplied,
        "rungs": _rung_legend(),
        "claim": EVIDENCE_CLAIM,
        "authority_effect": "none",
    }
    bundle["persistable"] = persistable_evidence(bundle)
    return _InProcessEvidence(bundle, _MINT)


#: What an in-process check adds to an item. Read back from a file, none of it is evidence.
_IN_PROCESS_FIELDS = ("live_check", "rung_reason", "fetched_at", "publisher")


def claims_only(bundle: Any) -> Any:
    """A bundle that was read from a file: whatever an item says of itself becomes a claim.

    A bundle file is as easy to write by hand as any other. So its rungs and its claim
    statuses move into ``source_claim``, every item becomes ``UNKNOWN`` / ``hypothesized`` /
    ``caller_supplied_file``, and what an in-process check would have added is removed. Such
    a bundle ranks nothing, contradicts nothing and seeds no closure.
    """
    if not isinstance(bundle, dict) or not isinstance(bundle.get("items"), list):
        return bundle
    items: list[Any] = []
    for item in bundle["items"]:
        if not isinstance(item, dict):
            items.append(item)
            continue
        earlier = item.get("source_claim")
        claim: dict[str, Any] = dict(earlier) if isinstance(earlier, dict) else {}
        if item.get("rung") in RUNGS:
            claim["rung"] = item["rung"]
        if item.get("claim_status") in CLAIM_STATUSES:
            claim["claim_status"] = item["claim_status"]
        claim["basis"] = "stated by an evidence bundle file"
        demoted = {key: value for key, value in item.items() if key not in _IN_PROCESS_FIELDS}
        demoted.update(
            rung=UNKNOWN_RUNG,
            claim_status="hypothesized",
            provenance=CALLER_FILE,
            source_claim=claim,
        )
        items.append(demoted)
    return {**bundle, "items": items, "mode": "files_only"}


def _counts(item: Mapping[str, Any]) -> bool:
    """May this item move anything: was its content, or its contradiction, made in-process?

    Only meaningful inside a bundle :func:`evidence_bundle` built; :func:`derive_closure`
    turns every other bundle into claims first.
    """
    return item.get("provenance") == FETCHED or (
        item.get("claim_status") == "contradicted" and isinstance(item.get("live_check"), dict)
    )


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
    """Is this evidence item exactly about ``ref``, by the item or by the Plan's own citation?

    ``subject_refs`` and the item's own ref and locator are exact identities (a pull request,
    a commit). ``context_refs`` (a repository, a product) never tie an item to anything.
    """
    about = {item.get("ref"), item["source"].get("locator"), *item["subject_refs"]}
    return ref in about or bool(set(_refs((nodes.get(ref) or {}).get("evidence_refs"))) & about)


def _contradicts(item: Mapping[str, Any], ref: str, nodes: Mapping[str, Mapping[str, Any]]) -> bool:
    """Does what this process fetched contradict what ``ref`` rests on?

    A fetched observation the publisher itself reports conflicting contradicts what it is
    linked to. A contradicted trigger file is different: its ref, locator and SHAs are the
    file's own words, so none of them is read here. It counts only when GitHub answered that
    the pull request is not merged, and only against a node that cites that pull request, or
    a commit GitHub says is its head or merge commit. A file with a wrong SHA about a merged
    pull request is a wrong file, and says nothing about any node.
    """
    if item.get("claim_status") != "contradicted" or not _counts(item):
        return False
    if item["source"].get("kind") != MERGED_PR:
        return _linked(item, ref, nodes)
    check = item["live_check"]
    if check.get("merged") is not False:
        return False
    fetched = check["publisher"]
    repo = fetched["repository"]
    pull = f"pr:{repo}#{fetched['pull_request']}@"
    commits = {
        f"commit:{repo}@{fetched[key]}"
        for key in ("head_sha", "merge_commit_sha")
        if _is_ref(fetched[key])
    }
    cited = {ref, *_refs((nodes.get(ref) or {}).get("evidence_refs"))}
    return any(entry.startswith(pull) or entry in commits for entry in cited)


def _item_problem(item: Any) -> str | None:
    """Why one bundle item cannot be reasoned over, or None. Checked before anything reads it."""
    if not isinstance(item, dict):
        return "is not an object"
    if not _is_ref(item.get("ref")) or not isinstance(item.get("digest"), str):
        return "has no string ref and digest"
    if not isinstance(item.get("source"), dict):
        return "has no source object"
    if not isinstance(item.get("subject_refs", []), list) or not all(
        isinstance(ref, str) for ref in item.get("subject_refs", [])
    ):
        return "has subject_refs that are not a list of strings"
    return None


def derive_closure(
    retrieval: Any,
    evidence: Any,
    *,
    affects: Sequence[tuple[str, str]] = (),
    trigger_refs: Sequence[str] = (),
    closure_ref: str | None = None,
    satisfied_at: str | None,
) -> dict[str, Any]:
    """The Affected Strategic Closure of one verified revision for one set of triggers.

    ``satisfied_at`` is the rung the caller counts as satisfying a dependency. No rung is
    declared a pass mark anywhere, so there is no default; ``None`` asks for the closure alone
    and computes no eligibility. The closure document depends only on the revision, the
    trigger items, ``affects`` and ``closure_ref``, so anyone holding those derives the same
    document and digest.
    """
    closure_schema = strategic_plan.load_schema(CLOSURE_SCHEMA)
    graph_schema = strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
    candidate_schema = strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA)
    reasons: list[str] = []
    if type(evidence) is not _InProcessEvidence:
        # Not built in this process: whatever its items say, they are claims.
        evidence = claims_only(evidence)
    graph, why = verified_revision(retrieval)
    if graph is None:
        reasons.append(f"{_refusal_code(retrieval)}: {why}")
    elif strategic_plan.check_graph(graph, graph_schema, candidate_schema)["findings"]:
        reasons.append("REVISION_INVALID: the verified revision does not pass strategic_plan check")
    bundle_ok = isinstance(evidence, dict) and evidence.get("schema") == EVIDENCE_SCHEMA_ID
    if not bundle_ok:
        reasons.append(f"EVIDENCE_INVALID: not a {EVIDENCE_SCHEMA_ID} bundle")
    if satisfied_at is not None and satisfied_at not in RUNGS:
        reasons.append(f"RUNG_UNKNOWN: {satisfied_at!r}")
    raw_items = evidence.get("items") if bundle_ok else []
    if not isinstance(raw_items, list):
        reasons.append("EVIDENCE_INVALID: items is not a list")
        raw_items = []
    items: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_items):
        problem = _item_problem(raw)
        if problem:
            reasons.append(f"EVIDENCE_INVALID: item {index} {problem}")
        else:
            items.append({**raw, "subject_refs": list(raw.get("subject_refs", []))})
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
    # A trigger is a changed input this process fetched from its publisher and found
    # observed. A claim from a file, a hypothesis or a contradicted claim seeds nothing.
    triggers = [
        item
        for item in named
        if item.get("provenance") == FETCHED and item.get("claim_status") == "observed"
    ]
    for item in named:
        if item in triggers:
            continue
        if item.get("provenance") == FETCHED or _counts(item):
            reasons.append(f"TRIGGER_REF_NOT_OBSERVED: {item['ref']} is {item.get('claim_status')}")
        elif isinstance(item.get("rung_reason"), str):
            # Checked in this process, and the publisher's answer proves no rung.
            reasons.append(f"TRIGGER_NOT_PROVEN: {item['ref']}: {item['rung_reason']}")
        else:
            reasons.append(
                f"TRIGGER_IS_A_CLAIM: {item['ref']} was not fetched in this process (--live)"
            )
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
            **plan_reading(retrieval),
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
            # Only what the closure is derived from: the trigger items, not the whole bundle.
            "trigger_evidence_digest": semantic_digest(
                sorted(
                    [
                        item["ref"],
                        item["digest"],
                        item["source"].get("locator"),
                        item["subject_refs"],
                    ]
                    for item in triggers
                )
            ),
            "plan_manifest_record": retrieval.document.get("manifest_record"),
            "plan_graph_digest_binding": retrieval.document.get("graph_digest_binding"),
        },
    }
    notes: list[str] = []
    bound = {**document, "closure_digest": bound_digest(document, "closure_digest")}
    if strategic_plan.digest_binding(bound, closure_schema, "closure_digest") == (
        strategic_plan.VERIFIED
    ):
        document = bound
        binding = "BOUND_BY_DECLARED_RULE"
    else:
        binding = "UNBOUND"
        notes.append("CLOSURE_DIGEST_RULE_UNDECLARED")
    findings = closure_findings(document, closure_schema)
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
        contradicting = [item["ref"] for item in items if _contradicts(item, ref, nodes)]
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

    floor = _rank(satisfied_at) if satisfied_at is not None else len(RUNGS)
    # "Newly": the satisfying evidence is a trigger, or is exactly about one.
    changed_now = {
        item["ref"]
        for item in items
        if item["ref"] in trigger_by_ref or set(item["subject_refs"]) & set(trigger_by_ref)
    }
    if satisfied_at is None:
        notes.append("ELIGIBILITY_NOT_ASKED: no satisfying rung was stated")
    elif not any(i.get("provenance") == FETCHED and i.get("rung") in RUNGS for i in items):
        notes.append(
            "ELIGIBILITY_NEEDS_LIVE_EVIDENCE: no item of this bundle was fetched in-process, so "
            "no dependency can be shown satisfied (closure --live)"
        )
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
            # Ranking reads ``rung`` and nothing else: never ``source_claim``, never text.
            proof = [
                item
                for item in linked
                if item.get("claim_status") == "observed"
                and item.get("provenance") == FETCHED
                and _rank(item.get("rung")) >= floor
            ]
            if not proof or any(_contradicts(item, target, nodes) for item in items):
                break
            best = max(proof, key=lambda item: _rank(item.get("rung")))
            met.append({"target_ref": target, "evidence_ref": best["ref"], "rung": best["rung"]})
        if needs and len(met) == len(needs) and any(m["evidence_ref"] in changed_now for m in met):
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
        "newly_eligible": eligible if satisfied_at is not None else None,
        "superseded": superseded,
        "possibly_unnecessary": unnecessary,
        "satisfied_at": satisfied_at,
        **plan_reading(retrieval),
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


#: Everything a proposed item may state. Any other key is refused, never ignored.
_CLASSIFY_FIELDS = frozenset(
    {
        "item",
        "advances_goal_ref",
        "supported_by_ref",
        "next_proof",
        "displaces",
        "requires_material_change_in",
        "lacks",
        "hypothesis",
        "wake_condition",
    }
)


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


NOT_CHECKED = "NOT_CHECKED"
NOT_NAMED = "NOT_NAMED"
RESOLVED = "RESOLVED"
EXTERNAL_NOT_CHECKED = "EXTERNAL_NOT_CHECKED"


def _plan_resolution(
    item: Mapping[str, Any], graph: Mapping[str, Any] | None
) -> tuple[dict[str, str], str]:
    """``(how each Plan ref the item names resolves, "")``, or why one of them refuses it.

    The goal must be a ``strategic_goal`` of the verified revision. The support may be an
    obligation that lives outside the Plan, so one that is no Plan node is reported as
    ``EXTERNAL_NOT_CHECKED``; one that is a node must be a ``strategic_commitment``.
    """
    refs = {key: item.get(key) for key in ("advances_goal_ref", "supported_by_ref")}
    for key, value in refs.items():
        if value is not None and not _is_ref(value):
            return {}, f"PLAN_REF_INVALID: {key} is not a reference"
    if graph is None:
        why = "no Memory read bundle was supplied (--bundle)"
        named = {key: NOT_NAMED if ref is None else NOT_CHECKED for key, ref in refs.items()}
        return {"status": NOT_CHECKED, "reason": why, **named}, ""
    kinds = {node.get("ref"): node.get("kind") for node in _dicts(graph.get("nodes"))}
    goal, support = refs["advances_goal_ref"], refs["supported_by_ref"]
    if goal is not None and kinds.get(goal) != "strategic_goal":
        return {}, "GOAL_REF_NOT_A_PLAN_GOAL: it is not a strategic_goal of the revision"
    if kinds.get(support) not in (None, "strategic_commitment"):
        return {}, "SUPPORT_REF_NOT_A_COMMITMENT: it is a Plan node of another kind"
    return {
        "status": "CHECKED",
        "advances_goal_ref": NOT_NAMED if goal is None else RESOLVED,
        "supported_by_ref": NOT_NAMED
        if support is None
        else (RESOLVED if support in kinds else EXTERNAL_NOT_CHECKED),
    }, ""


def classify(
    item: Any,
    discipline: Mapping[str, Any],
    retrieval: Any = None,
) -> dict[str, Any]:
    """ADVANCE, PARK or ESCALATE for one proposed item, or the refusal naming what is missing.

    The caller states the facts; this decides the label from them and checks nothing it was
    not told. ``requires_material_change_in`` and ``lacks`` must both be stated, as lists
    (empty when there is none): an omitted answer is not "no". With a verified revision, the
    goal and commitment the item names must resolve in it, whatever the label. A retrieval
    that verified no revision refuses every label: the caller asked for this Plan, and there
    is none to classify against.
    """
    base: dict[str, Any] = {
        "schema": CLASSIFICATION_SCHEMA_ID,
        "labels_are_mode_local": True,
        "plan_node_kind": None,
        "scoring": "none",
        "promotion_rule": " ".join(str(discipline["promotion_rule"]).split()),
        **plan_reading(retrieval),
        "authority_effect": "none",
    }

    def refused(*reasons: str) -> dict[str, Any]:
        return {**base, "status": "REFUSED", "reasons": list(reasons)}

    if not isinstance(item, dict):
        return refused("ITEM_NOT_AN_OBJECT")
    unknown = sorted(str(key) for key in set(item) - _CLASSIFY_FIELDS)
    if unknown:
        # Nothing the caller wrote is ignored without saying so.
        return refused(f"ITEM_FIELD_UNKNOWN: {', '.join(unknown)}")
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
    graph: dict[str, Any] | None = None
    if retrieval is not None:
        graph, why = verified_revision(retrieval)
        if graph is None:
            return refused(f"{_refusal_code(retrieval)}: {why}")

    def labelled(label: str, basis: dict[str, Any], **extra: Any) -> dict[str, Any]:
        resolution, problem = _plan_resolution(item, graph)
        if problem:
            return refused(problem)
        return {
            **base,
            "status": "CLASSIFIED",
            "label": label,
            "definition": " ".join(str(discipline["labels"][label]).split()),
            "item": _short(item["item"]),
            "basis": {**basis, "plan_resolution": resolution},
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
    return labelled(
        "ADVANCE",
        {
            "advances_goal_ref": item["advances_goal_ref"],
            "supported_by_ref": item["supported_by_ref"],
            "next_proof": _short(item["next_proof"]),
            "displaces": _short(item["displaces"]),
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


def _inaugural(revision: Any, schema: dict[str, Any]) -> tuple[dict[str, str] | None, str]:
    """``(absent revision, "")`` when an inaugural episode is expressible, else ``(None, why)``."""
    document = revision.document if type(revision) is RevisionRefused else {}
    if not (
        document.get("schema") == strategic_plan.RETRIEVAL_SCHEMA
        and document.get("status") == PROVEN_ABSENT
    ):
        return None, ""
    if document.get("authority_effect") != "none":
        return None, "the absence document does not say authority_effect: none"
    if not rules_listed(schema, INAUGURAL_EPISODE_RULE):
        return None, "the projection does not declare the inaugural case (INAUGURAL_EPISODE_RULE)"
    try:
        absent = strategic_plan.absent_revision(
            strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA)
        )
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
    schema: dict[str, Any],
    workspace: Path | None,
    meta_view_ref: str | None,
) -> tuple[list[str], dict[str, str], list[Any]]:
    """``(reasons, details, accepted triggers)``: each reason depends on its own input."""
    accepted = [item for item in triggers if trigger_is_valid(item)]
    reasons: list[str] = []
    details: dict[str, str] = {}
    if not accepted:
        reasons.append("NO_TRIGGER_SOURCES")
    graph, why = verified_revision(revision)
    if graph is None:
        absent, inaugural_why = _inaugural(revision, schema)
        if absent is None:
            code = _refusal_code(revision)
            reasons.append(code)
            details[code] = "; ".join(p for p in (why, inaugural_why) if p)
    if not rules_listed(schema, *META_VIEW_RULES):
        reasons.append("META_VIEW_SOURCE_UNDECLARED")
    else:
        _value, problem = current_meta_view(workspace, meta_view_ref)
        if problem:
            reasons.append("META_VIEW_NOT_RESOLVED")
            details["META_VIEW_NOT_RESOLVED"] = problem
    if not rules_listed(schema, strategic_plan.EPISODE_DIGEST_RULE):
        reasons.append("EPISODE_DIGEST_RULE_UNDECLARED")
    return reasons, details, accepted


def episode_refusal(
    revision: Any,
    triggers: list[Any],
    *,
    schema: dict[str, Any] | None = None,
    workspace: Path | None = None,
    meta_view_ref: str | None = None,
) -> dict[str, Any]:
    """Every reason an episode cannot be assembled from the given inputs.

    Only inputs that pass ``trigger_is_valid`` are counted as accepted trigger sources.
    ``revision`` counts only as the verdict :func:`_verified_revision` minted. With no reason
    left the status is ``INPUTS_ACCEPTED``: the gate is open, nothing is assembled yet.
    """
    details: dict[str, str] = {}
    try:
        bound = (
            schema
            if schema is not None
            else strategic_plan.load_schema(strategic_plan.EPISODE_SCHEMA)
        )
    except strategic_plan.ProjectionUnreadable:
        reasons, accepted = ["PROJECTION_UNRESOLVED"], [t for t in triggers if trigger_is_valid(t)]
    else:
        reasons, details, accepted = _episode_gate(
            revision, triggers, bound, workspace, meta_view_ref
        )
    verdict: dict[str, Any] = {
        "schema": ASSEMBLY_SCHEMA_ID,
        "status": "REFUSED" if reasons else "INPUTS_ACCEPTED",
        "reasons": reasons,
        **plan_reading(revision),
        "authority_effect": "none",
        "trigger_sources_accepted": len(accepted),
    }
    if details:
        verdict["details"] = details
    return verdict


def _confirm_triggers(
    triggers: Sequence[Any], live: LiveFetchers
) -> tuple[list[Any], list[str], list[dict[str, str]], LiveFetchers]:
    """``(confirmed, contradictions, unconfirmed, fetchers)`` for the valid trigger files.

    Each file is judged on its own against GitHub's answer, so one that repeats another's ref
    with other content cannot pass as it. The returned fetchers replay the answers of this
    run: what the episode's closure is derived from is what the triggers were judged by.
    """
    answers: dict[str, Any] = {}

    def github(path: str) -> Any:
        if path not in answers:
            answers[path] = live.github(path)
        return answers[path]

    replay = LiveFetchers(
        github=github,
        command_center=live.command_center,
        now=live.now,
        cc_windows=(),  # an episode needs the pull requests confirmed, nothing else
        github_fetched_with=live.github_fetched_with,
    )
    confirmed: list[Any] = []
    contradictions: list[str] = []
    unconfirmed: list[dict[str, str]] = []
    for trigger in triggers:
        if not trigger_is_valid(trigger):
            continue
        ref = trigger["trigger_source"]["ref"]
        judged = evidence_bundle(triggers=[(ref, trigger)], intel=False, live=replay)
        (item,) = judged["items"]
        if item["provenance"] == FETCHED:
            confirmed.append(trigger)
        elif item["claim_status"] == "contradicted":
            contradictions.append(
                f"TRIGGER_CONTRADICTED: {ref}: {item['rung_reason']}: GitHub's answer differs in "
                f"{', '.join(item['live_check']['fields'])}"
            )
        else:
            reason = item.get("rung_reason") or judged["unavailable_sources"][0]["reason"]
            unconfirmed.append({"ref": ref, "status": "claim", "reason": reason})
    return confirmed, contradictions, unconfirmed, replay


def _episode_closure(
    revision: Any,
    accepted: Sequence[Mapping[str, Any]],
    supplied: Any,
    *,
    affects: Sequence[tuple[str, str]],
    closure_ref: str | None,
    live: LiveFetchers | None,
) -> tuple[dict[str, str] | None, str]:
    """``({ref, digest} or None, problem)``: the closure this episode derives for itself.

    Derived in-process with :func:`derive_closure` from the verified revision and the
    accepted triggers, which with ``live`` are the ones GitHub confirmed in this run.
    Trigger files alone are claims and seed no closure, so without ``live`` none is cited.
    A supplied closure file is never the source: it is compared with the derived document in
    canonical JSON and must be equal, so a file edited by hand and re-digested is refused.
    """

    def uncited(why: str) -> tuple[None, str]:
        return None, f"CLOSURE_NOT_BOUND: {why}" if supplied is not None else ""

    if live is None:
        return uncited("the episode's triggers were not confirmed in this process (--live)")
    evidence = evidence_bundle(
        triggers=[(t["trigger_source"]["ref"], t) for t in accepted], intel=False, live=live
    )
    derived = derive_closure(
        revision,
        evidence,
        affects=affects,
        closure_ref=closure_ref,
        satisfied_at=None,
    )
    if derived["status"] not in ("DERIVED", "DERIVED_DIGEST_UNBOUND"):
        return (
            None,
            f"CLOSURE_NOT_DERIVED: {'; '.join(derived.get('reasons') or [derived['status']])}",
        )
    own = derived["closure"]
    if supplied is not None:
        inner = supplied.get("closure") if isinstance(supplied, dict) else None
        if not isinstance(inner, dict):
            return None, "CLOSURE_NOT_BOUND: the supplied file is not a closure result"
        if derived["status"] != "DERIVED":
            return None, (
                "CLOSURE_NOT_BOUND: no closure digest rule is declared (CLOSURE_DIGEST_RULE), "
                "so no closure can be cited"
            )
        try:
            same = canonical_json(inner) == canonical_json(own)
        except (TypeError, ValueError):
            same = False
        if not same:
            differs = sorted(k for k in {*inner, *own} if inner.get(k) != own.get(k))
            return None, (
                "CLOSURE_NOT_BOUND: the supplied closure is not the one this episode derives "
                f"from its revision and triggers; it differs in {', '.join(differs)}"
            )
    if derived["status"] != "DERIVED":
        return None, ""
    return {"ref": own["closure_ref"], "digest": own["closure_digest"]}, ""


_EVIDENCE_KEYS: Mapping[str, Any] = {
    "schema": str,
    "mode": str,
    "items": list,
    "unavailable_sources": list,
    "sources_not_supplied": list,
    "rungs": dict,
    "claim": str,
    "authority_effect": str,
    "persistable": dict,
}
#: Every key :func:`_item` writes, then what an in-process check may add.
_ITEM_KEYS: Mapping[str, Any] = {
    "ref": str,
    "digest": str,
    "source": dict,
    "subject_refs": list,
    "context_refs": list,
    "rung": str,
    "source_claim": (dict, type(None)),
    "provenance": str,
    "claim_status": str,
    "statement": str,
}
_ITEM_OPTIONAL: Mapping[str, Any] = {
    "rung_reason": str,
    "live_check": dict,
    "fetched_at": str,
    "publisher": dict,
}
_STATE_KEYS: Mapping[str, Any] = {
    "schema": str,
    "status": str,
    "reasons": list,
    "scopes": list,
    "absent": list,
    "authority_effect": str,
}
_STATE_OPTIONAL: Mapping[str, Any] = {
    "backend": (str, type(None)),
    "coverage": dict,
    "roots": list,
    "events": list,
    "changed_since_basis": str,
    "changed_since": list,
    "persistable": (dict, type(None)),
}
_SCOPE_KEYS: Mapping[str, Any] = {
    "state_ref": (str, type(None)),
    "scope": str,
    "object": str,
    "kind": str,
    "revision": int,
    "digest": str,
    "summary": dict,
}
_SCOPE_OPTIONAL: Mapping[str, Any] = {"lifecycle": (str, type(None))}
_STATE_LOCATOR = re.compile(r"^state:.+\|[A-Za-z0-9][A-Za-z0-9._:-]*@[0-9]+#[0-9a-f]{64}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _shape(
    record: Any, required: Mapping[str, Any], optional: Mapping[str, Any], label: str
) -> list[str]:
    """Every way ``record`` departs from a key -> type table. A bool is never an int."""
    if not isinstance(record, dict):
        return [f"{label} is not an object"]
    problems = [f"{label} has no {key}" for key in required if key not in record]
    for key, value in record.items():
        kinds = required.get(key, optional.get(key))
        if kinds is None:
            problems.append(f"{label} has an unknown field {key!r}")
        elif not isinstance(value, kinds) or isinstance(value, bool):
            problems.append(f"{label}.{key} has the wrong type")
    return problems


def _strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(entry, str) for entry in value)


def _item_shape(item: Any, label: str) -> list[str]:
    found = _shape(item, _ITEM_KEYS, _ITEM_OPTIONAL, label)
    if found:
        return found
    source, claim = item["source"], item["source_claim"]
    if set(source) != {"kind", "locator"} or not _strings(list(source.values())):
        found.append(f"{label}.source is not a kind and a locator")
    if not _is_ref(item["ref"]) or not _is_digest(item["digest"]):
        found.append(f"{label} has no ref and sha256 digest")
    if not _strings(item["subject_refs"]) or not _strings(item["context_refs"]):
        found.append(f"{label} has refs that are not strings")
    if item["rung"] not in (*RUNGS, UNKNOWN_RUNG):
        found.append(f"{label}.rung is not a rung")
    if item["claim_status"] not in CLAIM_STATUSES:
        found.append(f"{label}.claim_status is not a claim status")
    if item["provenance"] not in (CALLER_FILE, FETCHED):
        found.append(f"{label}.provenance is unknown")
    if claim is not None and not (
        claim.get("rung", RUNGS[0]) in RUNGS
        and all(isinstance(k, str) and isinstance(v, str) for k, v in claim.items())
    ):
        found.append(f"{label}.source_claim is not a claim")
    return found


def evidence_problems(evidence: Any) -> list[str]:
    """Every way a document is not an ``l9.planner-evidence/v1`` bundle as ``evidence`` prints it.

    Shape, vocabulary and the parts that are a function of the rest (the rung legend, the
    claim sentence, ``persistable``). It says the file is a bundle, never that it is true.
    """
    problems = _shape(evidence, _EVIDENCE_KEYS, {}, "the bundle")
    if problems:
        return problems
    if evidence["schema"] != EVIDENCE_SCHEMA_ID or evidence["authority_effect"] != "none":
        problems.append(f"the bundle is not a {EVIDENCE_SCHEMA_ID} with authority_effect none")
    if evidence["mode"] not in ("files_only", "live"):
        problems.append("the bundle has an unknown mode")
    if evidence["rungs"] != _rung_legend() or evidence["claim"] != EVIDENCE_CLAIM:
        problems.append("the bundle's rung legend or claim is not the one this tool writes")
    if not _strings(evidence["sources_not_supplied"]):
        problems.append("the bundle.sources_not_supplied is not a list of strings")
    for index, row in enumerate(evidence["unavailable_sources"]):
        if not isinstance(row, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in row.items()
        ):
            problems.append(f"unavailable source {index} is not an object of strings")
    for index, item in enumerate(evidence["items"]):
        problems += _item_shape(item, f"item {index}")
    if not problems and evidence["persistable"] != persistable_evidence(evidence):
        problems.append("the bundle's persistable form is not derived from its items")
    return problems


def state_snapshot_problems(state: Any) -> list[str]:
    """Every way a document is not an ``l9.planner-state-snapshot/v1`` as planner_state prints it.

    Shape and locators only. A record's ``summary`` is kind-specific and is not read here.
    """
    problems = _shape(state, _STATE_KEYS, _STATE_OPTIONAL, "the snapshot")
    if problems:
        return problems
    if state["schema"] != STATE_SNAPSHOT_SCHEMA_ID or state["authority_effect"] != "none":
        problems.append(
            f"the snapshot is not a {STATE_SNAPSHOT_SCHEMA_ID} with authority_effect none"
        )
    if state["status"] not in ("OK", "PARTIAL", "STATE_UNAVAILABLE"):
        problems.append("the snapshot has an unknown status")
    if not _strings(state["reasons"]):
        problems.append("the snapshot.reasons is not a list of strings")
    if not all(isinstance(row, dict) for row in state["absent"]):
        problems.append("the snapshot.absent has a row that is not an object")
    for index, scope in enumerate(state["scopes"]):
        label = f"scope {index}"
        found = _shape(scope, _SCOPE_KEYS, _SCOPE_OPTIONAL, label)
        if not found:
            locator = scope["state_ref"]
            if not _HEX64.match(scope["digest"]) or scope["revision"] < 0:
                found.append(f"{label} has no revision and digest")
            elif locator is not None and not (
                _STATE_LOCATOR.match(locator)
                and locator.startswith(f"state:{scope['scope']}|{scope['object']}@")
                and locator.endswith(f"@{scope['revision']}#{scope['digest']}")
            ):
                found.append(f"{label}.state_ref is not the locator of its own revision")
        problems += found
    return problems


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
    affects: Sequence[tuple[str, str]] = (),
    closure_ref: str | None = None,
    inaugural: Any = None,
    live: LiveFetchers | None = None,
) -> dict[str, Any]:
    """One ``l9.strategic-planning-episode/v1`` document, or the refusal naming every reason.

    Assembles; writes nothing. The workspace is the caller's reasoning, carried as supplied:
    no observation is added, no Unknown is resolved, and at most one candidate path may be
    recommended for a revision candidate.
    """
    schema = strategic_plan.load_schema(strategic_plan.EPISODE_SCHEMA)
    contradictions: list[str] = []
    unconfirmed: list[dict[str, str]] = []
    if live is not None:
        triggers, contradictions, unconfirmed, live = _confirm_triggers(triggers, live)
    reasons, details, accepted = _episode_gate(revision, triggers, schema, workspace, meta_view_ref)
    if unconfirmed and not accepted:
        details["NO_TRIGGER_SOURCES"] = "; ".join(
            f"{row['ref']}: {row['reason']}" for row in unconfirmed
        )
    reasons = [*contradictions, *reasons]
    listed = {"unconfirmed_triggers": unconfirmed} if live is not None else {}

    def refused(status: str = "REFUSED", **extra: Any) -> dict[str, Any]:
        return {
            "schema": ASSEMBLY_SCHEMA_ID,
            "status": status,
            "reasons": reasons,
            **({"details": details} if details else {}),
            **extra,
            **listed,
            **plan_reading(revision),
            "authority_effect": "none",
            "trigger_sources_accepted": len(accepted),
        }

    if reasons:
        return refused()

    graph, _why = verified_revision(revision)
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
            "manifest_record": revision.document.get("manifest_record"),
            "graph_digest_binding": revision.document.get("graph_digest_binding"),
            "admission_status": revision.document["admission"]["status"],
        }
    else:
        absent, _inaugural_why = _inaugural(revision, schema)
        keys = ("plan_ref", "strategic_authority_ref", "strategic_intent_refs", "objective_refs")
        if not isinstance(inaugural, dict) or any(key not in inaugural for key in keys):
            reasons.append(f"INAUGURAL_HEADER_MISSING: supply {', '.join(keys)}")
            return refused()
        assert absent is not None  # the gate admitted the inaugural case only when declared
        # ``plan_ref: null`` is how the retrieval says no revision of any plan lineage exists
        # under the retrieval key, which covers this plan. A named plan must be this one.
        if revision.document.get("plan_ref") not in (None, inaugural["plan_ref"]):
            reasons.append(
                "PLAN_REF_MISMATCH: the retrieval document proved another plan absent, not "
                "the inaugural header's plan_ref"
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

    # A bundle that is cited must be a bundle: an edited or truncated one is refused here,
    # before anything reads a ref or a locator out of it.
    for code, found in (
        ("EVIDENCE_INVALID", evidence_problems(evidence) if evidence is not None else []),
        ("STATE_SNAPSHOT_INVALID", state_snapshot_problems(state) if state is not None else []),
    ):
        reasons += [f"{code}: {problem}" for problem in found[:5]]
    if not reasons and evidence is not None:
        # What CEG computed over another revision says nothing about this one.
        other = {
            ref
            for item in evidence["items"]
            if item["source"]["kind"] == CEG_FRONTIER
            for ref in item["context_refs"]
        } - {header["plan_revision_ref"]}
        reasons += [f"CEG_FRONTIER_NOT_THIS_REVISION: {ref}" for ref in sorted(other)]
    if reasons:
        return refused()

    cited_closure: dict[str, str] | None = None
    if graph is None:
        # An inaugural episode has no revision to derive a closure from.
        if closure is not None:
            reasons.append("CLOSURE_NOT_BOUND: no Plan revision exists to derive a closure from")
    elif strategic_plan.check_graph(
        graph,
        strategic_plan.load_schema(strategic_plan.GRAPH_SCHEMA),
        strategic_plan.load_schema(strategic_plan.CANDIDATE_SCHEMA),
    )["findings"]:
        reasons.append("REVISION_INVALID: the verified revision does not pass strategic_plan check")
    else:
        cited_closure, problem = _episode_closure(
            revision,
            accepted,
            closure,
            affects=affects,
            closure_ref=closure_ref,
            live=live,
        )
        if problem:
            reasons.append(problem)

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

    known = _known_refs(graph, header, accepted, evidence, state, view, cited_closure)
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
            **plan_reading(revision),
            **listed,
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
    if cited_closure is not None:
        document["affected_closure"] = cited_closure
    document["episode_digest"] = bound_digest(document, "episode_digest")
    check = strategic_plan.check_episode(document, schema)
    if check["findings"] or check["episode_digest_binding"] != strategic_plan.VERIFIED:
        reasons.append("EPISODE_SCHEMA_INVALID")
        return refused("REJECTED", findings=check["findings"])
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
        "memory_record": (
            "to store it, pass the episode document to `python -m ops.memory.plan_write episode "
            "--file`, which prints the memory.write_agent arguments; nothing was written here"
        ),
        **listed,
        **plan_reading(revision),
        "writes": "none",
        "authority_effect": "none",
        "trigger_sources_accepted": len(accepted),
    }


# --------------------------------------------------------------------------- CLI


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except RecursionError as exc:
        # A document nested too deeply to decode is unreadable, not a crash.
        raise ValueError("document nested too deeply") from exc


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


def _live(args: argparse.Namespace) -> LiveFetchers:
    windows = getattr(args, "cc_window", None)
    return LiveFetchers(cc_windows=tuple(windows) if windows else CC_LIVE_WINDOWS)


def main(argv: list[str] | None = None) -> int:
    bundle_help = f"the Memory read of the Plan ({strategic_plan.READ_SCHEMA}), verified here"
    parser = argparse.ArgumentParser(prog="strategic_reconcile.py")
    sub = parser.add_subparsers(dest="command", required=True)
    trig = sub.add_parser("trigger", help="one merged PR -> one trigger_sources item")
    trig.add_argument("--repo", required=True)
    trig.add_argument("--evidence", type=Path, required=True)
    evid = sub.add_parser("evidence", help="evidence bundle from the existing readers' outputs")
    evid.add_argument("--trigger", type=Path, action="append", default=[])
    evid.add_argument("--state", type=Path, default=None)
    evid.add_argument("--ceg", type=Path, default=None, help="a planner_ceg.py frontier reading")
    evid.add_argument(
        "--cc-snapshot", "--cc-export", dest="cc_snapshot", type=Path, action="append", default=[]
    )
    evid.add_argument("--intel-index", type=Path, default=None)
    evid.add_argument("--no-intel", action="store_true")
    evid.add_argument("--live", action="store_true", help="fetch from the publishers")
    evid.add_argument("--cc-window", action="append", default=[], choices=[*CC_STALE_AFTER])
    clos = sub.add_parser("closure", help="affected strategic closure of one verified revision")
    clos.add_argument("--bundle", type=Path, required=True, help=bundle_help)
    clos.add_argument("--evidence", type=Path, default=None, help="a bundle file: claims only")
    clos.add_argument("--live", action="store_true", help="build the evidence in-process")
    clos.add_argument("--trigger", type=Path, action="append", default=[])
    clos.add_argument("--cc-window", action="append", default=[], choices=[*CC_STALE_AFTER])
    clos.add_argument("--affects", action="append", default=[], metavar="TRIGGER_REF=PLAN_REF")
    clos.add_argument("--trigger-ref", action="append", default=[])
    clos.add_argument("--closure-ref", default=None)
    clos.add_argument("--satisfied-at", required=True, choices=RUNGS)
    clas = sub.add_parser("classify", help="ADVANCE / PARK / ESCALATE for one proposed item")
    clas.add_argument("--file", type=Path, required=True)
    clas.add_argument("--bundle", type=Path, default=None, help=bundle_help)
    epi = sub.add_parser("episode", help="assemble a planning episode (refuses per input)")
    epi.add_argument("--trigger", type=Path, action="append", default=[])
    epi.add_argument("--bundle", type=Path, default=None, help=bundle_help)
    epi.add_argument("--reasoning", type=Path, default=None)
    epi.add_argument("--workspace", type=Path, default=None, help="holds the consume receipt")
    epi.add_argument("--meta-view-ref", default=None, help="which consumed view")
    epi.add_argument("--evidence", type=Path, default=None)
    epi.add_argument("--state", type=Path, default=None)
    epi.add_argument("--closure", type=Path, default=None, help="cross-checked, never trusted")
    epi.add_argument("--affects", action="append", default=[], metavar="TRIGGER_REF=PLAN_REF")
    epi.add_argument("--live", action="store_true", help="confirm the triggers with GitHub")
    epi.add_argument("--closure-ref", default=None)
    epi.add_argument("--inaugural", type=Path, default=None)
    args = parser.parse_args(argv)

    def optional(path: Path | None) -> Any:
        return _read(path) if path is not None else None

    revision: _Retrieval | RevisionRefused | None = None

    def refusal(status: str, reason: str) -> None:
        # The Plan is read first: what was read of it is said whatever else went wrong.
        printed = {"status": status, "reason": reason, **plan_reading(revision)}
        print(json.dumps(printed, sort_keys=True))

    try:
        revision = _verified_revision(getattr(args, "bundle", None), MODE_PATH)
        if args.command == "trigger":
            out = trigger_source(_read(args.evidence), args.repo)
            print(json.dumps({"status": "RECORDED", **out}, indent=2, sort_keys=True))
            return 0
        if args.command == "evidence":
            state = _source(args.state)[1] if args.state is not None else None
            if args.state is not None and state is None:
                state = {"schema": "unreadable"}
            ceg = _source(args.ceg)[1] if args.ceg is not None else None
            if args.ceg is not None and ceg is None:
                ceg = {"schema": "unreadable"}
            bundle = evidence_bundle(
                triggers=[_source(path) for path in args.trigger],
                state=state,
                ceg=ceg,
                cc_snapshots=[_source(path) for path in args.cc_snapshot],
                intel=not args.no_intel,
                intel_index=args.intel_index,
                live=_live(args) if args.live else None,
            )
            print(json.dumps(bundle, indent=2, sort_keys=True))
            return 0
        if args.command == "closure":
            if args.live == (args.evidence is not None) or (args.trigger and not args.live):
                raise Refused(
                    "EVIDENCE_SOURCE: give --evidence BUNDLE (claims only) or --live with "
                    "--trigger files (fetched in-process), not both and not neither"
                )
            result = derive_closure(
                revision,
                evidence_bundle(
                    triggers=[_source(path) for path in args.trigger], intel=False, live=_live(args)
                )
                if args.live
                else claims_only(_read(args.evidence)),
                affects=_affects(args.affects),
                trigger_refs=args.trigger_ref,
                closure_ref=args.closure_ref,
                satisfied_at=args.satisfied_at,
            )
            print(json.dumps(result, indent=2, sort_keys=True))
            return {"DERIVED": 0, "DERIVED_DIGEST_UNBOUND": 3}.get(result["status"], 1)
        if args.command == "classify":
            verdict = classify(
                _read(args.file),
                load_scope_discipline(),
                revision,
            )
            print(json.dumps(verdict, indent=2, sort_keys=True))
            return 0 if verdict["status"] == "CLASSIFIED" else 1
        result = assemble_episode(
            revision=revision,
            triggers=[_read(path) for path in args.trigger],
            reasoning=optional(args.reasoning),
            workspace=args.workspace,
            meta_view_ref=args.meta_view_ref,
            evidence=optional(args.evidence),
            state=optional(args.state),
            closure=optional(args.closure),
            affects=_affects(args.affects),
            closure_ref=args.closure_ref,
            inaugural=optional(args.inaugural),
            live=_live(args) if args.live else None,
        )
    except Refused as exc:
        refusal("REFUSED", str(exc))
        return 1
    except (strategic_plan.ProjectionUnreadable, ModeUnreadable) as exc:
        refusal("UNRESOLVED", str(exc))
        return 2
    except (OSError, ValueError) as exc:
        refusal("REFUSED", f"UNREADABLE: {exc.__class__.__name__}")
        return 1
    except (TypeError, AttributeError, KeyError, IndexError, RecursionError) as exc:
        # A malformed input file is a refusal, never a traceback.
        refusal("REFUSED", f"MALFORMED_INPUT: {exc.__class__.__name__}")
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "ASSEMBLED" else 1


if __name__ == "__main__":
    sys.exit(main())
