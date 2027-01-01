"""CTO-STATE-BACKEND: the CTO State consumer against l9-state's PUBLISHED contract.

Master M-ASN-CG-195 (operator: "Prepare the Cursor-Governance State consumer concurrently,
without making it an artificial prerequisite for Node qualification").

``tests/ops/autonomy/fixtures/l9_state_contract`` is l9-state's published v1.0 contract,
copied byte for byte at a pinned l9-state main commit (``SOURCE.json``; digests verified
below). ``PublishedContractState`` is an in-process double that implements the guards of the
pinned ``STATE_OPERATION_SEMANTICS.yaml`` that this consumer exercises. Every request the
consumer sends is validated against the pinned request schema, every answer the double gives
against the pinned response schema, and every reason code it returns must exist in the pinned
``ERRORS_AND_REASON_CODES.yaml``. So a consumer request that drifts from the published
contract fails here, and the double cannot answer anything the contract does not define.

Covered (the directive's list): expected-revision rejection, CLAIM_STALE_FENCE, inbox ack and
resume, and the fallback order with backend reporting (switch off by default).
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest
import yaml
from referencing import Registry, Resource

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402

PINNED = Path(__file__).resolve().parent / "fixtures" / "l9_state_contract"
SOURCE = json.loads((PINNED / "SOURCE.json").read_text(encoding="utf-8"))
SCHEMA_DIR = PINNED / "contracts" / "schemas"
SCHEMAS = {
    path.name.removesuffix(".schema.json"): json.loads(path.read_text(encoding="utf-8"))
    for path in SCHEMA_DIR.glob("*.schema.json")
}
REGISTRY = Registry().with_resources(
    (schema["$id"], Resource.from_contents(schema)) for schema in SCHEMAS.values()
)
REASON_CODES = yaml.safe_load(
    (PINNED / "contracts" / "ERRORS_AND_REASON_CODES.yaml").read_text(encoding="utf-8")
)
SEMANTICS = (PINNED / "contracts" / "STATE_OPERATION_SEMANTICS.yaml").read_text(encoding="utf-8")

REQUEST_SCHEMA = {
    "state.create": "StateCreateRequest",
    "state.get": "StateReadRequest",
    "state.transition": "StateTransitionRequest",
    "state.claim": "StateClaimRequest",
    "state.renew": "StateRenewRequest",
    "state.release": "StateReleaseRequest",
    "state.events": "StateEventReadRequest",
    "state.ack": "StateAckRequest",
}


def _validate(document: dict[str, Any], name: str) -> None:
    validator = jsonschema.Draft202012Validator(
        SCHEMAS[name], registry=REGISTRY, format_checker=jsonschema.FormatChecker()
    )
    validator.validate(document)


def _known_code(code: str) -> str:
    """Every code the double answers is one the pinned contract publishes."""
    published = set(REASON_CODES.get("terminal_receipt_recovery") or {}) | set(
        REASON_CODES.get("problem_codes") or {}
    )
    assert code in published, f"{code} is not a published l9-state reason code"
    return code


def _ts(at: datetime) -> str:
    return at.isoformat().replace("+00:00", "Z")


def _digest(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class PublishedContractState:
    """In-process l9-state double: the pinned v1.0 semantics this consumer exercises."""

    def __init__(self, principal: str = "cg-cto") -> None:
        self.principal = principal
        self.objects: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.claims: dict[tuple[str, str], dict[str, Any]] = {}
        self.fences: dict[tuple[str, str], int] = {}
        self.journal: dict[str, list[dict[str, Any]]] = {}
        self.checkpoints: dict[tuple[str, str], int] = {}
        self.now = datetime(2026, 12, 12, 3, 0, tzinfo=UTC)
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._n = 0

    # -- port -------------------------------------------------------------------------
    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        _validate(request, REQUEST_SCHEMA[action])  # the consumer speaks the published contract
        self.calls.append((action, request))
        self.now += timedelta(seconds=1)
        handler = getattr(self, "_" + action.removeprefix("state.").replace(".", "_"))
        answer, schema = handler(request)
        _validate(answer, schema)  # the double answers only what the contract defines
        return answer

    # -- helpers ----------------------------------------------------------------------
    def _id(self, prefix: str) -> str:
        self._n += 1
        return f"{prefix}-{self._n}"

    def _ref(self, key: tuple[str, str], record: dict[str, Any]) -> dict[str, Any]:
        return {
            "contract_version": "1.0",
            "object_id": key[1],
            "scope_ref": key[0],
            "revision": record["revision"],
            "state_digest": record["state_digest"],
            "schema_ref": record["schema_ref"],
            "schema_digest": record["schema_digest"],
            "lifecycle": "active",
        }

    def _receipt(self, action: str, request: dict[str, Any], status: str, codes, key=None):
        receipt: dict[str, Any] = {
            "contract_version": "1.0",
            "receipt_id": self._id("rcpt"),
            "action": action,
            "operation_id": request["operation_id"],
            "request_digest": _digest(request),
            "scope_ref": request["scope_ref"],
            "principal_ref": self.principal,
            "authorization_ref": "authz-test",
            "status": status,
            "issued_at": _ts(self.now),
            "reason_codes": [_known_code(c) for c in codes],
        }
        if status == "committed" and key is not None:
            record = self.objects[key][-1]
            receipt["state_ref"] = self._ref(key, record)
            receipt["event_ref"] = record["event_ref"]
        return receipt, "StateReceipt"

    def _problem(self, code: str, request: dict[str, Any]) -> tuple[dict[str, Any], str]:
        retry = (REASON_CODES.get("problem_codes") or {}).get(code, {}).get("retry_class", "no")
        return (
            {
                "contract_version": "1.0",
                "status": "failed",
                "code": _known_code(code),
                "retry_class": retry,
                "scope_ref": request["scope_ref"],
                "reason_codes": [code],
            },
            "StateProblem",
        )

    def _commit(self, key, payload, schema_ref, schema_digest, kind, label, op) -> None:
        history = self.objects.setdefault(key, [])
        revision = history[-1]["revision"] + 1 if history else 0
        event = {
            "contract_version": "1.0",
            "event_id": self._id("evt"),
            "journal_seq": 0,
            "event_kind": kind,
            "state_ref": None,
            "prior_revision": history[-1]["revision"] if history else None,
            "operation_id": op,
            "principal_ref": self.principal,
            "committed_at": _ts(self.now),
        }
        if label is not None:
            event["transition_label"] = label
        record = {
            "revision": revision,
            "payload": payload,
            "state_digest": _digest(payload),
            "schema_ref": schema_ref,
            "schema_digest": schema_digest,
            "event_ref": event["event_id"],
            "recorded_at": _ts(self.now),
        }
        history.append(record)
        journal = self.journal.setdefault(key[0], [])
        event["journal_seq"] = len(journal) + 1
        event["state_ref"] = self._ref(key, record)
        journal.append(event)

    # -- actions (guards cite STATE_OPERATION_SEMANTICS.yaml) -------------------------
    def _create(self, r):
        key = (r["scope_ref"], r["object_id"])
        if key in self.objects:  # StateKey absent, else conflict OBJECT_ALREADY_EXISTS
            return self._receipt("state.create", r, "conflict", ["OBJECT_ALREADY_EXISTS"])
        self._commit(
            key,
            r["payload"],
            r["schema_ref"],
            r["schema_digest"],
            "created",
            None,
            r["operation_id"],
        )
        return self._receipt("state.create", r, "committed", [], key)

    def _get(self, r):
        key = (r["scope_ref"], r["object_id"])
        history = self.objects.get(key)
        if not history:
            return self._problem("OBJECT_NOT_FOUND", r)
        record = history[-1] if r.get("revision") is None else history[r["revision"]]
        return (
            {
                "contract_version": "1.0",
                "state_ref": self._ref(key, record),
                "payload_status": "present",
                "payload": record["payload"],
                "recorded_at": record["recorded_at"],
                "observed_at": _ts(self.now),
            },
            "StateReadResult",
        )

    def _claim_guard(self, key, r) -> str | None:
        claim = self.claims.get(key)
        active = claim is not None and claim["expires"] > self.now
        if r.get("claim_id") is None:  # claimless_request
            return "CLAIM_REQUIRED" if active else None
        if claim is None:  # claimed_request
            return "CLAIM_NOT_FOUND"
        if claim["claim_id"] != r["claim_id"] or claim["fencing_token"] != r["fencing_token"]:
            return "CLAIM_STALE_FENCE"
        return None

    def _transition(self, r):
        key = (r["scope_ref"], r["object_id"])
        history = self.objects.get(key)
        if not history:
            return self._receipt("state.transition", r, "conflict", ["OBJECT_NOT_FOUND"])
        current = history[-1]
        if current["revision"] != r["expected_revision"]:
            return self._receipt("state.transition", r, "conflict", ["REVISION_CONFLICT"])
        if current["state_digest"] != r["expected_state_digest"]:
            return self._receipt("state.transition", r, "conflict", ["STATE_DIGEST_CONFLICT"])
        fence = self._claim_guard(key, r)
        if fence is not None:
            return self._receipt("state.transition", r, "conflict", [fence])
        self._commit(
            key,
            r["payload"],
            r["expected_schema_ref"],
            r["expected_schema_digest"],
            "transitioned",
            r["transition_label"],
            r["operation_id"],
        )
        return self._receipt("state.transition", r, "committed", [], key)

    def _claim_receipt(self, action, r, status, codes, claim=None):
        receipt: dict[str, Any] = {
            "contract_version": "1.0",
            "receipt_id": self._id("rcpt"),
            "action": action,
            "operation_id": r["operation_id"],
            "request_digest": _digest(r),
            "scope_ref": r["scope_ref"],
            "object_id": r["object_id"],
            "principal_ref": self.principal,
            "authorization_ref": "authz-test",
            "status": status,
            "issued_at": _ts(self.now),
            "reason_codes": [_known_code(c) for c in codes],
        }
        if claim is not None:
            receipt.update(
                claim_id=claim["claim_id"],
                fencing_token=claim["fencing_token"],
                holder_ref=self.principal,
            )
            if status == "released":
                receipt["released_at"] = _ts(self.now)
            else:
                receipt["expires_at"] = _ts(claim["expires"])
        return receipt, "StateClaimReceipt"

    def _claim(self, r):
        key = (r["scope_ref"], r["object_id"])
        history = self.objects.get(key)
        if not history:
            return self._claim_receipt("state.claim", r, "conflict", ["OBJECT_NOT_FOUND"])
        if history[-1]["revision"] != r["expected_revision"]:
            return self._claim_receipt("state.claim", r, "conflict", ["REVISION_CONFLICT"])
        claim = self.claims.get(key)
        if claim is not None and claim["expires"] > self.now:  # no active unexpired claim
            return self._claim_receipt("state.claim", r, "conflict", ["CLAIM_ACTIVE"])
        fence = self.fences.get(key, 0) + 1  # fencing_token: highest_fence + 1
        self.fences[key] = fence
        claim = {
            "claim_id": self._id("claim"),
            "fencing_token": fence,
            "expires": self.now + timedelta(seconds=r["ttl_seconds"]),
        }
        self.claims[key] = claim
        return self._claim_receipt("state.claim", r, "claimed", [], claim)

    def _holder_guard(self, key, r) -> str | None:
        """claim_holder_guard: lineage exists, then claim_guard.claimed_request in order."""
        if key not in self.fences:  # claim lineage exists, else CLAIM_NOT_FOUND
            return "CLAIM_NOT_FOUND"
        claim = self.claims.get(key)
        if claim is None:  # the current claim was released: claim active, else CLAIM_NOT_FOUND
            return "CLAIM_NOT_FOUND"
        if claim["claim_id"] != r["claim_id"] or claim["fencing_token"] != r["fencing_token"]:
            return "CLAIM_STALE_FENCE"
        if claim["expires"] <= self.now:  # claim unexpired at storage time, else CLAIM_EXPIRED
            return "CLAIM_EXPIRED"
        return None

    def _renew(self, r):
        key = (r["scope_ref"], r["object_id"])
        refused = self._holder_guard(key, r)
        if refused is not None:
            return self._claim_receipt("state.renew", r, "conflict", [refused])
        claim = self.claims[key]  # renewed: fencing_token unchanged, expires = now + ttl
        claim["expires"] = self.now + timedelta(seconds=r["ttl_seconds"])
        return self._claim_receipt("state.renew", r, "renewed", [], claim)

    def _release(self, r):
        key = (r["scope_ref"], r["object_id"])
        refused = self._holder_guard(key, r)
        if refused is not None:
            return self._claim_receipt("state.release", r, "conflict", [refused])
        claim = self.claims.pop(key)  # released, highest_fence unchanged
        return self._claim_receipt("state.release", r, "released", [], claim)

    def _cursor(self, scope: str, consumer: str, seq: int) -> str:
        return f"cur:{scope}:{consumer}:{seq}"

    def _events(self, r):
        scope, consumer = r["scope_ref"], r["consumer_ref"]
        if consumer != self.principal:  # base_policy_rule: consumer_ref must equal the principal
            return self._problem("SCOPE_FORBIDDEN", r)
        journal = self.journal.get(scope, [])
        if r.get("cursor"):
            after = int(r["cursor"].rpartition(":")[2])
        else:  # no cursor: resume from the consumer's durable checkpoint (C5)
            after = self.checkpoints.get((scope, consumer), 0)
        events = [e for e in journal if e["journal_seq"] > after][: r["limit"]]
        last = events[-1]["journal_seq"] if events else after
        high = journal[-1]["journal_seq"] if journal else 0
        page = {
            "contract_version": "1.0",
            "scope_ref": scope,
            "consumer_ref": consumer,
            "events": events,
            "next_cursor": self._cursor(scope, consumer, last),
            "coverage": "complete" if last >= high else "bounded",
            "high_water_seq": high,
            "observed_at": _ts(self.now),
        }
        return page, "StateEventPage"

    def _ack(self, r):
        scope, consumer = r["scope_ref"], r["consumer_ref"]
        if consumer != self.principal:  # base_policy_rule: consumer_ref must equal the principal
            return self._problem("SCOPE_FORBIDDEN", r)
        prefix = f"cur:{scope}:{consumer}:"
        if not r["cursor"].startswith(prefix):
            return self._problem("CURSOR_CONSUMER_MISMATCH", r)
        seq = int(r["cursor"].removeprefix(prefix))
        if seq < self.checkpoints.get((scope, consumer), 0):
            return self._problem("ACK_REGRESSION", r)
        self.checkpoints[(scope, consumer)] = seq
        return (
            {
                "contract_version": "1.0",
                "receipt_id": self._id("rcpt"),
                "operation_id": r["operation_id"],
                "request_digest": _digest(r),
                "scope_ref": scope,
                "consumer_ref": consumer,
                "principal_ref": self.principal,
                "authorization_ref": "authz-test",
                "status": "committed",
                "committed_cursor": r["cursor"],
                "issued_at": _ts(self.now),
                "reason_codes": [],
            },
            "StateAckReceipt",
        )


CAMPAIGN = {
    "schema": "l9.cto-campaign/v1",
    "grants_permission": False,
    "campaign": "c1",
    "cto_session": "session_cto",
    "repos": ["Quantum-L9/Cursor-Governance"],
    "pool": [
        {"agent": "a", "session": "session_a", "lane": "L1", "state": "working", "prs": [7]},
    ],
    "train": None,
    "checkin": {"cadence_min": 10, "last_tick_at": None, "last_digest": None},
    "updated_at": "2026-12-12T01:00:00Z",
}


def _ledger(*decisions: dict[str, Any]) -> dict[str, Any]:
    """A decisions.json document (l9.cto-decisions/v1)."""
    return {"schema": "l9.cto-decisions/v1", "grants_permission": False, "decisions": [*decisions]}


DECISION = {
    "id": "D1",
    "asked_at": "2026-12-12T01:00:00Z",
    "question": "Ship it?",
    "options": [{"key": "A", "text": "yes"}],
    "recommended": "A",
    "state": "answered",
    "answer": "A",
    "answered_at": "2026-12-12T01:05:00Z",
    "supersedes": None,
}


@pytest.fixture
def state() -> PublishedContractState:
    return PublishedContractState()


@pytest.fixture
def store(state: PublishedContractState) -> backend.CtoStateStore:
    return backend.CtoStateStore(state)


# ------------------------------------------------------------------ the pin itself


def test_the_pinned_contract_is_byte_identical_to_its_source_commit() -> None:
    assert SOURCE["repository"] == "Quantum-L9/l9-state"
    assert len(SOURCE["commit"]) == 40
    for rel, digest in SOURCE["files"].items():
        assert hashlib.sha256((PINNED / rel).read_bytes()).hexdigest() == digest, rel
    on_disk = {p.relative_to(PINNED).as_posix() for p in (PINNED / "contracts").rglob("*.*")}
    assert on_disk == set(SOURCE["files"])


def test_the_double_implements_the_published_guards_it_claims() -> None:
    """Each guard the double applies is written in the pinned semantics."""
    for guard in (
        "{conflict: REVISION_CONFLICT}",
        "{conflict: STATE_DIGEST_CONFLICT}",
        "{conflict: CLAIM_STALE_FENCE}",
        "{conflict: CLAIM_REQUIRED}",
        "{conflict: CLAIM_ACTIVE}",
        "{conflict: CLAIM_EXPIRED}",
        "{guard: claim lineage exists, else: {conflict: CLAIM_NOT_FOUND}}",
        "{outcome: renewed, fencing_token: unchanged",
        "fencing_token: highest_fence + 1",
        "{outcome: committed, revision: 0}",
        "{problem: ACK_REGRESSION",
        "brand_new_consumer",
        "consumer_ref must equal\n    the principal (else SCOPE_FORBIDDEN)",
    ):
        assert guard in SEMANTICS, guard


# ------------------------------------------------------------------ aggregates


def test_aggregates_are_valid_payloads_of_the_consumer_schemas() -> None:
    campaign = backend.campaign_aggregate(CAMPAIGN, _ledger(DECISION))
    jsonschema.validate(campaign, json.loads((REPO_ROOT / backend.SCHEMAS["campaign"]).read_text()))
    (lane,) = backend.lane_aggregates(CAMPAIGN).values()
    jsonschema.validate(lane, json.loads((REPO_ROOT / backend.SCHEMAS["lane"]).read_text()))


def test_a_campaign_is_created_then_transitioned_as_a_full_replacement(
    store: backend.CtoStateStore, state: PublishedContractState
) -> None:
    scope = backend.campaign_scope("c1")
    payload = backend.campaign_aggregate(CAMPAIGN, _ledger())
    assert store.put(scope, "campaign", "campaign", payload, label="tick").status == "committed"
    assert state.objects[(scope, "campaign")][-1]["revision"] == 0
    changed = backend.campaign_aggregate(CAMPAIGN, _ledger(DECISION))
    assert store.put(scope, "campaign", "campaign", changed, label="tick").committed
    assert state.objects[(scope, "campaign")][-1]["revision"] == 1
    assert state.objects[(scope, "campaign")][-1]["payload"] == changed
    # An unchanged payload sends no transition at all.
    before = len(state.calls)
    assert store.put(scope, "campaign", "campaign", changed, label="tick").status == "unchanged"
    assert [a for a, _ in state.calls[before:]] == ["state.get"]


# ------------------------------------------------------------------ expected revision


def test_a_stale_expected_revision_is_rejected_and_nothing_is_overwritten(
    store: backend.CtoStateStore, state: PublishedContractState
) -> None:
    scope = backend.campaign_scope("c1")
    first = backend.campaign_aggregate(CAMPAIGN, _ledger())
    store.put(scope, "campaign", "campaign", first, label="tick")
    stale = store.read(scope, "campaign")  # this writer's last read: revision 0
    other = backend.campaign_aggregate(CAMPAIGN, _ledger(DECISION))
    assert store.put(scope, "campaign", "campaign", other, label="other-writer").committed
    mine = backend.campaign_aggregate({**CAMPAIGN, "cto_session": "session_late"}, _ledger())
    outcome = store.put(scope, "campaign", "campaign", mine, label="tick", current=stale)
    assert outcome.status == "conflict"
    assert outcome.reason_codes == ("REVISION_CONFLICT",)
    assert state.objects[(scope, "campaign")][-1]["payload"] == other  # never forced


# ------------------------------------------------------------------ claim fencing


def test_a_stale_fence_is_refused_claim_stale_fence(
    store: backend.CtoStateStore, state: PublishedContractState
) -> None:
    scope, lane = backend.campaign_scope("c1"), backend.lane_object("L1")
    (payload,) = backend.lane_aggregates(CAMPAIGN).values()
    store.put(scope, lane, "lane", payload, label="pool-set")
    first = store.claim(scope, lane)
    assert first.status == "claimed" and first.detail["fencing_token"] == 1
    assert store.release(scope, lane, first.detail).status == "released"
    second = store.claim(scope, lane)
    assert second.detail["fencing_token"] == 2  # monotonic per StateKey
    working = {**payload, "state": "ready-to-merge"}
    stale = store.put(scope, lane, "lane", working, label="pool-set", claim=first.detail)
    assert stale.status == "conflict" and stale.reason_codes == ("CLAIM_STALE_FENCE",)
    fresh = store.put(scope, lane, "lane", working, label="pool-set", claim=second.detail)
    assert fresh.committed


def test_a_claimless_write_to_a_claimed_lane_is_claim_required(
    store: backend.CtoStateStore,
) -> None:
    scope, lane = backend.campaign_scope("c1"), backend.lane_object("L1")
    (payload,) = backend.lane_aggregates(CAMPAIGN).values()
    store.put(scope, lane, "lane", payload, label="pool-set")
    assert store.claim(scope, lane).status == "claimed"
    outcome = store.put(scope, lane, "lane", {**payload, "state": "idle"}, label="tick")
    assert outcome.reason_codes == ("CLAIM_REQUIRED",)


# ------------------------------------------------------------------ inbox ack / resume


def _message(mid: str) -> dict[str, Any]:
    return {
        "id": mid,
        "kind": "DIRECTIVE",
        "from": "session_cto",
        "campaign": "c1",
        "pr": None,
        "sent_at": "2026-12-12T03:00:00Z",
    }


def test_inbox_read_gets_each_event_then_acks_and_resumes_from_the_checkpoint(
    store: backend.CtoStateStore, state: PublishedContractState
) -> None:
    consumer = store.principal
    store.deliver("session_a", _message("M-1"))
    store.deliver("session_a", _message("M-2"))
    messages, cursor, coverage = store.read_inbox("session_a", consumer)
    assert [m["id"] for m in messages] == ["M-1", "M-2"]
    assert coverage == "complete" and cursor
    # Events carry no payload: every event was followed by a state.get of its revision.
    gets = [r for a, r in state.calls if a == "state.get" and r.get("revision") is not None]
    assert gets
    assert store.ack("session_a", consumer, cursor).status == "committed"
    # Same consumer principal, no cursor: resumes after the checkpoint, nothing new.
    again, _, _ = store.read_inbox("session_a", consumer)
    assert again == []
    store.deliver("session_a", _message("M-3"))
    resumed, cursor3, _ = store.read_inbox("session_a", consumer)
    assert [m["id"] for m in resumed] == ["M-3"]
    assert store.ack("session_a", consumer, cursor3).status == "committed"
    # A delivered message is never a second state.create.
    creates = [r for a, r in state.calls if a == "state.create"]
    assert len(creates) == 1 and creates[0]["object_id"] == "inbox"


def test_an_ack_behind_the_checkpoint_is_refused(store: backend.CtoStateStore) -> None:
    consumer = store.principal
    store.deliver("session_a", _message("M-1"))
    _, first, _ = store.read_inbox("session_a", consumer)
    store.ack("session_a", consumer, first)
    store.deliver("session_a", _message("M-2"))
    _, second, _ = store.read_inbox("session_a", consumer)
    store.ack("session_a", consumer, second)
    assert store.ack("session_a", consumer, first).reason_codes == ("ACK_REGRESSION",)


# ------------------------------------------------------------------ switch + fallback


def test_the_switch_is_off_by_default() -> None:
    assert backend.switch_on({}) is False
    assert backend.switch_on({backend.SWITCH_ENV: "0"}) is False
    for value in ("1", "on", "TRUE", "yes"):
        assert backend.switch_on({backend.SWITCH_ENV: value}) is True


def test_switch_off_is_todays_order_memory_then_local_and_says_so() -> None:
    def never(_: str) -> backend.StatePort:  # pragma: no cover - must not be built when off
        raise AssertionError("State must not be contacted with the switch off")

    memory = backend.resolve_backend({backend.MEMORY_REMOTE_ENV: "https://m.invalid"}, never)
    assert memory.name == "memory"
    assert memory.line == "STATE_BACKEND memory (skipped state: off (L9_CTO_STATE_BACKEND not set))"
    local = backend.resolve_backend({}, never)
    assert local.name == "local"
    assert "state: off" in local.line and "memory: no hosted memory door" in local.line


def test_switch_on_uses_state_first(state: PublishedContractState) -> None:
    choice = backend.resolve_backend({backend.SWITCH_ENV: "1"}, lambda tenant: state)
    assert choice.name == "state" and choice.line == "STATE_BACKEND state"
    report = backend.tick_report(
        {**CAMPAIGN}, _ledger(DECISION), env={backend.SWITCH_ENV: "1"}, port_factory=lambda t: state
    )
    assert report["backend"] == "state" and report["lines"] == ["STATE_BACKEND state"]
    scope = backend.campaign_scope("c1")
    assert (scope, "campaign") in state.objects and (scope, "lane.L1") in state.objects


def test_switch_on_without_the_state_client_is_unavailable_and_stops(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Switch on, the Gate SDK not installed: no memory or local fallback; the command stops."""
    monkeypatch.setitem(sys.modules, "constellation_node_sdk", None)
    env = {backend.SWITCH_ENV: "on", backend.MEMORY_REMOTE_ENV: "https://m.invalid"}
    choice = backend.resolve_backend(env)
    assert choice.name == "unavailable" and choice.unavailable and choice.store is None
    assert "state: unavailable: l9-state client not installed" in choice.line
    assert "memory" not in choice.line and "local" not in choice.line
    with pytest.raises(backend.StateUnavailable, match="STATE_REQUIRED"):
        choice.require()
    with pytest.raises(backend.StateUnavailable, match="STATE_REQUIRED"):
        backend.tick_report(CAMPAIGN, _ledger(), env=env)


