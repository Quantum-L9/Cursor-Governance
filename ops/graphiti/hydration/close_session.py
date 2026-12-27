"""sessionEnd close (campaign stages C5/C6): canonical candidate + memory.close.

Close sequence (plan §15):

    1. gather session state (transcript excerpt, git HEAD, identity)
    2. construct ContinuationCapsuleV2 (heuristic gathering — Phase A)
    3. canonical serialize + digest
    4. submit it as a governed candidate through the memory control plane
    5. validate the candidate receipt (admitted / duplicate / rejected / quarantined)
    6. keep the canonical reference (record id, capsule digest)
    7. build the close summary
    8. memory.close (idempotent: one key per session + transcript head)
    9. validate the CloseReceipt
   10. only then mark the local obligation CLOSED_CANONICALLY

A rejected continuation does not falsify the close; the close still commits
with ``continuation_status=rejected``. A failed close leaves the obligation
``close_incomplete``, never ``closed``. Nothing here writes to a provider:
Graphiti receives new records only through canonical projection (plan §29,
stage 3), and no rollback path may restore a direct write (plan §30).

``budget`` stays a per-call ceiling: a caller closing several repositories in
one hook window divides its own allowance. Phase A (capsule admission + close)
is always attempted. Distillation of the redacted excerpt is a canonical
``l9-memory distill`` operation (ADR-0033); no local cognition runs here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")
_FILE_RE = re.compile(r"[\w./-]+\.(?:py|md|ya?ml|json|sh|ts|tsx|js|jsx)")

#: An explicit "this is not finished" marker at the head of an agent write.
#: ADR-0034 folds *decisions, unfinished work and file paths* into the capsule
#: — three signals, not two. There is no `unfinished` memory class, so without
#: a marker the enrichment had nothing to test and treated every non-decision
#: record as pending work; a completed lesson then came back to the next
#: session as an outstanding task.
_UNFINISHED_RE = re.compile(
    r"^\s*(?:TODO|NEXT|BLOCKED|BLOCKER|UNFINISHED|WIP|IN[ _-]?PROGRESS|FOLLOW[ _-]?UP)\b[:\-—]?",
    re.IGNORECASE,
)

#: Tags that say the same thing on the record rather than in its text.
_UNFINISHED_TAGS = frozenset(
    {"unfinished", "todo", "next", "blocked", "blocker", "wip", "in-progress", "follow-up"}
)


def _is_unfinished_record(record: Any) -> bool:
    """Whether an agent-lane record explicitly represents outstanding work.

    Deliberately narrow. Admitting only explicitly-marked records keeps
    completed insights and lessons as evidence; the cost of a miss is a fact
    that stays out of ``unfinished_work``, while the cost of a false positive
    is the next session being told finished work is still pending.
    """
    tags = {str(tag).strip().lower() for tag in (getattr(record, "tags", ()) or ())}
    if tags & _UNFINISHED_TAGS:
        return True
    return bool(_UNFINISHED_RE.match(record.content or ""))


_GRAPHITI_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _GRAPHITI_DIR.parent.parent
if str(_GRAPHITI_DIR) not in sys.path:
    sys.path.insert(0, str(_GRAPHITI_DIR))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ops.graphiti.hydration import session_latches as _latches  # noqa: E402
from ops.graphiti.hydration.identity import IdentityError, resolve_write_identity  # noqa: E402
from ops.graphiti.hydration.transcript import load_transcript_excerpt  # noqa: E402
from ops.memory.agent_lane import (  # noqa: E402
    AGENT_LANE_LIMIT,
    AGENT_LANE_WINDOW,
    is_agent_lane_record,
)
from ops.memory.control_plane_client import (  # noqa: E402
    MemoryControlPlaneClient,
    OperationOutcome,
    OutcomeStatus,
)
from ops.memory.namespace_context import (  # noqa: E402
    repository_state_digest,
    resolve_namespace_context,
)
from ops.memory.runtime_binding import resolve_runtime_binding  # noqa: E402
from ops.memory.session_contracts import ContinuationCapsuleV2, session_task_objective  # noqa: E402
from ops.memory.session_state import read_session_state  # noqa: E402
from ops.memory.state_session import read_close  # noqa: E402

PHASE_A_BUDGET = 8.0
TOTAL_BUDGET = 30.0
#: Minimum time left after the close for the canonical distill to be attempted.
DISTILL_MIN_BUDGET = 3.0

STATUS_CLOSED_CANONICALLY = _latches.STATUS_CLOSED_CANONICALLY
STATUS_CLOSE_INCOMPLETE = _latches.STATUS_CLOSE_INCOMPLETE
STATUS_STATE_OWNED = _latches.STATUS_STATE_OWNED
#: Cutover switch for State-owned session close (State–Memory Integration M4).
#: Off when unset; it takes effect only together with ``L9_CTO_STATE_BACKEND`` and
#: ``L9_SESSION_STATE`` (the hooks that keep the session record, CC-44). CTO ANSWER CC-22 kept
#: it off until something wrote the record's continuation fields. The session hooks and
#: ``session_state.py note`` do since 2026-12-26, and the governed Claude settings set it
#: to ``1`` (CANONICAL_LAW SESSION_CONTINUES_IN_STATE_V1).
STATE_SESSION_CLOSE_ENV = "L9_MEMORY_STATE_SESSION_CLOSE"
STATE_BACKEND_ENV = "L9_CTO_STATE_BACKEND"
SESSION_STATE_ENV = "L9_SESSION_STATE"
#: A publication's close in State scope. The session is still open, so there is no close to
#: record and none is owed: its State record carries the work, and SessionEnd records the end.
STATUS_STATE_SESSION_OPEN = "state_session_open"


def state_owns_close(env: Any = None) -> bool:
    """Whether this session's close belongs to State (qualified State scope)."""

    source = os.environ if env is None else env
    on = {"1", "on", "true", "yes"}
    return str(source.get(STATE_SESSION_CLOSE_ENV) or "").strip().lower() == "1" and all(
        str(source.get(name) or "").strip().lower() in on
        for name in (STATE_BACKEND_ENV, SESSION_STATE_ENV)
    )


