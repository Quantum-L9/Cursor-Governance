"""Canonical session hydration (plan §10, §12; campaign stages C3/C4).

The only source of resume memory for a Cursor or Claude session is the
canonical memory control plane:

    repository identity + requested namespaces
        → memory.health            (interpreted in layers, never "Graphiti is up")
        → memory.hydrate           (bounded context; fan-in requested, memory authorizes)
        → memory.search --tag session_continuation
                                   (typed records; the latest valid capsule is evidence)
        → memory.search --recorded-after <now-24h>  (repo-scoped agent-lane writes)
        → CanonicalHydration       (what Cursor composes its packet from)

Nothing here reruns a provider search, fills gaps from a projection, revives
a superseded record, or overrides record lifecycle state (S-06). A
continuation capsule is evidence: when the checkout has moved on since it
was written it is reported ``stale`` and the current repository state wins
(plan §12, "Repository-state precedence").

Failure is classified, never collapsed into "memory empty" (S-07):
``NO_HITS`` is a normal empty answer; ``CANONICAL_UNAVAILABLE``,
``UNAUTHORIZED_NAMESPACE``, ``TIMEOUT``, ``INVALID_RECEIPT`` and
``BINDING_FAILED`` are not.
"""

from __future__ import annotations

import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ops.memory.agent_lane import AGENT_LANE_LIMIT, AGENT_LANE_WINDOW, is_agent_lane_record
from ops.memory.control_plane_client import (
    FAULT_CANONICAL,
    FAULT_ENVIRONMENT,
    FAULT_NONE,
    MemoryControlPlaneClient,
    OperationOutcome,
    OutcomeStatus,
    fault_class_for,
)
from ops.memory.namespace_context import (
    METHOD_AMBIGUOUS,
    ORG_NAMESPACE,
    NamespaceContext,
    repository_state_digest,
    resolve_namespace_context,
)
from ops.memory.receipts import SearchHitView, result_digest
from ops.memory.runtime_binding import RuntimeBinding, resolve_runtime_binding
from ops.memory.session_contracts import (
    CANDIDATE_CLASS,
    CONTINUATION_SCHEMA,
    ContinuationCapsuleV2,
    ContinuationContractError,
    continuation_from_record_metadata,
    task_signature_for,
)

#: Cursor-side outcome: identity resolved to no namespace Cursor may request.
STATUS_NAMESPACE_UNRESOLVED = "NAMESPACE_UNRESOLVED"
#: The tag memory stamps on an admitted continuation candidate (its class).
CONTINUATION_TAG = CANDIDATE_CLASS
SOURCE_CANONICAL = "canonical"
#: Migration-only marker for a continuation read outside the canonical plane
#: (plan §13). Never produced by this module; consumers that still carry the
#: legacy reader tag their result with it so it can never pass as canonical.
SOURCE_LEGACY_UNVERIFIED = "legacy_unverified"

_OK_STATUSES = frozenset({OutcomeStatus.OK.value, OutcomeStatus.NO_HITS.value})

#: How many 24h agent-lane sections are placed ahead of ordinary hydration
#: sections, so they survive the packet compiler's truncation of
#: ``context_sections``. Deliberately small: ``AGENT_LANE_LIMIT`` is 20 and the
#: packet renders only a handful, so an unbounded prepend would evict ordinary
#: hydration entirely. This reserves a guaranteed head without owning the
#: consumer's window size — agent-lane facts beyond the reserve keep their old
#: position after the ordinary sections.
AGENT_LANE_PACKET_RESERVE = 3

#: Continuation selection policies (audit P1-02). ``task`` is the default and
#: the only one a task-bearing caller should use: a capsule is resumed only
#: when it was written for the *same task in the same repository*, matched
#: on ``repository_identity`` and ``task_signature``, never on recency alone.
#: ``repository_fallback`` is the explicit degraded policy for a caller that
#: has no task yet (SessionStart): when nothing matches the task it may take
#: the newest capsule of this repository, and the receipt says so.
CONTINUATION_POLICY_TASK = "task"
CONTINUATION_POLICY_REPOSITORY_FALLBACK = "repository_fallback"
CONTINUATION_POLICIES = frozenset(
    {CONTINUATION_POLICY_TASK, CONTINUATION_POLICY_REPOSITORY_FALLBACK}
)
#: How the selected capsule was chosen (on the evidence, so every consumer
#: of a continuation can tell a task match from a repository-wide fallback).
SELECTION_TASK_MATCH = "task_match"
SELECTION_REPOSITORY_FALLBACK = "repository_fallback"