class _Flaky:
    """A port over the contract double whose transport can fail before or after a commit.

    It answers ``state.operation.inspect`` from the receipts of the mutations it carried, the
    way l9-state answers it from its durable receipts.
    """

    def __init__(self, inner: PublishedContractState) -> None:
        self.inner = inner
        self.receipts: dict[str, dict[str, Any]] = {}
        self.sent: list[tuple[str, str]] = []
        self.lose_reply = 0  # commit, then fail the transport
        self.drop_request = 0  # fail the transport before State sees the request
        self.down = False

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if self.down:
            raise ConnectionError("gate unreachable")
        if action == "state.operation.inspect":
            receipt = self.receipts.get(request["operation_id"])
            return {"status": "found", "receipt": receipt} if receipt else {"status": "not_found"}
        operation_id = request.get("operation_id")
        if operation_id is not None:
            self.sent.append((action, operation_id))
            if self.drop_request:
                self.drop_request -= 1
                raise ConnectionError("reset before send")
            if operation_id in self.receipts:  # exact retry: the original receipt
                return self.receipts[operation_id]
        answer = self.inner.call(action, request)
        if operation_id is not None:
            self.receipts[operation_id] = answer
            if self.lose_reply:
                self.lose_reply -= 1
                raise ConnectionError("reset after send")
        return answer


