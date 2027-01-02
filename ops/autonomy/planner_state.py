#!/usr/bin/env python3
"""Read-only State reader for the Planner (STRATEGIC-PLANNER-ACTIVATION-01, PR-3).

The Planner reasons over execution state that l9-state holds: campaigns, lanes, the master
ledger, sessions and path reservations (``governance/cto-mode/state/consumer-contract.yaml``),
and each campaign's own progression (its ``work`` records, ``record_kinds.session.campaign_work``).
This module reads them and changes nothing. It adds no State semantics and no record kind.

**Read-only, enforced here.** State has no read-only principal: the Gate identity this surface
signs with can also write. So every call goes through :class:`ReadOnlyStatePort`, which admits
``state.get`` and ``state.events`` and raises :class:`StateWriteRefused` on any other action
before it reaches the port. ``state.ack`` is refused too: the Planner keeps its own cursor and
never moves the checkpoint other sessions under this principal share.

**Built on the existing reader.** The backend is opened by
``cto_state_backend.resolve_backend`` and scopes come from its ``campaign_scope`` /
``lane_object`` / ``repo_scope``; a revision is cited as the ``ops/memory/state_ref.py``
locator and a previously cited one is checked with ``state_ref.resolve``. Aggregates are read
by ``state.get`` on the guarded port itself, not through ``CtoStateStore.read`` /
``read_ledger`` / ``restore_ledger``: those fold State's answer into one exception message,
and an outcome is classified here from typed answers only, never from message text.

**Outcomes stay apart.** ``NOT_FOUND`` (State answered ``OBJECT_NOT_FOUND``), ``FORBIDDEN``
(Gate refused the caller's authority, HTTP 401 or 403 with or without a code, or State
answered ``SCOPE_FORBIDDEN``), ``STATE_UNAVAILABLE`` (the switch is off, the client is not
installed, the Gate identity is unbound, or the connection, a timeout or a 5xx failed) and
``EMPTY_STORE_POSSIBLE`` (every named root is not found; State may have been redeployed with an
empty database) are four different answers. A not-found is never "no active campaigns".

**Discovery is partial by construction.** ``state.list`` is not admitted for this consumer and
the consumer contract defines no root index, so the walk starts from the roots the caller
names: campaign -> pool -> lanes, sessions, repositories; session -> repositories; repository
-> reservations -> campaigns. Every snapshot therefore says ``coverage.discovery: partial`` and
why.

**Two views of one read.** ``scopes[].summary`` is a bounded derived view for the session's
reasoning only. ``persistable`` holds only locators, revisions, digests and per-scope event
cursors, with no payload: that, and only that, may be written to Memory (founder rule: Memory
complements State and never mirrors it), under the tag ``strategic-state-observation``.

**Plan traceability.** ``strategic_handoff.py --campaign`` prints one line that ties a campaign
to the Plan node it serves, and the commissioned session records it as a sourced decision with
``session_state.py note``. ``summary.plan_refs`` of a session or work record is what
:func:`plan_refs` reads back out of those lines: revision, node and graph digest. An agent wrote
the line, so it is a claim of association; it proves no progress and no gate reads it.

**Changed since.** ``--since FILE`` takes a previous snapshot (or its ``persistable``). Scopes
whose revision or digest moved are listed, and each scope's journal is read from the saved
cursor with ``state.events`` (no ack). An event is listed only for an object this snapshot
cites and only past the revision the previous snapshot cited, so history the caller already
holds is never listed as change, wherever the saved cursor stood. The reverse is not
guaranteed: after a bounded journal read (``EVENTS_BOUNDED``, status ``PARTIAL``) a change can
appear in ``changed_since`` before its events are reached. ``changed_since``, computed from
revisions, is the authority; the events explain it when the journal head was reached.
``resync_required`` and ``CURSOR_INVALID`` are named and answered by the aggregate re-read the
snapshot already made. Without ``--since`` the answer is ``BASELINE``: no diff is invented.

Nothing that publishes depends on this module. With the switch off, the client missing or
State unreachable it returns ``STATE_UNAVAILABLE`` and touches nothing else.

Usage: planner_state.py snapshot --campaign NAME [--campaign ...] [--session ID ...]
           [--repo OWNER/NAME ...] [--since FILE] [--workspace DIR]
Exit codes: 0 OK, 1 an input was refused, 2 STATE_UNAVAILABLE, 3 PARTIAL.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _path in (str(_ROOT), str(_HERE)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import cto_state_backend as backend  # noqa: E402
import ledger_history  # noqa: E402

from ops.memory import state_ref  # noqa: E402

SNAPSHOT_SCHEMA = "l9.planner-state-snapshot/v1"
PERSISTABLE_SCHEMA = "l9.planner-state-observation/v1"
#: The Memory tag of a persisted ``persistable`` projection (never of a summary).
OBSERVATION_TAG = "strategic-state-observation"

#: The only l9-state actions the Planner may send.
READ_ACTIONS = frozenset({"state.get", "state.events"})

FOUND = "FOUND"
NOT_FOUND = "NOT_FOUND"
FORBIDDEN = "FORBIDDEN"
STATE_UNAVAILABLE = "STATE_UNAVAILABLE"
EMPTY_STORE_POSSIBLE = "EMPTY_STORE_POSSIBLE"

#: State's problem codes for a missing object and a refused scope
#: (l9-state ERRORS_AND_REASON_CODES.yaml).
STATE_NOT_FOUND_CODE = "OBJECT_NOT_FOUND"
STATE_FORBIDDEN_CODE = "SCOPE_FORBIDDEN"
#: HTTP statuses that mean Gate refused the caller's authority (gate_http_error).
GATE_AUTHORITY_STATUSES = frozenset({401, 403})
#: A saved cursor State no longer accepts (its HMAC secret changed, or it names another
#: scope or consumer). The scope is read again without it.
CURSOR_REJECTED = frozenset({"CURSOR_INVALID", "CURSOR_SCOPE_MISMATCH", "CURSOR_CONSUMER_MISMATCH"})

#: ``l9.session/<session id>`` (consumer-contract.yaml record_kinds.session.scope_ref).
SESSION_SCOPE_PREFIX = "l9.session/"
SESSION_OBJECT = "session"
CAMPAIGN_OBJECT = "campaign"
#: ``work.<lane>``, or ``work`` when the binding names no lane (consumer-contract.yaml
#: record_kinds.session.campaign_work).
WORK_OBJECT = "work"
_CAMPAIGN_SCOPE_PREFIX = backend.campaign_scope("")
_REPO_SCOPE_PREFIX = backend.repo_scope("")
#: The local, non-authoritative campaign cache a workspace may hold (consumer-contract.yaml
#: backend_authority.local_cache). Read only to learn a campaign name to ask State about.
LOCAL_CAMPAIGN_CACHE = Path(".l9") / "cto-mode" / "campaign.json"

#: Ledger item states that are closed (cto_campaign.LEDGER_TERMINAL).
LEDGER_CLOSED = frozenset({"done", "canceled", "superseded"})

#: Bounds. A snapshot that reaches one says so and is PARTIAL; it never silently truncates.
MAX_SCOPES = 200
MAX_EVENT_PAGES = 25
EVENT_PAGE_LIMIT = 200
MAX_LIST = 50
MAX_TEXT = 300
_CODE = re.compile(r"^[A-Z][A-Z0-9_]+$")
_GATE_CODE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

#: One line, in a record's ``decisions``, that ties the work to one node of one Plan revision.
PLAN_REF_PREFIX = "strategic-plan-node"
#: The session record's own bound for one decision line (session-aggregate.schema.json).
DECISION_LINE_MAX = 500
_PLAN_REF_LINE = re.compile(
    rf"^{PLAN_REF_PREFIX} (?P<revision>[^\s#]+)#(?P<node>\S+) "
    r"graph (?P<digest>sha256:[0-9a-f]{64}) \(source: \S.*\)$"
)

DISCOVERY_REASON = (
    "state.list is not admitted for this consumer and the consumer contract defines no root "
    "index: only campaigns, sessions and repositories reachable from the named roots (and "
    "campaigns holding a live reservation in a named repository) were read"
)


class StateWriteRefused(RuntimeError):
    """The Planner tried to send an action that is not a read. Nothing was sent."""


class SinceInvalid(ValueError):
    """The ``--since`` document is not a snapshot this module wrote."""


class ReadOnlyStatePort:
    """A :class:`cto_state_backend.StatePort` that forwards reads and nothing else."""

    def __init__(self, inner: backend.StatePort) -> None:
        self._inner = inner

    @property
    def principal(self) -> str | None:
        value = getattr(self._inner, "principal", None)
        return str(value) if value else None

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action not in READ_ACTIONS:
            raise StateWriteRefused(
                f"PLANNER_STATE_READ_ONLY: {action} is not sent; the Planner reads State with "
                f"{' and '.join(sorted(READ_ACTIONS))} only"
            )
        return self._inner.call(action, request)


@dataclass(frozen=True)
class Read:
    """One ``state.get``: its outcome and, when found, the StateReadResult."""

    scope: str
    object_id: str
    outcome: str
    result: dict[str, Any] | None = None
    detail: str = ""


def _gate_error_types() -> tuple[type[BaseException], type[BaseException]] | None:
    """``(GateAuthorizationError, GateHTTPError)`` of the SDK, or None when it is not installed."""
    try:
        from constellation_node_sdk.gate.errors import (  # noqa: PLC0415
            GateAuthorizationError,
            GateHTTPError,
        )
    except ImportError:
        return None
    return GateAuthorizationError, GateHTTPError


def classify_failure(exc: BaseException) -> tuple[str, str]:
    """``(outcome, detail)`` of a call that raised. A refusal of authority is never "unavailable".

    Decided by the SDK's exception type and its structured ``status_code`` / ``code``, never
    by message text. Gate refusing the caller (``GateAuthorizationError``, or any Gate HTTP
    error with status 401 or 403) is ``FORBIDDEN`` with the status and Gate's code. Anything
    else (connection, timeout, 5xx, an undecodable response) is ``STATE_UNAVAILABLE``. The
    detail is a class name, a status or a code: never the exception text, which may name a
    host.
    """
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in chain:
        chain.append(current)
        current = current.__cause__
    for error in chain:
        # The L9-Ops-MCP route names a refusal of authority by its own code, not an SDK type.
        code = getattr(error, "code", None)
        if type(error).__name__ == "OpsMcpRefused" and isinstance(code, str) and _CODE.match(code):
            return FORBIDDEN, f"ops-mcp:{code}"
    types = _gate_error_types()
    if types is not None:
        authorization, http = types
        for error in chain:
            if not isinstance(error, http):
                continue
            status = getattr(error, "status_code", None)
            if isinstance(error, authorization) or status in GATE_AUTHORITY_STATUSES:
                code = getattr(error, "code", None)
                named = code if isinstance(code, str) and _GATE_CODE.match(code) else "no_code"
                return FORBIDDEN, f"gate:{status}:{named}"
            return STATE_UNAVAILABLE, f"gate:{status}"
    return STATE_UNAVAILABLE, type(chain[-1]).__name__


def classify_problem(result: Mapping[str, Any]) -> tuple[str, str]:
    """``(outcome, detail)`` of a StateProblem State answered, by its ``code`` field."""
    code = str(result.get("code") or "")
    if code == STATE_NOT_FOUND_CODE:
        return NOT_FOUND, ""
    if code == STATE_FORBIDDEN_CODE:
        return FORBIDDEN, f"state:{code}"
    return STATE_UNAVAILABLE, f"state:{code}" if _CODE.match(code) else "state:problem"


def _text(value: Any, limit: int = MAX_TEXT) -> str:
    text = value if isinstance(value, str) else ""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _bounded(items: Sequence[Any]) -> tuple[list[Any], bool]:
    return list(items[:MAX_LIST]), len(items) > MAX_LIST


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


# --------------------------------------------------------------------------- summaries


def _campaign_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    record = payload.get("campaign_record")
    record = record if isinstance(record, dict) else {}
    decisions = payload.get("decisions_record")
    decisions = _dicts(decisions.get("decisions")) if isinstance(decisions, dict) else []
    pending = [str(d.get("id")) for d in decisions if d.get("state") in {"pending", "routed"}]
    pool = _dicts(record.get("pool"))
    lanes = sorted({str(p["lane"]) for p in pool if p.get("lane")})
    members, truncated = _bounded(
        [
            {
                "lane": p.get("lane"),
                "agent": _text(p.get("agent"), 80),
                "session": _text(p.get("session"), 80),
                "state": p.get("state"),
            }
            for p in pool
        ]
    )
    return {
        "campaign": payload.get("campaign"),
        "status": "closed" if isinstance(record.get("closed"), dict) else "open",
        "cto_session": _text(record.get("cto_session"), 80),
        "repos": [str(r) for r in (record.get("repos") or [])][:MAX_LIST],
        "lane_ids": lanes[:MAX_LIST],
        "pool": members,
        "pool_truncated": truncated,
        "decisions": {
            "total": len(decisions),
            "pending": len(pending),
            "pending_ids": pending[:MAX_LIST],
        },
        "updated_at": record.get("updated_at"),
    }


def _lane_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    builder = payload.get("builder")
    blocker = payload.get("blocker")
    claim = payload.get("claim")
    prs = [
        {"number": pr.get("number"), "state": pr.get("state"), "head": pr.get("head")}
        for pr in _dicts(payload.get("prs"))
    ]
    return {
        "campaign": payload.get("campaign"),
        "lane": payload.get("lane"),
        "state": payload.get("state"),
        "repo": payload.get("repo"),
        "builder": (
            {
                "agent": _text(builder.get("agent"), 80),
                "session": _text(builder.get("session"), 80),
            }
            if isinstance(builder, dict)
            else None
        ),
        "prs": prs[:MAX_LIST],
        "blocker": (
            {"what": _text(blocker.get("what")), "owner": _text(blocker.get("owner"), 80)}
            if isinstance(blocker, dict)
            else None
        ),
        "claim_state": claim.get("state") if isinstance(claim, dict) else None,
    }


def _ledger_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    ledger = payload.get("ledger")
    items = _dicts(ledger.get("items")) if isinstance(ledger, dict) else []

    def row(item: Mapping[str, Any]) -> dict[str, Any]:
        authorization = item.get("authorization")
        return {
            "id": item.get("id"),
            "kind": item.get("kind"),
            "state": item.get("state"),
            "title": _text(item.get("request"), 160),
            "authorization": (
                authorization.get("status") if isinstance(authorization, dict) else None
            ),
            "blocked_on": _text(item.get("blocked_on"), 160) or None,
        }

    open_items = [row(i) for i in items if i.get("state") not in LEDGER_CLOSED]
    closed_items = [row(i) for i in items if i.get("state") in LEDGER_CLOSED]
    # Closed items move to history records the ledger lists; their ids are counted from there.
    listed = _dicts(ledger.get(ledger_history.INDEX)) if isinstance(ledger, dict) else []
    moved = {str(i) for entry in listed for i in entry.get("closed") or []}
    moved -= {str(i.get("id")) for i in items}
    open_rows, open_truncated = _bounded(open_items)
    closed_rows, closed_truncated = _bounded(closed_items)
    return {
        "campaign": payload.get("campaign"),
        "open_count": len(open_items),
        "closed_count": len(closed_items) + len(moved),
        "open": open_rows,
        "closed": closed_rows,
        "truncated": open_truncated or closed_truncated or bool(moved),
    }


def plan_ref_line(revision_ref: str, node_ref: str, graph_digest: str, source: str) -> str:
    """The decision line that records which Plan node a campaign serves. ValueError when the
    parts cannot be read back out of it, so an association is never recorded and then lost."""
    line = f"{PLAN_REF_PREFIX} {revision_ref}#{node_ref} graph {graph_digest} (source: {source})"
    read_back = {
        "plan_revision_ref": revision_ref,
        "node_ref": node_ref,
        "graph_digest": graph_digest,
    }
    if len(line) > DECISION_LINE_MAX or plan_refs([line]) != [read_back]:
        raise ValueError("the Plan refs cannot be written as one readable line")
    return line


def plan_refs(decisions: Any) -> list[dict[str, str]]:
    """Every Plan node a record's decision lines name, once each, in the order recorded."""
    found: list[dict[str, str]] = []
    for line in decisions if isinstance(decisions, list) else []:
        match = _PLAN_REF_LINE.match(line) if isinstance(line, str) else None
        if match is None:
            continue
        entry = {
            "plan_revision_ref": match["revision"],
            "node_ref": match["node"],
            "graph_digest": match["digest"],
        }
        if entry not in found:
            found.append(entry)
    return found[:MAX_LIST]