@dataclass(frozen=True)
class ContinuationEvidence:
    record_id: str
    capsule: ContinuationCapsuleV2
    stale: bool
    recorded_at: str | None
    source: str = SOURCE_CANONICAL
    selection: str = SELECTION_TASK_MATCH

    @property
    def fallback(self) -> bool:
        """True when this capsule was not written for the current task."""

        return self.selection == SELECTION_REPOSITORY_FALLBACK

    def as_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "session_id": self.capsule.session_id,
            "task_signature": self.capsule.task_signature,
            "repository_identity": self.capsule.repository_identity,
            "repository_state_digest": self.capsule.repository_state_digest,
            "created_at": self.capsule.created_at,
            "recorded_at": self.recorded_at,
            "stale": self.stale,
            "source": self.source,
            "selection": self.selection,
            "schema": self.capsule.schema,
            "digest": self.capsule.digest(),
        }


@dataclass(frozen=True)
class ContinuationSelection:
    """What :func:`select_continuation` decided, with the exclusions counted."""

    evidence: ContinuationEvidence | None
    candidates: int
    excluded: int
    warnings: tuple[str, ...]

    def __iter__(self) -> Iterator[Any]:
        """Tuple-unpacking convenience: ``evidence, candidates, excluded, warnings``."""

        yield self.evidence
        yield self.candidates
        yield self.excluded
        yield self.warnings


