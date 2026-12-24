"""Strategic Plan memory records: ``l9.strategic-plan-write.v1``.

A Plan revision is stored in L9 Memory as one small governed **manifest** record plus
content-addressed **part** records, because a whole revision graph is larger than one Memory
record may be (64,000 characters, below). This module builds the exact ARGUMENTS of the Memory
tools for those records, and for planning episodes, revision candidates and outcome evidence.
It is the sibling of ``ops/memory/agent_write.py`` and reuses its tag, identity and
idempotency conventions by import.

    python -m ops.memory.plan_write normalise  --file ARTIFACT.json
    python -m ops.memory.plan_write parts      --graph REVISION.json [--key-salt SALT]
    python -m ops.memory.plan_write manifest   --graph REVISION.json --draft
    python -m ops.memory.plan_write episode    --file EPISODE.json
    python -m ops.memory.plan_write candidate  --file CANDIDATE.json
    python -m ops.memory.plan_write outcome    --file OUTCOME.json
    python -m ops.memory.plan_write revocation --file REVOCATION.json
    python -m ops.memory.plan_write reassemble --manifest MANIFEST.json --parts PARTS.json

What this module is and is not:

* A builder. It does no Memory I/O, opens no network connection, constructs no Memory client
  and calls no tool. The command line reads the files it is given and prints JSON.
* Not an authority and not a control. Memory write permission is never Strategic Authority,
  and neither is this module: anyone can call :func:`manifest_arguments` with any admission
  block, and anyone with a write grant can store the result. What makes a stored manifest
  the Plan is decided when it is READ: ``strategic_plan.py retrieve-verify`` reports a
  revision as ``VERIFIED`` only when the operator instruction its manifest cites resolves
  and the graph's digest binds its content. The command line here prints a manifest only as
  a draft, stamped ``DRAFT_NOT_AN_ADMISSION``, for a dry run. ``MemoryService`` still
  decides identity, grants, admission and quarantine.
* Not a repairer. A builder accepts an artifact only in normal form: every string and key
  already equal to its :func:`normalise_text`, and a graph's nodes and relations sorted by
  ``ref``. That is a superset of what Memory's pass over the whole content changes, so the
  stored content always equals the submitted content. ``normalise`` is the separate,
  explicit step that produces that form. An artifact carries declared digests
  (``graph_digest``, ``candidate_digest``, ``episode_digest``), so it is normalised before
  those digests are computed, never after.

Memory facts this module relies on (l9-graphiti-memory 3.4.10, ``src/l9_graphite_memory``):

* ``admission/normalization.py:199-203`` ``normalize_text``: NFKC, CR and CRLF to LF,
  zero-width characters removed, runs of spaces and tabs collapsed and line ends stripped,
  three or more newlines collapsed to two, the whole text stripped. :func:`normalise_text`
  mirrors it and ``tests/ops/memory/test_plan_write.py`` compares the two on a corpus.
* ``admission/normalization.py:206-257`` ``normalize_candidate``: the stored content is the
  normalised text after PII and credential redaction (``services/memory_service.py:664``),
  and ``original_digest`` is the sha256 of that stored content (``normalization.py:252``).
* ``admission/normalization.py:149`` and ``admission/engine.py:141-152``: a bare 9- or
  10-digit token that the write does not declare is stored redacted and the record is
  quarantined. The declaration is the ``numeric_declarations`` argument
  (``mcp_tools.py:142-151``, ``990-1005``); a declared ``epoch`` or ``identifier`` is kept.
* ``contracts/requests.py:71`` and ``admission/policy.py:51`` with ``admission/engine.py:83``:
  content is at most 64,000 characters, measured on the stored content.
* ``contracts/class_vocabulary.py`` ``AGENT_WRITABLE_CLASSES``: every class except
  ``identity``. ``curation/retention.py:43-48``: ``decision`` is never archived automatically.
* ``mcp_tools.py:871-874``: a caller ``actor:`` or ``claimed-*`` tag is refused, and
  ``surface:`` / ``hook-surface:`` are the server's to stamp.

Memory classes, and why:

* manifest: ``decision``. It records an admitted decision and must never be archived.
* part: ``meta``. A content-addressed fragment of an artifact. It asserts nothing by itself,
  so it must not rank as a decision.
* episode: ``episodic``. A record of one bounded reasoning session.
* candidate: ``meta``. A proposal artifact with no authority until admitted.
* outcome: ``observation``. Evidence observed against the Plan.
* revocation: ``constraint``. It cites the operator's typed withdrawal of one admission and
  must never be archived, or the withdrawn admission would read as admitted again.

Machine form: ``ops/memory/schemas/l9.strategic-plan-write.v1.schema.json``.
Contract: ``ops/memory/PLAN_WRITE_CONTRACT.md``.
Exit codes: 0 arguments printed, 1 refused (the reason is on stderr).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ops.memory import agent_write
from ops.memory.agent_identity import HISTORICAL_ACTOR_ALIASES, resolve_agent_id

SCHEMA_ID = "l9.strategic-plan-write.v1"
PART_SCHEMA = "l9.strategic-plan-part/v1"
MANIFEST_SCHEMA = "l9.strategic-plan-revision-manifest/v1"
OUTCOME_SCHEMA = "l9.strategic-outcome-evidence/v1"
REVOCATION_SCHEMA = "l9.strategic-plan-admission-revocation/v1"
GRAPH_SCHEMA = "l9.strategic-plan-graph/v1"
CANDIDATE_SCHEMA = "l9.strategic-plan-revision-candidate/v1"
EPISODE_SCHEMA = "l9.strategic-planning-episode/v1"

#: Record-kind tags. They are the record model of this contract; the mode contract's
#: retrieval key may restate them and must then agree (:func:`retrieval_key`).
TAG_MANIFEST = "strategic-plan-revision"
TAG_PART = "strategic-plan-part"
TAG_EPISODE = "strategic-planning-episode"
TAG_CANDIDATE = "strategic-plan-revision-candidate"
TAG_OUTCOME = "strategic-outcome-evidence"
TAG_REVOCATION = "strategic-plan-admission-revocation"
RECORD_TAGS = {
    "manifest": TAG_MANIFEST,
    "part": TAG_PART,
    "episode": TAG_EPISODE,
    "candidate": TAG_CANDIDATE,
    "outcome": TAG_OUTCOME,
    "revocation": TAG_REVOCATION,
}

CLASS_MANIFEST = "decision"
CLASS_PART = "meta"
CLASS_EPISODE = "episodic"
CLASS_CANDIDATE = "meta"
CLASS_OUTCOME = "observation"
#: ``constraint`` is never archived automatically (curation/retention.py:43-48). An archived
#: revocation would silently make a withdrawn admission read as admitted again.
CLASS_REVOCATION = "constraint"

#: Memory's per-record content limit (contracts/requests.py:71, admission/policy.py:51).
MAX_CONTENT = 64_000
#: Memory's phase-lock lifetime bounds and default (mcp_tools.py:544-549, ``ttl_seconds``).
MIN_LOCK_TTL, MAX_LOCK_TTL, DEFAULT_LOCK_TTL = 60, 86_400, 1_800

MANIFEST_KEY_PREFIX = "strategic-plan:"
PART_KEY_PREFIX = "strategic-plan-part:"
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}\Z")
#: A suffix a writer adds to a key Memory answered ``DUPLICATE`` for while holding other
#: content (someone else wrote that key first). Readers ignore keys, so a salt costs nothing.
SALT_RE = re.compile(r"[A-Za-z0-9._-]{1,40}\Z")
#: Every object of a draft manifest carries this stamp, and its write is a ``dry_run``.
DRAFT_STAMP = "DRAFT_NOT_AN_ADMISSION"

# Mirrors of admission/normalization.py:23-25 and :149. Held to the bound package by
# tests/ops/memory/test_plan_write.py; a change upstream fails that test, not a write.
_ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\ufeff]")
_WHITESPACE = re.compile(r"[ \t]+")
_BLANK_LINES = re.compile(r"\n{3,}")
_AMBIGUOUS_NUMERIC = re.compile(r"(?<![0-9A-Za-z])(\d{9}|\d{10})(?![0-9A-Za-z])")
#: Declarations under which Memory keeps a bare numeral verbatim (normalization.py:158).
KEPT_NUMERIC_KINDS = ("epoch", "identifier")
NUMERIC_DECLARATIONS = "numeric_declarations"

#: The evidence item of the campaign's planner evidence interface (``l9.planner-evidence/v1``).
#: Quantum-L9/.github projects no outcome-evidence schema, so this shape is a
#: Cursor-Governance operating-plane record, not Foundation semantics.
EVIDENCE_RUNGS = (
    "implemented",
    "qualified",
    "deployed",
    "operational",
    "consumed",
    "demonstrated_value",
    "UNKNOWN",
)
EVIDENCE_CLAIMS = ("observed", "hypothesized", "contradicted")
EVIDENCE_ITEM_KEYS = frozenset(
    {"ref", "digest", "source", "subject_refs", "rung", "claim_status", "statement"}
)


class PlanWriteError(ValueError):
    """The artifact or key does not satisfy l9.strategic-plan-write.v1."""


class RetrievalKeyUndeclared(PlanWriteError):
    """The mode contract declares no ``plan_access.retrieval_key``."""


# --- canonical form and digests ------------------------------------------------


def canonical_json(value: Any) -> str:
    """The org ``canonical_json``: sorted keys, compact separators, UTF-8 text kept."""
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
    except (TypeError, ValueError) as exc:
        raise PlanWriteError(f"value is not canonical JSON: {exc}") from exc


def semantic_digest(value: Any) -> str:
    """``sha256:<64 hex>`` over :func:`canonical_json` of *value*."""
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def stored_digest(content: str) -> str:
    """The ``original_digest`` Memory reports for a record whose stored content is *content*.

    normalization.py:252 takes it over the stored (redacted) content, and
    services/memory_service.py:664 stores exactly that text, so a reader recomputes it from
    the ``content`` it was given.
    """
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def normalise_text(value: str) -> str:
    """Mirror of Memory's ``normalize_text`` (admission/normalization.py:199-203)."""
    text = unicodedata.normalize("NFKC", value).replace("\r\n", "\n").replace("\r", "\n")
    text = _ZERO_WIDTH.sub("", text)
    text = "\n".join(_WHITESPACE.sub(" ", line).rstrip() for line in text.splitlines())
    return _BLANK_LINES.sub("\n\n", text).strip()