def _session_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    owned = [
        {"repo": pr.get("repo"), "number": pr.get("number")}
        for pr in _dicts(payload.get("owned_prs"))
    ]
    blockers = payload.get("blockers")
    return {
        "session": payload.get("session"),
        "actor": payload.get("actor"),
        "surface": payload.get("surface"),
        "objective": _text(payload.get("objective")),
        "repositories": [str(r) for r in (payload.get("repositories") or [])][:MAX_LIST],
        "owned_prs": owned[:MAX_LIST],
        "blockers": len(blockers) if isinstance(blockers, list) else 0,
        "next_action": _text(payload.get("next_action")),
        "plan_refs": plan_refs(payload.get("decisions")),
        "ended_at": payload.get("ended_at"),
        "updated_at": payload.get("updated_at"),
    }


def _reservations_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
    by_campaign: dict[str, dict[str, int]] = {}
    for row in _dicts(payload.get("reservations")):
        entry = by_campaign.setdefault(str(row.get("campaign")), {"lanes": 0, "paths": 0})
        entry["lanes"] += 1
        paths = row.get("paths")
        entry["paths"] += len(paths) if isinstance(paths, list) else 0
    return {
        "repo": payload.get("repo"),
        "reservation_count": sum(entry["lanes"] for entry in by_campaign.values()),
        "campaigns": {name: by_campaign[name] for name in sorted(by_campaign)[:MAX_LIST]},
    }