@dataclass(frozen=True)
class HydratedSection:
    """One rendered hydration section and the records it holds.

    ``record_ids`` are this section's own ids as memory reported them (a
    section can hold several records). Empty when memory reported none or the
    receipt omitted them; never filled by position from another section.
    """

    memory_class: str
    content: str
    record_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class CanonicalHydration:
    status: str
    namespace_context: NamespaceContext
    requested_namespaces: tuple[str, ...]
    repository_state_digest: str | None
    task_signature: str | None
    context_sections: tuple[tuple[str, str], ...] = ()
    #: Flat record ids across every section, for counts and legacy keys. Not
    #: index-aligned with ``context_sections``; per-section ids live on
    #: :attr:`sections`.
    record_ids: tuple[str, ...] = ()
    continuation: ContinuationEvidence | None = None
    continuation_candidates: int = 0
    continuation_excluded: int = 0
    continuation_policy: str = CONTINUATION_POLICY_TASK
    projection_status: str | None = None
    fan_in_denied: str | None = None
    error: str | None = None
    calls: int = 0
    latency_ms: int = 0
    hydrate_receipt_digest: str | None = None
    integration_receipts: tuple[dict[str, Any], ...] = field(default_factory=tuple, repr=False)
    warnings: tuple[str, ...] = ()
    #: Repo-scoped agent-lane records admitted by the 24h prefetch (ADR-0034).
    agent_lane_record_ids: tuple[str, ...] = ()
    agent_lane_window_hours: int = 24
    #: What the one-shot environment heal did on the bound runtime, carried so
    #: an ``environment`` fault names its own repair attempt.
    environment_heal: str | None = None
    #: Sections with their own record ids. ``context_sections`` is the
    #: ``(memory_class, content)`` view of the same sections; a caller that
    #: supplies only one gets the other derived (a ``context_sections``-only
    #: caller gets sections with no ids, never ids borrowed by position).
    sections: tuple[HydratedSection, ...] = ()

    def __post_init__(self) -> None:
        if self.sections and not self.context_sections:
            object.__setattr__(
                self,
                "context_sections",
                tuple((section.memory_class, section.content) for section in self.sections),
            )
        elif self.context_sections and not self.sections:
            object.__setattr__(
                self,
                "sections",
                tuple(
                    HydratedSection(memory_class=memory_class, content=content)
                    for memory_class, content in self.context_sections
                ),
            )

    @property
    def ok(self) -> bool:
        return self.status in _OK_STATUSES

    @property
    def degraded(self) -> bool:
        """Not an answering status. Coarse; prefer :attr:`fault_class`."""

        return not self.ok

    @property
    def fault_class(self) -> str:
        """``none`` / ``environment`` / ``canonical`` (ADR-0032).

        ``BINDING_FAILED`` and Cursor's own ``NAMESPACE_UNRESOLVED`` never
        reached memory: they are environment faults. Every other non-answer
        is memory itself not answering — canonical degradation.
        """

        if self.ok:
            return FAULT_NONE
        if self.status == STATUS_NAMESPACE_UNRESOLVED:
            return FAULT_ENVIRONMENT
        return fault_class_for(self.status)

    @property
    def environment_fault(self) -> bool:
        return self.fault_class == FAULT_ENVIRONMENT

    @property
    def memory_degraded(self) -> bool:
        """Canonical memory ran and did not answer. False for an unbound runtime."""

        return self.fault_class == FAULT_CANONICAL

    @property
    def has_hits(self) -> bool:
        return bool(self.record_ids)

    def _hydrate_call_evidence(self) -> dict[str, Any]:
        """``hydrate_transport`` / ``hydrate_receipt_id`` of the last hydrate call."""

        for receipt in reversed(self.integration_receipts):
            if isinstance(receipt, dict) and receipt.get("operation") == "hydrate":
                return {
                    "hydrate_transport": receipt.get("transport"),
                    "hydrate_receipt_id": receipt.get("canonical_receipt_id"),
                }
        return {"hydrate_transport": None, "hydrate_receipt_id": None}

    def as_dict(self) -> dict[str, Any]:
        """Integration-receipt shape (plan §31): ids, digests, statuses; no content."""

        return {
            "status": self.status,
            "fault_class": self.fault_class,
            "environment_fault": self.environment_fault,
            "memory_degraded": self.memory_degraded,
            "environment_heal": self.environment_heal,
            "transport": "cli",
            "namespace_context": self.namespace_context.as_dict(),
            "requested_namespaces": list(self.requested_namespaces),
            "repository_state_digest": self.repository_state_digest,
            "task_signature": self.task_signature,
            "record_ids": list(self.record_ids),
            "record_count": len(self.record_ids),
            "continuation": self.continuation.as_dict() if self.continuation else None,
            "continuation_candidates": self.continuation_candidates,
            "continuation_excluded": self.continuation_excluded,
            "continuation_policy": self.continuation_policy,
            "projection_status": self.projection_status,
            "fan_in_denied": self.fan_in_denied,
            "error": self.error,
            "calls": self.calls,
            "agent_lane_record_ids": list(self.agent_lane_record_ids),
            "agent_lane_window_hours": self.agent_lane_window_hours,
            "latency_ms": self.latency_ms,
            "hydrate_receipt_digest": self.hydrate_receipt_digest,
            # The hydrate call's own transport and canonical receipt id (MEM-ON
            # item 8): ``hosted-mcp`` with the hosted receipt id when the hosted
            # carrier answered (CG-HOOK-HOSTED-READ), the CLI transport otherwise.
            **self._hydrate_call_evidence(),
            "warnings": list(self.warnings),
            "timestamp": datetime.now(UTC).isoformat(),
        }