#: Why State does not show the close, by ``ops.memory.state_session`` status.
_STATE_CLOSE_FAILURES = {
    "unrecorded": ("state_session_unrecorded", "State holds no record of this session"),
    "not_ended": ("state_session_not_ended", "State's session record does not show it ended"),
    "unavailable": ("state_unavailable", "State could not be read"),
}


#: Why a close without a resolvable HEAD stays incomplete (MEM-G4).
HEAD_UNRESOLVED_REASON = "head unresolved; continuation not written"
STATUS_CLOSE_CONFLICTED = _latches.STATUS_CLOSE_CONFLICTED
PRODUCER_VERSION = "2.0.0"


def re_safe(session_id: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in session_id)[:120]


def _closes_dir(project_dir: Path) -> str:
    """Real path to project_dir/.l9/memory/closes (must stay under project root)."""
    return _latches.closes_dir(project_dir)


def already_closed(
    project_dir: Path, session_id: str, head_hash: str, *, strict: bool = False
) -> bool:
    try:
        path_r = _latches.receipt_path(project_dir, session_id)
    except ValueError:
        return False
    if not os.path.isfile(path_r):
        return False
    try:
        # path_r is commonpath-bounded under project_dir/.l9/memory/closes
        with open(path_r, encoding="utf-8") as handle:  # NOSONAR python:S2083
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return False
    # Done only when THIS transcript head closed. A conversation that was
    # reopened after a canonical close has a new head; its close runs and
    # supersedes the earlier continuation instead of being skipped (the work
    # done after reopening was otherwise never captured). ``strict`` is kept
    # for callers; both paths now key on the head.
    del strict
    return _latches.receipt_is_successful_close(data) and data.get("head_hash") == head_hash


def _hook_carrier() -> str | None:
    """The hook carrier this close runs under, or None when it cannot be resolved."""
    from ops.memory.hook_carrier import CarrierError, resolve_carrier  # noqa: PLC0415

    try:
        return resolve_carrier(os.environ)
    except CarrierError:
        return None


def _previous_continuation(
    project_dir: Path, session_id: str, carrier: str | None = None
) -> str | None:
    """This session's last admitted continuation record, to supersede.

    Only a reference admitted into the same store is returned: an id from the
    container-local store does not exist in the hosted store, which refuses the
    whole candidate when asked to supersede it (observed 2026-11-17,
    "supersession refused: superseded record does not exist"). ``relay`` and
    ``hosted`` are two routes into the same hosted store, so they supersede
    each other (``hook_carrier.store_of``, ADR-0055). A receipt written before
    the carrier was recorded counts as local.
    """
    from ops.memory.hook_carrier import store_of  # noqa: PLC0415

    try:
        path_r = _latches.receipt_path(project_dir, session_id)
        with open(path_r, encoding="utf-8") as handle:  # NOSONAR python:S2083
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if data.get("status") != STATUS_CLOSED_CANONICALLY:
        return None
    ref = str(data.get("continuation_reference") or "").strip()
    if not ref:
        return None
    recorded = str(data.get("continuation_carrier") or "local")
    if carrier is not None and store_of(recorded) != store_of(carrier):
        return None
    return ref