_SUMMARIES: Mapping[str, Callable[[Mapping[str, Any]], dict[str, Any]]] = {
    "campaign": _campaign_summary,
    "lane": _lane_summary,
    "ledger": _ledger_summary,
    "session": _session_summary,
    # The same aggregate, filed under the campaign (consumer-contract.yaml campaign_work).
    "work": _session_summary,
    "reservations": _reservations_summary,
}


def record_kind(scope: str, object_id: str) -> str:
    """The consumer-contract record kind of ``(scope, object_id)``, or ``unknown``."""
    if scope.startswith(_CAMPAIGN_SCOPE_PREFIX):
        if object_id == CAMPAIGN_OBJECT:
            return "campaign"
        if object_id == backend.LEDGER_OBJECT or object_id.startswith(ledger_history.OBJECT_PREFIX):
            return "ledger"
        if object_id.startswith("lane."):
            return "lane"
        if object_id == WORK_OBJECT or object_id.startswith(f"{WORK_OBJECT}."):
            return "work"
    if scope.startswith(SESSION_SCOPE_PREFIX) and object_id == SESSION_OBJECT:
        return "session"
    if scope.startswith(_REPO_SCOPE_PREFIX) and object_id == backend.RESERVATIONS_OBJECT:
        return "reservations"
    return "unknown"