def _sorted_by_ref(items: list[Any]) -> list[Any]:
    return sorted(items, key=lambda item: (str(item.get("ref")), canonical_json(item)))


def normalise(value: Any) -> Any:
    """*value* in the form Memory stores: every string and key normalised.

    A Plan revision graph also has its ``nodes`` and ``relations`` sorted by ``ref``, the
    order reassembly produces. The result is a new value; the input is not changed.
    """
    if isinstance(value, str):
        return normalise_text(value)
    if isinstance(value, list):
        return [normalise(item) for item in value]
    if isinstance(value, dict):
        out = {normalise_text(str(key)): normalise(item) for key, item in value.items()}
        if out.get("schema") == GRAPH_SCHEMA:
            for field in ("nodes", "relations"):
                rows = out.get(field)
                if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
                    out[field] = _sorted_by_ref(rows)
        return out
    return value


def unstable_paths(value: Any, path: str = "$") -> list[str]:
    """Paths of the strings and keys :func:`normalise` would change."""
    found: list[str] = []
    if isinstance(value, str):
        if normalise_text(value) != value:
            found.append(path)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += unstable_paths(item, f"{path}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or normalise_text(key) != key:
                found.append(f"{path}.{key!s} (key)")
            found += unstable_paths(item, f"{path}.{key!s}")
    return found


def ambiguous_numerals(content: str) -> tuple[str, ...]:
    """Bare 9- or 10-digit tokens in *content* (normalization.py:149), in first-seen order."""
    return tuple(dict.fromkeys(match.group(0) for match in _AMBIGUOUS_NUMERIC.finditer(content)))


def _memory_normaliser() -> Any:
    """The bound package's ``normalize_candidate``. A missing package fails closed.

    Redaction of PII and credential shapes, and the injection markers that quarantine a
    record, are Memory's own tables. Copying a dozen patterns here would drift, so the
    stored form is asked of the bound package, as ``agent_write`` asks it for the class
    vocabulary.
    """
    try:
        from l9_graphite_memory.admission.normalization import (  # noqa: PLC0415
            normalize_candidate,
        )
    except ImportError as exc:
        raise PlanWriteError(
            "bound l9-graphite-memory normaliser is not importable; refusing to guess what "
            "Memory would store"
        ) from exc
    return normalize_candidate


def record_content(
    record: Any, *, numeric_kinds: Mapping[str, str] | None = None
) -> tuple[str, dict[str, str]]:
    """``(content, numeric_declarations)`` for one record object, or a refusal.

    The content is the canonical JSON of *record*. It is refused unless Memory would store
    exactly that text: stable under normalisation, within the size limit, not redacted, not
    quarantined. Every bare 9- or 10-digit token is declared, ``identifier`` unless
    *numeric_kinds* names it an ``epoch``.
    """
    if not isinstance(record, dict):
        raise PlanWriteError("a record is a JSON object")
    unstable = unstable_paths(record)
    if unstable:
        raise PlanWriteError(
            "not in normal form (run `plan_write normalise` before computing any digest): "
            f"{', '.join(unstable[:5])}"
        )
    content = canonical_json(record)
    if normalise_text(content) != content:
        raise PlanWriteError("canonical content is not stable under Memory's normalisation")
    if len(content) > MAX_CONTENT:
        raise PlanWriteError(
            f"content is {len(content)} characters; Memory admits at most {MAX_CONTENT}"
        )
    if re.search(agent_write.SECRET_RE, content):
        raise PlanWriteError("content looks like it carries a credential; never write secrets")
    kinds = dict(numeric_kinds or {})
    unknown = sorted(kind for kind in kinds.values() if kind not in KEPT_NUMERIC_KINDS)
    if unknown:
        raise PlanWriteError(
            f"numeric kind(s) {', '.join(unknown)} would be redacted; only "
            f"{' or '.join(KEPT_NUMERIC_KINDS)} keeps a numeral"
        )
    declarations = {token: kinds.get(token, "identifier") for token in ambiguous_numerals(content)}
    context = {NUMERIC_DECLARATIONS: declarations} if declarations else None
    stored = _memory_normaliser()(content, context=context)
    if stored.redacted_content != content:
        raise PlanWriteError(
            "Memory would redact this content and store something else "
            f"(types: {', '.join(stored.pii_types) or 'unnamed'})"
        )
    if stored.unresolved_ambiguous:
        raise PlanWriteError("an undeclared bare numeral would quarantine this record")
    if stored.safety_signals:
        raise PlanWriteError(
            f"Memory would quarantine this content (signals: {', '.join(stored.safety_signals)})"
        )
    return content, declarations


# --- retrieval key ------------------------------------------------------------------


@dataclass(frozen=True)
class RetrievalKey:
    """Where Plan records live: one namespace and one repository.

    ``revocation_declared`` says the mode contract names the admission-revocation tag
    (``tags.admission_revocation``). Until it does, a withdrawal cannot be read where readers
    look, so no revocation is built and no reader calls an admission verified.
    """

    namespace: str
    repository: str
    revocation_declared: bool = False

    def __post_init__(self) -> None:
        if not re.search(agent_write.NAMESPACE_RE, self.namespace):
            raise PlanWriteError(f"namespace {self.namespace!r} is not a namespace slug")
        if self.namespace in agent_write.FORBIDDEN_NAMESPACES:
            raise PlanWriteError(f"namespace {self.namespace!r} is never a write target")
        if not re.search(agent_write.REPOSITORY_RE, self.repository):
            raise PlanWriteError(f"repository {self.repository!r} is not owner/name")

    def query(self, kind: str) -> dict[str, Any]:
        """The ``query`` block of a Memory read bundle for one record kind."""
        return {
            "namespace": self.namespace,
            "repository": self.repository,
            "tags": [RECORD_TAGS[kind]],
        }

    def read_query(self) -> dict[str, Any]:
        """The ``query`` of the one read a reader judges a stored revision from: the
        manifests, the parts and the admission revocations."""
        return {
            "namespace": self.namespace,
            "repository": self.repository,
            "tags": [TAG_MANIFEST, TAG_PART, TAG_REVOCATION],
        }


#: The mode contract's names for the record kinds (``plan_access.retrieval_key.tags``) and
#: the record kind each one is here. ``state_observation`` is declared there and is not a
#: record of this contract.
CONTRACT_TAG_KINDS = {
    "revision_manifest": "manifest",
    "revision_part": "part",
    "planning_episode": "episode",
    "revision_candidate": "candidate",
    "outcome_evidence": "outcome",
    "admission_revocation": "revocation",
}


def retrieval_key(contract: Any) -> RetrievalKey:
    """The key the planner mode contract declares under ``plan_access.retrieval_key``.

    ``{namespace, repository, tag, tags: {revision_manifest, revision_part,
    planning_episode, revision_candidate, outcome_evidence, admission_revocation, ...}}``.
    The key names the namespace and the repository, and says whether the contract declares
    the admission-revocation tag. ``tag`` and each ``tags`` entry for a record kind of this
    contract must equal this contract's record tag: a disagreement is refused, never
    adopted. A kind this contract does not own is left alone.
    """
    access = contract.get("plan_access") if isinstance(contract, dict) else None
    declared = access.get("retrieval_key") if isinstance(access, dict) else None
    if not isinstance(declared, dict):
        raise RetrievalKeyUndeclared(
            "RETRIEVAL_KEY_UNDECLARED: the planner mode contract declares no "
            "plan_access.retrieval_key (namespace, repository)"
        )
    namespace, repository = declared.get("namespace"), declared.get("repository")
    if not isinstance(namespace, str) or not isinstance(repository, str):
        raise PlanWriteError("plan_access.retrieval_key needs a namespace and a repository")
    tags = declared.get("tags")
    if tags is not None and not isinstance(tags, dict):
        raise PlanWriteError("plan_access.retrieval_key.tags is a mapping of record kind to tag")
    restated = [(CONTRACT_TAG_KINDS.get(str(name)), tag) for name, tag in (tags or {}).items()]
    if "tag" in declared:
        restated.append(("manifest", declared["tag"]))
    for kind, tag in restated:
        if kind is not None and tag != RECORD_TAGS[kind]:
            raise PlanWriteError(
                f"plan_access.retrieval_key names tag {tag!r} for the {kind} record, which is "
                f"not this contract's tag ({RECORD_TAGS[kind]})"
            )
    return RetrievalKey(
        namespace=namespace,
        repository=repository,
        revocation_declared=isinstance(tags, dict) and "admission_revocation" in tags,
    )


# --- argument objects ---------------------------------------------------------------


def _writable(memory_class: str) -> str:
    """*memory_class* when the bound package's agent lane accepts it; a refusal otherwise."""
    try:
        _, writable, _allowed = agent_write._vocabulary()
        return str(writable(memory_class).value)
    except agent_write.AgentWriteError as exc:
        raise PlanWriteError(str(exc)) from exc
    except ValueError as exc:
        raise PlanWriteError(str(exc)) from exc


def _tags(agent_id: str, tag: str) -> list[str]:
    if not agent_id or agent_id in HISTORICAL_ACTOR_ALIASES:
        raise PlanWriteError(f"agent id {agent_id!r} is not a current author identity")
    tags = [f"agent:{agent_id}", tag]
    if not re.search(agent_write.AGENT_TAG_RE, tags[0]):
        raise PlanWriteError(f"tag {tags[0]!r} is not an agent:<id> tag")
    for item in tags:
        if not re.search(agent_write.TAG_RE, item):
            raise PlanWriteError(f"tag {item!r} is not a lowercase tag")
    if tag.startswith(agent_write.RESERVED_TAG_PREFIXES):
        raise PlanWriteError(f"tag {tag!r} is provenance the memory server stamps")
    return tags


def _key(value: str) -> str:
    if not re.search(agent_write.IDEMPOTENCY_RE, value):
        raise PlanWriteError(
            f"idempotency key {value!r} is not 8-200 characters of [A-Za-z0-9._:/#@-]; the "
            "refs it is built from cannot be expressed as a key"
        )
    return value


def _arguments(
    record: dict[str, Any],
    *,
    key: RetrievalKey,
    agent_id: str,
    tag: str,
    memory_class: str,
    idempotency_key: str,
    numeric_kinds: Mapping[str, str] | None = None,
    references: list[str] | tuple[str, ...] = (),
    dry_run: bool = False,
) -> dict[str, Any]:
    content, declarations = record_content(record, numeric_kinds=numeric_kinds)
    arguments: dict[str, Any] = {
        "namespace": key.namespace,
        "repository": key.repository,
        "content": content,
        "memory_class": _writable(memory_class),
        "tags": _tags(agent_id, tag),
        "idempotency_key": _key(idempotency_key),
    }
    if declarations:
        arguments[NUMERIC_DECLARATIONS] = declarations
    if references:
        if len(references) > agent_write.MAX_REFS:
            raise PlanWriteError(f"at most {agent_write.MAX_REFS} references")
        for item in references:
            try:
                uuid.UUID(str(item))
            except ValueError as exc:
                raise PlanWriteError(f"reference {item!r} is not a record id (UUID)") from exc
        arguments["references"] = [str(item) for item in references]
    if dry_run:
        arguments["dry_run"] = True
    return arguments


def _require_graph(graph: Any) -> dict[str, Any]:
    if not isinstance(graph, dict) or graph.get("schema") != GRAPH_SCHEMA:
        raise PlanWriteError(f"a Plan revision graph has schema {GRAPH_SCHEMA}")
    for field in ("plan_ref", "revision_ref", "graph_digest"):
        if not isinstance(graph.get(field), str) or not graph[field].strip():
            raise PlanWriteError(f"graph.{field} is required")
    if not DIGEST_RE.match(graph["graph_digest"]):
        raise PlanWriteError("graph.graph_digest must be sha256:<64 hex>")
    for field in ("nodes", "relations"):
        rows = graph.get(field)
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("ref"), str) and row["ref"] for row in rows
        ):
            raise PlanWriteError(f"graph.{field} is a list of objects with a ref")
        refs = [row["ref"] for row in rows]
        if len(set(refs)) != len(refs):
            raise PlanWriteError(f"graph.{field} carries a duplicate ref")
        if refs != sorted(refs):
            raise PlanWriteError(
                f"graph.{field} is not sorted by ref; the stored form is, and graph_digest "
                "binds exact content (run `plan_write normalise` first)"
            )
    return graph