def _handoff_pickup(handoff: dict[str, Any], pickup: dict[str, Any]) -> dict[str, Any]:
    """Headline capsule fields FROM the agent's brief (no inference, no scoring)."""
    merged = dict(pickup)
    merged["active_objective"] = handoff["objective"]
    merged["next_action"] = (handoff.get("next_actions") or [handoff["status"]])[0]
    merged["blockers"] = [
        b["item"]
        + (f" — {b['blocker']}" if b.get("blocker") else "")
        + (f" (unblock: {b['unblock']})" if b.get("unblock") else "")
        for b in handoff.get("blocked") or []
    ]
    merged["decisions"] = [
        d["decision"] + (f" — {d['rationale']}" if d.get("rationale") else "")
        for d in handoff.get("decisions") or []
    ]
    merged["unfinished_work"] = [
        n["item"] + (f" — {n['reason']}" if n.get("reason") else "")
        for n in handoff.get("not_completed") or []
    ]
    return merged


def write_receipt(project_dir: Path, session_id: str, payload: dict[str, Any]) -> None:
    """Persist the close obligation with taint-safe scalars only (plan §16)."""
    _latches.write_receipt(project_dir, session_id, payload)


#: Default hook-lane surface for a close (ADR-0033 B7). The Claude Stop hook
#: passes ``claude-session-end``; both envelopes live in
#: ``ops/config/memory-hook-envelopes.json``.
DEFAULT_CLOSE_SURFACE = "cursor-session-end"


def memory_client(
    session_id: str | None = None, *, surface: str | None = DEFAULT_CLOSE_SURFACE
) -> MemoryControlPlaneClient:
    """The bound memory runtime under the close surface's envelope.

    Tests substitute a scripted CLI here. ``surface=None`` is the operator
    form (no envelope) and is reserved for ``ops.memory.cli``.
    """
    return MemoryControlPlaneClient(
        resolve_runtime_binding(), session_id=session_id, surface=surface
    )


def _git_signal(project_dir: Path) -> str:
    """Project basename only — no git filesystem reads (avoids path-injection sinks)."""
    name = Path(project_dir).name
    if not _SAFE_NAME.match(name):
        name = "project"
    return f"project={name}"


def _heuristic_pickup(
    *,
    project_dir: Path,
    session_id: str,
    transcript: str,
    reason: str,
) -> dict[str, Any]:
    git = _git_signal(project_dir)
    last_lines = [ln for ln in transcript.splitlines() if ln.strip()][-8:]
    slice_text = "\n".join(last_lines)[:1500]
    objective = session_task_objective(project_dir.name)
    next_action = "Resume from the canonical continuation and the user request"
    for ln in reversed(last_lines):
        low = ln.lower()
        if low.startswith("user:") or "user_query" in low:
            next_action = ln.split(":", 1)[-1].strip()[:400] or next_action
            break
    files = []
    for match in _FILE_RE.findall(transcript):
        if match not in files:
            files.append(match)
        if len(files) >= 12:
            break
    return {
        "active_objective": objective,
        "next_action": next_action,
        "context_slice": f"{git}\nreason={reason}\nsession={session_id}\n{slice_text}"[:3500],
        "blockers": [],
        "active_files": files,
        "decisions": [],
        "unfinished_work": [],
    }


def _enrich_pickup_from_agent_writes(
    pickup: dict[str, Any],
    client: MemoryControlPlaneClient,
    *,
    workspace: str,
    namespace: str,
    warnings: list[str],
) -> dict[str, Any]:
    """Fold last-24h repo-scoped agent writes into the close capsule (ADR-0034).

    Fail-open: a missing ``--recorded-after`` flag, a refused search, or an
    empty window leaves the heuristic pickup unchanged. Never writes.
    """

    recorded_after = (datetime.now(UTC) - AGENT_LANE_WINDOW).replace(microsecond=0)
    outcome = client.search(
        str(pickup.get("active_objective") or session_task_objective("project")),
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
        tags=(),
        limit=AGENT_LANE_LIMIT,
        recorded_after=recorded_after,
    )
    if outcome.status not in {OutcomeStatus.OK, OutcomeStatus.NO_HITS}:
        warnings.append(
            f"24h agent-lane search {outcome.status.value}: {outcome.error or 'no detail'}"
        )
        return pickup
    if outcome.receipt is None:
        return pickup
    decisions = list(pickup.get("decisions") or [])
    unfinished = list(pickup.get("unfinished_work") or [])
    files = list(pickup.get("active_files") or [])
    for hit in outcome.receipt.hits:
        record = hit.record
        if not is_agent_lane_record(record):
            continue
        head = ""
        if record.content.strip():
            head = record.content.strip().splitlines()[0][:200]
        kind = (record.memory_class or "").lower()
        if head:
            if kind == "decision":
                if head not in decisions:
                    decisions.append(head)
            elif _is_unfinished_record(record):
                # Only an explicitly-marked record is pending work. Everything
                # else stays evidence: a completed insight or lesson is not a
                # task, and reporting it as one made the next continuation
                # instruct the agent to redo finished work.
                if head not in unfinished and head not in decisions:
                    unfinished.append(head)
        for match in _FILE_RE.findall(record.content or ""):
            if match not in files:
                files.append(match)
    enriched = dict(pickup)
    enriched["decisions"] = decisions[:8]
    enriched["unfinished_work"] = unfinished[:8]
    enriched["active_files"] = files[:12]
    return enriched


