#!/usr/bin/env python3
"""CTO campaign state in l9-state, behind an OFF-by-default switch (CTO-STATE-BACKEND).

Master M-ASN-CG-36 / M-ASN-CG-195. Operator, in the master session: "Now we need state to
close the persistence and continuity loop" and "Prepare the Cursor-Governance State consumer
concurrently, without making it an artificial prerequisite for Node qualification."

**Switch.** ``L9_CTO_STATE_BACKEND`` (``1``/``on``/``true``/``yes`` turns it on; anything
else, or unset, is off). Off, behaviour is exactly what it was before this module: the memory
``cto-state`` snapshot (``cto_memory_snapshot``), then the local ``.l9/cto-mode`` ledger. On,
State comes first, and the ``cto-state`` memory snapshot writes nothing (MEM-COMPLEMENTS-STATE;
founder, 2026-12-21: "Memory should complement state not be a backup of state"). Turning it
on needs no code change once State is live: the transport is the public Gate SDK's
``constellation_node_sdk.GateClient`` (locked in ``uv.lock``) configured from the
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
- An inbox is read with ``state.events`` as the reading session's own consumer principal.
  Events carry no payload, so at most two ``state.get`` follow for the whole page: the inbox
  before its first event and the inbox at its newest. The page is acknowledged with
  ``state.ack``. A read with no cursor resumes from that consumer's durable checkpoint.

**Never silent, and fail closed when on.** :func:`resolve_backend` names the backend in use and
why each earlier one was skipped, and ``cto_campaign.py tick`` prints it every tick
(``STATE_BACKEND ...``). With the switch on, State is the only authority: when it cannot be
reached the backend is ``unavailable``, every consequential command stops and reports
(:class:`StateUnavailable`, ``STATE_REQUIRED``), and nothing falls back to memory, the local
ledger or the GitHub registry comment. Those stay readable as caches and derived indexes; they
are never a second ownership authority. With the switch off, the order is what it always was.
The one thing allowed while State gives no answer is a launch State had already approved and
recorded (OIC-G1, ``cto_campaign._offline_launch``); the copy it is judged from and the journal
it is written to are kept here.

**Operation identity.** A ``state.create`` / ``state.transition`` carries an ``operation_id``
derived from the request itself, so an exact retry (same expected revision, same payload) is the
same operation and State replays its receipt; a changed world is a new operation. A mutation
whose outcome is unknown (the transport failed after the request left) is reconciled with
``state.operation.inspect`` and, when State holds no receipt, retried once under the same
``operation_id``; it is never re-sent as a new operation.
"""

from __future__ import annotations

import asyncio
import contextlib
import fcntl
import functools
import hashlib
import json
import os
import sys
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import ledger_history  # noqa: E402 - sibling module, pure stdlib

SWITCH_ENV = "L9_CTO_STATE_BACKEND"
TENANT_ENV = "L9_CTO_STATE_TENANT"
DEFAULT_TENANT = "quantum-l9"
#: Whether a live port names its caller by the node name ``state-binding.json`` gives the surface
#: it signs for. Off: the tenant is the caller too. A committed decision, never an environment
#: variable: a checkpoint and a claim belong to the name that made them.
OWN_NAME = False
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
    "session": "governance/cto-mode/state/schemas/session-aggregate.schema.json",
    "ledger": "governance/cto-mode/state/schemas/ledger-aggregate.schema.json",
    "reservations": "governance/cto-mode/state/schemas/reservations-aggregate.schema.json",
}
#: Cross-campaign path reservations: one record per repository (C3).
RESERVATIONS_OBJECT = "reservations"


def repo_scope(repo: str) -> str:
    return f"l9.cto.repo/{repo}"


#: The master ledger's own record in the campaign scope (CAMPAIGN-STATE-CONVERGENCE C1).
LEDGER_OBJECT = "ledger"
#: The retention contract State admits for this consumer. State's catalog admits a retention
#: policy only as a JSON object that declares the ref its catalog entry names, identified by the
#: sha256 of its bytes (l9-state ``src/l9_state/admission.py``), so it is its own document.
RETENTION_REF = "governance/cto-mode/state/retention-policy.json"

#: Conflict reason codes (l9-state ERRORS_AND_REASON_CODES.yaml, terminal status conflict).
CONFLICTS = frozenset(
    {"REVISION_CONFLICT", "STATE_DIGEST_CONFLICT", "CLAIM_REQUIRED", "CLAIM_STALE_FENCE"}
)


class StateUnavailable(RuntimeError):
    """State cannot be reached or is not installed.

    Switch on: the caller stops and reports (State is the only authority). Switch off: State is
    never contacted, so this is never raised.

    ``unreachable`` is true only when State gave no answer at all: the connection failed or
    timed out on a read, or this surface's Gate keys could not be bound. An answer that cannot
    be used (a refusal, a bad signature, a malformed reply), a mutation whose outcome is
    unknown and a missing or misconfigured client all leave it false. It is what an offline
    launch depends on (OIC-G1), so anything unrecognised is false.
    """

    def __init__(self, *args: object, unreachable: bool = False) -> None:
        super().__init__(*args)
        self.unreachable = unreachable


def _no_answer(exc: BaseException) -> bool:
    """Whether ``exc`` says the request got no answer (never: an answer we rejected)."""
    if isinstance(exc, (ConnectionError, TimeoutError)):  # GateTimeoutError is a TimeoutError
        return True
    try:
        from constellation_node_sdk.gate.errors import GateConnectionError  # noqa: PLC0415
    except ImportError:
        return False
    return isinstance(exc, GateConnectionError)


#: Gate answers that mean "the node behind me did not answer", not "no": a read is asked again.
_TRANSIENT_GATE_STATUSES = frozenset({502, 503, 504})
READ_RETRY_PAUSE_SECONDS = 0.5


def _transient_gate_answer(exc: BaseException) -> bool:
    """Whether Gate itself reported a passing upstream failure (never a refusal or a timeout)."""
    try:
        from constellation_node_sdk.gate.errors import GateHTTPError  # noqa: PLC0415
    except ImportError:
        return False
    return isinstance(exc, GateHTTPError) and exc.status_code in _TRANSIENT_GATE_STATUSES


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
    """A fresh operation id: one claim, renew, release or ack intent.

    These are per-holder intents (two holders claiming the same lane at the same revision are
    two operations), so their id is never derived from the request.
    """
    return f"cg-{uuid.uuid4().hex}"