def split(graph: Any) -> list[dict[str, Any]]:
    """The part objects of *graph*: one per node, and one residual part when needed.

    A node's part carries the relations whose ``source_ref`` is that node. The residual
    part (``node`` null) carries relations whose source is not a node of this revision.
    """
    graph = _require_graph(graph)
    plan_ref = graph["plan_ref"]
    by_source: dict[str, list[dict[str, Any]]] = {node["ref"]: [] for node in graph["nodes"]}
    residual: list[dict[str, Any]] = []
    for relation in graph["relations"]:
        by_source.get(str(relation.get("source_ref")), residual).append(relation)
    parts: list[dict[str, Any]] = [
        {
            "schema": PART_SCHEMA,
            "plan_ref": plan_ref,
            "node": node,
            "relations": _sorted_by_ref(by_source[node["ref"]]),
        }
        for node in graph["nodes"]
    ]
    if residual:
        parts.append(
            {
                "schema": PART_SCHEMA,
                "plan_ref": plan_ref,
                "node": None,
                "relations": _sorted_by_ref(residual),
            }
        )
    return parts


def _salted(key: str, salt: str | None) -> str:
    if salt is None:
        return key
    if not isinstance(salt, str) or not SALT_RE.match(salt):
        raise PlanWriteError("a key salt is 1-40 characters of [A-Za-z0-9._-]")
    return f"{key}:{salt}"