# --------------------------------------------------------------------------- the walk


def _has_state_ref(found: Mapping[str, Any]) -> bool:
    """Does a ``state.get`` answer carry the StateRef a citation is built from?"""
    ref = found.get("state_ref")
    return (
        isinstance(ref, dict)
        and isinstance(ref.get("scope_ref"), str)
        and isinstance(ref.get("object_id"), str)
        and isinstance(ref.get("revision"), int)
        and not isinstance(ref.get("revision"), bool)
        and isinstance(ref.get("state_digest"), str)
    )


class _Walk:
    """One bounded discovery walk over a read-only store."""

    def __init__(self, port: backend.StatePort, max_scopes: int) -> None:
        self.port = port
        self.max_scopes = max_scopes
        self.reads: dict[tuple[str, str], Read] = {}
        self.entries: dict[tuple[str, str], dict[str, Any]] = {}
        self.reasons: list[str] = []
        self.bound_reached = False

    def get(self, scope: str, object_id: str) -> Read:
        key = (scope, object_id)
        if key in self.reads:
            return self.reads[key]
        if len(self.reads) >= self.max_scopes:
            self.bound_reached = True
            return Read(scope, object_id, STATE_UNAVAILABLE, detail="NOT_READ:bound")
        request = {
            "contract_version": backend.CONTRACT_VERSION,
            "object_id": object_id,
            "scope_ref": scope,
        }
        try:
            found = self.port.call("state.get", request)
        except StateWriteRefused:
            raise
        except Exception as exc:  # noqa: BLE001 - any failure of the call means State was not read
            outcome, detail = classify_failure(exc)
            read = Read(scope, object_id, outcome, detail=detail)
        else:
            if not isinstance(found, dict):
                read = Read(
                    scope, object_id, STATE_UNAVAILABLE, detail="state:ANSWER_NOT_AN_OBJECT"
                )
            elif found.get("status") == "failed":
                outcome, detail = classify_problem(found)
                read = Read(scope, object_id, outcome, detail=detail)
            elif not _has_state_ref(found):
                # An answer that names no revision cannot be cited, so nothing was read.
                read = Read(
                    scope, object_id, STATE_UNAVAILABLE, detail="state:ANSWER_WITHOUT_STATE_REF"
                )
            else:
                read = Read(scope, object_id, FOUND, result=found)
        self.reads[key] = read
        if read.outcome == FOUND and read.result is not None:
            self.entries[key] = self._entry(read.result)
        return read

    def _entry(self, found: Mapping[str, Any]) -> dict[str, Any]:
        ref = found["state_ref"]
        scope, object_id = str(ref["scope_ref"]), str(ref["object_id"])
        kind = record_kind(scope, object_id)
        try:
            locator: str | None = state_ref.StateRevision.from_state_ref(ref).locator()
        except state_ref.StateRefError:
            locator = None
            self.reasons.append(f"STATE_REF_UNCITABLE: {scope}|{object_id}")
        payload = found.get("payload")
        if found.get("payload_status") == "erased" or not isinstance(payload, dict):
            summary: dict[str, Any] = {"payload_status": found.get("payload_status")}
        elif kind in _SUMMARIES:
            summary = _SUMMARIES[kind](payload)
        else:
            summary = {}
        return {
            "state_ref": locator,
            "scope": scope,
            "object": object_id,
            "kind": kind,
            "revision": ref["revision"],
            "digest": ref["state_digest"],
            "lifecycle": ref.get("lifecycle"),
            "summary": summary,
        }

    def campaign(self, name: str, pending: _Pending) -> None:
        scope = backend.campaign_scope(name)
        read = self.get(scope, CAMPAIGN_OBJECT)
        self.get(scope, backend.LEDGER_OBJECT)
        self.get(scope, WORK_OBJECT)
        if read.outcome != FOUND or read.result is None:
            return
        payload = read.result.get("payload")
        record = payload.get("campaign_record") if isinstance(payload, dict) else None
        if not isinstance(record, dict):
            return
        for member in _dicts(record.get("pool")):
            if member.get("lane"):
                lane = backend.lane_object(str(member["lane"]))
                self.get(scope, lane)
                self.get(scope, WORK_OBJECT + lane.removeprefix("lane"))
            if member.get("session"):
                pending.add("session", str(member["session"]), "walk")
        if record.get("cto_session"):
            pending.add("session", str(record["cto_session"]), "walk")
        for repo in record.get("repos") or []:
            if isinstance(repo, str) and repo:
                pending.add("repo", repo, "walk")

    def session(self, session_id: str, pending: _Pending) -> None:
        read = self.get(SESSION_SCOPE_PREFIX + session_id, SESSION_OBJECT)
        payload = read.result.get("payload") if read.result else None
        if isinstance(payload, dict):
            for repo in payload.get("repositories") or []:
                if isinstance(repo, str) and repo:
                    pending.add("repo", repo, "walk")

    def repo(self, name: str, pending: _Pending) -> None:
        read = self.get(backend.repo_scope(name), backend.RESERVATIONS_OBJECT)
        payload = read.result.get("payload") if read.result else None
        if isinstance(payload, dict):
            for row in _dicts(payload.get("reservations")):
                if row.get("campaign"):
                    pending.add("campaign", str(row["campaign"]), "walk")