def build_capsule(
    *,
    session_id: str,
    repository_identity: str,
    head: str | None,
    pickup: dict[str, Any],
    decisions: list[str] | None = None,
    unfinished_work: list[str] | None = None,
    task_signature: str | None = None,
    handoff: dict[str, Any] | None = None,
) -> ContinuationCapsuleV2:
    """The Cursor-owned continuation capsule for this session (plan §12).

    ``task_signature`` is the signature the session hydrated under (its local
    session state); the capsule carries it so the next hydration of the same
    task selects this capsule and no other task's (audit P1-02). Without one
    the capsule derives its signature from its own objective.
    """
    return ContinuationCapsuleV2(
        session_id=session_id,
        repository_identity=repository_identity,
        objective=str(pickup.get("active_objective") or "").strip() or "Continue work",
        next_action=str(pickup.get("next_action") or "").strip() or "Proceed from user request",
        repository_state_digest=head or "unknown",
        producer_version=PRODUCER_VERSION,
        task_signature=str(task_signature or "").strip(),
        active_files=tuple(str(f) for f in pickup.get("active_files") or ())[:12],
        blockers=tuple(str(b) for b in pickup.get("blockers") or ())[:8],
        decisions=tuple(decisions or ())[:8],
        unfinished_work=tuple(unfinished_work or ())[:8],
        handoff=handoff,
    )


def session_task_signature(session_id: str) -> str | None:
    """The task signature this session hydrated under, from local session state.

    Local state is evidence, never authority: it only tells the close which
    task the continuation belongs to. Absent state means the capsule derives
    its own signature from its objective.
    """
    state = read_session_state(session_id)
    if not state:
        return None
    signature = state.get("task_signature")
    return str(signature).strip() or None if signature else None


def close_idempotency_key(
    namespace: str, session_id: str, head_hash: str, repository: str | None = None
) -> str:
    """Stable operation identity: producer, namespace, [repository,] session, transcript head.

    Every repository shares the organization namespace (Memory ADR-111), and a session that
    closes several repositories closes each with the same session id and transcript. The
    repository is therefore part of the identity: without it the second close would replay
    as a payload drift of the first. It is hashed to a fixed width so the key stays within
    the key grammar; a close with no repository keeps the earlier shape.
    """
    if not repository:
        return f"cursor-close:{namespace}:{session_id}:{head_hash}"
    scope = hashlib.sha256(repository.casefold().encode("utf-8")).hexdigest()[:12]
    return f"cursor-close:{namespace}:{scope}:{session_id}:{head_hash}"


#: ``report["distill"]["status"]`` when distill was not run by design (MEM-G6).
DISTILL_SKIPPED = "SKIPPED"


def _distill_enabled() -> bool:
    return os.environ.get("L9_MEMORY_DISTILL", "1").strip() not in ("0", "false", "False")