def test_an_exact_retry_is_the_same_operation_and_a_changed_world_is_a_new_one(
    state: PublishedContractState,
) -> None:
    port = _Flaky(state)
    store = backend.CtoStateStore(port)
    scope = backend.campaign_scope("c1")
    first = {"contract_version": "1.0", "scope_ref": scope, "object_id": "campaign", "payload": 1}
    assert backend._content_op("state.create", first) == backend._content_op(
        "state.create", {**first, "operation_id": "ignored"}
    )
    assert backend._content_op("state.create", first) != backend._content_op(
        "state.create", {**first, "payload": 2}
    )
    payload = backend.campaign_aggregate(CAMPAIGN, _ledger())
    assert store.put(scope, "campaign", "campaign", payload, label="tick").committed
    before = store.read(scope, "campaign")
    moved = {**payload, "updated_at": "2026-12-12T09:00:00Z"}
    assert store.put(scope, "campaign", "campaign", moved, label="tick", current=before).committed
    again = {**payload, "updated_at": "2026-12-12T10:00:00Z"}
    assert store.put(scope, "campaign", "campaign", again, label="tick").committed
    transitions = [op for action, op in port.sent if action == "state.transition"]
    assert len(set(transitions)) == 2  # a changed world is a new operation


def test_an_unknown_outcome_is_reconciled_by_inspect_and_never_duplicated(
    state: PublishedContractState,
) -> None:
    port = _Flaky(state)
    store = backend.CtoStateStore(port)
    scope = backend.campaign_scope("c1")
    payload = backend.campaign_aggregate(CAMPAIGN, _ledger())
    port.lose_reply = 1  # State committed; the reply was lost
    assert store.put(scope, "campaign", "campaign", payload, label="tick").committed
    assert len(state.objects[(scope, "campaign")]) == 1  # one revision, not two
    assert [action for action, _ in port.sent] == ["state.create"]  # inspected, not re-sent

    port.drop_request = 1  # State never saw it: the same operation is sent once more
    moved = {**payload, "updated_at": "2026-12-12T09:00:00Z"}
    assert store.put(scope, "campaign", "campaign", moved, label="tick").committed
    transitions = [op for action, op in port.sent if action == "state.transition"]
    assert len(transitions) == 2 and len(set(transitions)) == 1  # exact retry, same id
    assert len(state.objects[(scope, "campaign")]) == 2