class _Pending:
    """The roots still to read, each with the source that named it."""

    def __init__(self) -> None:
        self.queue: list[tuple[str, str]] = []
        self.sources: dict[tuple[str, str], str] = {}

    def add(self, kind: str, name: str, source: str) -> None:
        key = (kind, name)
        if name and key not in self.sources:
            self.sources[key] = source
            self.queue.append(key)


# --------------------------------------------------------------------------- events


def read_events(
    port: backend.StatePort, scope: str, consumer_ref: str, cursor: str | None
) -> dict[str, Any]:
    """The scope's journal from ``cursor`` to its head, without acknowledging anything.

    With no cursor State starts at this consumer's durable checkpoint, or at the earliest
    retained event. A cursor State no longer accepts is named (``cursor_invalid``) and the
    scope is read again without it. ``resync_required`` is named (``resync``): events were
    lost to retention, and the aggregates must be re-read (the snapshot already did).
    """
    out: dict[str, Any] = {
        "scope": scope,
        "basis": "SINCE_CURSOR" if cursor else "BASELINE",
        "outcome": FOUND,
        "cursor": None,
        "coverage": None,
        "high_water_seq": None,
        "resync": False,
        "cursor_invalid": False,
        "events": [],
    }
    current = cursor
    for _ in range(MAX_EVENT_PAGES):
        request: dict[str, Any] = {
            "contract_version": backend.CONTRACT_VERSION,
            "scope_ref": scope,
            "consumer_ref": consumer_ref,
            "limit": EVENT_PAGE_LIMIT,
        }
        if current:
            request["cursor"] = current
        try:
            page = port.call("state.events", request)
        except StateWriteRefused:
            raise
        except Exception as exc:  # noqa: BLE001 - any transport failure means the journal was not read
            out["outcome"], out["detail"] = classify_failure(exc)
            return out
        if not isinstance(page, dict):
            out["outcome"], out["detail"] = STATE_UNAVAILABLE, "state:ANSWER_NOT_AN_OBJECT"
            return out
        if page.get("status") == "failed":
            code = str(page.get("code") or "")
            if code in CURSOR_REJECTED and current is not None and not out["cursor_invalid"]:
                # Events read from the checkpoint are not "since the saved cursor".
                out["cursor_invalid"] = True
                out["basis"] = "BASELINE"
                out["events"] = []
                current = None
                continue
            out["outcome"], out["detail"] = classify_problem(page)
            if out["outcome"] == NOT_FOUND:
                out["outcome"], out["detail"] = STATE_UNAVAILABLE, f"state:{code}"
            return out
        out["coverage"] = page.get("coverage")
        out["high_water_seq"] = page.get("high_water_seq")
        if page.get("coverage") == "resync_required":
            out["retained_from_seq"] = page.get("retained_from_seq")
            if current is not None and not out["resync"]:
                out["resync"] = True
                out["basis"] = "BASELINE"
                out["events"] = []
                current = None
                continue
            out["resync"] = True
            return out
        out["events"] += [_event(event) for event in _dicts(page.get("events"))]
        current = page.get("next_cursor")
        out["cursor"] = current
        if page.get("coverage") == "complete":
            return out
    out["coverage"] = "bounded"
    out["detail"] = f"more than {MAX_EVENT_PAGES} pages; the journal head was not reached"
    return out