def _canonical_distill(
    client: MemoryControlPlaneClient,
    *,
    project: Path,
    workspace: str,
    namespace: str,
    repository: str | None,
    session_id: str,
    transcript: str,
    report: dict[str, Any],
    remaining: float,
    dry_run: bool,
) -> None:
    """Hand the redacted excerpt to canonical ``l9-memory distill`` (ADR-0033).

    The hook lane prepares the excerpt (load + cap + PII redact, already done
    by ``load_transcript_excerpt``) and writes it to a bounded path under
    ``.l9/memory/distill``; memory extracts and admits every atomic candidate
    through its own ``MemoryService.write``. Nothing here reads a provider,
    scores a candidate or promotes a class, and no outcome here can turn a
    canonical close into a non-close.

    On a hook surface distill is not run at all: the memory server forbids it
    for every hook principal (MEM-G6). The skip is named in ``warnings`` and
    ``report["distill"]["status"] == "SKIPPED"`` — not a fault, not ``OK``,
    and no write entry — so the close verdict is exactly what the close made it.
    """
    envelope = getattr(client, "envelope", None)
    if envelope is not None and not envelope.permits("distill"):
        reason = (
            f"hook surface {envelope.surface} may not distill "
            "(the memory server forbids distill for hook principals)"
        )
        report["warnings"].append(f"distill skipped: {reason}")
        report["distill"] = {"status": DISTILL_SKIPPED, "reason": reason}
        return
    if not _distill_enabled():
        report["warnings"].append("distill skipped: L9_MEMORY_DISTILL=0")
        return
    if remaining < DISTILL_MIN_BUDGET:
        report["warnings"].append("distill skipped: insufficient time budget")
        return
    excerpt = (transcript or "").strip()
    if not excerpt:
        report["warnings"].append("distill skipped: empty transcript excerpt")
        return
    try:
        source = _latches.distill_source_path(project, session_id)
        os.makedirs(os.path.dirname(source), exist_ok=True)
        with open(source, "w", encoding="utf-8") as handle:  # NOSONAR python:S2083
            handle.write(excerpt + "\n")
    except (OSError, ValueError) as exc:
        report["warnings"].append(f"distill skipped: excerpt not written ({type(exc).__name__})")
        return
    outcome = client.distill(
        workspace=workspace,
        namespace=namespace,
        source_path=source,
        repository=repository,
        dry_run=dry_run,
        timeout=remaining,
    )
    report["writes"].append(_write_entry(outcome, kind="distill"))
    receipt = outcome.receipt
    report["distill"] = {
        "status": outcome.status.value,
        "candidate_count": getattr(receipt, "candidate_count", None),
        "written_count": getattr(receipt, "written_count", None),
        "rejected_count": len(getattr(receipt, "rejected_items", ()) or ()),
        "record_ids": list(getattr(receipt, "record_ids", ()) or ()),
        "source_digest": getattr(receipt, "source_digest", None),
        "extractor": getattr(receipt, "extractor", None),
        "error": outcome.error,
    }
    if outcome.status not in {OutcomeStatus.OK, OutcomeStatus.NO_HITS, OutcomeStatus.NOT_COMMITTED}:
        report["warnings"].append(f"distill {outcome.status.value}: {outcome.error or 'no detail'}")


def _write_entry(outcome: OperationOutcome, *, kind: str) -> dict[str, Any]:
    """A canonical operation as it appears in ``report["writes"]`` (no content)."""
    receipt = outcome.receipt
    return {
        "kind": kind,
        "operation": outcome.operation,
        "status": outcome.status.value,
        "written": outcome.ok,
        "record_id": getattr(receipt, "record_id", None),
        "receipt_id": getattr(receipt, "receipt_id", None),
        "error": outcome.error,
        "latency_ms": outcome.latency_ms,
    }


def _persist_obligation(
    project: Path,
    session_id: str,
    report: dict[str, Any],
    *,
    status: str,
    dry_run: bool = False,
    **fields: Any,
) -> None:
    now = datetime.now(UTC).isoformat()
    receipt = {
        "status": status,
        "session_id": session_id,
        "head_hash": report.get("head_hash", ""),
        "phase_a": bool(report.get("phase_a")),
        "write_count": len([w for w in (report.get("writes") or []) if w.get("written")]),
        "closed_at": now,
        "attempt_timestamp": now,
        "retry_count": int(report.get("retry_count") or 0),
        **fields,
    }
    if receipt.get("continuation_reference") and "continuation_carrier" not in receipt:
        receipt["continuation_carrier"] = _hook_carrier()
    report["receipt"] = receipt
    if not dry_run:
        try:
            write_receipt(project, session_id, receipt)
        except (OSError, ValueError) as exc:
            report["warnings"].append(f"obligation write failed: {exc}")