def test_state_lost_part_way_stops_the_sync_and_names_the_operation(
    state: PublishedContractState,
) -> None:
    port = _Flaky(state)
    env = {backend.SWITCH_ENV: "1"}
    backend.tick_report(CAMPAIGN, _ledger(), env=env, port_factory=lambda t: port)
    port.down = True
    moved = {**CAMPAIGN, "updated_at": "2026-12-12T09:00:00Z"}
    with pytest.raises(backend.StateUnavailable, match="state.get"):
        backend.tick_report(moved, _ledger(), env=env, port_factory=lambda t: port)
    store = backend.CtoStateStore(port)
    port.down = False
    port.drop_request = 2  # the request and its one exact retry both fail
    scope = backend.campaign_scope("c1")
    with pytest.raises(backend.StateUnavailable, match="operation_id=cg-.*exact retry failed"):
        store.put(
            scope, "campaign", "campaign", backend.campaign_aggregate(moved, _ledger()), label="t"
        )


class _GateAnswers:
    """A port whose reads raise the queued errors first, then reach the contract double."""

    def __init__(self, inner: PublishedContractState, *errors: Exception) -> None:
        self.inner, self.errors, self.calls = inner, [*errors], 0

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return self.inner.call(action, request)


def _gate_http(status: int) -> Exception:
    errors = pytest.importorskip("constellation_node_sdk.gate.errors")
    return errors.GateHTTPError(f"Gate returned {status}", status_code=status)