def select_continuation(
    hits: Sequence[SearchHitView],
    *,
    current_repository_state: str | None,
    repository_identity: str | None = None,
    task_signature: str | None = None,
    allow_repository_fallback: bool = False,
) -> ContinuationSelection:
    """The newest valid ``cursor.continuation/v2`` capsule *for this task*.

    Task scoping (audit P1-02): a capsule is a candidate only when its
    ``repository_identity`` equals ``repository_identity`` and its
    ``task_signature`` equals ``task_signature``; only those are ordered, so
    two tasks closed against the same repository at the same HEAD never
    resume each other. Records outside the task are counted as ``excluded``
    and named in a warning.

    With ``allow_repository_fallback`` and no task match, the newest capsule
    of the same repository is returned with ``selection=repository_fallback``
    — an explicit degraded policy for callers that have no task yet, never
    the default. Without a task signature at all no task match is possible,
    so the strict policy returns nothing and says why.

    Records that claim the schema but fail validation are skipped and named;
    nothing is repaired or guessed. Ordering is the canonical record's own
    ``created_at`` (falling back to ``recorded_at``), never the capsule's
    self-reported clock.
    """

    warnings: list[str] = []
    typed: list[tuple[str, SearchHitView, ContinuationCapsuleV2]] = []
    for hit in hits:
        record = hit.record
        if record.metadata.get("payload_schema") != CONTINUATION_SCHEMA:
            continue
        try:
            capsule = continuation_from_record_metadata(record.metadata)
        except ContinuationContractError as exc:
            warnings.append(f"continuation record {record.record_id[:8]} malformed: {exc}")
            continue
        if capsule is None:
            continue
        order_key = record.created_at or record.recorded_at or ""
        typed.append((order_key, hit, capsule))
    if not typed:
        return ContinuationSelection(None, 0, 0, tuple(warnings))

    def same_repository(capsule: ContinuationCapsuleV2) -> bool:
        return repository_identity is None or capsule.repository_identity == repository_identity

    in_repository = [item for item in typed if same_repository(item[2])]
    matching = (
        [item for item in in_repository if item[2].task_signature == task_signature]
        if task_signature
        else []
    )
    selection = SELECTION_TASK_MATCH
    if matching:
        pool = matching
    elif allow_repository_fallback and in_repository:
        pool = in_repository
        selection = SELECTION_REPOSITORY_FALLBACK
        warnings.append(
            f"continuation repository_fallback: no capsule for task signature "
            f"{task_signature or 'unset'}; newest of {len(in_repository)} repository "
            "continuation(s) shown — verify it is this task before acting"
        )
    else:
        pool = []
    excluded = len(typed) - len(pool)
    if excluded and selection == SELECTION_TASK_MATCH:
        reason = "task signature mismatch" if task_signature else "no task signature to match"
        if len(in_repository) < len(typed):
            reason += f"; {len(typed) - len(in_repository)} from another repository"
        warnings.append(f"{excluded} continuation candidate(s) excluded: {reason}")
    if not pool:
        return ContinuationSelection(None, len(typed), excluded, tuple(warnings))
    pool.sort(key=lambda item: item[0], reverse=True)
    _, newest, capsule = pool[0]
    stale = bool(current_repository_state) and capsule.is_stale_for(str(current_repository_state))
    evidence = ContinuationEvidence(
        record_id=newest.record.record_id,
        capsule=capsule,
        stale=stale,
        recorded_at=newest.record.recorded_at or newest.record.created_at,
        selection=selection,
    )
    return ContinuationSelection(evidence, len(typed), excluded, tuple(warnings))


def _projection_status(health: OperationOutcome | None) -> str | None:
    if health is None:
        return None
    return health.integration_receipt.get("projection_status")


