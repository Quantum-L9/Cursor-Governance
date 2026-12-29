"""Consumer-side parsing of canonical memory receipts.

These are *views* over the JSON the memory-owned CLI prints, not a second
schema. Each view keeps the complete receipt under ``raw`` and exposes only
the fields Cursor session composition needs.

They are deliberately **not** the validation authority. Canonical validation
lives in :mod:`ops.memory.canonical_validation`, which checks the raw payload
against the schema the *bound release* exported, and the client runs it before
any view here reads a field (audit CG-P1-02). An in-process
``import l9_graphite_memory.contracts`` cannot serve that purpose: in pinned
mode the memory runtime is a different interpreter, so such a check can only
ever decline, and a validator that declines is how structural acceptance
becomes the silent default.

A receipt that lacks the fields a view requires raises
:class:`InvalidReceiptError`; the client maps that to ``INVALID_RECEIPT`` and
never treats it as success (INV-06).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

#: Canonical write statuses that count as "the record exists" (accepted set).
ACCEPTED_WRITE_STATUSES = frozenset({"admitted", "duplicate"})
#: Candidate ingestion statuses that mean the candidate is durably stored.
ACCEPTED_CANDIDATE_STATUSES = frozenset({"admitted", "duplicate"})


class InvalidReceiptError(ValueError):
    """The memory transport returned something that is not a canonical receipt."""


def _require(raw: dict[str, Any], *keys: str) -> None:
    missing = [key for key in keys if key not in raw]
    if missing:
        raise InvalidReceiptError(f"receipt is missing required fields: {', '.join(missing)}")


def _optional_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _string_tuple(value: Any) -> tuple[str, ...]:
    """A reported list of strings as a tuple; anything else (absent, wrong type) is empty."""

    if not isinstance(value, list | tuple):
        return ()
    return tuple(str(item) for item in value)


def _optional_id_tuple(raw: dict[str, Any], key: str) -> tuple[str, ...] | None:
    """A list of ids the receipt carries, or ``None`` when it does not carry the key.

    ``None`` is *unknown*, never an empty answer (L9-UNKNOWN-001): a receipt
    that omits ``dropped_record_ids`` has not said that nothing was dropped.
    A value that is present but not a list is equally unproven.
    """

    if key not in raw:
        return None
    value = raw[key]
    if value is None or not isinstance(value, list | tuple):
        return None
    return tuple(str(item) for item in value)


def _optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_bool(raw: dict[str, Any], key: str) -> bool | None:
    value = raw.get(key)
    return value if isinstance(value, bool) else None


def result_digest(payload: Any) -> str:
    """Stable digest of a receipt for integration evidence (never the content)."""

    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CapabilitiesReceipt:
    package: str
    package_version: str
    schema_version: str
    contract_version: str
    cli_operations: dict[str, str]
    mcp_operations: dict[str, str]
    exit_codes: dict[str, int]
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> CapabilitiesReceipt:
        _require(raw, "package", "package_version", "contract_version", "transports")
        transports = {
            str(item.get("transport")): dict(item.get("operations") or {})
            for item in raw.get("transports") or []
            if isinstance(item, dict)
        }
        return cls(
            package=str(raw["package"]),
            package_version=str(raw["package_version"]),
            schema_version=str(raw.get("schema_version", "")),
            contract_version=str(raw["contract_version"]),
            cli_operations=transports.get("cli", {}),
            mcp_operations=transports.get("mcp", {}),
            exit_codes={str(k): int(v) for k, v in (raw.get("exit_codes") or {}).items()},
            raw=raw,
        )


@dataclass(frozen=True)
class HealthReceipt:
    status: str
    package_version: str
    contract_version: str | None
    store_healthy: bool
    projection_name: str | None
    projection_healthy: bool | None
    degraded_reasons: tuple[str, ...]
    outbox_backlog: int
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> HealthReceipt:
        _require(raw, "status", "package_version", "store", "projection")
        store = raw.get("store") or {}
        projection = raw.get("projection") or {}
        projection_name = _optional_str(projection.get("name"))
        return cls(
            status=str(raw["status"]),
            package_version=str(raw["package_version"]),
            contract_version=_optional_str(raw.get("contract_version")),
            store_healthy=bool(store.get("healthy")),
            projection_name=projection_name,
            projection_healthy=(
                None if projection_name in (None, "none") else bool(projection.get("healthy"))
            ),
            degraded_reasons=tuple(str(item) for item in raw.get("degraded_reasons") or ()),
            outbox_backlog=int(raw.get("outbox_backlog") or 0),
            raw=raw,
        )

    @property
    def canonical_ready(self) -> bool:
        return self.store_healthy and self.status in {"complete", "partial"}


@dataclass(frozen=True)
class ResolveReceipt:
    group_id: str | None
    method: str
    readonly: bool
    error: str | None
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> ResolveReceipt:
        _require(raw, "method", "readonly")
        return cls(
            group_id=_optional_str(raw.get("group_id")),
            method=str(raw["method"]),
            readonly=bool(raw["readonly"]),
            error=_optional_str(raw.get("error")),
            raw=raw,
        )


#: Status memory reports when a read with a deadline ran out of time
#: (``OperationStatus.DEFERRED``): what was served before expiry, never an
#: empty success.
DEADLINE_STATUS = "deferred"
#: The only status under which an empty read can mean "memory holds nothing".
COMPLETE_STATUS = "complete"


@dataclass(frozen=True)
class RecordAttributionView:
    """Who wrote a hydrated record and the trust ranking used (memory M-G)."""

    record_id: str
    author: str | None
    recorded_at: str | None
    effective_trust: float | None

    @classmethod
    def parse(cls, raw: Any) -> RecordAttributionView | None:
        if not isinstance(raw, dict) or raw.get("record_id") is None:
            return None
        trust = raw.get("effective_trust")
        try:
            effective_trust = None if trust is None else float(trust)
        except (TypeError, ValueError):
            effective_trust = None
        return cls(
            record_id=str(raw["record_id"]),
            author=_optional_str(raw.get("author")),
            recorded_at=_optional_str(raw.get("recorded_at")),
            effective_trust=effective_trust,
        )


@dataclass(frozen=True)
class HydrationSection:
    memory_class: str
    content: str
    record_ids: tuple[str, ...]
    tokens_estimated: int
    highest_score: float
    #: Matching records of this class memory did not serve (token budget or
    #: deadline). ``None`` when the receipt did not carry the field: unknown,
    #: not "nothing was dropped".
    dropped_record_ids: tuple[str, ...] | None = None
    #: One attribution per served record. ``None`` when the receipt did not
    #: carry the field.
    attributions: tuple[RecordAttributionView, ...] | None = None
    #: Whether the receipt carried this section's own ``record_ids`` as a list.
    #: False means unknown: :attr:`record_ids` is then empty, and no consumer
    #: may fill it from another section.
    record_ids_reported: bool = True

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> HydrationSection:
        attributions: tuple[RecordAttributionView, ...] | None = None
        if isinstance(raw.get("attributions"), list | tuple):
            parsed = (RecordAttributionView.parse(item) for item in raw["attributions"])
            attributions = tuple(item for item in parsed if item is not None)
        return cls(
            memory_class=str(raw.get("memory_class", "")),
            content=str(raw.get("content", "")),
            record_ids=_optional_id_tuple(raw, "record_ids") or (),
            tokens_estimated=int(raw.get("tokens_estimated") or 0),
            highest_score=float(raw.get("highest_score") or 0.0),
            dropped_record_ids=_optional_id_tuple(raw, "dropped_record_ids"),
            attributions=attributions,
            record_ids_reported=_optional_id_tuple(raw, "record_ids") is not None,
        )


@dataclass(frozen=True)
class HydrationReceipt:
    receipt_id: str
    status: str
    task: str
    sections: tuple[HydrationSection, ...]
    token_budget: int
    tokens_used: int
    result_digest: str
    warnings: tuple[str, ...]
    raw: dict[str, Any] = field(repr=False)
    #: The deadline the request carried, echoed by memory. ``None`` either when
    #: the request had none or when the receipt did not carry the field;
    #: :attr:`deadline_ms_reported` tells the two apart.
    deadline_ms: int | None = None
    deadline_ms_reported: bool = False

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> HydrationReceipt:
        _require(raw, "receipt_id", "status", "task", "result_digest", "sections")
        sections = tuple(
            HydrationSection.parse(item)
            for item in raw.get("sections") or []
            if isinstance(item, dict)
        )
        return cls(
            receipt_id=str(raw["receipt_id"]),
            status=str(raw["status"]),
            task=str(raw["task"]),
            sections=sections,
            token_budget=int(raw.get("token_budget") or 0),
            tokens_used=int(raw.get("tokens_used") or 0),
            result_digest=str(raw["result_digest"]),
            warnings=tuple(str(item) for item in raw.get("warnings") or ()),
            raw=raw,
            deadline_ms=_optional_int(raw.get("deadline_ms")),
            deadline_ms_reported="deadline_ms" in raw,
        )

    @property
    def namespaces_authorized(self) -> tuple[str, ...]:
        """The namespaces memory read (ADR-111 decision e); empty when not reported."""

        return _string_tuple(self.raw.get("namespaces_authorized"))

    @property
    def namespaces_refused(self) -> tuple[str, ...]:
        """Requested namespaces memory refused and reported (filter-and-report).

        A refused namespace never fails the read while another was authorized; it is
        evidence the caller asked for something it may not read. Empty when memory
        reported none or does not report the field (an older release).
        """

        return _string_tuple(self.raw.get("namespaces_refused"))

    @property
    def dropped_record_ids(self) -> tuple[str, ...] | None:
        """Every record memory matched and did not serve, or ``None`` if unknown.

        Unknown when any section omits ``dropped_record_ids``: one silent
        section is enough that the receipt cannot prove nothing was left out.
        """

        seen: dict[str, None] = {}
        for section in self.sections:
            if section.dropped_record_ids is None:
                return None
            for record_id in section.dropped_record_ids:
                seen.setdefault(record_id, None)
        return tuple(seen)

    @property
    def attributions(self) -> tuple[RecordAttributionView, ...] | None:
        """Attributions across sections, or ``None`` if any section omits them."""

        collected: list[RecordAttributionView] = []
        for section in self.sections:
            if section.attributions is None:
                return None
            collected.extend(section.attributions)
        return tuple(collected)

    @property
    def deadline_hit(self) -> bool:
        """The receipt states that the read's deadline expired."""

        return self.status == DEADLINE_STATUS

    @property
    def proven_empty(self) -> bool:
        """Memory proved it holds nothing for this read.

        Only a ``complete`` receipt with no served record and a known, empty
        set of dropped records proves absence. Anything else that served
        nothing failed to answer fully; it never says "no memory exists".
        """

        return (
            self.status == COMPLETE_STATUS and not self.has_hits and self.dropped_record_ids == ()
        )

    @property
    def record_ids(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for section in self.sections:
            for record_id in section.record_ids:
                seen.setdefault(record_id, None)
        return tuple(seen)

    @property
    def has_hits(self) -> bool:
        return bool(self.record_ids)


@dataclass(frozen=True)
class SearchRecordView:
    """The canonical record inside a search hit (full metadata, never a summary)."""

    record_id: str
    namespace: str
    memory_class: str
    state: str
    content: str
    tags: tuple[str, ...]
    metadata: dict[str, Any]
    created_at: str | None
    recorded_at: str | None
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> SearchRecordView:
        _require(raw, "record_id", "namespace", "memory_class")
        temporal = raw.get("temporal") or {}
        metadata = raw.get("metadata")
        return cls(
            record_id=str(raw["record_id"]),
            namespace=str(raw["namespace"]),
            memory_class=str(raw["memory_class"]),
            state=str(raw.get("state") or ""),
            content=str(raw.get("content") or ""),
            tags=tuple(str(item) for item in raw.get("tags") or ()),
            metadata=dict(metadata) if isinstance(metadata, dict) else {},
            created_at=_optional_str(raw.get("created_at")),
            recorded_at=_optional_str(temporal.get("recorded_at")) if temporal else None,
            raw=raw,
        )


@dataclass(frozen=True)
class SearchHitView:
    record: SearchRecordView
    score: float
    matched_by: tuple[str, ...]


@dataclass(frozen=True)
class SearchReceipt:
    receipt_id: str
    status: str
    query: str
    namespaces_authorized: tuple[str, ...]
    hits: tuple[SearchHitView, ...]
    raw: dict[str, Any] = field(repr=False)
    #: Memory's ``candidate_window_truncated``: the canonical store's recency
    #: window held fewer records than matched, so a match may lie beyond it.
    #: ``None`` when the receipt did not carry the field (unknown).
    candidate_window_truncated: bool | None = None

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> SearchReceipt:
        _require(raw, "receipt_id", "status", "query", "namespaces_authorized")
        hits: list[SearchHitView] = []
        for item in raw.get("hits") or []:
            if not isinstance(item, dict) or not isinstance(item.get("record"), dict):
                raise InvalidReceiptError("search hit without a record")
            hits.append(
                SearchHitView(
                    record=SearchRecordView.parse(item["record"]),
                    score=float(item.get("score") or 0.0),
                    matched_by=tuple(str(value) for value in item.get("matched_by") or ()),
                )
            )
        return cls(
            receipt_id=str(raw["receipt_id"]),
            status=str(raw["status"]),
            query=str(raw["query"]),
            namespaces_authorized=tuple(str(v) for v in raw["namespaces_authorized"]),
            hits=tuple(hits),
            raw=raw,
            candidate_window_truncated=_optional_bool(raw, "candidate_window_truncated"),
        )

    @property
    def namespaces_refused(self) -> tuple[str, ...]:
        """Requested namespaces memory refused and reported (ADR-111 filter-and-report)."""

        return _string_tuple(self.raw.get("namespaces_refused"))

    @property
    def has_hits(self) -> bool:
        return bool(self.hits)

    @property
    def deadline_hit(self) -> bool:
        """The receipt states that the read's deadline expired."""

        return self.status == DEADLINE_STATUS

    @property
    def proven_empty(self) -> bool:
        """Memory proved no record matches: complete, no hit, window not truncated.

        An absent ``candidate_window_truncated`` is unknown, so it does not
        prove the window held every match.
        """

        return (
            self.status == COMPLETE_STATUS
            and not self.has_hits
            and self.candidate_window_truncated is False
        )


@dataclass(frozen=True)
class WriteReceipt:
    """View over the memory write receipt (generic ``write``)."""

    receipt_id: str
    status: str
    namespace: str
    record_id: str | None
    idempotency_key: str | None
    admission_reasons: tuple[str, ...]
    warnings: tuple[str, ...]
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> WriteReceipt:
        _require(raw, "receipt_id", "status", "namespace")
        admission = raw.get("admission") or {}
        reasons = admission.get("reasons") if isinstance(admission, dict) else ()
        return cls(
            receipt_id=str(raw["receipt_id"]),
            status=str(raw["status"]),
            namespace=str(raw["namespace"]),
            record_id=_optional_str(raw.get("record_id")),
            idempotency_key=_optional_str(raw.get("idempotency_key")),
            admission_reasons=tuple(str(item) for item in reasons or ()),
            warnings=tuple(str(item) for item in raw.get("warnings") or ()),
            raw=raw,
        )

    @property
    def accepted(self) -> bool:
        return self.status in ACCEPTED_WRITE_STATUSES and self.record_id is not None


@dataclass(frozen=True)
class CandidateReceipt:
    status: str
    candidate_id: str
    namespace: str
    record_id: str | None
    write_receipt_id: str | None
    storage_committed: bool
    memory_state: str | None
    reason: str | None
    raw: dict[str, Any] = field(repr=False)
    #: Records memory superseded on admission (the candidate named them in
    #: ``supersedes``; memory validated and applied the transition). Empty on
    #: every other verdict — a refused supersession rejects the candidate.
    superseded_record_ids: tuple[str, ...] = ()

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> CandidateReceipt:
        _require(raw, "status", "candidate_id", "namespace")
        return cls(
            status=str(raw["status"]),
            candidate_id=str(raw["candidate_id"]),
            namespace=str(raw["namespace"]),
            record_id=_optional_str(raw.get("record_id")),
            write_receipt_id=_optional_str(raw.get("write_receipt_id")),
            storage_committed=bool(raw.get("storage_committed")),
            memory_state=_optional_str(raw.get("memory_state")),
            reason=_optional_str(raw.get("reason")),
            raw=raw,
            superseded_record_ids=tuple(
                str(item) for item in raw.get("superseded_record_ids") or ()
            ),
        )

    @property
    def accepted(self) -> bool:
        return self.status in ACCEPTED_CANDIDATE_STATUSES and self.record_id is not None


@dataclass(frozen=True)
class CloseReceipt:
    receipt_id: str
    status: str
    namespace: str
    record_id: str | None
    write_receipt_id: str | None
    replayed: bool
    raw: dict[str, Any] = field(repr=False)
    #: Replay forensics (audit P2-01): on an idempotent replay memory reports
    #: whether the replayed payload matched the stored record, with both
    #: digests. ``None`` when the close was not a replay (or the runtime
    #: predates the field); ``False`` is payload drift, which the caller must
    #: surface — an idempotent status alone never proves the same request.
    replay_payload_matched: bool | None = None
    stored_digest: str | None = None
    replay_digest: str | None = None
    warnings: tuple[str, ...] = ()

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> CloseReceipt:
        _require(raw, "receipt_id", "status", "namespace", "write_receipt_id")
        matched = raw.get("replay_payload_matched")
        return cls(
            receipt_id=str(raw["receipt_id"]),
            status=str(raw["status"]),
            namespace=str(raw["namespace"]),
            record_id=_optional_str(raw.get("record_id")),
            write_receipt_id=_optional_str(raw.get("write_receipt_id")),
            replayed=bool(raw.get("replayed", False)),
            raw=raw,
            replay_payload_matched=None if matched is None else bool(matched),
            stored_digest=_optional_str(raw.get("stored_digest")),
            replay_digest=_optional_str(raw.get("replay_digest")),
            warnings=tuple(str(item) for item in raw.get("warnings") or ()),
        )

    @property
    def committed(self) -> bool:
        """Only a COMPLETE close with a record is a canonical close (INV-06)."""

        return self.status == "complete" and self.record_id is not None

    @property
    def payload_drifted(self) -> bool:
        """A replay whose payload memory proved different from the stored close."""

        return self.replayed and self.replay_payload_matched is False


@dataclass(frozen=True)
class DistillationReceipt:
    """Cursor's view of memory's ``DistillationReceipt`` (``l9-memory distill``).

    Memory extracts atomic candidates from a redacted source and submits each
    through its own ``MemoryService.write``; this side sees only the outcome.
    No extraction, scoring or promotion happens on this side (ADR-0033).
    """

    status: str
    source_id: str
    source_digest: str
    namespace: str
    extractor: str
    candidate_count: int
    written_count: int
    raw: dict[str, Any] = field(repr=False)
    rejected_items: tuple[str, ...] = ()
    record_ids: tuple[str, ...] = ()
    write_receipt_ids: tuple[str, ...] = ()
    #: Since 3.1.0 ``written_count`` counts only committing writes (admitted or
    #: superseded); a candidate memory already holds is ``duplicate_count`` and
    #: one it parked is ``quarantined_count``. A 3.0.x receipt has neither field,
    #: so both read 0 and nothing is accounted for that the receipt did not say.
    duplicate_count: int = 0
    quarantined_count: int = 0

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> DistillationReceipt:
        _require(raw, "status", "source_id", "source_digest", "namespace", "extractor")
        writes = [item for item in raw.get("write_receipts") or () if isinstance(item, dict)]
        return cls(
            status=str(raw["status"]),
            source_id=str(raw["source_id"]),
            source_digest=str(raw["source_digest"]),
            namespace=str(raw["namespace"]),
            extractor=str(raw["extractor"]),
            candidate_count=int(raw.get("candidate_count") or 0),
            written_count=int(raw.get("written_count") or 0),
            raw=raw,
            rejected_items=tuple(str(item) for item in raw.get("rejected_items") or ()),
            record_ids=tuple(str(w["record_id"]) for w in writes if w.get("record_id")),
            write_receipt_ids=tuple(str(w["receipt_id"]) for w in writes if w.get("receipt_id")),
            duplicate_count=int(raw.get("duplicate_count") or 0),
            quarantined_count=int(raw.get("quarantined_count") or 0),
        )

    @property
    def failed(self) -> bool:
        return self.status == "failed"

    @property
    def wrote_something(self) -> bool:
        return self.written_count > 0

    @property
    def all_already_held(self) -> bool:
        """A complete pass that wrote nothing new because memory held it all.

        True only when the receipt is ``complete``, wrote no record, and every
        candidate is accounted for as a duplicate or a quarantine. Counts that
        do not add up are never this: that receipt contradicts itself.
        """
        return (
            self.status == "complete"
            and self.candidate_count > 0
            and self.written_count == 0
            and self.duplicate_count >= 0
            and self.quarantined_count >= 0
            and self.duplicate_count + self.quarantined_count == self.candidate_count
        )


@dataclass(frozen=True)
class ConflictsReceipt:
    namespace: str
    status: str
    conflict_count: int
    checked_record_count: int
    snapshot_digest: str
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> ConflictsReceipt:
        _require(raw, "namespace", "conflicts", "snapshot_digest")
        return cls(
            namespace=str(raw["namespace"]),
            status=str(raw.get("status", "complete")),
            conflict_count=len(raw.get("conflicts") or []),
            checked_record_count=int(raw.get("checked_record_count") or 0),
            snapshot_digest=str(raw["snapshot_digest"]),
            raw=raw,
        )

    @property
    def has_conflicts(self) -> bool:
        return self.conflict_count > 0


@dataclass(frozen=True)
class PhaseLockReceipt:
    lock_id: str
    namespace: str
    task_signature: str
    granted: bool
    snapshot_digest: str
    expires_at: str
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> PhaseLockReceipt:
        _require(raw, "lock_id", "namespace", "task_signature", "granted", "expires_at")
        return cls(
            lock_id=str(raw["lock_id"]),
            namespace=str(raw["namespace"]),
            task_signature=str(raw["task_signature"]),
            granted=bool(raw["granted"]),
            snapshot_digest=str(raw.get("snapshot_digest", "")),
            expires_at=str(raw["expires_at"]),
            raw=raw,
        )


@dataclass(frozen=True)
class PhaseLockVerificationReceipt:
    namespace: str
    task_signature: str
    valid: bool
    reasons: tuple[str, ...]
    current_snapshot_digest: str
    raw: dict[str, Any] = field(repr=False)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> PhaseLockVerificationReceipt:
        _require(raw, "namespace", "task_signature", "valid", "reasons")
        return cls(
            namespace=str(raw["namespace"]),
            task_signature=str(raw["task_signature"]),
            valid=bool(raw["valid"]),
            reasons=tuple(str(item) for item in raw.get("reasons") or ()),
            current_snapshot_digest=str(raw.get("current_snapshot_digest", "")),
            raw=raw,
        )


__all__ = [
    "ACCEPTED_CANDIDATE_STATUSES",
    "ACCEPTED_WRITE_STATUSES",
    "COMPLETE_STATUS",
    "DEADLINE_STATUS",
    "CandidateReceipt",
    "CapabilitiesReceipt",
    "CloseReceipt",
    "ConflictsReceipt",
    "DistillationReceipt",
    "HealthReceipt",
    "HydrationReceipt",
    "HydrationSection",
    "InvalidReceiptError",
    "PhaseLockReceipt",
    "PhaseLockVerificationReceipt",
    "RecordAttributionView",
    "ResolveReceipt",
    "SearchHitView",
    "SearchReceipt",
    "SearchRecordView",
    "WriteReceipt",
    "result_digest",
]


# Qualification run; removed before this merges (see #2410).