@pytest.mark.parametrize("status", [502, 503, 504])
def test_a_read_is_asked_again_after_a_passing_gate_failure(
    state: PublishedContractState, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    monkeypatch.setattr(backend, "READ_RETRY_PAUSE_SECONDS", 0)
    scope = backend.campaign_scope("c1")
    payload = backend.campaign_aggregate(CAMPAIGN, _ledger())
    backend.CtoStateStore(state).put(scope, "campaign", "campaign", payload, label="tick")
    port = _GateAnswers(state, _gate_http(status))
    found = backend.CtoStateStore(port).read(scope, "campaign")
    assert found is not None and port.calls == 2


def test_a_second_gate_failure_is_unavailable_and_not_asked_a_third_time(
    state: PublishedContractState, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(backend, "READ_RETRY_PAUSE_SECONDS", 0)
    port = _GateAnswers(state, _gate_http(502), _gate_http(502), _gate_http(502))
    with pytest.raises(backend.StateUnavailable, match="502") as raised:
        backend.CtoStateStore(port).read(backend.campaign_scope("c1"), "campaign")
    assert port.calls == 2
    assert raised.value.unreachable is False  # Gate answered: never grounds for an offline launch


@pytest.mark.parametrize("make", [lambda: _gate_http(403), lambda: _gate_http(500), TimeoutError])
def test_a_refusal_or_a_timeout_is_never_asked_again(
    state: PublishedContractState, make: Any
) -> None:
    port = _GateAnswers(state, make())
    with pytest.raises(backend.StateUnavailable):
        backend.CtoStateStore(port).read(backend.campaign_scope("c1"), "campaign")
    assert port.calls == 1


def test_a_state_conflict_at_tick_is_reported_not_forced(state: PublishedContractState) -> None:
    env = {backend.SWITCH_ENV: "1"}
    backend.tick_report(CAMPAIGN, _ledger(), env=env, port_factory=lambda t: state)
    scope, lane = backend.campaign_scope("c1"), backend.lane_object("L1")
    backend.CtoStateStore(state).claim(scope, lane)  # the builder now holds its lane
    moved = {**CAMPAIGN, "pool": [{**CAMPAIGN["pool"][0], "state": "idle"}]}
    report = backend.tick_report(moved, _ledger(), env=env, port_factory=lambda t: state)
    assert any(
        line.startswith(f"STATE_CONFLICT {scope}/{lane}: CLAIM_REQUIRED")
        for line in report["lines"]
    )
    assert state.objects[(scope, lane)][-1]["payload"]["state"] == "working"


# ------------------------------------------------------------------ tick (CLI)


def _campaign_fixtures() -> Any:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_cto_campaign_fixtures_state", Path(__file__).with_name("test_cto_campaign.py")
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_fx = _campaign_fixtures()
gh = _fx.gh


def test_every_tick_names_its_backend_switch_off(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import cto_campaign

    for name in (backend.SWITCH_ENV, backend.MEMORY_REMOTE_ENV):
        monkeypatch.delenv(name, raising=False)
    _fx._init(tmp_path)
    capsys.readouterr()
    assert _fx._cli(tmp_path, "tick") == 0
    err = capsys.readouterr().err
    assert "STATE_BACKEND local (skipped state: off (L9_CTO_STATE_BACKEND not set)" in err
    assert _fx._cli(tmp_path, "tick", "--json") == 0
    report = json.loads(capsys.readouterr().out)["state_backend"]
    assert report["backend"] == "local"
    assert cto_campaign.STATE_PORT_FACTORY is None  # off by default: no State port is built


def test_a_tick_with_the_switch_on_writes_the_aggregates_to_state(
    tmp_path: Path,
    gh: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: PublishedContractState,
) -> None:
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    _fx._init(tmp_path)
    capsys.readouterr()
    assert _fx._cli(tmp_path, "tick", "--json") == 0
    report = json.loads(capsys.readouterr().out)["state_backend"]
    assert report == {"backend": "state", "skipped": {}, "lines": ["STATE_BACKEND state"]}
    payload = state.objects[(backend.campaign_scope("c1"), "campaign")][-1]["payload"]
    assert payload["kind"] == "cto.campaign" and payload["campaign"] == "c1"


# ------------------------------------------------------------------ F04: successor restore


def test_a_successor_restores_and_resumes_from_state_alone(
    tmp_path: Path,
    gh: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: PublishedContractState,
) -> None:
    """PR audit F04: pending, answered, free-text, superseded and retracted decisions all
    survive State, and the successor answers, renders and briefs them as the original would."""
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    original, successor = tmp_path / "original", tmp_path / "successor"
    original.mkdir()
    successor.mkdir()
    cli = _fx._cli
    _fx._init(original)
    ask = ("decide", "ask", "--question")
    assert (
        cli(original, *ask, "Pending?", "--id", "D1", "--option", "A:yes", "--option", "B:no") == 0
    )
    assert (
        cli(original, *ask, "Answer?", "--id", "D2", "--option", "A:ship", "--recommended", "A")
        == 0
    )
    assert cli(original, "decide", "answer", "--id", "D2", "--answer", "A", "--note", "go") == 0
    assert cli(original, *ask, "Free?", "--id", "D3", "--option", "A:x") == 0
    assert cli(original, "decide", "answer", "--id", "D3", "--answer", "use v2", "--free") == 0
    assert cli(original, *ask, "Old?", "--id", "D4", "--option", "A:old") == 0
    assert cli(original, "decide", "answer", "--id", "D4", "--answer", "A") == 0
    assert cli(original, *ask, "New?", "--id", "D5", "--option", "A:new", "--supersedes", "D4") == 0
    assert cli(original, "decide", "answer", "--id", "D5", "--answer", "A") == 0
    assert cli(original, *ask, "Withdrawn?", "--id", "D6", "--option", "A:w") == 0
    assert cli(original, "decide", "retract", "--id", "D6", "--reason", "asked twice") == 0
    states = {d["id"]: d["state"] for d in cto_campaign.load_decisions(original)["decisions"]}
    assert states == {
        "D1": "pending",
        "D2": "answered",
        "D3": "answered",
        "D4": "superseded",
        "D5": "answered",
        "D6": "retracted",
    }
    assert cli(original, "tick") == 0  # the original CTO's tick writes the aggregate to State

    # The successor has no local files at all.
    assert not any(successor.rglob("*"))
    capsys.readouterr()
    assert cli(successor, "state-restore", "--campaign", "c1", "--json") == 0
    restored_summary = json.loads(capsys.readouterr().out)
    assert restored_summary["campaign"] == "c1" and restored_summary["decisions"] == 6
    assert cto_campaign.load_campaign(successor) == cto_campaign.load_campaign(original)
    assert cto_campaign.load_decisions(successor) == cto_campaign.load_decisions(original)
    # Rendering and briefing are identical: options, notes, free text and tombstones survived.
    assert cto_campaign.brief_block(successor) == cto_campaign.brief_block(original)
    restored = {d["id"]: d for d in cto_campaign.load_decisions(successor)["decisions"]}
    assert cto_campaign._answer_text(restored["D2"]) == "A — ship"
    assert cto_campaign._answer_text(restored["D3"]) == "use v2"
    assert restored["D6"]["retracted_reason"] == "asked twice"
    assert restored["D4"]["superseded_by"] == "D5"
    # The successor resumes: it answers the pending decision exactly as the original could.
    assert cli(successor, "decide", "answer", "--id", "D1", "--answer", "B") == 0
    resumed = {d["id"]: d for d in cto_campaign.load_decisions(successor)["decisions"]}
    assert resumed["D1"]["state"] == "answered"
    assert cto_campaign._answer_text(resumed["D1"]) == "B — no"


def test_state_restore_never_overwrites_a_local_ledger_and_needs_state(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, state: PublishedContractState
) -> None:
    import cto_campaign

    # Setup runs with the switch off whatever the ambient environment holds
    # (#2256 turns it on for Claude Code sessions).
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _fx._init(tmp_path)
    with pytest.raises(cto_campaign.CampaignError, match="needs the State backend"):
        cto_campaign.restore_from_state(tmp_path, "c1")
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    with pytest.raises(cto_campaign.CampaignError, match="never overwrites"):
        cto_campaign.restore_from_state(tmp_path, "c1")
    with pytest.raises(cto_campaign.CampaignError, match="no campaign aggregate"):
        cto_campaign.restore_from_state(tmp_path, "c1", force=True)


# ------------------------------------------------------------------ fail closed (CLI)


def _down(_tenant: str) -> Any:
    raise backend.StateUnavailable("Gate client not configured: GATE_URL")


def test_switch_on_and_state_down_stops_every_consequential_command(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import cto_campaign

    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)  # ambient switch (#2256) off
    _fx._init(tmp_path)  # switch off: the ledger exists
    ledger = cto_campaign.campaign_path(tmp_path)
    before = ledger.read_bytes()
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setenv(backend.MEMORY_REMOTE_ENV, "https://m.invalid")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    capsys.readouterr()
    for command in (("tick",), ("merge-bar", "--text", "green", "--decision", "D1")):
        assert _fx._cli(tmp_path, *command) == 1
        err = capsys.readouterr().err
        assert "STATE_REQUIRED" in err and "STATE_BACKEND unavailable" in err
        assert "STATE_BACKEND local" not in err and "STATE_BACKEND memory" not in err
    assert ledger.read_bytes() == before  # stopped before the local cache changed
    assert _fx._cli(tmp_path, "pool", "show") == 0  # reading the cache is still allowed


def test_a_recorded_send_reaches_the_receivers_state_inbox_once(
    tmp_path: Path,
    gh: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: PublishedContractState,
) -> None:
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    _fx._init(tmp_path)
    send = ("send", "record", "--id", "M-DIR-1", "--to", "session_child", "--kind", "DIRECTIVE")
    assert _fx._cli(tmp_path, *send) == 0
    inbox = state.objects[(backend.inbox_scope("session_child"), "inbox")][-1]["payload"]
    assert [m["id"] for m in inbox["messages"]] == ["M-DIR-1"]
    assert inbox["messages"][0]["campaign"] == "c1"
    fresh, cursor, _ = backend.CtoStateStore(state).read_inbox("session_child", state.principal)
    assert [m["id"] for m in fresh] == ["M-DIR-1"] and cursor


# ------------------------------------------------------------------ inbox continuity (CLI)


def _send(tmp_path: Path, send_id: str, to: str = "session_child") -> None:
    assert (
        _fx._cli(tmp_path, "send", "record", "--id", send_id, "--to", to, "--kind", "DIRECTIVE")
        == 0
    )


def _inbox(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, *args: str
) -> tuple[int, dict[str, Any]]:
    capsys.readouterr()
    code = _fx._cli(tmp_path, "inbox", *args, "--json")
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.strip() else {})


def test_an_inbox_survives_its_reader_and_resumes_from_the_checkpoint(
    tmp_path: Path,
    gh: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    state: PublishedContractState,
) -> None:
    """A reader that dies before it acks reads the same messages again; after the ack a fresh
    reader with no local files sees only what arrived since; another consumer's checkpoint is
    its own."""
    import cto_campaign

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    sender, reader = tmp_path / "cto", tmp_path / "child"
    sender.mkdir()
    reader.mkdir()  # the reader has no ledger: its inbox lives in State alone
    _fx._init(sender)
    _send(sender, "M-DIR-1")
    _send(sender, "M-DIR-2")

    code, first = _inbox(capsys, reader, "read", "--session", "session_child")
    assert code == 0 and [m["id"] for m in first["messages"]] == ["M-DIR-1", "M-DIR-2"]
    assert first["consumer"] == state.principal and first["next_cursor"]
    # Nothing was acknowledged: a reader that stops here loses nothing.
    code, again = _inbox(capsys, reader, "read", "--session", "session_child")
    assert [m["id"] for m in again["messages"]] == ["M-DIR-1", "M-DIR-2"]

    cursor = first["next_cursor"]
    code, acked = _inbox(capsys, reader, "ack", "--session", "session_child", "--cursor", cursor)
    assert code == 0 and acked["status"] == "committed"
    code, empty = _inbox(capsys, reader, "read", "--session", "session_child")
    assert code == 0 and empty["messages"] == []

    _send(sender, "M-DIR-3")
    successor = tmp_path / "successor"
    successor.mkdir()  # a fresh workspace for the same session resumes from the checkpoint
    code, resumed = _inbox(capsys, successor, "read", "--session", "session_child")
    assert [m["id"] for m in resumed["messages"]] == ["M-DIR-3"]

    # Another consumer principal is refused under State's base policy (consumer_ref must equal
    # the caller principal); a delegated reader needs a configured ScopeAuthorizationPort.
    capsys.readouterr()
    read_other = ("inbox", "read", "--session", "session_child", "--consumer", "session_audit")
    assert _fx._cli(successor, *read_other) == 1
    assert "SCOPE_FORBIDDEN" in capsys.readouterr().err

    # A checkpoint never moves backwards, and no other consumer can ack this one's cursor.
    args = ("inbox", "ack", "--session", "session_child", "--cursor")
    assert _fx._cli(successor, *args, cursor, "--consumer", "session_audit") == 1
    assert "SCOPE_FORBIDDEN" in capsys.readouterr().err
    code, last = _inbox(
        capsys, successor, "ack", "--session", "session_child", "--cursor", resumed["next_cursor"]
    )
    assert code == 0
    assert _fx._cli(successor, *args, cursor) == 1
    assert "ACK_REGRESSION" in capsys.readouterr().err


def test_an_inbox_needs_state_and_never_reads_a_local_file(
    tmp_path: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import cto_campaign

    # Setup runs with the switch off whatever the ambient environment holds (#2256).
    monkeypatch.delenv(backend.SWITCH_ENV, raising=False)
    _fx._init(tmp_path)
    capsys.readouterr()
    assert _fx._cli(tmp_path, "inbox", "read", "--session", "s") == 1
    assert "L9_CTO_STATE_BACKEND is off" in capsys.readouterr().err
    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", _down)
    for command in (("read",), ("ack", "--cursor", "c")):
        assert _fx._cli(tmp_path, "inbox", command[0], "--session", "s", *command[1:]) == 1
        assert "STATE_REQUIRED" in capsys.readouterr().err


# ------------------------------------------------- STATE-ACTIVATION-01: the surface's Gate identity

_CLAUDE_ENV = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_ENTRYPOINT": "remote_mobile"}
_BOUND = {
    "L9_STATE_SIGNING_PRIVATE_KEY_CLAUDE_CODE": "claude-private",
    "L9_GATE_PROD_VERIFYING_KEY": "gate-public",
}


def test_a_platform_gate_environment_is_kept_unchanged() -> None:
    def refuse(name: str) -> str | None:
        raise AssertionError(f"bound {name} although the platform supplies GATE_URL")

    assert backend.gate_client_overrides({"GATE_URL": "https://gate.example"}, bind=refuse) == {}


def test_the_claude_surface_signs_as_its_own_consumer_key() -> None:
    overrides = backend.gate_client_overrides(_CLAUDE_ENV, bind=_BOUND.get)
    assert overrides["gate_url"] == "https://gate.quantumaipartners.com"
    assert overrides["local_node"] == "claude-code"
    assert overrides["signing_key_id"] == "claude-code-state-v1"
    assert overrides["signing_key"] == "claude-private"
    assert overrides["signing_algorithm"] == "ed25519"
    assert overrides["require_signature"] is True
    assert overrides["verify_response_signatures"] is True
    assert overrides["verifying_keys"] == {"gate-prod": "gate-public"}
    assert overrides["verifying_key_algorithms"] == {"gate-prod": "ed25519"}


def test_cursor_is_not_provisioned_and_fails_closed() -> None:
    # STATE-ACTIVATION-01 provisions Claude Code only. Cursor resolves as its own
    # actor and, with no gate_identity entry, is refused rather than signing as Claude.
    with pytest.raises(backend.StateUnavailable, match="no Gate identity for surface 'cursor'"):
        backend.gate_client_overrides({"CURSOR_AGENT": "1"}, bind=_BOUND.get)


def test_an_unbound_key_is_unavailable_and_names_the_missing_secret() -> None:
    with pytest.raises(backend.StateUnavailable, match="L9_STATE_SIGNING_PRIVATE_KEY_CLAUDE_CODE"):
        backend.gate_client_overrides(_CLAUDE_ENV, bind=lambda _name: None)


def test_a_surface_without_an_identity_is_unavailable() -> None:
    with pytest.raises(backend.StateUnavailable, match="no Gate identity"):
        backend.gate_client_overrides({}, bind=_BOUND.get)


def test_the_gate_identity_names_gate_and_no_state_host() -> None:
    identity = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))["gate_identity"]
    assert "state" not in identity["gate_url"].lower()
    actions = set(backend._CLIENT_ACTIONS)  # noqa: SLF001 - the consumer's own action table
    assert len(actions) == 9


@pytest.mark.parametrize("surface", [_CLAUDE_ENV, {"CURSOR_AGENT": "1"}, {}])
@pytest.mark.parametrize("name", ["planner", "session"])
@pytest.mark.parametrize(("gate", "tail"), [("prod", ""), ("staging", "-staging")])
def test_a_named_caller_signs_with_its_own_key_on_any_surface(
    surface: dict[str, str], name: str, gate: str, tail: str
) -> None:
    vault = f"L9_OPS_{name.upper()}_SIGNING_PRIVATE_KEY{tail.upper().replace('-', '_')}"
    bound = {vault: "own-private", f"L9_GATE_{gate.upper()}_VERIFYING_KEY": "gate-public"}
    env = {**surface, backend.GATE_ENVIRONMENT_ENV: gate}
    overrides = backend.gate_client_overrides(env, caller=f"l9-ops-{name}", bind=bound.get)
    assert overrides["gate_url"] == f"https://gate{tail}.quantumaipartners.com"
    assert overrides["local_node"] == f"l9-ops-{name}"
    assert overrides["signing_key_id"] == f"l9-ops-{name}{tail}-v1"
    assert overrides["signing_key"] == "own-private"
    assert overrides["verifying_keys"] == {f"gate-{gate}": "gate-public"}
    assert overrides["require_signature"] and overrides["verify_response_signatures"]


def test_a_named_caller_never_borrows_the_surface_key() -> None:
    with pytest.raises(backend.StateUnavailable, match="L9_OPS_PLANNER_SIGNING_PRIVATE_KEY"):
        backend.gate_client_overrides(_CLAUDE_ENV, caller="l9-ops-planner", bind=_BOUND.get)
    # The feed's key is held by its workflow alone, so an agent session has no identity for it.
    for caller in ("l9-ops-topology", "claude-code"):
        with pytest.raises(backend.StateUnavailable, match="no Gate identity for caller"):
            backend.gate_client_overrides(_CLAUDE_ENV, caller=caller, bind=_BOUND.get)


def test_a_misspelled_gate_stops_and_state_keeps_production() -> None:
    env = {**_CLAUDE_ENV, backend.GATE_ENVIRONMENT_ENV: "stagin"}
    with pytest.raises(backend.StateUnavailable, match="prod or staging"):
        backend.gate_client_overrides(env, caller="l9-ops-planner", bind=_BOUND.get)
    env[backend.GATE_ENVIRONMENT_ENV] = "staging"
    overrides = backend.gate_client_overrides(env, bind=_BOUND.get)
    assert overrides["gate_url"] == "https://gate.quantumaipartners.com"


def test_cursor_markers_never_sign_as_claude_even_with_claude_markers() -> None:
    # Review F-2248-2: resolve_agent_id lets a live Claude runtime win for attribution,
    # but a Cursor host marker must never obtain the Claude Code signing key.
    env = {**_CLAUDE_ENV, "CURSOR_AGENT": "1"}
    with pytest.raises(backend.StateUnavailable, match="no Gate identity for surface 'cursor'"):
        backend.gate_client_overrides(env, bind=_BOUND.get)


def test_gate_state_port_builds_its_client_from_the_surface_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import types

    received: dict[str, Any] = {}

    def fake_config(**overrides: Any) -> dict[str, Any]:
        received.update(overrides)
        return {"config": overrides}

    sdk = types.ModuleType("constellation_node_sdk")
    sdk.GateClient = lambda config: ("gate", config)  # type: ignore[attr-defined]
    gate_pkg = types.ModuleType("constellation_node_sdk.gate")
    gate_config = types.ModuleType("constellation_node_sdk.gate.config")
    gate_config.get_gate_client_config_from_env = fake_config  # type: ignore[attr-defined]
    state_pkg = types.ModuleType("l9_state")
    state_pkg.models = types.ModuleType("l9_state.models")  # type: ignore[attr-defined]
    state_client = types.ModuleType("l9_state.client")
    state_client.StateClient = lambda gate: ("state-client", gate)  # type: ignore[attr-defined]
    for name, module in {
        "constellation_node_sdk": sdk,
        "constellation_node_sdk.gate": gate_pkg,
        "constellation_node_sdk.gate.config": gate_config,
        "l9_state": state_pkg,
        "l9_state.models": state_pkg.models,  # type: ignore[attr-defined]
        "l9_state.client": state_client,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    expected = backend.gate_client_overrides(_CLAUDE_ENV, bind=_BOUND.get)
    monkeypatch.setattr(backend, "gate_client_overrides", lambda: expected)

    backend.GateStatePort("quantum-l9")

    assert received == expected
    assert received["signing_key_id"] == "claude-code-state-v1"


def test_inbox_read_and_ack_default_to_the_callers_authenticated_principal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # STATE-ACTIVATION-01, found against live State: State admits state.events and state.ack
    # only when consumer_ref equals the caller's principal_ref (Gate-validated tenant.actor).
    # The CLI used the session id as the reader, so every default read was SCOPE_FORBIDDEN.
    import cto_campaign

    state = PublishedContractState(principal="quantum-l9")

    class PrincipalPort:
        principal = "quantum-l9"

        def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
            return state.call(action, request)

    monkeypatch.setenv(backend.SWITCH_ENV, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: PrincipalPort())
    backend.CtoStateStore(state).deliver("session_child", _message("M-P1"))

    page = cto_campaign.read_inbox("session_child")
    assert page["consumer"] == "quantum-l9"
    assert [m["id"] for m in page["messages"]] == ["M-P1"]
    acked = cto_campaign.ack_inbox("session_child", page["next_cursor"])
    assert acked["consumer"] == "quantum-l9"
    readers = {r["consumer_ref"] for a, r in state.calls if a in {"state.events", "state.ack"}}
    assert readers == {"quantum-l9"}


def test_governed_claude_code_settings_turn_the_state_backend_on_and_cursor_stays_off() -> None:
    # STATE-ACTIVATION-01: Claude Code only. The code default stays off; the governed
    # Claude settings env (template and its committed projection) turns it on.
    for rel in (
        "environment/agents/adapters/claude-code/settings.template.json",
        ".claude/settings.json",
    ):
        env = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))["env"]
        assert env.get(backend.SWITCH_ENV) == "1", rel
    assert backend.switch_on({}) is False
    cursor = REPO_ROOT / "environment" / "agents" / "adapters" / "cursor"
    for path in cursor.rglob("*"):
        if path.is_file() and path.suffix in {".json", ".yaml", ".yml", ".sh", ".env"}:
            assert backend.SWITCH_ENV not in path.read_text(encoding="utf-8", errors="ignore"), path