def _event(event: Mapping[str, Any]) -> dict[str, Any]:
    ref = event.get("state_ref")
    try:
        locator: str | None = (
            state_ref.StateRevision.from_state_ref(ref).locator() if isinstance(ref, dict) else None
        )
    except state_ref.StateRefError:
        locator = None
    return {
        "journal_seq": event.get("journal_seq"),
        "event_kind": event.get("event_kind"),
        "state_ref": locator,
        "object": ref.get("object_id") if isinstance(ref, dict) else None,
        "revision": ref.get("revision") if isinstance(ref, dict) else None,
        "prior_revision": event.get("prior_revision"),
        "transition_label": event.get("transition_label"),
        "committed_at": event.get("committed_at"),
    }


# --------------------------------------------------------------------------- since


def load_since(document: Any) -> dict[str, Any]:
    """The ``persistable`` projection of a previous snapshot, checked. Raises SinceInvalid."""
    if isinstance(document, dict) and document.get("schema") == SNAPSHOT_SCHEMA:
        document = document.get("persistable")
    if not isinstance(document, dict) or document.get("schema") != PERSISTABLE_SCHEMA:
        raise SinceInvalid(f"SINCE_INVALID: not a {PERSISTABLE_SCHEMA} or {SNAPSHOT_SCHEMA}")
    listed, saved = document.get("scopes", []), document.get("cursors", [])
    if not isinstance(listed, list) or not isinstance(saved, list):
        raise SinceInvalid("SINCE_INVALID: scopes and cursors must be lists")
    scopes: list[dict[str, Any]] = []
    for row in listed:
        locator = row.get("state_ref") if isinstance(row, dict) else None
        try:
            if not isinstance(locator, str):
                raise state_ref.StateRefError("not a string")
            revision = state_ref.parse(locator)
        except state_ref.StateRefError as exc:
            raise SinceInvalid(f"SINCE_INVALID: a scope carries no State locator ({exc})") from exc
        scopes.append({"state_ref": locator, "revision": revision})
    cursors: dict[str, str] = {}
    for row in saved:
        if not (
            isinstance(row, dict)
            and isinstance(row.get("scope"), str)
            and isinstance(row.get("cursor"), str)
        ):
            raise SinceInvalid("SINCE_INVALID: a cursor row needs a scope and a cursor string")
        cursors[row["scope"]] = row["cursor"]
    return {"scopes": scopes, "cursors": cursors}


def _since_roots(since: Mapping[str, Any], pending: _Pending) -> list[tuple[str, str]]:
    """Queue the roots a previous snapshot names; return its scopes of no known kind."""
    direct: list[tuple[str, str]] = []
    for row in since["scopes"]:
        revision: state_ref.StateRevision = row["revision"]
        scope, object_id = revision.scope_ref, revision.object_id
        kind = record_kind(scope, object_id)
        if kind in {"campaign", "ledger", "lane"}:
            pending.add("campaign", scope.removeprefix(_CAMPAIGN_SCOPE_PREFIX), "previous_snapshot")
        elif kind == "session":
            pending.add("session", scope.removeprefix(SESSION_SCOPE_PREFIX), "previous_snapshot")
        elif kind == "reservations":
            pending.add("repo", scope.removeprefix(_REPO_SCOPE_PREFIX), "previous_snapshot")
        direct.append((scope, object_id))
    return direct