def _content_op(action: str, request: Mapping[str, Any]) -> str:
    """The operation id of a create or transition: a digest of the request itself.

    An exact retry is byte-for-byte the same request, so it is the same operation and State
    returns the original receipt. A changed expected revision, digest, payload or fence is a
    different request and so a new operation.
    """
    body = {k: v for k, v in request.items() if k != "operation_id"}
    canonical = json.dumps(
        {"action": action, "request": body}, sort_keys=True, separators=(",", ":")
    )
    return "cg-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:40]


# --------------------------------------------------------------------------- port


class StatePort(Protocol):
    """One l9-state action: a request in the published request schema, the payload back."""

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]: ...


#: The v1.0 actions this consumer sends -> whether the action is a mutation. A mutation carries
#: its ``operation_id`` as the packet's idempotency key; a read carries none.
_CLIENT_ACTIONS: Mapping[str, bool] = {
    "state.create": True,
    "state.get": False,
    "state.transition": True,
    "state.claim": True,
    "state.renew": True,
    "state.release": True,
    "state.events": False,
    "state.ack": True,
    "state.operation.inspect": False,
}


@functools.lru_cache(maxsize=1)
def _wire() -> Mapping[str, tuple[Any, Any]]:
    """Action -> (request, answer) in State's published v1.0 shapes, plus ``failed`` (the problem).

    A request outside its shape is never sent. An answer outside its shape is an error the store
    reports as :class:`StateUnavailable`: it is never read as "no record" or as a commit.
    Built on first use, so importing this module needs no pydantic.
    """
    from typing import Annotated, ClassVar, Literal  # noqa: PLC0415

    from pydantic import (  # noqa: PLC0415
        BaseModel,
        ConfigDict,
        Field,
        create_model,
        model_validator,
    )

    class Shape(BaseModel):
        model_config = ConfigDict(extra="forbid", frozen=True)
        #: Fields whose null is a value; any other null is refused (v1.0 says none by absence).
        null_allowed: ClassVar[frozenset[str]] = frozenset()
        #: (field, its values, fields then required, fields then forbidden)
        rules: ClassVar[tuple[Any, ...]] = ()

        @model_validator(mode="before")
        @classmethod
        def _no_explicit_null(cls, value: Any) -> Any:
            if isinstance(value, dict):
                null = [k for k, v in value.items() if v is None and k not in cls.null_allowed]
                if null:
                    raise ValueError(f"explicit null: {null}")
            return value

        @model_validator(mode="after")
        def _dependent_fields(self) -> Any:
            for key, values, needed, forbidden in self.rules:
                if getattr(self, key) not in values:
                    continue
                missing = [name for name in needed if getattr(self, name) is None]
                extra = [name for name in forbidden if getattr(self, name) not in (None, ())]
                if missing or extra:
                    raise ValueError(f"{key}={getattr(self, key)}: lacks {missing}, has {extra}")
            return self

    class Fenced(Shape):
        @model_validator(mode="after")
        def _claim_and_fence_together(self) -> Any:
            if (getattr(self, "claim_id") is None) != (getattr(self, "fencing_token") is None):
                raise ValueError("claim_id and fencing_token go together")
            return self

    def text(limit: int, pattern: str | None = None) -> Any:
        return Annotated[str, Field(min_length=1, max_length=limit, pattern=pattern)]

    def whole(low: int, high: int | None = None) -> Any:
        return Annotated[int, Field(ge=low, le=high)]

    def shape(title: str, base: type[Shape] = Shape, **fields: Any) -> Any:
        """A shape of these fields; a tuple ``(type,)`` marks an optional one."""
        given: dict[str, Any] = {
            field: (kind[0] | None, None) if isinstance(kind, tuple) else (kind, ...)
            for field, kind in fields.items()
        }
        return create_model(title, __base__=base, contract_version=(Literal["1.0"], ...), **given)

    def ruled(*rules: Any, null_allowed: tuple[str, ...] = ()) -> type[Shape]:
        return type("Ruled", (Shape,), {"rules": rules, "null_allowed": frozenset(null_allowed)})

    name = text(200, r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    ref = text(512)
    digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    count, ordinal, ttl = whole(0), whole(1), whole(1, 3600)
    body = Annotated[dict[str, Any], Field(max_length=1000)]
    codes = Annotated[tuple[str, ...], Field(max_length=32)]
    target = {"object_id": name, "scope_ref": ref}
    held = {**target, "claim_id": name, "fencing_token": ordinal, "operation_id": name}
    reader = {"scope_ref": ref, "consumer_ref": ref}
    receipt = {
        "receipt_id": name,
        "operation_id": name,
        "request_digest": digest,
        "scope_ref": ref,
        "principal_ref": ref,
        "authorization_ref": ref,
        "issued_at": datetime,
        "reason_codes": codes,
    }

    state_ref = shape(
        "StateRef",
        **target,
        revision=count,
        state_digest=digest,
        schema_ref=ref,
        schema_digest=digest,
        lifecycle=Literal["active", "tombstoned", "erased"],
    )
    problem = shape(
        "Problem",
        status=Literal["failed"],
        code=name,
        retry_class=Literal[
            "no",
            "same_operation",
            "refresh_then_decide",
            "cold_resync",
            "later",
            "inspect_then_same_operation",
        ],
        operation_id=(name,),
        scope_ref=(ref,),
        current_state_ref=(state_ref,),
        reason_codes=codes,
    )
    written = shape(
        "WriteReceipt",
        ruled(("status", ("committed",), ("state_ref", "event_ref"), ())),
        **receipt,
        action=Literal["state.create", "state.transition", "state.tombstone", "state.restore"],
        status=Literal["committed", "conflict", "refused"],
        state_ref=(state_ref,),
        event_ref=(name,),
    )
    holder = ("claim_id", "fencing_token", "holder_ref")
    claimed = shape(
        "ClaimReceipt",
        ruled(
            ("status", ("claimed", "renewed"), (*holder, "expires_at"), ()),
            ("status", ("released",), (*holder, "released_at"), ()),
        ),
        **receipt,
        object_id=name,
        action=Literal["state.claim", "state.renew", "state.release"],
        status=Literal["claimed", "renewed", "released", "refused", "conflict"],
        claim_id=(name,),
        fencing_token=(ordinal,),
        holder_ref=(ref,),
        expires_at=(datetime,),
        released_at=(datetime,),
    )
    acknowledged = shape(
        "AckReceipt",
        ruled(("status", ("committed",), ("committed_cursor",), ())),
        **receipt,
        consumer_ref=ref,
        status=Literal["committed", "conflict", "refused"],
        committed_cursor=(ref,),
    )
    event: Any = shape(
        "Event",
        ruled(
            ("event_kind", ("transitioned", "restored"), ("transition_label",), ()),
            null_allowed=("prior_revision",),
        ),
        event_id=name,
        journal_seq=ordinal,
        event_kind=Literal["created", "transitioned", "tombstoned", "restored", "erased"],
        state_ref=state_ref,
        prior_revision=count | None,
        transition_label=(name,),
        operation_id=name,
        principal_ref=ref,
        committed_at=datetime,
        causation_ref=(ref,),
    )
    create = shape(
        "CreateRequest",
        **target,
        schema_ref=ref,
        schema_digest=digest,
        payload=body,
        operation_id=name,
        retention_policy_ref=ref,
        retention_policy_digest=digest,
    )
    transition = shape(
        "TransitionRequest",
        Fenced,
        **target,
        expected_revision=count,
        expected_state_digest=digest,
        expected_schema_ref=ref,
        expected_schema_digest=digest,
        payload=body,
        transition_label=name,
        operation_id=name,
        claim_id=(name,),
        fencing_token=(ordinal,),
    )
    claim = shape(
        "ClaimRequest", **target, expected_revision=count, operation_id=name, ttl_seconds=ttl
    )
    found = shape(
        "ReadResult",
        ruled(
            ("payload_status", ("present",), ("payload",), ()),
            ("payload_status", ("erased",), (), ("payload",)),
        ),
        state_ref=state_ref,
        payload_status=Literal["present", "erased"],
        payload=(body,),
        recorded_at=datetime,
        observed_at=datetime,
    )
    page = shape(
        "EventPage",
        ruled(
            ("coverage", ("complete", "bounded"), ("next_cursor",), ()),
            ("coverage", ("resync_required",), ("retained_from_seq",), ("events", "next_cursor")),
        ),
        **reader,
        events=Annotated[tuple[event, ...], Field(max_length=200)],
        next_cursor=(ref,),
        coverage=Literal["complete", "bounded", "resync_required"],
        retained_from_seq=(ordinal,),
        high_water_seq=count,
        observed_at=datetime,
    )
    inspected = shape(
        "InspectResult",
        ruled(("status", ("found",), ("request_digest", "receipt_schema_ref", "receipt"), ())),
        scope_ref=ref,
        operation_id=name,
        status=Literal["found", "not_found"],
        request_digest=(digest,),
        receipt_schema_ref=(ref,),
        receipt=(Annotated[dict[str, Any], Field(max_length=100)],),
    )
    return {
        "failed": (None, problem),
        "state.create": (create, written),
        "state.get": (shape("ReadRequest", **target, revision=(count,)), found),
        "state.transition": (transition, written),
        "state.claim": (claim, claimed),
        "state.renew": (shape("RenewRequest", **held, ttl_seconds=ttl), claimed),
        "state.release": (shape("ReleaseRequest", **held), claimed),
        "state.events": (
            shape("EventsRequest", **reader, cursor=(ref,), limit=whole(1, 200)),
            page,
        ),
        "state.ack": (shape("AckRequest", **reader, cursor=ref, operation_id=name), acknowledged),
        "state.operation.inspect": (
            shape("InspectRequest", scope_ref=ref, operation_id=name),
            inspected,
        ),
    }


#: Where this surface's Gate identity is declared (``gate_identity``).
STATE_BINDING = _ROOT / "ops" / "config" / "state-binding.json"


#: Which Gate a named caller speaks to: ``prod`` (the default) or ``staging``.
GATE_ENVIRONMENT_ENV = "L9_GATE_ENVIRONMENT"


def gate_environment(env: Mapping[str, str] | None = None) -> str:
    """The Gate a named caller uses. Any other word stops: a typo must not reach production."""
    source = os.environ if env is None else env
    name = source.get(GATE_ENVIRONMENT_ENV, "").strip().lower() or "prod"
    if name not in {"prod", "staging"}:
        raise StateUnavailable(f"{GATE_ENVIRONMENT_ENV} must be prod or staging")
    return name


def gate_client_overrides(
    env: Mapping[str, str] | None = None,
    *,
    caller: str | None = None,
    bind: Callable[[str], str | None] | None = None,
) -> dict[str, Any]:
    """The ``GateClientConfig`` overrides that make this agent surface a signed Gate caller.

    A platform that supplies ``GATE_URL`` keeps its own environment: no overrides.
    Otherwise the surface derived from host markers (``ops/memory/agent_identity.py``)
    selects its entry in ``state-binding.json`` ``gate_identity``, and its ed25519 private
    key and Gate's verifying key are bound from Infisical in-process; nothing is written
    to the environment. A surface with no entry, or a key that does not bind, is
    :class:`StateUnavailable`: the command stops and names what is missing.

    ``caller`` names a program that signs as itself, not as the surface it runs on: one
    ``gate_identity.callers`` entry, whichever agent started it. Only a named caller can speak
    to staging Gate (:func:`gate_environment`).
    """
    source = os.environ if env is None else env
    if source.get("GATE_URL", "").strip():
        return {}
    # The CTO CLIs put only ops/autonomy on sys.path; the identity resolver and the
    # credential binder live under the repository's ops package.
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from ops.memory.agent_identity import CURSOR, resolve_agent_id  # noqa: PLC0415

    identity = json.loads(STATE_BINDING.read_text(encoding="utf-8"))["gate_identity"]
    if caller is not None:
        if gate_environment(source) == "staging":
            identity = identity["staging"]
        surface = identity["callers"].get(caller)
        if surface is None:
            raise StateUnavailable(f"no Gate identity for caller {caller!r}")
        return _signed_overrides(identity, surface, bind)
    # Signing is least privilege, not attribution. resolve_agent_id lets a live Claude
    # runtime win over an inherited CURSOR_AGENT so memory names the real author; a key
    # must not follow that rule, or a Cursor-hosted process would sign as Claude Code.
    # Any Cursor host marker therefore selects the cursor surface (review F-2248-2).
    actor = CURSOR if source.get("CURSOR_AGENT", "").strip() else resolve_agent_id(source)
    surface = identity["surfaces"].get(actor)
    if surface is None:
        raise StateUnavailable(f"no Gate identity for surface {actor or 'unknown'!r}")
    return _signed_overrides(identity, surface, bind)


_NO_NODE_NAME = (
    "this caller has no node name in ops/config/state-binding.json gate_identity; "
    "State was not asked"
)


def _signed_overrides(
    identity: Mapping[str, Any],
    surface: Mapping[str, Any],
    bind: Callable[[str], str | None] | None,
) -> dict[str, Any]:
    if OWN_NAME and not surface.get("node"):
        raise StateUnavailable(_NO_NODE_NAME)
    if bind is None:
        secrets_dir = str(_ROOT / "ops" / "secrets")
        if secrets_dir not in sys.path:
            sys.path.insert(0, secrets_dir)
        import capability_bind  # noqa: PLC0415

        bind = capability_bind.bind
    private_key = bind(surface["private_key_vault_name"])
    gate_key = bind(identity["gate_verifying_key_vault_name"])
    missing = [
        name
        for name, value in (
            (surface["private_key_vault_name"], private_key),
            (identity["gate_verifying_key_vault_name"], gate_key),
        )
        if not value
    ]
    if missing:
        raise StateUnavailable(f"Gate identity not bound: {', '.join(missing)}", unreachable=True)
    algorithm = identity["signing_algorithm"]
    gate_key_id = identity["gate_verifying_key_id"]
    return {
        "gate_url": identity["gate_url"],
        "local_node": surface["node"],
        "signing_key": private_key,
        "signing_key_id": surface["key_id"],
        "signing_algorithm": algorithm,
        "require_signature": True,
        "verify_response_signatures": True,
        "verifying_keys": {gate_key_id: gate_key},
        "verifying_key_algorithms": {gate_key_id: algorithm},
    }


class GateStatePort:
    """The live port: the public Gate SDK (TransportPacket), configured by the platform.

    Imported only when the switch is on; an absent package or Gate configuration is
    :class:`StateUnavailable`, which stops the consequential command and is reported.
    """

    def __init__(self, tenant: str) -> None:
        try:
            from constellation_node_sdk import GateClient  # noqa: PLC0415
            from constellation_node_sdk.gate.config import (  # noqa: PLC0415
                get_gate_client_config_from_env,
            )

            self._shapes = _wire()
        except ImportError as exc:
            raise StateUnavailable(f"l9-state client not installed ({exc.name})") from exc
        try:
            overrides = gate_client_overrides()
            # A platform that supplies GATE_URL is not in the binding: it has no name there.
            if OWN_NAME and not overrides.get("local_node"):
                raise StateUnavailable(_NO_NODE_NAME)
            self._gate = GateClient(get_gate_client_config_from_env(**overrides))
        except StateUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - a Gate configuration gap is reported as unavailable
            raise StateUnavailable(f"Gate client not configured: {exc}") from exc
        # The principal State records and authorizes for this caller is tenant.actor, which
        # Gate binds to the verified key (R8). The SDK turns a string tenant into an actor of
        # the same name. State admits an inbox read or ack only as this principal
        # (consumer_ref == caller principal_ref), so readers default to it.
        self.principal: str = overrides["local_node"] if OWN_NAME else tenant
        self._tenant: str | dict[str, str] = tenant
        if OWN_NAME:
            callers = dict.fromkeys(("actor", "on_behalf_of", "originator"), self.principal)
            self._tenant = {**callers, "org_id": tenant}

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        asked, answered = self._shapes[action]
        sent = asked.model_validate(request).model_dump(mode="json", exclude_none=True)
        packet = asyncio.run(
            self._gate.execute(
                action=action,
                payload=sent,
                tenant=self._tenant,
                idempotency_key=sent["operation_id"] if _CLIENT_ACTIONS[action] else None,
            )
        )
        payload = dict(packet.payload)
        if payload.get("status") == "failed":
            answered = self._shapes["failed"][1]
        return dict(answered.model_validate(payload).model_dump(mode="json"))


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


def _at_or_after(event: Mapping[str, Any], since: datetime) -> bool:
    return datetime.fromisoformat(str(event["committed_at"]).replace("Z", "+00:00")) >= since


@dataclass(frozen=True)
class InboxPage:
    """One inbox read. ``first``: the page starts at the inbox's beginning (or is a resync)."""

    messages: list[dict[str, Any]]
    next_cursor: str | None
    coverage: str
    first: bool


@dataclass
class ScopeWrites:
    """The writes of one scope since a time; ``gap`` says what State did not show, if anything."""

    scope: str
    writers: dict[str, int] = field(default_factory=dict)
    objects: list[str] = field(default_factory=list)
    gap: str | None = None


class CtoStateStore:
    """Cursor-Governance's CTO record kinds over a :class:`StatePort`."""

    @property
    def principal(self) -> str | None:
        """The caller principal State authorizes this port as, when the port declares one."""
        value = getattr(self.port, "principal", None)
        return str(value) if value else None

    def __init__(self, port: StatePort) -> None:
        self.port = port

    def _observe(
        self, action: str, request: dict[str, Any], *, again: bool = True
    ) -> dict[str, Any]:
        """One read, asked once more after a passing 502/503/504 from Gate.

        A transport failure is :class:`StateUnavailable`. Only that answer is repeated: a
        timeout already spent the caller's budget, and a refusal or credential error would only
        be refused again.
        """
        try:
            return self.port.call(action, request)
        except StateUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - any transport failure means State was not read
            if again and _transient_gate_answer(exc):
                time.sleep(READ_RETRY_PAUSE_SECONDS)
                return self._observe(action, request, again=False)
            raise StateUnavailable(
                f"{action} {request.get('scope_ref')}: {exc}", unreachable=_no_answer(exc)
            ) from exc

    def _mutate(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        """One mutation, reconciled when its outcome is unknown.

        If the call fails in transport the request may or may not have committed. State is asked
        for the operation's receipt (``state.operation.inspect``): a receipt is the outcome; no
        receipt means it did not commit, and the same request (same ``operation_id``) is sent
        once more. Anything still unknown is :class:`StateUnavailable` naming the operation, and
        is never re-sent as a new operation.
        """
        try:
            return self.port.call(action, request)
        except StateUnavailable:
            raise
        except Exception as first:  # noqa: BLE001 - outcome unknown; reconcile, never guess
            operation_id = str(request["operation_id"])
            scope = str(request["scope_ref"])
            where = f"{action} {scope} operation_id={operation_id}"
            try:
                seen = self.port.call(
                    "state.operation.inspect",
                    {
                        "contract_version": CONTRACT_VERSION,
                        "scope_ref": scope,
                        "operation_id": operation_id,
                    },
                )
            except Exception as exc:  # noqa: BLE001 - still unknown
                raise StateUnavailable(
                    f"{where}: outcome unknown ({first}); inspect failed ({exc})"
                ) from exc
            if seen.get("status") == "found" and isinstance(seen.get("receipt"), dict):
                return dict(seen["receipt"])
            if seen.get("status") != "not_found":
                answered = seen.get("code") or seen.get("status")
                raise StateUnavailable(
                    f"{where}: outcome unknown ({first}); inspect answered {answered}"
                ) from first
            try:
                return self.port.call(action, request)
            except Exception as exc:  # noqa: BLE001 - the exact retry failed too
                raise StateUnavailable(
                    f"{where}: not committed ({first}); exact retry failed ({exc})"
                ) from exc

    def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
        """The current StateReadResult, or None when the object does not exist."""
        result = self._observe(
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
        expect_absent: bool = False,
    ) -> Outcome:
        """Create the aggregate, or transition it as a full replacement fenced on the last read.

        ``expect_absent``: the caller's own read found nothing and its payload was derived from
        that, so the write must be a create. A record someone created since is then State's
        ``OBJECT_ALREADY_EXISTS`` conflict, never a transition that overwrites it.
        """
        if expect_absent:
            found = None
        else:
            found = current if current is not None else self.read(scope, object_id)
        if found is None:
            created: dict[str, Any] = {
                "contract_version": CONTRACT_VERSION,
                "object_id": object_id,
                "scope_ref": scope,
                "schema_ref": SCHEMAS[kind],
                "schema_digest": schema_digest(kind),
                "payload": payload,
                "retention_policy_ref": RETENTION_REF,
                "retention_policy_digest": retention_digest(),
            }
            created["operation_id"] = _content_op("state.create", created)
            return _outcome(self._mutate("state.create", created))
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
        }
        if claim is not None:
            request["claim_id"] = claim["claim_id"]
            request["fencing_token"] = claim["fencing_token"]
        request["operation_id"] = _content_op("state.transition", request)
        return _outcome(self._mutate("state.transition", request))

    def claim(self, scope: str, object_id: str, *, ttl_seconds: int = 3600) -> Outcome:
        """Take the lane's claim; the receipt carries ``claim_id`` and ``fencing_token``."""
        found = self.read(scope, object_id)
        if found is None:
            return Outcome("problem", ("OBJECT_NOT_FOUND",))
        return _outcome(
            self._mutate(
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
            self._mutate(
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
            self._mutate(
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

        Returns ``(messages, next_cursor, coverage)``. Ack ``next_cursor`` with :meth:`ack` once
        the messages are handled; reading acknowledges nothing. ``coverage`` is State's own
        answer: ``bounded`` means more events follow this page. On ``resync_required`` it is
        ``resync`` and the whole inbox is returned (cold resume).

        At most three State calls, however many messages are unread. Events carry no payload and
        :meth:`deliver` only ever appends, so the inbox before the page's first event and the
        inbox at its newest event name every new message, in order. An inbox that lost a message
        in between is refused, because those two reads could not name what came and went.
        """
        page = self.inbox_page(session, consumer_ref, limit=limit)
        return page.messages, page.next_cursor, page.coverage

    def _events(
        self, scope: str, consumer_ref: str, limit: int, cursor: str | None = None
    ) -> dict[str, Any]:
        request = {
            "contract_version": CONTRACT_VERSION,
            "scope_ref": scope,
            "consumer_ref": consumer_ref,
            "limit": limit,
        }
        page = self._observe("state.events", {**request, "cursor": cursor} if cursor else request)
        if page.get("status") == "failed":
            raise StateUnavailable(f"state.events {scope}: {page.get('code')}")
        return page

    def inbox_page(self, session: str, consumer_ref: str, *, limit: int = 200) -> InboxPage:
        """:meth:`read_inbox`, and whether the page starts at the inbox's beginning.

        Such a page needs no read of an earlier inbox. With :data:`OWN_NAME` on, that call
        fetches a second page of events when the first is not complete.
        """
        scope = inbox_scope(session)
        page = self._events(scope, consumer_ref, limit)
        if page["coverage"] == "resync_required":
            current = self.read(scope, "inbox")
            whole = list((current or {}).get("payload", {}).get("messages") or [])
            return InboxPage(whole, None, "resync", first=True)
        starts = bool(page["events"]) and page["events"][0].get("prior_revision") is None
        if OWN_NAME and starts and page["coverage"] == "bounded":
            second = self._events(scope, consumer_ref, limit, page["next_cursor"])
            if second["events"]:  # a resync answer has none: the first page stands, not complete
                page = {**second, "events": [*page["events"], *second["events"]]}
        fresh: dict[Any, dict[str, Any]] = {}
        if page["events"]:
            first, newest = page["events"][0], page["events"][-1]["state_ref"]
            prior = first.get("prior_revision")
            older = (
                self._at(scope, first["state_ref"]["object_id"], prior)
                if prior is not None
                else None
            )
            latest = self._at(scope, newest["object_id"], newest["revision"])
            before = {m.get("id") for m in (older or {}).get("messages", [])}
            after = [dict(m) for m in (latest or {}).get("messages", [])]
            if latest is None or not before <= {m.get("id") for m in after}:
                raise StateUnavailable(
                    f"{scope}: revision {newest['revision']} no longer holds every message of "
                    "the revisions before it, so the unread ones cannot be named"
                )
            for message in after:
                if message.get("id") not in before:
                    fresh.setdefault(message.get("id"), message)
        return InboxPage(
            list(fresh.values()), page.get("next_cursor"), str(page["coverage"]), first=starts
        )

    def writes_since(self, scope: str, since: datetime, *, pages: int = 25) -> ScopeWrites:
        """Who wrote to ``scope`` since ``since``, from the caller and time of each event.

        Reads only. State starts at this caller's own checkpoint when it has one, and may have
        dropped its oldest events; ``gap`` then says that earlier writes may be missing.
        """
        found = ScopeWrites(scope)
        cursor: str | None = None
        for number in range(pages):
            page = self._events(scope, self.principal or DEFAULT_TENANT, 200, cursor)
            if page["coverage"] == "resync_required":
                found.gap = f"State shows events only from number {page['retained_from_seq']}"
                return found
            events = page["events"]
            if number == 0:
                begin = events[0] if events else None
                if begin is None and page["high_water_seq"]:
                    found.gap = "this caller acknowledged every event, so State shows none"
                elif begin and begin["journal_seq"] > 1 and _at_or_after(begin, since):
                    found.gap = f"State shows events only from number {begin['journal_seq']}"
            for event in events:
                found.objects.append(str(event["state_ref"]["object_id"]))
                if _at_or_after(event, since):
                    name = str(event["principal_ref"])
                    found.writers[name] = found.writers.get(name, 0) + 1
            cursor = page.get("next_cursor")
            if page["coverage"] == "complete":
                return found
        found.gap = f"more than {pages} pages of events; the newest are missing"
        return found

    def _at(self, scope: str, object_id: str, revision: int) -> dict[str, Any] | None:
        result = self._observe(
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
            self._mutate(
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


def ledger_aggregate(document: Mapping[str, Any], items: Mapping[str, str]) -> dict[str, Any]:
    """The master ledger's StateRecord payload: the l9.cto-campaign-ledger/v1 document unchanged
    and each item's markdown artifact, so a successor needs no workspace (C1)."""
    return {
        "kind": "cto.ledger",
        "grants_permission": False,
        "campaign": str(document["campaign"]),
        "ledger": json.loads(json.dumps(document)),
        "items": {str(k): str(v) for k, v in sorted(items.items())},
    }


def ledger_digest(document: Mapping[str, Any]) -> str:
    """The canonical digest the ledger has always been verified by (cto_campaign._ledger_digest)."""
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def read_ledger(
    store: CtoStateStore, campaign: str, *, cache: Path | None = None
) -> dict[str, Any] | None:
    """The ledger record's StateReadResult, or None when State holds no ledger for ``campaign``.

    Settled content lives in history records (``ledger_history``); ``payload`` is the whole
    ledger with that content put back. Then ``record`` is the payload as State stores it and
    ``parts`` its history, which :func:`write_ledger` needs. ``cache`` keeps history records on
    disk: they never change and are checked against the ledger's digest at every use.
    """
    found = store.read(campaign_scope(campaign), LEDGER_OBJECT)
    return found if found is None else _with_history(store, campaign, found, cache=cache)


def _with_history(
    store: CtoStateStore,
    campaign: str,
    found: Mapping[str, Any],
    *,
    cache: Path | None = None,
    known: Mapping[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    record = found.get("payload")
    index = ledger_history.index_of(record) if isinstance(record, dict) else []
    if not isinstance(record, dict) or not index:
        return dict(found)

    def part(entry: Mapping[str, Any]) -> dict[str, Any]:
        object_id = str(entry["object"])
        if known and object_id in known:
            return ledger_history.verified(entry, known[object_id])
        kept = cache / f"{object_id}.json" if cache else None
        if kept:
            with contextlib.suppress(OSError, ValueError):
                return ledger_history.verified(entry, json.loads(kept.read_text(encoding="utf-8")))
        read = store.read(campaign_scope(campaign), object_id)
        payload = ledger_history.verified(entry, (read or {}).get("payload"))
        if kept:
            with contextlib.suppress(OSError):
                kept.parent.mkdir(parents=True, exist_ok=True)
                partial = kept.with_name(f".{kept.name}.{os.getpid()}.tmp")
                partial.write_text(json.dumps(payload), encoding="utf-8")
                os.replace(partial, kept)
        return payload

    with ThreadPoolExecutor(max_workers=8) as pool:
        parts = list(pool.map(part, index))
    return {
        **found,
        "payload": ledger_history.merge(record, parts),
        "record": record,
        "parts": parts,
    }


def _write_history(store: CtoStateStore, scope: str, object_id: str, payload: Any) -> None:
    """Write one history record and read it back: only then may the ledger let go of it.

    The object id is the content's digest, so a record that already exists is an earlier,
    interrupted move of the same content, and the read-back proves it.
    """
    ledger_history.require_writable(payload, f"history record {object_id}")
    outcome = store.put(
        scope, object_id, "ledger", payload, label="ledger.history", expect_absent=True
    )
    if not outcome.committed and "OBJECT_ALREADY_EXISTS" not in outcome.reason_codes:
        codes = ",".join(outcome.reason_codes) or outcome.status
        raise ValueError(f"LEDGER_STATE_REFUSED: history record {object_id}: {codes}")
    back = store.read(scope, object_id)
    if back is None or back.get("payload") != payload:
        raise ValueError(f"LEDGER_COMMIT_FAILED: history record {object_id} does not read back")


def write_ledger(
    store: CtoStateStore,
    document: Mapping[str, Any],
    items: Mapping[str, str],
    *,
    current: Mapping[str, Any] | None,
    label: str,
    observed: Callable[[Mapping[str, Any]], None] = lambda _found: None,
) -> dict[str, Any]:
    """One conditional ledger transition, verified; returns the committed ``state_ref``.

    ``current`` is the read the change was computed from (None to create), so a concurrent
    writer is a ``LEDGER_CONFLICT``, never an overwrite. The write counts only when State
    commits it and a read-back of the committed revision carries the exact digest written
    (the State form of the old ``git show HEAD:ledger.json`` check). Raises ValueError with the
    named code on a conflict, a refusal or a failed read-back; :class:`StateUnavailable` when
    State cannot be reached (the caller stops; nothing is written elsewhere). ``observed`` is
    given the ledger record State last answered, once the write is known to stand.

    A ledger that has grown lets its settled content go to history records, each written and
    read back before the ledger's own transition. Stopped in between, or beaten by another
    writer, the ledger still holds all of it and lists no new record.
    """
    campaign = str(document["campaign"])
    scope = campaign_scope(campaign)
    before = dict(current) if current else None
    parts: list[dict[str, Any]] = before.pop("parts", []) if before else []
    if before and "record" in before:
        before["payload"] = before.pop("record")
    index = ledger_history.index_of(before["payload"]) if before else []
    payload, moved = ledger_history.split(ledger_aggregate(document, items), index, parts)
    ledger_history.require_writable(payload, "the ledger")
    for object_id, settled in moved:
        _write_history(store, scope, object_id, settled)
    known = {str(e["object"]): p for e, p in zip(index, parts, strict=True)} | dict(moved)

    def saw(found: Mapping[str, Any]) -> None:
        # The write stands. If another writer's history cannot be read now, there is only no
        # copy of this answer to keep.
        with contextlib.suppress(StateUnavailable, ledger_history.LedgerHistoryError):
            observed(_with_history(store, campaign, found, known=known))

    outcome = store.put(
        scope,
        LEDGER_OBJECT,
        "ledger",
        payload,
        label=label,
        current=before,
        expect_absent=before is None,
    )
    if outcome.status == "unchanged":
        if before:
            saw(before)
        return dict(outcome.state_ref or {})
    if not outcome.committed:
        codes = ",".join(outcome.reason_codes) or outcome.status
        if outcome.status == "conflict":
            raise ValueError(f"LEDGER_CONFLICT: {codes}")
        raise ValueError(f"LEDGER_STATE_REFUSED: {codes}")
    committed = dict(outcome.state_ref or {})
    back = store.read(scope, LEDGER_OBJECT)
    if back is None or not isinstance(back.get("payload"), dict):
        raise ValueError("LEDGER_COMMIT_FAILED: State read-back found no ledger")
    if back["state_ref"].get("revision") != committed.get("revision"):
        # A later revision already exists: State committed ours (the receipt says so) and a
        # successor revision was fenced on it; the receipt is the evidence.
        saw(back)
        return committed
    stored = back["payload"].get("ledger")
    if not isinstance(stored, dict) or ledger_digest(stored) != ledger_digest(payload["ledger"]):
        raise ValueError("LEDGER_COMMIT_FAILED: State read-back digest differs")
    saw(back)
    return dict(back["state_ref"])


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
        for item in p.get("prs") or []:
            # C6: a PR is stored as owner/name#n (older records: a bare number in the lane's repo).
            pr_repo, _, tail = str(item).rpartition("#")
            number = int(tail)
            key = f"{pr_repo or repo}#{number}"
            obs = (observations or {}).get(key) or {}
            prs.append({"number": number, "state": obs.get("state"), "head": obs.get("head")})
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
    """Keep what State granted, and the session of this workspace it was granted to."""
    import session_role  # noqa: PLC0415 - sibling module

    claims = load_held_claims(workspace)
    claims[_held_key(campaign, lane)] = {
        "claim_id": str(claim["claim_id"]),
        "fencing_token": int(claim["fencing_token"]),
        "expires_at": claim.get("expires_at"),
        "session": session_role.current_session_id() or claim.get("session"),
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


# --------------------------------------------------------------------------- offline launches

#: OIC-G1 (founder, 2026-12-24): the ledger as State last answered it, kept so that a launch
#: State already recorded can still go out while State cannot be reached. It is evidence of
#: what State said at one revision, never an authority: only ``cto_campaign``'s offline launch
#: check reads it, and any answer from State replaces or removes it.
LEDGER_COPY_REL = Path(".l9") / "cto-mode" / "ledger-copy.json"
LEDGER_COPY_SCHEMA = "l9.cto-ledger-copy/v1"
LEDGER_COPY_MAX_AGE_S = 3600
#: Every offline launch, one JSON line per event, written before the host call. Append-only.
OFFLINE_JOURNAL_REL = Path(".l9") / "cto-mode" / "offline-launches.jsonl"
OFFLINE_EVENTS = frozenset({"attempt", "result", "synced", "conflict", "resolved"})


class OfflineJournalError(RuntimeError):
    """The offline launch journal cannot be read, so what was launched is not known."""


def _copy_digest(copy: Mapping[str, Any]) -> str:
    return ledger_digest({k: v for k, v in copy.items() if k != "digest"})


def save_ledger_copy(workspace: Path, campaign: str, found: Mapping[str, Any]) -> None:
    """Keep ``found`` (a ledger StateReadResult) with its revision, digest, time and claims.

    A copy that cannot be written is removed: an older one must not stand in for this answer.
    """
    ref = found["state_ref"]
    copy: dict[str, Any] = {
        "schema": LEDGER_COPY_SCHEMA,
        "grants_permission": False,
        "campaign": campaign,
        "revision": ref["revision"],
        "state_digest": ref["state_digest"],
        "saved_at": time.time(),
        "ledger": found["payload"]["ledger"],
        "claims": held_lanes(workspace, campaign),
    }
    copy["digest"] = _copy_digest(copy)
    path = workspace / LEDGER_COPY_REL
    partial = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        partial.write_text(json.dumps(copy, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(partial, path)
    except OSError:
        partial.unlink(missing_ok=True)
        drop_ledger_copy(workspace)


def drop_ledger_copy(workspace: Path) -> None:
    (workspace / LEDGER_COPY_REL).unlink(missing_ok=True)


def load_ledger_copy(workspace: Path, campaign: str) -> tuple[dict[str, Any] | None, str]:
    """``(copy, "")`` when it may be relied on, else ``(None, why not)``."""
    try:
        copy = json.loads((workspace / LEDGER_COPY_REL).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "there is no copy of State's last ledger answer"
    except (OSError, ValueError):
        return None, "the copy of State's ledger is unreadable"
    if not isinstance(copy, dict) or copy.get("schema") != LEDGER_COPY_SCHEMA:
        return None, "the copy of State's ledger is unreadable"
    if copy.get("digest") != _copy_digest(copy):
        return None, "the copy of State's ledger does not match its digest"
    if copy.get("campaign") != campaign:
        return None, f"the copy of State's ledger is for campaign {copy.get('campaign')}"
    age = time.time() - float(copy["saved_at"])
    if not 0 <= age < LEDGER_COPY_MAX_AGE_S:
        return None, (
            f"the copy of State's ledger is {int(age)}s old (limit {LEDGER_COPY_MAX_AGE_S}s)"
        )
    return copy, ""


@contextlib.contextmanager
def offline_journal_lock(workspace: Path) -> Iterator[None]:
    """One reader-then-writer of the offline journal at a time, in this workspace."""
    path = workspace / OFFLINE_JOURNAL_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def journal_offline(workspace: Path, event: str, **fields: Any) -> None:
    """Append one event and flush it to disk before returning. Raises OSError if it did not."""
    line = json.dumps({"event": event, **fields}, sort_keys=True) + "\n"
    path = workspace / OFFLINE_JOURNAL_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())


def offline_launches(workspace: Path) -> list[dict[str, Any]]:
    """Every offline launch, oldest first, with its ``status`` and host ``session``.

    ``status`` is ``pending`` (State does not have it yet), ``synced``, ``conflict`` (State had
    moved on, so nothing was written) or ``resolved`` (a coordinator settled the conflict).
    """
    try:
        text = (workspace / OFFLINE_JOURNAL_REL).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        raise OfflineJournalError(f"{OFFLINE_JOURNAL_REL}: {exc}") from exc
    launches: dict[str, dict[str, Any]] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        try:
            entry = json.loads(line)
            event, launch_id = entry["event"], entry["launch"]
            if event not in OFFLINE_EVENTS:
                raise ValueError(event)
            if event == "attempt":
                launches[launch_id] = {**entry, "status": "pending", "session": None}
            elif event == "result":
                launches[launch_id].update(
                    session=entry["session"], confirmed_at_utc=entry["at_utc"]
                )
            else:
                launches[launch_id].update(status=event, detail=entry.get("detail"))
        except (KeyError, TypeError, ValueError) as exc:
            raise OfflineJournalError(f"{OFFLINE_JOURNAL_REL} line {number} is damaged") from exc
    return list(launches.values())


# --------------------------------------------------------------------------- backend

#: The backend name when the switch is on and State cannot be used.
UNAVAILABLE = "unavailable"


@dataclass
class BackendChoice:
    """The backend in use and why each earlier one in the order was skipped."""

    name: str
    skipped: list[tuple[str, str]] = field(default_factory=list)
    store: CtoStateStore | None = None
    #: Why State is unavailable, when it is (its ``unreachable`` says whether it answered).
    cause: StateUnavailable | None = None

    @property
    def line(self) -> str:
        why = "; ".join(f"{name}: {reason}" for name, reason in self.skipped)
        return f"STATE_BACKEND {self.name}" + (f" (skipped {why})" if why else "")

    @property
    def unavailable(self) -> bool:
        """The switch is on and State cannot be used: stop, report, no other authority."""
        return self.name == UNAVAILABLE

    def require(self) -> CtoStateStore | None:
        """The State store when it is the authority; None when the switch is off.

        Raises :class:`StateUnavailable` (``STATE_REQUIRED``) when the switch is on and State
        cannot be used, so a consequential command stops before it changes anything.
        """
        if self.unavailable:
            raise StateUnavailable(
                f"STATE_REQUIRED: {SWITCH_ENV} is on and State is the only authority; "
                f"{self.line}. Stopped; nothing was written to another store.",
                unreachable=self.cause is not None and self.cause.unreachable,
            )
        return self.store


@functools.lru_cache(maxsize=4)
def _shared_port(tenant: str, _environment: str) -> StatePort:
    """One live port per process, tenant and environment.

    Opening a port binds two credentials and imports the client (about 2.5 s); the launch gate
    needs State twice for one decision. Only the connection is reused: every read still goes to
    State. The digest covers the whole environment, because that selects the Gate, the signing key
    and the host identity: any change opens a new port. A failure raises, so it is never
    remembered.
    """
    return open_live_port(tenant)


def open_live_port(tenant: str) -> StatePort:
    """The live port of the route ``state-binding.json`` ``agent_transport.route`` names.

    ``ops-mcp``: L9-Ops-MCP holds this surface's key and signs for it (``state_ops_port``).
    ``gate-sdk`` or absent: this process signs with the Gate SDK. Never one after the other.
    """
    import state_ops_port  # noqa: PLC0415 - imports this module

    if state_ops_port.agent_route() == state_ops_port.ROUTE_OPS_MCP:
        return state_ops_port.OpsMcpStatePort(tenant)
    return GateStatePort(tenant)


def _live_port(tenant: str) -> StatePort:
    environment = json.dumps(sorted(os.environ.items()))
    return _shared_port(tenant, hashlib.sha256(environment.encode("utf-8", "replace")).hexdigest())


def _state_first(
    source: Mapping[str, str],
    port_factory: Callable[[str], StatePort] | None,
    skipped: list[tuple[str, str]],
) -> tuple[CtoStateStore | None, StateUnavailable | None]:
    """The State store when the switch is on and State is reachable; else why, in ``skipped``."""
    if not switch_on(source):
        skipped.append(("state", f"off ({SWITCH_ENV} not set)"))
        return None, None
    tenant = str(source.get(TENANT_ENV) or DEFAULT_TENANT).strip() or DEFAULT_TENANT
    try:
        port = (port_factory or _live_port)(tenant)
    except StateUnavailable as exc:
        skipped.append(("state", f"unavailable: {exc}"))
        return None, exc
    return CtoStateStore(port), None


def resolve_backend(
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], StatePort] | None = None,
) -> BackendChoice:
    """Switch on: State or ``unavailable``. Switch off: memory, then local. Never silent."""
    source = os.environ if env is None else env
    skipped: list[tuple[str, str]] = []
    store, cause = _state_first(source, port_factory, skipped)
    if store is not None:
        return BackendChoice("state", skipped, store)
    if switch_on(source):
        return BackendChoice(UNAVAILABLE, skipped, cause=cause)
    if str(source.get(MEMORY_REMOTE_ENV) or "").strip():
        return BackendChoice("memory", skipped)
    skipped.append(("memory", f"no hosted memory door ({MEMORY_REMOTE_ENV} not set)"))
    return BackendChoice("local", skipped)


def resolve_claims_backend(
    env: Mapping[str, str] | None = None,
    port_factory: Callable[[str], StatePort] | None = None,
) -> BackendChoice:
    """Lane claims. Switch on: State or ``unavailable``. Switch off: the registry comment.

    The same switch and the same report as :func:`resolve_backend`. With the switch on the
    GitHub registry comment is only the derived cross-campaign index written after a State
    claim; it is never where a claim is taken when State cannot be reached.
    """
    source = os.environ if env is None else env
    skipped: list[tuple[str, str]] = []
    store, cause = _state_first(source, port_factory, skipped)
    if store is not None:
        return BackendChoice("state", skipped, store)
    if switch_on(source):
        return BackendChoice(UNAVAILABLE, skipped, cause=cause)
    return BackendChoice("github", skipped)


def sync_campaign(
    choice: BackendChoice,
    campaign: Mapping[str, Any],
    decisions: Mapping[str, Any],
    observations: Mapping[str, Mapping[str, Any]] | None = None,
    held: Mapping[str, Mapping[str, Any]] | None = None,
    label: str = "tick",
    lanes: bool = True,
) -> list[str]:
    """Write the campaign and lane aggregates when State is the backend; report every outcome.

    A conflict is reported, never forced. State becoming unreachable part-way raises
    :class:`StateUnavailable`: the caller stops and reports, and no other store takes over.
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
    # ``lanes=False`` writes the campaign aggregate only: a ledger command between ticks has no
    # lane observations, and must not replace what the last tick observed.
    lane_payloads = lane_aggregates(campaign, observations) if lanes else {}
    targets += [
        (lane_object(lane), "lane", payload) for lane, payload in sorted(lane_payloads.items())
    ]
    lane_by_object = {lane_object(lane): lane for lane in lane_payloads}
    for object_id, kind, payload in targets:
        if kind == "lane":
            current = store.read(scope, object_id)
            kept = (current or {}).get("payload") or {}
            if isinstance(kept, dict) and "claim" in kept:
                payload = {**payload, "claim": kept["claim"]}
            claim = (held or {}).get(lane_by_object[object_id])
            outcome = store.put(
                scope, object_id, kind, payload, label=label, claim=claim, current=current
            )
        else:
            outcome = store.put(scope, object_id, kind, payload, label=label)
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
    """What ``tick`` prints and returns: the backend line and any State outcome lines.

    Raises :class:`StateUnavailable` when the switch is on and State cannot be used.
    """
    choice = resolve_backend(env, port_factory)
    choice.require()
    lines = [choice.line, *sync_campaign(choice, campaign, decisions, observations, held)]
    return {"backend": choice.name, "skipped": dict(choice.skipped), "lines": lines}