def test_one_process_opens_one_live_port_and_never_remembers_a_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened: list[str] = []

    class Port:
        def __init__(self, tenant: str) -> None:
            opened.append(tenant)
            if len(opened) == 1:
                raise backend.StateUnavailable("Gate unreachable")

    monkeypatch.setattr(backend, "GateStatePort", Port)
    monkeypatch.delenv("GATE_URL", raising=False)
    env = {backend.SWITCH_ENV: "1"}
    backend._shared_port.cache_clear()
    try:
        assert backend.resolve_backend(env).store is None  # the failure is reported
        first = backend.resolve_backend(env).require()
        second = backend.resolve_backend(env).require()
        assert first is not None and second is not None
        assert first.port is second.port and len(opened) == 2
        # Anything that can select another identity or key opens another port.
        for name in ("GATE_URL", "L9_SIGNING_KEY_ID", "L9_NODE_NAME", "CURSOR_AGENT"):
            monkeypatch.setenv(name, f"other-{name}")
            other = backend.resolve_backend(env).require()
            assert other is not None and other.port is not second.port, name
            second = other
    finally:
        backend._shared_port.cache_clear()


# -------------------------------------------------- the port over the public Gate SDK


class _Gate:
    """Gate as the SDK shows it: it carries a call to State, or answers with what is set."""

    def __init__(self, state: PublishedContractState | None = None, answer: Any = None) -> None:
        self.state = state
        self.answer = answer
        self.sent: list[dict[str, Any]] = []

    async def execute(self, **call: Any) -> Any:
        import types

        self.sent.append(call)
        if isinstance(self.answer, Exception):
            raise self.answer
        payload = self.answer
        if payload is None:
            assert self.state is not None
            payload = self.state.call(call["action"], call["payload"])
        return types.SimpleNamespace(payload=payload)


