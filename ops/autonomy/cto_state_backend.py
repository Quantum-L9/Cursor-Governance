#!/usr/bin/env python3
"""CTO campaign state in l9-state, behind an OFF-by-default switch (CTO-STATE-BACKEND).

Master M-ASN-CG-36 / M-ASN-CG-195. Operator, in the master session: "Now we need state to
close the persistence and continuity loop" and "Prepare the Cursor-Governance State consumer
concurrently, without making it an artificial prerequisite for Node qualification."

**Switch.** ``L9_CTO_STATE_BACKEND`` (``1``/``on``/``true``/``yes`` turns it on; anything
else, or unset, is off). Off, behaviour is exactly what it was before this module: the memory
``cto-state`` snapshot (``cto_memory_snapshot``), then the local ``.l9/cto-mode`` ledger. On,
State comes first. Turning it on needs no code change once State is live: the transport is
``l9_state.client.StateClient`` over ``constellation_node_sdk.GateClient`` configured from the
platform's own Gate environment (``GATE_URL`` and the rest of
``get_gate_client_config_from_env``); Cursor-Governance names no State URL and routes to no
peer. ``L9_CTO_STATE_TENANT`` names the tenant (default ``quantum-l9``).

**Meaning vs mechanics.** ``governance/cto-mode/state/consumer-contract.yaml`` is the meaning
Cursor-Governance owns (record kinds, StateKeys, schemas); l9-state owns the mechanics
(revisions, digests, fencing, journal, cursors). This module adds no State semantics: every
call is an existing v1.0 action, and every request is the JSON of l9-state's published request
schema (pinned for tests under ``tests/ops/autonomy/fixtures/l9_state_contract``).

- One aggregate StateRecord per campaign and per lane (scope ``l9.cto.campaign/<campaign>``),
  and one inbox aggregate per session (scope ``l9.cto.inbox/<session>``, one event scope per
  inbox). Decisions and pool members live in the campaign aggregate, messages in the receiving
  session's inbox; neither is ever its own ``state.create``.
- Every change is ``state.transition`` with ``expected_revision`` and ``expected_state_digest``
  from the last read and a full-replacement payload. A conflict (``REVISION_CONFLICT``,
  ``STATE_DIGEST_CONFLICT``, ``CLAIM_REQUIRED``, ``CLAIM_STALE_FENCE``) is reported, never
  forced: the next tick re-reads and re-derives.
- A lane's builder holds ``state.claim`` on its lane; its transitions carry ``claim_id`` and
  ``fencing_token``, and a stale holder is refused ``CLAIM_STALE_FENCE`` by State.
- An inbox is read with ``state.events`` as the reading session's own consumer principal; each
  event is followed by ``state.get`` (events carry no payload) and the page is acknowledged
  with ``state.ack``. A read with no cursor resumes from that consumer's durable checkpoint.

**Never silent.** :func:`resolve_backend` names the backend in use and why each earlier one was
skipped, and ``cto_campaign.py tick`` prints it every tick (``STATE_BACKEND ...``). A State
failure falls back to memory, then local, and says so.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

SWITCH_ENV = "L9_CTO_STATE_BACKEND"
TENANT_ENV = "L9_CTO_STATE_TENANT"
DEFAULT_TENANT = "quantum-l9"
MEMORY_REMOTE_ENV = "L9_MEMORY_REMOTE_URL"
_ON = frozenset({"1", "on", "true", "yes"})
CONTRACT_VERSION = "1.0"

_ROOT = Path(__file__).resolve().parents[2]
STATE_DIR = _ROOT / "governance" / "cto-mode" / "state"
CONTRACT_PATH = STATE_DIR / "consumer-contract.yaml"
SCHEMAS = {
    "campaign": "governance/cto-mode/state/schemas/campaign-aggregate.schema.json",
    "lane": "governance/cto-mode/state/schemas/lane-aggregate.schema.json",
    "inbox": "governance/cto-mode/state/schemas/inbox-aggregate.schema.json",
}
RETENTION_REF = "governance/cto-mode/state/consumer-contract.yaml#retention"

#: Conflict reason codes (l9-state ERRORS_AND_REASON_CODES.yaml, terminal status conflict).
CONFLICTS = frozenset(
    {"REVISION_CONFLICT", "STATE_DIGEST_CONFLICT", "CLAIM_REQUIRED", "CLAIM_STALE_FENCE"}
)


class StateUnavailable(RuntimeError):
    """State cannot be reached or is not installed: the caller falls back."""


def switch_on(env: Mapping[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    return str(source.get(SWITCH_ENV, "")).strip().lower() in _ON


def _digest_file(rel: str) -> str:
    return hashlib.sha256((_ROOT / rel.partition("#")[0]).read_bytes()).hexdigest()


def schema_digest(kind: str) -> str:
    return _digest_file(SCHEMAS[kind])


def retention_digest() -> str:
    return _digest_file(RETENTION_REF)


def campaign_scope(campaign: str) -> str:
    return f"l9.cto.campaign/{campaign}"


def inbox_scope(session: str) -> str:
    return f"l9.cto.inbox/{session}"


def lane_object(lane: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "._:-" else "-" for ch in lane)
    return f"lane.{safe}"[:200]


def _op() -> str:
    return f"cg-{uuid.uuid4().hex}"


# --------------------------------------------------------------------------- port


class StatePort(Protocol):
    """One l9-state action: a request in the published request schema, the payload back."""

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]: ...


#: Action -> (StateClient method, request model) of l9-state's published client.
_CLIENT_ACTIONS: Mapping[str, tuple[str, str]] = {
    "state.create": ("create", "StateCreateRequest"),
    "state.get": ("get", "StateReadRequest"),
    "state.transition": ("transition", "StateTransitionRequest"),
    "state.claim": ("claim", "StateClaimRequest"),
    "state.renew": ("renew", "StateRenewRequest"),
    "state.release": ("release", "StateReleaseRequest"),
    "state.events": ("events", "StateEventReadRequest"),
    "state.ack": ("acknowledge", "StateAckRequest"),
}


class GateStatePort:
    """The live port: ``StateClient`` over Gate (TransportPacket), configured by the platform.

    Imported only when the switch is on; an absent package or Gate configuration is
    :class:`StateUnavailable`, so the caller falls back instead of failing.
    """

    def __init__(self, tenant: str) -> None:
        try:
            from constellation_node_sdk import GateClient  # noqa: PLC0415
            from constellation_node_sdk.gate.config import (  # noqa: PLC0415
                get_gate_client_config_from_env,
            )
            from l9_state import models  # noqa: PLC0415
            from l9_state.client import StateClient  # noqa: PLC0415
        except ImportError as exc:
            raise StateUnavailable(f"l9-state client not installed ({exc.name})") from exc
        try:
            gate = GateClient(get_gate_client_config_from_env())
        except Exception as exc:  # noqa: BLE001 - a Gate configuration gap is a fallback
            raise StateUnavailable(f"Gate client not configured: {exc}") from exc
        self._client = StateClient(gate)
        self._models = models
        self._tenant = tenant

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        method, model = _CLIENT_ACTIONS[action]
        typed = getattr(self._models, model).model_validate(request)
        result = asyncio.run(getattr(self._client, method)(typed, tenant=self._tenant))
        return dict(result.model_dump(mode="json"))


# --------------------------------------------------------------------------- store


@dataclass
class Outcome:
    """What State said about one mutation (``committed`` | ``conflict`` | ``refused``)."""

    status: str
    reason_codes: tuple[str, ...] = ()
    state_ref: dict[str, Any] | None = None
    detail: dict[str, Any] = field(default_factory=dict)

    @property
    def committed(self) -> bool:
        return self.status in {"committed", "claimed", "renewed", "released"}


def _outcome(payload: Mapping[str, Any]) -> Outcome:
    if payload.get("status") == "failed":  # StateProblem
        return Outcome("problem", (str(payload.get("code")),), None, dict(payload))
    return Outcome(
        str(payload.get("status")),
        tuple(str(code) for code in payload.get("reason_codes") or ()),
        payload.get("state_ref"),
        dict(payload),
    )


class CtoStateStore:
    """Cursor-Governance's CTO record kinds over a :class:`StatePort`."""

    def __init__(self, port: StatePort) -> None:
        self.port = port

    def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
        """The current StateReadResult, or None when the object does not exist."""
        result = self.port.call(
            "state.get",
            {"contract_version": CONTRACT_VERSION, "object_id": object_id, "scope_ref": scope},
        )
        if result.get("status") == "failed":
            if result.get("code") == "OBJECT_NOT_FOUND":
                return None
            raise StateUnavailable(f"state.get {scope}/{object_id}: {result.get('code')}")
        return result

    def put(
        self,
        scope: str,
        object_id: str,
        kind: str,
        payload: dict[str, Any],
        *,
        label: str,
        claim: Mapping[str, Any] | None = None,
        current: Mapping[str, Any] | None = None,
    ) -> Outcome:
        """Create the aggregate, or transition it as a full replacement fenced on the last read."""
        found = current if current is not None else self.read(scope, object_id)
        if found is None:
            return _outcome(
                self.port.call(
                    "state.create",
                    {
                        "contract_version": CONTRACT_VERSION,
                        "object_id": object_id,
                        "scope_ref": scope,
                        "schema_ref": SCHEMAS[kind],
                        "schema_digest": schema_digest(kind),
                        "payload": payload,
                        "operation_id": _op(),
                        "retention_policy_ref": RETENTION_REF,
                        "retention_policy_digest": retention_digest(),
                    },
                )
            )
        ref = found["state_ref"]
        if found.get("payload") == payload:
            return Outcome("unchanged", (), ref)
        request: dict[str, Any] = {
            "contract_version": CONTRACT_VERSION,
            "object_id": object_id,
            "scope_ref": scope,
            "expected_revision": ref["revision"],
            "expected_state_digest": ref["state_digest"],
            "expected_schema_ref": SCHEMAS[kind],
            "expected_schema_digest": schema_digest(kind),
            "payload": payload,
            "transition_label": label,
            "operation_id": _op(),
        }
        if claim is not None:
            request["claim_id"] = claim["claim_id"]
            request["fencing_token"] = claim["fencing_token"]
        return _outcome(self.port.call("state.transition", request))

    def claim(self, scope: str, object_id: str, *, ttl_seconds: int = 3600) -> Outcome:
        """Take the lane's claim; the receipt carries ``claim_id`` and ``fencing_token``."""
        found = self.read(scope, object_id)
        if found is None:
            return Outcome("problem", ("OBJECT_NOT_FOUND",))
        return _outcome(
            self.port.call(
                "state.claim",
                {
                    "contract_version": CONTRACT_VERSION,
                    "object_id": object_id,
                    "scope_ref": scope,
                    "expected_revision": found["state_ref"]["revision"],
                    "operation_id": _op(),
                    "ttl_seconds": ttl_seconds,
                },
            )
        )

    def renew(
        self, scope: str, object_id: str, claim: Mapping[str, Any], *, ttl_seconds: int = 3600
    ) -> Outcome:
        """Renew the exact current claim; ``fencing_token`` is unchanged, the expiry moves."""
        return _outcome(
            self.port.call(
                "state.renew",
                {
                    "contract_version": CONTRACT_VERSION,
                    "claim_id": claim["claim_id"],
                    "object_id": object_id,
                    "scope_ref": scope,
                    "fencing_token": claim["fencing_token"],
                    "operation_id": _op(),
                    "ttl_seconds": ttl_seconds,
                },
            )
        )

    def release(self, scope: str, object_id: str, claim: Mapping[str, Any]) -> Outcome:
        return _outcome(
            self.port.call(
                "state.release",
                {
                    "contract_version": CONTRACT_VERSION,
                    "claim_id": claim["claim_id"],
                    "object_id": object_id,
                    "scope_ref": scope,
                    "fencing_token": claim["fencing_token"],
                    "operation_id": _op(),
                },
            )
        )

    # ----------------------------------------------------------------- inbox

    def deliver(self, session: str, message: Mapping[str, Any]) -> Outcome:
        """Append ``message`` to ``session``'s inbox aggregate (once per message id)."""
        scope = inbox_scope(session)
        found = self.read(scope, "inbox")
        payload: dict[str, Any] = (
            dict(found["payload"])
            if found and found.get("payload")
            else {"kind": "cto.inbox", "grants_permission": False, "session": session}
        )
        messages = [dict(m) for m in list(payload.get("messages") or [])]
        if any(m.get("id") == message.get("id") for m in messages):
            return Outcome("unchanged", (), (found or {}).get("state_ref"))
        payload["messages"] = [*messages, dict(message)]
        return self.put(scope, "inbox", "inbox", payload, label="send-record", current=found)

    def read_inbox(
        self, session: str, consumer_ref: str, *, limit: int = 200
    ) -> tuple[list[dict[str, Any]], str | None, str]:
        """New inbox messages since ``consumer_ref``'s durable checkpoint.

        Returns ``(messages, next_cursor, coverage)``. Each event is followed by ``state.get``
        of its revision (events carry no payload); the messages are those added since the
        event's prior revision. Ack ``next_cursor`` with :meth:`ack` once they are handled.
        ``coverage == "resync_required"`` returns the whole inbox (cold resume).
        """
        scope = inbox_scope(session)
        page = self.port.call(
            "state.events",
            {
                "contract_version": CONTRACT_VERSION,
                "scope_ref": scope,
                "consumer_ref": consumer_ref,
                "limit": limit,
            },
        )
        if page.get("status") == "failed":
            raise StateUnavailable(f"state.events {scope}: {page.get('code')}")
        if page["coverage"] == "resync_required":
            current = self.read(scope, "inbox")
            return list((current or {}).get("payload", {}).get("messages") or []), None, "resync"
        seen: set[str] = set()
        fresh: list[dict[str, Any]] = []
        for event in page["events"]:
            ref = event["state_ref"]
            prior = event.get("prior_revision")
            before = (
                {
                    m.get("id")
                    for m in (self._at(scope, ref["object_id"], prior) or {}).get("messages", [])
                }
                if prior is not None
                else set()
            )
            for message in (self._at(scope, ref["object_id"], ref["revision"]) or {}).get(
                "messages", []
            ):
                if message.get("id") not in before and message.get("id") not in seen:
                    seen.add(str(message.get("id")))
                    fresh.append(dict(message))
        return fresh, page.get("next_cursor"), str(page["coverage"])

    def _at(self, scope: str, object_id: str, revision: int) -> dict[str, Any] | None:
        result = self.port.call(
            "state.get",
            {
                "contract_version": CONTRACT_VERSION,
                "object_id": object_id,
                "scope_ref": scope,
                "revision": revision,
            },
        )
        if result.get("status") == "failed":
            raise StateUnavailable(f"state.get {scope}/{object_id}@{revision}: {result['code']}")
        return result.get("payload")

    def ack(self, session: str, consumer_ref: str, cursor: str) -> Outcome:
        return _outcome(
            self.port.call(
                "state.ack",
                {
                    "contract_version": CONTRACT_VERSION,
                    "scope_ref": inbox_scope(session),
                    "consumer_ref": consumer_ref,
                    "cursor": cursor,
                    "operation_id": _op(),
                },
            )
        )