def part_key(part: dict[str, Any], salt: str | None = None) -> str:
    """``strategic-plan-part:<hex of the part's semantic digest>``, optionally salted."""
    return _salted(PART_KEY_PREFIX + semantic_digest(part).removeprefix("sha256:"), salt)


def manifest_key(plan_ref: str, revision_ref: str, salt: str | None = None) -> str:
    """``strategic-plan:<hex>``, where the hex is the digest of ``[plan_ref, revision_ref]``.

    A digest of the pair, not the two refs joined by a separator: ``("a:b", "c")`` and
    ``("a", "b:c")`` are different keys. The same revision is the same key, so a retry is
    one record. A key is an operation identity for the writer; a reader never trusts it.
    """
    pair = semantic_digest([plan_ref, revision_ref]).removeprefix("sha256:")
    return _salted(MANIFEST_KEY_PREFIX + pair, salt)


def part_arguments(
    graph: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    numeric_kinds: Mapping[str, str] | None = None,
    dry_run: bool = False,
    key_salt: str | None = None,
) -> list[dict[str, Any]]:
    """One ``memory.write_agent`` argument object per part of *graph*."""
    return [
        _arguments(
            part,
            key=key,
            agent_id=agent_id,
            tag=TAG_PART,
            memory_class=CLASS_PART,
            idempotency_key=part_key(part, key_salt),
            numeric_kinds=numeric_kinds,
            dry_run=dry_run,
        )
        for part in split(graph)
    ]