def _live_port(monkeypatch: pytest.MonkeyPatch, gate: _Gate) -> backend.GateStatePort:
    import constellation_node_sdk

    monkeypatch.setattr(constellation_node_sdk, "GateClient", lambda _config: gate)
    monkeypatch.setattr(
        backend,
        "gate_client_overrides",
        lambda: {"gate_url": "https://gate.invalid", "local_node": "test"},
    )
    return backend.GateStatePort("quantum-l9")


def test_the_port_speaks_the_published_contract_without_the_private_package(
    state: PublishedContractState, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "l9_state", None)
    gate = _Gate(state)
    store = backend.CtoStateStore(_live_port(monkeypatch, gate))
    scope = backend.campaign_scope("c1")
    assert store.read(scope, "campaign") is None
    assert store.put(scope, "campaign", "campaign", {"a": None}, label="one").committed
    assert store.put(scope, "campaign", "campaign", {"a": 2}, label="two").committed
    found = store.read(scope, "campaign")
    assert found is not None
    assert (found["payload"], found["state_ref"]["revision"]) == ({"a": 2}, 1)
    claim = store.claim(scope, "campaign")
    assert claim.committed and claim.detail["fencing_token"] == 1

    create = next(call for call in gate.sent if call["action"] == "state.create")
    assert create["payload"]["payload"] == {"a": None}, "a null inside a record is kept"
    for call in gate.sent:
        assert set(call) == {"action", "payload", "tenant", "idempotency_key"}
        assert call["tenant"] == "quantum-l9"
        assert call["idempotency_key"] == call["payload"].get("operation_id")