def _changed_since(walk: _Walk, since: Mapping[str, Any], port: backend.StatePort) -> list[dict]:
    changes: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for row in since["scopes"]:
        before: state_ref.StateRevision = row["revision"]
        key = (before.scope_ref, before.object_id)
        seen.add(key)
        now = walk.entries.get(key)
        if now is not None and (
            now["revision"] == before.revision and now["digest"] == before.state_digest
        ):
            continue
        change: dict[str, Any] = {
            "state_ref_before": row["state_ref"],
            "state_ref_now": now["state_ref"] if now else None,
        }
        if now is None:
            read = walk.reads.get(key)
            change["outcome"] = read.outcome if read else "NOT_READ"
            # State answering "no such object" for a revision it once held is a withdrawal,
            # a real observation, not a gap in the read.
            change["withdrawn"] = change["outcome"] == NOT_FOUND
        else:
            # Is the revision the last episode cited still the one State holds? A store that
            # was redeployed empty answers not_found or digest_mismatch here.
            change["before_resolution"] = state_ref.resolve(port, before).outcome.value
        changes.append(change)
    for key in sorted(walk.entries):
        if key not in seen:
            changes.append(
                {"state_ref_before": None, "state_ref_now": walk.entries[key]["state_ref"]}
            )
    return changes


# --------------------------------------------------------------------------- snapshot


def _unavailable(reasons: list[str], backend_line: str | None = None) -> dict[str, Any]:
    return {
        "schema": SNAPSHOT_SCHEMA,
        "status": STATE_UNAVAILABLE,
        "reasons": reasons,
        "backend": backend_line,
        "coverage": {"discovery": "none", "reason": "State was not read"},
        "roots": [],
        "scopes": [],
        "absent": [],
        "events": [],
        "changed_since_basis": "NOT_READ",
        "changed_since": [],
        "persistable": None,
        "authority_effect": "none",
    }