# --------------------------------------------------------------------------- aggregates


def campaign_aggregate(campaign: Mapping[str, Any], decisions: Mapping[str, Any]) -> dict[str, Any]:
    """The campaign's StateRecord payload: the whole local ledger, field for field.

    ``campaign`` is the campaign.json document (l9.cto-campaign/v1) and ``decisions`` the
    decisions.json document (l9.cto-decisions/v1). Carrying both verbatim is what makes the
    round trip lossless (PR audit F04): a successor restores them unchanged with
    :func:`restore_ledger` and resumes with ``decide ask``/``answer``, ``_answer_text`` and
    ``brief_block`` exactly as the original CTO would.
    """
    return {
        "kind": "cto.campaign",
        "grants_permission": False,
        "campaign": str(campaign["campaign"]),
        "campaign_record": json.loads(json.dumps(campaign)),
        "decisions_record": json.loads(json.dumps(decisions)),
    }


def restore_ledger(store: CtoStateStore, campaign: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The campaign.json and decisions.json documents a successor resumes from, read from State.

    Raises :class:`StateUnavailable` when State holds no aggregate for ``campaign``.
    """
    found = store.read(campaign_scope(campaign), "campaign")
    if found is None or not found.get("payload"):
        raise StateUnavailable(f"State holds no campaign aggregate for {campaign}")
    payload = found["payload"]
    return dict(payload["campaign_record"]), dict(payload["decisions_record"])


def lane_aggregates(
    campaign: Mapping[str, Any], observations: Mapping[str, Mapping[str, Any]] | None = None
) -> dict[str, dict[str, Any]]:
    """``{lane: payload}`` for every pool member that holds a lane."""
    repos = list(campaign.get("repos") or [])
    single = repos[0] if len(repos) == 1 else None
    out: dict[str, dict[str, Any]] = {}
    for p in campaign.get("pool") or []:
        lane = p.get("lane")
        if not lane:
            continue
        repo = p.get("repo") or single
        prs = []
        for number in p.get("prs") or []:
            obs = (observations or {}).get(f"{repo}#{int(number)}") or {}
            prs.append({"number": int(number), "state": obs.get("state"), "head": obs.get("head")})
        state = str(p.get("state") or "unknown")
        blocker = None
        if state == "blocked":
            blocker = {"what": f"lane {lane} is blocked", "owner": str(p.get("session") or "")}
        elif state == "question":
            owner = str(campaign["cto_session"])
            blocker = {"what": f"lane {lane} asked a question", "owner": owner}
        if blocker and not blocker["owner"]:
            blocker["owner"] = "unknown"
        out[str(lane)] = {
            "kind": "cto.lane",
            "grants_permission": False,
            "campaign": str(campaign["campaign"]),
            "lane": str(lane),
            "builder": {"agent": str(p.get("agent")), "session": str(p.get("session") or "")},
            "state": state,
            "repo": repo,
            "prs": prs,
            "blocker": blocker,
        }
    return out


# --------------------------------------------------------------------------- held claims

#: The State claims this workspace holds, by ``<campaign>/<lane>`` (CTO-CLAIMS-STATE). State is
#: the authority on every claim; this file only remembers the ``claim_id`` and ``fencing_token``
#: a later renew, release or fenced transition must present. It is a cache: losing it loses no
#: claim, and the next ``state.claim`` after expiry takes a higher fence.
HELD_CLAIMS_REL = Path(".l9") / "cto-mode" / "state-claims.json"
HELD_CLAIMS_SCHEMA = "l9.cto-state-claims/v1"


def _held_key(campaign: str, lane: str) -> str:
    return f"{campaign}/{lane}"


def load_held_claims(workspace: Path) -> dict[str, dict[str, Any]]:
    path = workspace / HELD_CLAIMS_REL
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(doc, dict) or doc.get("schema") != HELD_CLAIMS_SCHEMA:
        return {}
    claims = doc.get("claims")
    return {str(k): dict(v) for k, v in claims.items()} if isinstance(claims, dict) else {}


def save_held_claims(workspace: Path, claims: Mapping[str, Mapping[str, Any]]) -> None:
    path = workspace / HELD_CLAIMS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": HELD_CLAIMS_SCHEMA,
        "grants_permission": False,
        "claims": {k: dict(v) for k, v in sorted(claims.items())},
    }
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def held_claim(workspace: Path, campaign: str, lane: str) -> dict[str, Any] | None:
    return load_held_claims(workspace).get(_held_key(campaign, lane))


def remember_claim(workspace: Path, campaign: str, lane: str, claim: Mapping[str, Any]) -> None:
    claims = load_held_claims(workspace)
    claims[_held_key(campaign, lane)] = {
        "claim_id": str(claim["claim_id"]),
        "fencing_token": int(claim["fencing_token"]),
        "expires_at": claim.get("expires_at"),
    }
    save_held_claims(workspace, claims)


def forget_claim(workspace: Path, campaign: str, lane: str) -> None:
    claims = load_held_claims(workspace)
    if claims.pop(_held_key(campaign, lane), None) is not None:
        save_held_claims(workspace, claims)


def held_lanes(workspace: Path, campaign: str) -> dict[str, dict[str, Any]]:
    """``{lane: claim}`` of every claim this workspace holds in ``campaign``."""
    prefix = f"{campaign}/"
    return {
        key.removeprefix(prefix): value
        for key, value in load_held_claims(workspace).items()
        if key.startswith(prefix)
    }


# --------------------------------------------------------------------------- backend


@dataclass
class BackendChoice:
    """The backend in use and why each earlier one in the order was skipped."""

    name: str
    skipped: list[tuple[str, str]] = field(default_factory=list)
    store: CtoStateStore | None = None

    @property
    def line(self) -> str:
        why = "; ".join(f"{name}: {reason}" for name, reason in self.skipped)
        return f"STATE_BACKEND {self.name}" + (f" (skipped {why})" if why else "")


def _state_first(
    source: Mapping[str, str],
    port_factory: Callable[[str], StatePort] | None,
    skipped: list[tuple[str, str]],
) -> CtoStateStore | None:
    """The State store when the switch is on and State is reachable; else why, in ``skipped``."""
    if not switch_on(source):
        skipped.append(("state", f"off ({SWITCH_ENV} not set)"))
        return None
    tenant = str(source.get(TENANT_ENV) or DEFAULT_TENANT).strip() or DEFAULT_TENANT
    try:
        port = (port_factory or GateStatePort)(tenant)
    except StateUnavailable as exc:
        skipped.append(("state", f"unavailable: {exc}"))
        return None
    return CtoStateStore(port)


def resolve_backend(
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], StatePort] | None = None,
) -> BackendChoice:
    """Fallback order State -> memory -> local; never silent about what was skipped."""
    source = os.environ if env is None else env
    skipped: list[tuple[str, str]] = []
    store = _state_first(source, port_factory, skipped)
    if store is not None:
        return BackendChoice("state", skipped, store)
    if str(source.get(MEMORY_REMOTE_ENV) or "").strip():
        return BackendChoice("memory", skipped)
    skipped.append(("memory", f"no hosted memory door ({MEMORY_REMOTE_ENV} not set)"))
    return BackendChoice("local", skipped)


def resolve_claims_backend(
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], StatePort] | None = None,
) -> BackendChoice:
    """Lane claims: State, then the GitHub registry comment (``cto_claims``'s store today).

    The same switch and the same report as :func:`resolve_backend`. Memory holds no claim, so
    the fallback after State is the registry comment the claims have always used.
    """
    source = os.environ if env is None else env
    skipped: list[tuple[str, str]] = []
    store = _state_first(source, port_factory, skipped)
    if store is not None:
        return BackendChoice("state", skipped, store)
    return BackendChoice("github", skipped)


def sync_campaign(
    choice: BackendChoice,
    campaign: Mapping[str, Any],
    decisions: Mapping[str, Any],
    observations: Mapping[str, Mapping[str, Any]] | None = None,
    held: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[str]:
    """Write the campaign and lane aggregates when State is the backend; report every outcome.

    A conflict or failure is reported and the backend line says State fell back for this tick.
    A lane's ``claim`` (written by ``cto_claims``) is carried over unchanged, and a lane this
    workspace holds a claim on (``held``, by lane) is written fenced with that claim.
    """
    if choice.store is None:
        return []
    store = choice.store
    scope = campaign_scope(str(campaign["campaign"]))
    lines: list[str] = []
    targets: list[tuple[str, str, dict[str, Any]]] = [
        ("campaign", "campaign", campaign_aggregate(campaign, decisions))
    ]
    targets += [
        (lane_object(lane), "lane", payload)
        for lane, payload in sorted(lane_aggregates(campaign, observations).items())
    ]
    lane_by_object = {lane_object(lane): lane for lane in lane_aggregates(campaign, observations)}
    for object_id, kind, payload in targets:
        try:
            if kind == "lane":
                current = store.read(scope, object_id)
                kept = (current or {}).get("payload") or {}
                if isinstance(kept, dict) and "claim" in kept:
                    payload = {**payload, "claim": kept["claim"]}
                claim = (held or {}).get(lane_by_object[object_id])
                outcome = store.put(
                    scope, object_id, kind, payload, label="tick", claim=claim, current=current
                )
            else:
                outcome = store.put(scope, object_id, kind, payload, label="tick")
        except StateUnavailable as exc:
            lines.append(f"STATE_FALLBACK {object_id}: {exc}; memory snapshot, then local")
            continue
        if outcome.committed or outcome.status == "unchanged":
            continue
        codes = ", ".join(outcome.reason_codes) or outcome.status
        lines.append(
            f"STATE_{outcome.status.upper()} {scope}/{object_id}: {codes}; "
            "not forced, re-read and re-derived next tick"
        )
    return lines


def tick_report(
    campaign: Mapping[str, Any],
    decisions: Mapping[str, Any],
    observations: Mapping[str, Mapping[str, Any]] | None = None,
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], StatePort] | None = None,
    held: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """What ``tick`` prints and returns: the backend line and any State outcome lines."""
    choice = resolve_backend(env, port_factory)
    lines = [choice.line, *sync_campaign(choice, campaign, decisions, observations, held)]
    return {"backend": choice.name, "skipped": dict(choice.skipped), "lines": lines}