def close_session(
    *,
    project_dir: str | Path,
    session_id: str,
    reason: str = "completed",
    transcript_path: str | None = None,
    agent_id: str | None = None,
    is_background_agent: bool = False,
    dry_run: bool = False,
    clock: Any = None,
    budget: float | None = None,
    client: MemoryControlPlaneClient | None = None,
    surface: str = DEFAULT_CLOSE_SURFACE,
    handoff: dict[str, Any] | None = None,
    publication: str | None = None,
    state_session_ref: str | None = None,
) -> dict[str, Any]:
    """Canonical close. Fail-open to hooks; never raises. Never writes a provider.

    In a qualified State scope (:func:`state_owns_close`) the session's close is
    State's: no continuation capsule is admitted and ``memory.close`` is not
    called. State's session record is read for a recorded close
    (``ops.memory.state_session``), unless ``state_session_ref`` already names it
    (a ``state:`` locator); the receipt keeps the locator whole and reports
    ``state_owned``. When State does not show the close it is ``close_incomplete``
    with the reason, and nothing falls back to a Memory capsule. Knowledge capture
    (agent writes, the governance handoff) is separate and unaffected.

    ``handoff`` + ``publication``: the post-publish close. The capsule carries
    the agent's comprehensive brief (``l9.session_handoff.v1``) losslessly, its
    headline fields come from that brief, and idempotency is scoped to the
    publication.

    Every close is idempotent per transcript head only: an identical head is an
    ``idempotent_skip``, and a new head (a resumed conversation, or a later
    publication) closes again and supersedes the session's previous
    continuation, so exactly one stays ACTIVE.

    ``surface`` names the hook-lane envelope this close runs under when no
    ``client`` is injected (``cursor-session-end`` by default,
    ``claude-session-end`` from the Claude Stop and SessionEnd hooks).

    ``dry_run`` admits nothing and commits nothing: the capsule and the close
    pass memory's admission dry runs and the obligation is not persisted.
    """
    clock = clock or time.monotonic
    started = clock()
    total_budget = TOTAL_BUDGET if budget is None else max(0.0, float(budget))
    project = Path(project_dir).expanduser().resolve()
    session_id = _latches.resolve_session_id(explicit=session_id)
    report: dict[str, Any] = {
        "status": "skipped",
        "session_id": session_id,
        "reason": reason,
        "phase_a": False,
        "writes": [],
        "warnings": [],
        "continuation": None,
        "close": None,
    }

    try:
        identity = resolve_write_identity(
            explicit_agent_id=agent_id,
            surface="claude-code" if (agent_id or "").startswith("claude") else "cursor",
        )
    except IdentityError as exc:
        report["warnings"].append(str(exc))
        report["status"] = "close_failed"
        _persist_obligation(
            project,
            session_id,
            report,
            status="close_failed",
            dry_run=dry_run,
            failure_class="identity",
        )
        return report

    transcript, t_source = load_transcript_excerpt(
        transcript_path=transcript_path,
        conversation_id=session_id,
    )
    if publication:
        # One close per publication: the key is the publication, not the
        # transcript, so a later turn of the same publication is a replay.
        head_hash = hashlib.sha256(f"{session_id}:publication:{publication}".encode()).hexdigest()[
            :24
        ]
    else:
        head_hash = hashlib.sha256(
            f"{session_id}:{reason}:{transcript[:2000]}:{t_source}".encode()
        ).hexdigest()[:24]
    report["head_hash"] = head_hash
    if publication:
        report["publication"] = publication

    if already_closed(project, session_id, head_hash, strict=bool(publication)) and not dry_run:
        report["status"] = "idempotent_skip"
        return report

    if state_owns_close():
        # State–Memory Integration M4: the operational continuation is State's.
        # No capsule, no memory.close, no Memory call; never a fake close.
        failure_class, why, detail = "", "", ""
        if publication and not state_session_ref:
            # Asking State whether a running session has ended would wait for nothing and
            # then report a close gap that does not exist.
            report["status"] = STATUS_STATE_SESSION_OPEN
            return report
        if not (state_session_ref and str(state_session_ref).strip()):
            recorded = read_close(session_id, wait=total_budget / 2)
            state_session_ref = recorded.locator
            if state_session_ref is None:
                failure_class, why = _STATE_CLOSE_FAILURES[recorded.status]
                detail = f" ({recorded.detail})" if recorded.detail else ""
        if state_session_ref:
            report["status"] = STATUS_STATE_OWNED
            report["state_session_ref"] = str(state_session_ref)
            _persist_obligation(
                project,
                session_id,
                report,
                status=STATUS_STATE_OWNED,
                dry_run=dry_run,
                state_session_ref=str(state_session_ref),
            )
            return report
        reason_text = (
            f"State owns this session's close but {why}{detail}; "
            "no Memory capsule was written in its place"
        )
        report["warnings"].append(reason_text)
        report["status"] = STATUS_CLOSE_INCOMPLETE
        report["incomplete_reason"] = reason_text
        _persist_obligation(
            project,
            session_id,
            report,
            status=STATUS_CLOSE_INCOMPLETE,
            dry_run=dry_run,
            failure_class=failure_class,
            last_error_code=failure_class.upper(),
        )
        return report

    context = resolve_namespace_context(project)
    namespace = context.write_namespace_hint
    if not namespace:
        msg = "; ".join(context.warnings) or "no write namespace hint"
        report["warnings"].append(f"WARN: close blocked — {msg}")
        report["status"] = "skipped"
        report["skip_reason"] = msg
        _persist_obligation(
            project,
            session_id,
            report,
            status="close_failed",
            dry_run=dry_run,
            failure_class="namespace_unresolved",
        )
        return report
    report["group_id"] = namespace
    # Memory derives the local principal (write grants) from the cwd it resolves,
    # so the CLI runs at the repository root the namespace context resolved; the
    # close obligation still lives under ``project_dir``.
    workspace = context.git_root or str(project)
    head = repository_state_digest(project)
    repository_identity = context.repository_identity or namespace
    if not head:
        # MEM-G4: never fabricate a source SHA. The governed candidate's
        # ``source_sha`` binds the continuation's freshness to a checkout
        # (ops/memory/session_contracts.py); a placeholder would assert a
        # checkout that does not exist. Without HEAD no continuation is written
        # and the close is left incomplete through the same obligation path an
        # unbound runtime takes below (``close_incomplete``, surfaced by
        # SessionStart as CLOSE_GAP and repaired by /end-session). No Memory
        # call is made.
        reason_text = HEAD_UNRESOLVED_REASON
        report["warnings"].append(reason_text)
        report["incomplete_reason"] = reason_text
        report["status"] = STATUS_CLOSE_INCOMPLETE
        _persist_obligation(
            project,
            session_id,
            report,
            status=STATUS_CLOSE_INCOMPLETE,
            dry_run=dry_run,
            canonical_namespace_requested=namespace,
            failure_class="head_unresolved",
            last_error_code="HEAD_UNRESOLVED",
        )
        return report

    if is_background_agent and not transcript:
        report["warnings"].append("background agent without transcript — Phase A git-only")

    client = client or memory_client(session_id, surface=surface)
    if not client.binding.ok:
        reason_text = "; ".join(client.binding.reasons) or "memory runtime unbound"
        report["warnings"].append(f"memory runtime unbound: {reason_text}")
        report["status"] = STATUS_CLOSE_INCOMPLETE
        _persist_obligation(
            project,
            session_id,
            report,
            status=STATUS_CLOSE_INCOMPLETE,
            dry_run=dry_run,
            canonical_namespace_requested=namespace,
            failure_class="BINDING_FAILED",
            last_error_code="BINDING_FAILED",
        )
        return report

    # --- Phase A: continuation capsule -> governed candidate ---
    pickup = _heuristic_pickup(
        project_dir=project, session_id=session_id, transcript=transcript, reason=reason
    )
    pickup = _enrich_pickup_from_agent_writes(
        pickup,
        client,
        workspace=workspace,
        namespace=namespace,
        warnings=report["warnings"],
    )
    task_signature = session_task_signature(session_id)
    if handoff:
        pickup = _handoff_pickup(handoff, pickup)
    capsule = build_capsule(
        session_id=session_id,
        repository_identity=repository_identity,
        head=head,
        pickup=pickup,
        decisions=list(pickup.get("decisions") or []),
        unfinished_work=list(pickup.get("unfinished_work") or []),
        task_signature=task_signature,
        handoff=({**handoff, "publication": publication} if handoff else None),
    )
    # Continuations append; they never send ``supersedes`` (CANONICAL_LAW MEMORY_ON_V1
    # item 4, ADR-109 Option A, superseding §8.12 item 6). The hosted store
    # REJECTED every second close of a session that named its predecessor;
    # supersession is MAINTAIN's job, and hydrate selects the newest record.
    candidate = capsule.to_governed_candidate(
        namespace=namespace,
        source_sha=head,
        agent_id=identity["agent_id"],
    )
    admitted = client.ingest_candidate(candidate, workspace=workspace)
    report["writes"].append(_write_entry(admitted, kind="session_continuation"))
    continuation_status = (
        admitted.receipt.status if admitted.receipt is not None else admitted.status.value.lower()
    )
    continuation_reference = admitted.receipt.record_id if admitted.receipt is not None else None
    if admitted.status in {
        OutcomeStatus.CANONICAL_UNAVAILABLE,
        OutcomeStatus.TIMEOUT,
        OutcomeStatus.BINDING_FAILED,
        OutcomeStatus.INVALID_RECEIPT,
    }:
        report["warnings"].append(f"continuation not admitted: {admitted.status.value}")
    elif not admitted.ok:
        # Rejected / quarantined stays visible; the close still proceeds (plan §15).
        report["warnings"].append(
            f"continuation {continuation_status}: {admitted.error or 'no detail'}"
        )
    report["phase_a"] = admitted.ok
    report["pickup"] = {k: v for k, v in pickup.items() if k != "context_slice"}
    # Memory's own words for a refused continuation, kept on the receipt (MC-A488).
    continuation_error = None if admitted.ok else admitted.error
    report["continuation"] = {
        "status": continuation_status,
        "record_id": continuation_reference,
        "capsule_digest": capsule.digest(),
        "session_id": session_id,
        "task_signature": capsule.task_signature,
        "error": continuation_error,
    }

    key = close_idempotency_key(namespace, session_id, head_hash, context.repository)
    # The obligation is on disk BEFORE the close so a kill between candidate
    # admission and memory.close leaves a visible close_incomplete, never a
    # fabricated success (adversarial test G).
    _persist_obligation(
        project,
        session_id,
        report,
        status=STATUS_CLOSE_INCOMPLETE,
        dry_run=dry_run,
        canonical_namespace_requested=namespace,
        close_idempotency_key=key,
        payload_digest=capsule.digest(),
        continuation_status=continuation_status,
        continuation_reference=continuation_reference,
        continuation_error=continuation_error,
        failure_class="pending_close",
    )

    elapsed_a = clock() - started
    if elapsed_a > PHASE_A_BUDGET:
        report["warnings"].append(f"Phase A over budget ({elapsed_a:.1f}s)")

    # --- memory.close: the only thing that can make this session CLOSED ---
    summary = (
        f"session {session_id} {reason}: {capsule.objective} | next: {capsule.next_action} | "
        f"continuation={continuation_status} | transcript={t_source} | {_git_signal(project)}"
    )[:2000]
    close_request = {
        "close_summary": summary,
        "close_capsule_digest": capsule.digest(),
        "close_session_id": session_id,
    }
    # The exact close request is on disk BEFORE memory.close runs, so a retry
    # of an interrupted close replays this summary and digest under this key
    # (audit P2-01) — never a synthesized "retry" summary that memory would
    # accept as an idempotent replay while the payload silently differed.
    _persist_obligation(
        project,
        session_id,
        report,
        status=STATUS_CLOSE_INCOMPLETE,
        dry_run=dry_run,
        canonical_namespace_requested=namespace,
        close_idempotency_key=key,
        payload_digest=capsule.digest(),
        continuation_status=continuation_status,
        continuation_reference=continuation_reference,
        continuation_error=continuation_error,
        failure_class="pending_close",
        **close_request,
    )
    closed = client.close(
        workspace=workspace,
        namespace=namespace,
        summary=summary,
        session_id=session_id,
        capsule_digest=capsule.digest(),
        idempotency_key=key,
        dry_run=dry_run,
    )
    report["writes"].append(_write_entry(closed, kind="close"))
    close_receipt = closed.receipt
    replay_matched = getattr(close_receipt, "replay_payload_matched", None)
    report["close"] = {
        "status": closed.status.value,
        "receipt_id": getattr(close_receipt, "receipt_id", None),
        "record_id": getattr(close_receipt, "record_id", None),
        "replayed": bool(getattr(close_receipt, "replayed", False)),
        "replay_payload_matched": replay_matched,
        "warnings": list(getattr(close_receipt, "warnings", ()) or ()),
        "idempotency_key": key,
        "error": closed.error,
    }
    if getattr(close_receipt, "payload_drifted", False):
        report["warnings"].append(
            "close replay payload drift: memory replayed the close under this key but the "
            "stored close differs from this request (see close.warnings)"
        )

    if closed.status is OutcomeStatus.IDEMPOTENCY_CONFLICT:
        # CG-P1-01. Ahead of the committed promotion below: memory returned a
        # committed record, but it is the *first* close under this key, not
        # this one. The obligation stays open and conflicted.
        final_status = STATUS_CLOSE_CONFLICTED
        failure_class = closed.status.value
        report["status"] = STATUS_CLOSE_CONFLICTED
        report["warnings"].append(f"close idempotency conflict: {closed.error or 'no detail'}")
    elif closed.ok and close_receipt is not None and close_receipt.committed:
        final_status = STATUS_CLOSED_CANONICALLY
        failure_class = None
        report["status"] = STATUS_CLOSED_CANONICALLY
    elif dry_run and closed.status is OutcomeStatus.NOT_COMMITTED:
        final_status = STATUS_CLOSE_INCOMPLETE
        failure_class = "dry_run"
        report["status"] = "dry_run"
    else:
        final_status = STATUS_CLOSE_INCOMPLETE
        failure_class = closed.status.value
        report["status"] = STATUS_CLOSE_INCOMPLETE
        report["warnings"].append(f"close {closed.status.value}: {closed.error or 'no detail'}")

    _persist_obligation(
        project,
        session_id,
        report,
        status=final_status,
        dry_run=dry_run,
        canonical_namespace_requested=namespace,
        close_idempotency_key=key,
        payload_digest=capsule.digest(),
        continuation_status=continuation_status,
        continuation_reference=continuation_reference,
        canonical_operation_id=getattr(close_receipt, "receipt_id", None),
        continuation_error=continuation_error,
        failure_class=failure_class,
        last_error_code=None if final_status == STATUS_CLOSED_CANONICALLY else closed.status.value,
        last_error_reason=None if final_status == STATUS_CLOSED_CANONICALLY else closed.error,
        **close_request,
    )
    # --- canonical distill: supplementary lifecycle capture, after the close ---
    # The close above is what makes the session CLOSED; distillation of the
    # redacted excerpt is memory's own cognition and rides after it, bounded
    # by whatever budget is left, and never changes the close verdict.
    _canonical_distill(
        client,
        project=project,
        workspace=workspace,
        namespace=namespace,
        repository=repository_identity,
        session_id=session_id,
        transcript=transcript,
        report=report,
        remaining=total_budget - (clock() - started),
        dry_run=dry_run,
    )
    report["elapsed_s"] = round(clock() - started, 3)
    if report["elapsed_s"] > total_budget:
        report["warnings"].append(f"close over budget ({report['elapsed_s']:.1f}s)")
    return report