def require_admission(admission: Any, graph_digest: str) -> dict[str, Any]:
    """*admission* when it is a structurally complete admission block for *graph_digest*.

    Complete means: the candidate ref and digest, the proposed-graph digest equal to the
    revision's ``graph_digest``, and the citation of the operator instruction: ``host``,
    ``session_id``, ``event_ref`` (the hosted session's event uuid of the operator's turn, or
    null when the host has no such record), ``recorded_at`` and ``instruction_digest`` (the
    sha256 of the exact typed line). It says the block is well formed. It never says the
    instruction exists: only a reader that resolves the citation can say that.
    """
    if not isinstance(admission, dict):
        raise PlanWriteError("the admission block is a JSON object")
    expected = {
        "candidate_ref",
        "candidate_digest",
        "proposed_graph_digest",
        "operator_instruction",
    }
    if set(admission) != expected:
        raise PlanWriteError(f"the admission block has exactly {', '.join(sorted(expected))}")
    if not isinstance(admission["candidate_ref"], str) or not admission["candidate_ref"].strip():
        raise PlanWriteError("admission.candidate_ref is required")
    for field in ("candidate_digest", "proposed_graph_digest"):
        if not isinstance(admission[field], str) or not DIGEST_RE.match(admission[field]):
            raise PlanWriteError(f"admission.{field} must be sha256:<64 hex>")
    if admission["proposed_graph_digest"] != graph_digest:
        raise PlanWriteError("admission.proposed_graph_digest is not this graph's graph_digest")
    instruction = admission["operator_instruction"]
    fields = {"host", "session_id", "event_ref", "recorded_at", "instruction_digest"}
    if not isinstance(instruction, dict) or set(instruction) != fields:
        raise PlanWriteError(
            f"admission.operator_instruction has exactly {', '.join(sorted(fields))}"
        )
    for field in ("host", "session_id", "recorded_at"):
        if not isinstance(instruction[field], str) or not instruction[field].strip():
            raise PlanWriteError(f"admission.operator_instruction.{field} is a non-empty string")
    event_ref = instruction["event_ref"]
    if event_ref is not None and not (isinstance(event_ref, str) and event_ref.strip()):
        raise PlanWriteError("admission.operator_instruction.event_ref is an event id or null")
    digest = instruction["instruction_digest"]
    if not isinstance(digest, str) or not DIGEST_RE.match(digest):
        raise PlanWriteError(
            "admission.operator_instruction.instruction_digest must be sha256:<64 hex>"
        )
    return admission


def manifest_object(graph: Any, admission: Any) -> dict[str, Any]:
    """The ``l9.strategic-plan-revision-manifest/v1`` record for *graph* and *admission*."""
    graph = _require_graph(graph)
    return _manifest(graph, require_admission(admission, graph["graph_digest"]))


def _manifest(graph: dict[str, Any], admission: dict[str, Any]) -> dict[str, Any]:
    parts = [
        {"node_ref": part["node"]["ref"] if part["node"] else None, "digest": semantic_digest(part)}
        for part in split(graph)
    ]
    parts.sort(key=lambda item: (item["node_ref"] is None, item["node_ref"] or ""))
    return {
        "schema": MANIFEST_SCHEMA,
        "plan_ref": graph["plan_ref"],
        "revision_ref": graph["revision_ref"],
        "predecessor_revision_ref": graph.get("predecessor_revision_ref"),
        "graph_digest": graph["graph_digest"],
        "header": {k: v for k, v in graph.items() if k not in ("nodes", "relations")},
        "parts": parts,
        "admission": admission,
    }


def manifest_arguments(
    graph: Any,
    admission: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    predecessor_record_id: str | None = None,
    lock_ttl_seconds: int = DEFAULT_LOCK_TTL,
    numeric_kinds: Mapping[str, str] | None = None,
    dry_run: bool = False,
    key_salt: str | None = None,
) -> dict[str, dict[str, Any]]:
    """``{"phase_lock": {...}, "write_governed": {...}}`` for one Plan revision manifest.

    ``references`` names the predecessor's manifest record when the revision has a
    predecessor. This function is not a control: it emits arguments for whatever admission
    block it is given, and anyone can call it. The command line does not offer it;
    ``ops/autonomy/strategic_plan.py admit`` calls it after its own checks. What makes a
    stored manifest the Plan is a reader resolving the citation in that block, never the
    fact that this function produced the arguments.
    """
    manifest = manifest_object(graph, admission)
    return _governed(
        manifest,
        key=key,
        agent_id=agent_id,
        predecessor_record_id=predecessor_record_id,
        lock_ttl_seconds=lock_ttl_seconds,
        numeric_kinds=numeric_kinds,
        dry_run=dry_run,
        key_salt=key_salt,
    )