def canonical_hydrate(
    workspace: str | Path,
    *,
    task: str,
    session_id: str | None = None,
    client: MemoryControlPlaneClient | None = None,
    binding: RuntimeBinding | None = None,
    explicit_namespace: str | None = None,
    token_budget: int = 1_200,
    max_records: int = 40,
    continuation_limit: int = 10,
    check_health: bool = True,
    continuation_policy: str = CONTINUATION_POLICY_TASK,
    surface: str | None = None,
) -> CanonicalHydration:
    """Hydrate a session from canonical memory and return typed evidence.

    ``client`` may be injected (tests, diagnostics); otherwise the bound
    runtime is resolved through the binding manifest and, when ``surface``
    names a hook surface (ADR-0033 B7), the client runs under that surface's
    read envelope. Every CLI call's integration receipt is kept so the caller
    can persist observability without logging memory content.

    ``continuation_policy`` is ``task`` (default: resume only a capsule
    written for this task in this repository) or ``repository_fallback``
    (SessionStart, no task yet: the newest repository capsule when no task
    match exists, marked as such on the evidence and in ``warnings``).
    """

    if continuation_policy not in CONTINUATION_POLICIES:
        raise ValueError(
            f"unknown continuation_policy {continuation_policy!r}; "
            f"expected one of {sorted(CONTINUATION_POLICIES)}"
        )
    started = time.monotonic()
    workspace_path = str(Path(workspace).expanduser().resolve())
    context = resolve_namespace_context(workspace_path, explicit=explicit_namespace)
    head = repository_state_digest(Path(workspace_path))
    signature = (
        task_signature_for(task, context.repository_identity)
        if context.repository_identity
        else None
    )
    receipts: list[dict[str, Any]] = []
    warnings: list[str] = list(context.warnings)

    def finish(
        status: str,
        *,
        error: str | None = None,
        requested: Sequence[str] = (),
        health: OperationOutcome | None = None,
        **extra: Any,
    ) -> CanonicalHydration:
        return CanonicalHydration(
            status=status,
            namespace_context=context,
            requested_namespaces=tuple(requested),
            repository_state_digest=head,
            task_signature=signature,
            continuation_policy=continuation_policy,
            projection_status=_projection_status(health),
            error=error,
            calls=len(receipts),
            latency_ms=int((time.monotonic() - started) * 1000),
            integration_receipts=tuple(receipts),
            warnings=tuple(warnings),
            **extra,
        )

    # A workspace holding several repositories names no single one, so it has no write hint.
    # Its reads are not ambiguous: every repository shares the organization namespace
    # (Memory ADR-111), so that is what is asked for.
    read_hints = context.read_namespace_hints
    if not read_hints and context.method == METHOD_AMBIGUOUS:
        read_hints = (ORG_NAMESPACE,)
    if not read_hints:
        return finish(STATUS_NAMESPACE_UNRESOLVED, error="no namespace to request")

    if client is None:
        binding = binding or resolve_runtime_binding()
        client = MemoryControlPlaneClient(binding, session_id=session_id, surface=surface)
    heal_outcome = getattr(client.binding, "environment_heal", None)
    if not client.binding.ok:
        return finish(
            OutcomeStatus.BINDING_FAILED.value,
            error="; ".join(client.binding.reasons) or "memory runtime unbound",
            environment_heal=heal_outcome,
        )

    health: OperationOutcome | None = None
    if check_health:
        health = client.health()
        receipts.append(health.integration_receipt)
        if health.status in {
            OutcomeStatus.CANONICAL_UNAVAILABLE,
            OutcomeStatus.TIMEOUT,
            OutcomeStatus.INVALID_RECEIPT,
            OutcomeStatus.BINDING_FAILED,
        }:
            return finish(health.status.value, error=health.error, health=health)
        if health.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED:
            warnings.append("projection degraded; canonical operations continue")

    primary = context.write_namespace_hint
    requested = tuple(read_hints)
    hydrate = client.hydrate(
        task,
        workspace=workspace_path,
        write_namespace_hint=primary,
        read_namespace_hints=requested,
        token_budget=token_budget,
        max_records=max_records,
        task_signature=signature,
    )
    receipts.append(hydrate.integration_receipt)
    fan_in_denied: str | None = None
    if hydrate.status is OutcomeStatus.UNAUTHORIZED_NAMESPACE and primary and len(requested) > 1:
        # Memory refused the fan-in; the narrower request to the same
        # authority is the repository's own namespace. Never a fallback to a
        # different store, and the denial stays visible.
        fan_in_denied = hydrate.error
        requested = (primary,)
        hydrate = client.hydrate(
            task,
            workspace=workspace_path,
            write_namespace_hint=primary,
            read_namespace_hints=requested,
            token_budget=token_budget,
            max_records=max_records,
            task_signature=signature,
        )
        receipts.append(hydrate.integration_receipt)
    if hydrate.status not in (OutcomeStatus.OK, OutcomeStatus.NO_HITS):
        return finish(
            hydrate.status.value,
            error=hydrate.error,
            requested=requested,
            health=health,
            fan_in_denied=fan_in_denied,
        )

    sections = tuple(
        HydratedSection(
            memory_class=section.memory_class,
            content=section.content,
            record_ids=section.record_ids,
        )
        for section in hydrate.receipt.sections
        if section.content
    )
    record_ids = tuple(hydrate.receipt.record_ids)

    continuation: ContinuationEvidence | None = None
    candidates = 0
    excluded = 0
    if primary:
        search = client.search(
            task,
            workspace=workspace_path,
            write_namespace_hint=primary,
            read_namespace_hints=(primary,),
            tags=(CONTINUATION_TAG,),
            limit=continuation_limit,
            task_signature=signature,
        )
        receipts.append(search.integration_receipt)
        if search.status is OutcomeStatus.OK:
            continuation, candidates, excluded, selection_warnings = select_continuation(
                search.receipt.hits,
                current_repository_state=head,
                repository_identity=context.repository_identity,
                task_signature=signature,
                allow_repository_fallback=(
                    continuation_policy == CONTINUATION_POLICY_REPOSITORY_FALLBACK
                ),
            )
            warnings.extend(selection_warnings)
        elif search.status is not OutcomeStatus.NO_HITS:
            warnings.append(
                f"continuation search {search.status.value}: {search.error or 'no detail'}"
            )
    else:
        warnings.append("no write namespace hint: continuation not requested")

    agent_lane_ids: tuple[str, ...] = ()
    if primary:
        recorded_after = (datetime.now(UTC) - AGENT_LANE_WINDOW).replace(microsecond=0)
        recent = client.search(
            task,
            workspace=workspace_path,
            write_namespace_hint=primary,
            read_namespace_hints=(primary,),
            tags=(),
            limit=AGENT_LANE_LIMIT,
            recorded_after=recorded_after,
            task_signature=signature,
        )
        receipts.append(recent.integration_receipt)
        if recent.status is OutcomeStatus.OK and recent.receipt is not None:
            seen = set(record_ids)
            extra_sections: list[HydratedSection] = []
            extra_ids: list[str] = []
            for hit in recent.receipt.hits:
                record = hit.record
                if not is_agent_lane_record(record):
                    continue
                if record.record_id in seen or not record.content:
                    continue
                extra_sections.append(
                    HydratedSection(
                        memory_class=record.memory_class,
                        content=record.content,
                        record_ids=(record.record_id,),
                    )
                )
                extra_ids.append(record.record_id)
                seen.add(record.record_id)
            if extra_sections:
                # Reserve packet space rather than appending. The packet
                # compiler renders only the first `context_sections`, so
                # appending put the 24h agent-lane facts behind a truncation
                # boundary: the search could report OK and expose none of the
                # agent-written content to the next session.
                #
                # Not a bare prepend either — AGENT_LANE_LIMIT is 20 against a
                # much smaller packet window, so leading with all of them would
                # evict ordinary hydration completely. The reserved head is
                # guaranteed, the remainder keeps its old place behind the
                # ordinary sections. Each section carries its own record id,
                # so the reorder cannot detach an id from its content.
                # (`lane_head`, not `head`: `head` is the repository state
                # digest that `finish` reports.)
                lane_head = tuple(extra_sections[:AGENT_LANE_PACKET_RESERVE])
                lane_tail = tuple(extra_sections[AGENT_LANE_PACKET_RESERVE:])
                sections = lane_head + sections + lane_tail
                # The flat list keeps its section order for counts and legacy
                # keys; nothing pairs it with sections by position.
                record_ids = (
                    tuple(extra_ids[:AGENT_LANE_PACKET_RESERVE])
                    + record_ids
                    + tuple(extra_ids[AGENT_LANE_PACKET_RESERVE:])
                )
                agent_lane_ids = tuple(extra_ids)
        elif recent.status is not OutcomeStatus.NO_HITS:
            warnings.append(
                f"24h agent-lane search {recent.status.value}: {recent.error or 'no detail'}"
            )

    status = OutcomeStatus.OK.value if (record_ids or continuation) else OutcomeStatus.NO_HITS.value
    return finish(
        status,
        requested=requested,
        health=health,
        sections=sections,
        record_ids=record_ids,
        continuation=continuation,
        continuation_candidates=candidates,
        continuation_excluded=excluded,
        fan_in_denied=fan_in_denied,
        hydrate_receipt_digest=result_digest(hydrate.receipt.raw),
        agent_lane_record_ids=agent_lane_ids,
    )


__all__ = [
    "CONTINUATION_POLICIES",
    "CONTINUATION_POLICY_REPOSITORY_FALLBACK",
    "CONTINUATION_POLICY_TASK",
    "CONTINUATION_TAG",
    "HydratedSection",
    "SELECTION_REPOSITORY_FALLBACK",
    "SELECTION_TASK_MATCH",
    "SOURCE_CANONICAL",
    "SOURCE_LEGACY_UNVERIFIED",
    "STATUS_NAMESPACE_UNRESOLVED",
    "CanonicalHydration",
    "ContinuationEvidence",
    "ContinuationSelection",
    "canonical_hydrate",
    "select_continuation",
]