def test_an_inspected_operation_is_a_read_and_carries_no_idempotency_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = {"contract_version": "1.0", "scope_ref": "s", "operation_id": "cg-1"}
    gate = _Gate(answer={**asked, "status": "not_found"})
    answer = _live_port(monkeypatch, gate).call("state.operation.inspect", asked)
    assert answer["status"] == "not_found" and answer["receipt"] is None
    assert gate.sent[0]["idempotency_key"] is None


def test_the_inspect_shapes_are_exactly_the_public_schemas() -> None:
    folder = PINNED.parent / "l9_state_inspect"
    source = json.loads((folder / "SOURCE.json").read_text(encoding="utf-8"))
    assert {p.name for p in folder.glob("*.schema.json")} == set(source["files"])
    for (rel, digest), shape in zip(
        sorted(source["files"].items()), backend._wire()["state.operation.inspect"], strict=True
    ):
        raw = (folder / rel).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest, rel
        schema = json.loads(raw)
        fields = shape.model_fields
        assert set(fields) == set(schema["properties"])
        assert {f for f, i in fields.items() if i.is_required()} == set(schema["required"])
    (found,) = schema["allOf"]
    assert shape.rules == (("status", ("found",), tuple(found["then"]["required"]), ()),)


#: Published schema -> the shape the port checks that message with.
_ANSWERS = {
    "StateReceipt": "state.create",
    "StateReadResult": "state.get",
    "StateClaimReceipt": "state.claim",
    "StateEventPage": "state.events",
    "StateAckReceipt": "state.ack",
    "StateProblem": "failed",
}


@pytest.mark.parametrize("name", [*REQUEST_SCHEMA.values(), *_ANSWERS])
def test_each_shape_has_exactly_the_published_fields(name: str) -> None:
    wire = backend._wire()
    if name in _ANSWERS:
        shape = wire[_ANSWERS[name]][1]
    else:
        shape = next(wire[action][0] for action, s in REQUEST_SCHEMA.items() if s == name)
    fields = shape.model_fields
    assert set(fields) == set(SCHEMAS[name]["properties"])
    assert {f for f, info in fields.items() if info.is_required()} == set(SCHEMAS[name]["required"])


def _gate_error(name: str, *args: Any, **kwargs: Any) -> Exception:
    from constellation_node_sdk.gate import errors

    return getattr(errors, name)(*args, **kwargs)


#: What Gate or the network said -> whether State gave no answer at all.
_NO_ANSWER = {
    "unreachable": (_gate_error("GateConnectionError", "no route"), True),
    "timeout": (_gate_error("GateTimeoutError", "deadline"), True),
    "refused": (_gate_error("GateAuthorizationError", "no", status_code=403), False),
    "server-error": (_gate_error("GateHTTPError", "broken", status_code=503), False),
    "untrusted": (_gate_error("GateSecurityError", "signature", direction="inbound"), False),
    "not-a-packet": (_gate_error("GateResponseError", "not JSON"), False),
    "empty": ({}, False),
    "another-shape": ({"status": "ok"}, False),
    "half-a-problem": ({"status": "failed", "code": "OBJECT_NOT_FOUND"}, False),
}


@pytest.mark.parametrize("case", _NO_ANSWER)
def test_an_unusable_answer_is_unknown_never_no_record_and_never_written(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    answer, unreachable = _NO_ANSWER[case]
    monkeypatch.setattr(backend, "READ_RETRY_PAUSE_SECONDS", 0)
    store = backend.CtoStateStore(_live_port(monkeypatch, _Gate(answer=answer)))
    scope = backend.campaign_scope("c1")
    with pytest.raises(backend.StateUnavailable) as read:
        store.read(scope, "campaign")
    assert read.value.unreachable is unreachable
    with pytest.raises(backend.StateUnavailable, match="outcome unknown") as write:
        store.put(scope, "campaign", "campaign", {"a": 1}, label="one", expect_absent=True)
    assert not write.value.unreachable


def test_a_committed_receipt_without_its_revision_is_not_a_commit(
    state: PublishedContractState, monkeypatch: pytest.MonkeyPatch
) -> None:
    scope = backend.campaign_scope("c1")
    store = backend.CtoStateStore(state)
    receipt = store.put(scope, "campaign", "campaign", {"a": 1}, label="one").detail
    port = _live_port(
        monkeypatch, _Gate(answer={k: v for k, v in receipt.items() if k != "state_ref"})
    )
    with pytest.raises(backend.StateUnavailable, match="outcome unknown"):
        backend.CtoStateStore(port).put(
            scope, "campaign", "campaign", {"a": 1}, label="one", expect_absent=True
        )


def test_a_request_outside_the_contract_is_never_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = _Gate(answer={})
    port = _live_port(monkeypatch, gate)
    with pytest.raises(ValueError, match="object_id"):
        port.call("state.get", {"contract_version": "1.0", "scope_ref": "s", "object_id": "a b"})
    assert gate.sent == []


def test_a_missing_identity_is_unknown_and_opens_no_port(monkeypatch: pytest.MonkeyPatch) -> None:
    unbound = backend.gate_client_overrides

    def nothing_bound() -> dict[str, Any]:
        return unbound(_CLAUDE_ENV, bind=lambda _name: None)

    monkeypatch.setattr(backend, "gate_client_overrides", nothing_bound)
    with pytest.raises(backend.StateUnavailable, match="Gate identity not bound") as stopped:
        backend.GateStatePort("quantum-l9")
    assert stopped.value.unreachable