def draft_manifest_arguments(
    graph: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    predecessor_record_id: str | None = None,
    numeric_kinds: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """A draft manifest for a dry run. It is not an admission and cannot become one.

    Every object carries :data:`DRAFT_STAMP`. The record's admission block is the stamp, not
    a citation, so a reader treats the record as inert even if someone stored it. The write
    is ``dry_run: true`` and its key is salted ``draft``, so it never occupies the key of
    the real revision.
    """
    manifest = _manifest(_require_graph(graph), {"draft": DRAFT_STAMP})
    pair = _governed(
        manifest,
        key=key,
        agent_id=agent_id,
        predecessor_record_id=predecessor_record_id,
        lock_ttl_seconds=DEFAULT_LOCK_TTL,
        numeric_kinds=numeric_kinds,
        dry_run=True,
        key_salt="draft",
    )
    return {
        "stamp": DRAFT_STAMP,
        "phase_lock": {"stamp": DRAFT_STAMP, "arguments": pair["phase_lock"]},
        "write_governed": {"stamp": DRAFT_STAMP, "arguments": pair["write_governed"]},
    }


def _governed(
    manifest: dict[str, Any],
    *,
    key: RetrievalKey,
    agent_id: str,
    predecessor_record_id: str | None,
    lock_ttl_seconds: int,
    numeric_kinds: Mapping[str, str] | None,
    dry_run: bool,
    key_salt: str | None,
) -> dict[str, dict[str, Any]]:
    has_predecessor = manifest["predecessor_revision_ref"] is not None
    if has_predecessor and not predecessor_record_id:
        raise PlanWriteError(
            "this revision names a predecessor; the predecessor manifest's record id is required"
        )
    if not has_predecessor and predecessor_record_id:
        raise PlanWriteError("a first revision has no predecessor record to reference")
    if not MIN_LOCK_TTL <= int(lock_ttl_seconds) <= MAX_LOCK_TTL:
        raise PlanWriteError(f"lock_ttl_seconds must be {MIN_LOCK_TTL}..{MAX_LOCK_TTL}")
    idempotency_key = manifest_key(manifest["plan_ref"], manifest["revision_ref"], key_salt)
    write = _arguments(
        manifest,
        key=key,
        agent_id=agent_id,
        tag=TAG_MANIFEST,
        memory_class=CLASS_MANIFEST,
        idempotency_key=idempotency_key,
        numeric_kinds=numeric_kinds,
        references=[predecessor_record_id] if predecessor_record_id else (),
        dry_run=dry_run,
    )
    write["task_signature"] = idempotency_key
    lock = {
        "namespace": key.namespace,
        "task_signature": idempotency_key,
        "ttl_seconds": int(lock_ttl_seconds),
    }
    return {"phase_lock": lock, "write_governed": write}


def _artifact_arguments(
    artifact: Any,
    *,
    schema: str,
    key: RetrievalKey,
    agent_id: str,
    tag: str,
    memory_class: str,
    numeric_kinds: Mapping[str, str] | None,
    dry_run: bool,
) -> dict[str, Any]:
    if not isinstance(artifact, dict) or artifact.get("schema") != schema:
        raise PlanWriteError(f"this record carries one artifact of schema {schema}")
    return _arguments(
        artifact,
        key=key,
        agent_id=agent_id,
        tag=tag,
        memory_class=memory_class,
        idempotency_key=f"{tag}:{semantic_digest(artifact).removeprefix('sha256:')}",
        numeric_kinds=numeric_kinds,
        dry_run=dry_run,
    )


def episode_arguments(
    episode: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    numeric_kinds: Mapping[str, str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """One ``memory.write_agent`` argument object for a validated planning episode."""
    return _artifact_arguments(
        episode,
        schema=EPISODE_SCHEMA,
        key=key,
        agent_id=agent_id,
        tag=TAG_EPISODE,
        memory_class=CLASS_EPISODE,
        numeric_kinds=numeric_kinds,
        dry_run=dry_run,
    )


def candidate_arguments(
    candidate: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    numeric_kinds: Mapping[str, str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """One ``memory.write_agent`` argument object for a validated revision candidate."""
    return _artifact_arguments(
        candidate,
        schema=CANDIDATE_SCHEMA,
        key=key,
        agent_id=agent_id,
        tag=TAG_CANDIDATE,
        memory_class=CLASS_CANDIDATE,
        numeric_kinds=numeric_kinds,
        dry_run=dry_run,
    )


def check_outcome(outcome: Any) -> list[str]:
    """Findings for one ``l9.strategic-outcome-evidence/v1`` record; empty when well formed."""
    if not isinstance(outcome, dict):
        return ["outcome: must be a JSON object"]
    findings: list[str] = []
    expected = {"schema", "plan_ref", "revision_ref", "evidence"}
    if set(outcome) != expected:
        findings.append(f"outcome: has exactly {', '.join(sorted(expected))}")
    if outcome.get("schema") != OUTCOME_SCHEMA:
        findings.append(f"outcome.schema: must be {OUTCOME_SCHEMA!r}")
    for field in ("plan_ref", "revision_ref"):
        if not isinstance(outcome.get(field), str) or not str(outcome.get(field)).strip():
            findings.append(f"outcome.{field}: must be a non-empty reference")
    item = outcome.get("evidence")
    if not isinstance(item, dict):
        return [*findings, "outcome.evidence: must be one evidence item"]
    if set(item) != EVIDENCE_ITEM_KEYS:
        findings.append(f"outcome.evidence: has exactly {', '.join(sorted(EVIDENCE_ITEM_KEYS))}")
    for field in ("ref", "statement"):
        if not isinstance(item.get(field), str) or not str(item.get(field)).strip():
            findings.append(f"outcome.evidence.{field}: must be a non-empty string")
    if not isinstance(item.get("digest"), str) or not DIGEST_RE.match(str(item.get("digest"))):
        findings.append("outcome.evidence.digest: must be sha256:<64 hex>")
    source = item.get("source")
    if not isinstance(source, dict) or not all(
        isinstance(source.get(field), str) and source[field].strip()
        for field in ("kind", "locator")
    ):
        findings.append("outcome.evidence.source: needs a kind and a locator")
    subjects = item.get("subject_refs")
    if not isinstance(subjects, list) or not all(
        isinstance(s, str) and s.strip() for s in subjects
    ):
        findings.append("outcome.evidence.subject_refs: must be a list of references")
    if item.get("rung") not in EVIDENCE_RUNGS:
        findings.append(f"outcome.evidence.rung: must be one of {', '.join(EVIDENCE_RUNGS)}")
    if item.get("claim_status") not in EVIDENCE_CLAIMS:
        findings.append(
            f"outcome.evidence.claim_status: must be one of {', '.join(EVIDENCE_CLAIMS)}"
        )
    return findings


def outcome_arguments(
    outcome: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    numeric_kinds: Mapping[str, str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """One ``memory.write_agent`` argument object for one outcome-evidence record."""
    findings = check_outcome(outcome)
    if findings:
        raise PlanWriteError("; ".join(findings))
    return _artifact_arguments(
        outcome,
        schema=OUTCOME_SCHEMA,
        key=key,
        agent_id=agent_id,
        tag=TAG_OUTCOME,
        memory_class=CLASS_OUTCOME,
        numeric_kinds=numeric_kinds,
        dry_run=dry_run,
    )


# --- admission revocation ------------------------------------------------------------

REVOCATION_CITATION = ("host", "session_id", "event_ref", "instruction_digest")


def require_revocation(revocation: Any) -> dict[str, Any]:
    """*revocation* when it is a structurally complete admission-revocation record.

    ``{schema, candidate_digest, operator_instruction: {host, session_id, event_ref,
    instruction_digest}}``: the candidate whose admission is withdrawn, and the citation of
    the operator's typed revoke line in a hosted session's own record. It says the record is
    well formed. It never says the operator typed anything: a reader withdraws an admission
    only after it resolves the cited event itself, so a writer cannot revoke by assertion.
    """
    if not isinstance(revocation, dict) or revocation.get("schema") != REVOCATION_SCHEMA:
        raise PlanWriteError(f"a revocation has schema {REVOCATION_SCHEMA}")
    if set(revocation) != {"schema", "candidate_digest", "operator_instruction"}:
        raise PlanWriteError(
            "a revocation has exactly schema, candidate_digest and operator_instruction"
        )
    digest = revocation["candidate_digest"]
    if not isinstance(digest, str) or not DIGEST_RE.match(digest):
        raise PlanWriteError("revocation.candidate_digest must be sha256:<64 hex>")
    cited = revocation["operator_instruction"]
    if not isinstance(cited, dict) or set(cited) != set(REVOCATION_CITATION):
        raise PlanWriteError(
            f"revocation.operator_instruction has exactly {', '.join(REVOCATION_CITATION)}"
        )
    for field in ("host", "session_id", "event_ref"):
        if not isinstance(cited[field], str) or not cited[field].strip():
            raise PlanWriteError(f"revocation.operator_instruction.{field} is a non-empty string")
    line_digest = cited["instruction_digest"]
    if not isinstance(line_digest, str) or not DIGEST_RE.match(line_digest):
        raise PlanWriteError(
            "revocation.operator_instruction.instruction_digest must be sha256:<64 hex>"
        )
    return revocation


def revocation_arguments(
    revocation: Any,
    *,
    key: RetrievalKey,
    agent_id: str,
    dry_run: bool = False,
    key_salt: str | None = None,
) -> dict[str, Any]:
    """One ``memory.write_agent`` argument object for one admission-revocation record.

    An ordinary write: the record is evidence a reader checks, not authority. It is refused
    until the mode contract declares the revocation tag, because a record no reader is told
    to read withdraws nothing.
    """
    revocation = require_revocation(revocation)
    if not key.revocation_declared:
        raise PlanWriteError(
            "REVOCATION_TAG_UNDECLARED: the planner mode contract does not declare "
            "plan_access.retrieval_key.tags.admission_revocation, so readers do not read "
            "revocations"
        )
    digest = semantic_digest(revocation).removeprefix("sha256:")
    return _arguments(
        revocation,
        key=key,
        agent_id=agent_id,
        tag=TAG_REVOCATION,
        memory_class=CLASS_REVOCATION,
        idempotency_key=_salted(f"{TAG_REVOCATION}:{digest}", key_salt),
        dry_run=dry_run,
    )


# --- reassembly ---------------------------------------------------------------------


def reassemble(manifest: Any, parts: Any) -> dict[str, Any]:
    """The Plan revision graph a manifest and its parts stand for. Pure; verifies nothing
    beyond the manifest's own part list.

    graph = header + nodes (from the parts, sorted by ref) + relations (union, sorted by
    ref). Every part the manifest names must be present with that exact digest, and nothing
    else is used: a part the manifest does not name is ignored.
    """
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        raise PlanWriteError(f"a manifest has schema {MANIFEST_SCHEMA}")
    header, named = manifest.get("header"), manifest.get("parts")
    if not isinstance(header, dict) or not isinstance(named, list) or not named:
        raise PlanWriteError("a manifest carries a header and a non-empty part list")
    if not isinstance(parts, list):
        raise PlanWriteError("parts is a list of part objects")
    by_digest: dict[str, dict[str, Any]] = {}
    for part in parts:
        if isinstance(part, dict) and part.get("schema") == PART_SCHEMA:
            by_digest[semantic_digest(part)] = part
    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    for entry in named:
        if not isinstance(entry, dict) or set(entry) != {"node_ref", "digest"}:
            raise PlanWriteError("a manifest part entry has exactly node_ref and digest")
        part = by_digest.get(str(entry["digest"]))
        if part is None:
            raise PlanWriteError(
                f"PART_MISSING: node_ref={entry['node_ref']!r} digest={entry['digest']}"
            )
        node = part.get("node")
        node_ref = node.get("ref") if isinstance(node, dict) else None
        if node_ref != entry["node_ref"] or part.get("plan_ref") != manifest.get("plan_ref"):
            raise PlanWriteError(
                f"PART_MISMATCH: node_ref={entry['node_ref']!r} digest={entry['digest']}"
            )
        if isinstance(node, dict):
            nodes.append(node)
        rows = part.get("relations")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise PlanWriteError(f"PART_MISMATCH: relations of digest={entry['digest']}")
        relations += rows
    return {**header, "nodes": _sorted_by_ref(nodes), "relations": _sorted_by_ref(relations)}


# --- command line -------------------------------------------------------------------

REPO = Path(__file__).resolve().parents[2]
MODE_CONTRACT = REPO / "governance/planner-mode/MODE.yaml"


def load_retrieval_key(path: Path = MODE_CONTRACT) -> RetrievalKey:
    """:func:`retrieval_key` of the planner mode contract at *path*."""
    import yaml  # noqa: PLC0415 - command-line and admission paths only

    try:
        contract = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PlanWriteError(f"mode contract unreadable: {exc.__class__.__name__}") from exc
    return retrieval_key(contract)


def _strategic_plan() -> Any:
    """``ops/autonomy/strategic_plan.py``, the validator of the projected schemas."""
    autonomy = str(REPO / "ops" / "autonomy")
    if autonomy not in sys.path:
        sys.path.insert(0, autonomy)
    import strategic_plan  # noqa: PLC0415 - loaded only by the command line

    return strategic_plan


def _validated(kind: str, artifact: Any) -> None:
    """Refuse *artifact* unless the bound projection's schema for *kind* accepts it."""
    plan = _strategic_plan()
    try:
        graph = plan.load_schema(plan.GRAPH_SCHEMA)
        candidate = plan.load_schema(plan.CANDIDATE_SCHEMA)
        if kind == "graph":
            verdict = plan.check_graph(artifact, graph, candidate)
        elif kind == "candidate":
            verdict = plan.check_candidate(artifact, candidate, graph)
        else:
            verdict = plan.check_episode(artifact, plan.load_schema(plan.EPISODE_SCHEMA))
    except plan.ProjectionUnreadable as exc:
        raise PlanWriteError(f"projection unreadable: {exc}") from exc
    if verdict["findings"]:
        raise PlanWriteError("; ".join(verdict["findings"]))


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ops.memory.plan_write")
    sub = parser.add_subparsers(dest="command", required=True)
    norm = sub.add_parser("normalise", help="print an artifact in Memory's stored form")
    norm.add_argument("--file", type=Path, required=True)
    builders = {}
    for name, flag in (
        ("parts", "--graph"),
        ("manifest", "--graph"),
        ("episode", "--file"),
        ("candidate", "--file"),
        ("outcome", "--file"),
        ("revocation", "--file"),
    ):
        builders[name] = sub.add_parser(name, help=f"print Memory arguments for a Plan {name}")
        builders[name].add_argument(flag, dest="file", type=Path, required=True)
        builders[name].add_argument("--mode-contract", type=Path, default=MODE_CONTRACT)
        builders[name].add_argument("--dry-run", action="store_true")
    builders["manifest"].add_argument(
        "--draft",
        action="store_true",
        help=f"required: the only manifest this command prints is stamped {DRAFT_STAMP}",
    )
    builders["manifest"].add_argument("--predecessor-record-id", default=None)
    builders["parts"].add_argument(
        "--key-salt",
        default=None,
        help="re-emit under salted idempotency keys after Memory answered DUPLICATE for a key "
        "another record holds; readers ignore keys",
    )
    back = sub.add_parser("reassemble", help="print the graph a manifest and its parts stand for")
    back.add_argument("--manifest", type=Path, required=True)
    back.add_argument("--parts", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "normalise":
            out: Any = normalise(_load(args.file))
        elif args.command == "reassemble":
            out = reassemble(_load(args.manifest), _load(args.parts))
        else:
            agent_id = resolve_agent_id()
            if not agent_id:
                raise PlanWriteError(
                    "no memory identity for this process (ops/memory/agent_identity.py)"
                )
            key = load_retrieval_key(args.mode_contract)
            artifact = _load(args.file)
            common: dict[str, Any] = {"key": key, "agent_id": agent_id, "dry_run": args.dry_run}
            if args.command == "parts":
                _validated("graph", artifact)
                out = part_arguments(artifact, **common, key_salt=args.key_salt)
            elif args.command == "manifest":
                if not args.draft:
                    raise PlanWriteError(
                        "this command prints only a draft manifest (--draft). The arguments "
                        "of an admission come from `strategic_plan.py admit`, after the "
                        "operator's typed instruction"
                    )
                _validated("graph", artifact)
                out = draft_manifest_arguments(
                    artifact,
                    key=key,
                    agent_id=agent_id,
                    predecessor_record_id=args.predecessor_record_id,
                )
            elif args.command == "episode":
                _validated("episode", artifact)
                out = episode_arguments(artifact, **common)
            elif args.command == "candidate":
                _validated("candidate", artifact)
                out = candidate_arguments(artifact, **common)
            elif args.command == "revocation":
                out = revocation_arguments(artifact, **common)
            else:
                out = outcome_arguments(artifact, **common)
    except (PlanWriteError, json.JSONDecodeError, OSError) as exc:
        print(f"REFUSED ({SCHEMA_ID}): {exc}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


__all__ = [
    "CANDIDATE_SCHEMA",
    "EPISODE_SCHEMA",
    "GRAPH_SCHEMA",
    "MANIFEST_SCHEMA",
    "MAX_CONTENT",
    "OUTCOME_SCHEMA",
    "PART_SCHEMA",
    "RECORD_TAGS",
    "REVOCATION_SCHEMA",
    "SCHEMA_ID",
    "PlanWriteError",
    "RetrievalKey",
    "RetrievalKeyUndeclared",
    "ambiguous_numerals",
    "candidate_arguments",
    "canonical_json",
    "check_outcome",
    "draft_manifest_arguments",
    "episode_arguments",
    "load_retrieval_key",
    "main",
    "manifest_arguments",
    "manifest_key",
    "manifest_object",
    "normalise",
    "normalise_text",
    "outcome_arguments",
    "part_arguments",
    "part_key",
    "reassemble",
    "record_content",
    "require_admission",
    "require_revocation",
    "retrieval_key",
    "revocation_arguments",
    "semantic_digest",
    "split",
    "stored_digest",
    "unstable_paths",
]

if __name__ == "__main__":
    raise SystemExit(main())