def _workspace_campaign(workspace: Path | None) -> str | None:
    if workspace is None:
        return None
    try:
        document = json.loads((workspace / LOCAL_CAMPAIGN_CACHE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    name = document.get("campaign") if isinstance(document, dict) else None
    return name if isinstance(name, str) and name else None


def snapshot(
    *,
    campaigns: Sequence[str] = (),
    sessions: Sequence[str] = (),
    repos: Sequence[str] = (),
    since: Any = None,
    workspace: Path | None = None,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], backend.StatePort] | None = None,
    max_scopes: int = MAX_SCOPES,
) -> dict[str, Any]:
    """The State snapshot document. Reads only; raises :class:`SinceInvalid` on a bad ``since``."""
    previous = load_since(since) if since is not None else None
    try:
        choice = backend.resolve_backend(env, port_factory)
    except Exception as exc:  # noqa: BLE001 - an unopened backend is unavailable, never a crash
        return _unavailable([f"{STATE_UNAVAILABLE}: {type(exc).__name__}"])
    if choice.store is None:
        return _unavailable([f"{STATE_UNAVAILABLE}: {choice.line}"], choice.line)
    port = ReadOnlyStatePort(choice.store.port)
    walk = _Walk(port, max_scopes)

    pending = _Pending()
    for name in campaigns:
        pending.add("campaign", name, "named")
    for name in sessions:
        pending.add("session", name, "named")
    for name in repos:
        pending.add("repo", name, "named")
    cached = _workspace_campaign(workspace)
    if cached:
        pending.add("campaign", cached, "workspace_cache")
    direct = _since_roots(previous, pending) if previous else []

    handlers = {"campaign": walk.campaign, "session": walk.session, "repo": walk.repo}
    index = 0
    while index < len(pending.queue):
        kind, name = pending.queue[index]
        index += 1
        handlers[kind](name, pending)
    for scope, object_id in direct:
        walk.get(scope, object_id)

    reasons = list(walk.reasons)
    absent = [
        {"scope": r.scope, "object": r.object_id, "outcome": r.outcome, "detail": r.detail}
        for r in walk.reads.values()
        if r.outcome != FOUND
    ]
    outcomes = {r.outcome for r in walk.reads.values()}
    if walk.reads and outcomes == {STATE_UNAVAILABLE}:
        details = sorted({r.detail for r in walk.reads.values()})
        return _unavailable(
            [f"{STATE_UNAVAILABLE}: every read failed ({', '.join(details)})"], choice.line
        )

    roots: list[dict[str, Any]] = []
    for kind, name in pending.queue:
        if kind == "campaign":
            key = (backend.campaign_scope(name), CAMPAIGN_OBJECT)
        elif kind == "session":
            key = (SESSION_SCOPE_PREFIX + name, SESSION_OBJECT)
        else:
            key = (backend.repo_scope(name), backend.RESERVATIONS_OBJECT)
        read = walk.reads.get(key)
        roots.append(
            {
                "kind": kind,
                "name": name,
                "source": pending.sources[(kind, name)],
                "outcome": read.outcome if read else "NOT_READ",
            }
        )
    named = [root for root in roots if root["source"] != "walk"]
    partial = False
    if not named:
        partial = True
        reasons.append("NO_ROOTS: name a campaign, session or repository; State has no root index")
    elif all(root["outcome"] == NOT_FOUND for root in named):
        partial = True
        reasons.append(
            f"{EMPTY_STORE_POSSIBLE}: every named root is not found. State may have been "
            "redeployed with an empty database, or the names are wrong; this is not evidence "
            "that no campaign is active"
        )
    for root in named:
        if root["outcome"] == NOT_FOUND:
            partial = True
            reasons.append(f"{NOT_FOUND}: {root['kind']} {root['name']}")
    for row in absent:
        if row["outcome"] in {FORBIDDEN, STATE_UNAVAILABLE}:
            partial = True
            reasons.append(f"{row['outcome']}: {row['scope']}|{row['object']} ({row['detail']})")
    if walk.bound_reached:
        partial = True
        reasons.append(
            f"SCOPE_BOUND_REACHED: more than {max_scopes} objects; the rest were not read"
        )

    events: list[dict[str, Any]] = []
    consumer = port.principal
    cited = (
        {
            (row["revision"].scope_ref, row["revision"].object_id): row["revision"].revision
            for row in previous["scopes"]
        }
        if previous
        else {}
    )
    event_scopes = sorted({key[0] for key in walk.entries})
    if event_scopes and consumer is None:
        partial = True
        reasons.append("EVENT_CONSUMER_UNRESOLVED: the port declares no principal; no journal read")
    elif consumer is not None:
        for scope in event_scopes:
            saved = previous["cursors"].get(scope) if previous else None
            page = read_events(port, scope, consumer, saved)
            if page["basis"] == "BASELINE":
                # No saved cursor: the read only finds the head to resume from. Listing the
                # scope's whole history as "changes" would invent a diff.
                page["event_count"] = len(page.pop("events"))
            else:
                # Only what moved past the revision the last snapshot cited is a change. An
                # event at or before it is history the caller already holds, whatever the
                # saved cursor's position was (a bounded earlier read leaves it short of the
                # head). An object the last snapshot cited and State no longer holds was
                # withdrawn (tombstoned): its events are kept, and changed_since reports it with
                # ``state_ref_now: null``. Only an object neither snapshot cites has no "now".
                kept: list[dict[str, Any]] = []
                earlier = uncited = 0
                for event in page["events"]:
                    key = (scope, str(event.get("object")))
                    revision = event.get("revision")
                    if key in cited:
                        if isinstance(revision, int) and revision > cited[key]:
                            kept.append(event)
                        else:
                            earlier += 1
                    elif key in walk.entries:
                        kept.append(event)
                    else:
                        uncited += 1
                page["events"], page["events_truncated"] = _bounded(kept)
                page["events_at_or_before_cited_revision"] = earlier
                page["events_of_uncited_objects"] = uncited
            if page["outcome"] != FOUND:
                partial = True
                reasons.append(f"EVENTS_{page['outcome']}: {scope} ({page.get('detail', '')})")
            if page["resync"]:
                reasons.append(
                    f"EVENTS_RESYNC_REQUIRED: {scope}: events were lost to retention; the "
                    "aggregates in this snapshot are the re-read"
                )
            if page["cursor_invalid"]:
                reasons.append(
                    f"EVENTS_CURSOR_INVALID: {scope}: State no longer accepts the saved cursor; "
                    "the journal was read again without it and the aggregates were re-read"
                )
            if page["coverage"] == "bounded":
                partial = True
                reasons.append(f"EVENTS_BOUNDED: {scope}: {page.get('detail', '')}")
            events.append(page)

    scopes = [walk.entries[key] for key in sorted(walk.entries)]
    persistable = {
        "schema": PERSISTABLE_SCHEMA,
        "tag": OBSERVATION_TAG,
        "scopes": [
            {
                "state_ref": entry["state_ref"],
                "scope": entry["scope"],
                "object": entry["object"],
                "revision": entry["revision"],
                "digest": entry["digest"],
            }
            for entry in scopes
            if entry["state_ref"] is not None
        ],
        "cursors": [
            {"scope": page["scope"], "cursor": page["cursor"]}
            for page in events
            if page.get("cursor")
        ],
        "coverage": "partial",
        "authority_effect": "none",
    }
    return {
        "schema": SNAPSHOT_SCHEMA,
        "status": "PARTIAL" if partial else "OK",
        "reasons": reasons,
        "backend": choice.line,
        "coverage": {"discovery": "partial", "reason": DISCOVERY_REASON},
        "roots": roots,
        "scopes": scopes,
        "absent": absent,
        "events": events,
        "changed_since_basis": "SINCE" if previous else "BASELINE",
        "changed_since": _changed_since(walk, previous, port) if previous else [],
        "persistable": persistable,
        "authority_effect": "none",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="planner_state.py")
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot", help="read-only State snapshot for the Planner")
    snap.add_argument("--campaign", action="append", default=[])
    snap.add_argument("--session", action="append", default=[])
    snap.add_argument("--repo", action="append", default=[])
    snap.add_argument("--since", type=Path, default=None)
    snap.add_argument("--workspace", type=Path, default=None)
    args = parser.parse_args(argv)
    since: Any = None
    try:
        if args.since is not None:
            since = json.loads(args.since.read_text(encoding="utf-8"))
        document = snapshot(
            campaigns=args.campaign,
            sessions=args.session,
            repos=args.repo,
            since=since,
            workspace=args.workspace,
        )
    except SinceInvalid as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc)}, sort_keys=True))
        return 1
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": f"UNREADABLE: {exc.__class__.__name__}"}))
        return 1
    except (TypeError, AttributeError, KeyError, IndexError) as exc:
        # An answer or input of an unexpected shape is a refusal, never a traceback.
        reason = f"MALFORMED_INPUT: {exc.__class__.__name__}"
        print(json.dumps({"status": "REFUSED", "reason": reason}))
        return 1
    print(json.dumps(document, indent=2, sort_keys=True))
    return {"OK": 0, STATE_UNAVAILABLE: 2}.get(document["status"], 3)


if __name__ == "__main__":
    sys.exit(main())
