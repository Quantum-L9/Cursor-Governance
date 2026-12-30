#!/usr/bin/env python3
"""L-27 live probe: what State itself enforces, asked of the deployed State through Gate.

Run from the repository root with the governance interpreter. It reads one live campaign
(argument 1) and never writes to it. Every write goes to new ``work.L27-*`` records in the
witness campaign named by ``WITNESS``. Requests go to the port directly, below
``CtoStateStore``, so a refusal shown here is State's or Gate's and not this client's. Prints
one JSON document: refs, digests, codes and receipts, no payload text and no credential.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from typing import Any

sys.path.insert(0, "ops/autonomy")

import cto_state_backend as backend  # noqa: E402
from l9_state.digests import state_digest  # noqa: E402

WITNESS = "L9-STATE-CAMPAIGN-CONTINUITY-01-WITNESS-B"
SCOPE = backend.campaign_scope(WITNESS)
RUN = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%SZ")
V = {"contract_version": "1.0"}
OUT: dict[str, Any] = {"run": RUN, "witness_scope": SCOPE}


def payload(step: str) -> dict[str, Any]:
    now = datetime.now(tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "kind": "l9.session",
        "grants_permission": False,
        "session": f"l27-probe-{RUN}",
        "actor": "claude-code",
        "surface": "",
        "objective": f"L-27 probe {step}",
        "started_at": now,
        "updated_at": now,
        **{k: [] for k in ("repositories", "owned_prs", "holds", "blockers", "pushes")},
    }


def answer(call: Any) -> dict[str, Any]:
    """The typed answer, or the Gate/transport refusal, without any payload."""
    try:
        got = call()
    except Exception as exc:  # noqa: BLE001 - a refusal at any layer is the result being recorded
        chain, seen = [], exc
        while seen is not None and len(chain) < 4:
            text = " ".join(str(seen).split())[:300]
            chain.append(f"{type(seen).__name__}: {text}")
            seen = seen.__cause__
        return {"layer": "gate-or-transport", "error": chain}
    keep = ("status", "code", "reason_codes", "receipt_id", "operation_id", "state_ref")
    return {"layer": "state", **{k: got[k] for k in keep if got.get(k)}}


def create(obj: str, body: dict[str, Any], op: str, **over: Any) -> dict[str, Any]:
    return {
        **V,
        "object_id": obj,
        "scope_ref": SCOPE,
        "schema_ref": backend.SCHEMAS["session"],
        "schema_digest": backend.schema_digest("session"),
        "payload": body,
        "retention_policy_ref": backend.RETENTION_REF,
        "retention_policy_digest": backend.retention_digest(),
        "operation_id": op,
        **over,
    }


def transition(ref: dict[str, Any], body: dict[str, Any], op: str, **over: Any) -> dict[str, Any]:
    return {
        **V,
        "object_id": ref["object_id"],
        "scope_ref": SCOPE,
        "expected_revision": ref["revision"],
        "expected_state_digest": ref["state_digest"],
        "expected_schema_ref": backend.SCHEMAS["session"],
        "expected_schema_digest": backend.schema_digest("session"),
        "payload": body,
        "transition_label": "l27.probe",
        "operation_id": op,
        **over,
    }


class LostAnswer:
    """The live port with one mutation's answer lost: after it was sent, or before."""

    def __init__(self, port: Any, *, sent: bool) -> None:
        self.port, self.sent, self.armed, self.log = port, sent, True, []

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        self.log.append(action)
        if self.armed and action == "state.transition":
            self.armed = False
            if self.sent:
                self.port.call(action, request)
            raise ConnectionError("answer lost (injected in the client)")
        return self.port.call(action, request)


def main(live: str) -> int:
    port = backend.GateStatePort(backend.DEFAULT_TENANT)

    def get(scope: str, obj: str, **over: Any) -> dict[str, Any]:
        return port.call("state.get", {**V, "scope_ref": scope, "object_id": obj, **over})

    # 1. exact identity read-back
    first = get(backend.campaign_scope(live), "campaign")
    ref = first["state_ref"]
    named = get(backend.campaign_scope(live), "campaign", revision=ref["revision"])
    decisions = first["payload"]["decisions_record"].get("decisions") or []
    OUT["1_identity"] = {
        "state_ref": ref,
        "campaign_named_in_payload": first["payload"]["campaign"] == live,
        "digest_recomputed_from_payload": state_digest(
            schema_ref=ref["schema_ref"],
            schema_digest=ref["schema_digest"],
            lifecycle=ref["lifecycle"],
            payload=first["payload"],
        ),
        "named_revision_is_identical": named["state_ref"] == ref
        and named["payload"] == first["payload"],
        "decision_ids": [d.get("id") for d in decisions],
    }

    # 2. a different principal
    a = f"work.L27-{RUN}"
    made = port.call("state.create", create(a, payload("a0"), f"l27-{RUN}-a0"))
    events = {**V, "scope_ref": SCOPE, "limit": 1}
    from constellation_node_sdk.transport.tenant import TenantContext  # noqa: PLC0415

    def as_tenant(tenant: Any) -> dict[str, Any]:
        other = backend.GateStatePort(backend.DEFAULT_TENANT)
        other._tenant = tenant
        return other.call("state.get", {**V, "scope_ref": SCOPE, "object_id": a})

    who = backend.DEFAULT_TENANT
    OUT["2_principal"] = {
        "own_consumer": answer(lambda: port.call("state.events", {**events, "consumer_ref": who})),
        "foreign_consumer": answer(
            lambda: port.call("state.events", {**events, "consumer_ref": "l27-other"})
        ),
        "foreign_tenant": answer(lambda: as_tenant("l27-other-tenant")),
        "own_org_other_actor": answer(
            lambda: as_tenant(
                TenantContext(actor="l27-other-actor", originator=who, org_id=who, on_behalf_of=who)
            )
        ),
    }

    # 3. a stale writer
    r0 = made["state_ref"]
    won = port.call("state.transition", transition(r0, payload("a1"), f"l27-{RUN}-a1"))
    r1 = won["state_ref"]
    stale = transition(r0, payload("stale"), f"l27-{RUN}-stale")
    wrong = transition({**r1, "state_digest": "0" * 64}, payload("w"), f"l27-{RUN}-digest")

    def claim(n: int) -> dict[str, Any]:
        return port.call(
            "state.claim",
            {
                **V,
                "object_id": a,
                "scope_ref": SCOPE,
                "expected_revision": r1["revision"],
                "ttl_seconds": 300,
                "operation_id": f"l27-{RUN}-claim{n}",
            },
        )

    def release(held: dict[str, Any], n: int) -> dict[str, Any]:
        return port.call(
            "state.release",
            {
                **V,
                "object_id": a,
                "scope_ref": SCOPE,
                "claim_id": held["claim_id"],
                "fencing_token": held["fencing_token"],
                "operation_id": f"l27-{RUN}-release{n}",
            },
        )

    old = claim(1)
    release(old, 1)
    new = claim(2)
    fenced = {k: old[k] for k in ("claim_id", "fencing_token")}
    OUT["3_stale_writer"] = {
        "old_revision": answer(lambda: port.call("state.transition", stale)),
        "wrong_digest": answer(lambda: port.call("state.transition", wrong)),
        "fences": [old["fencing_token"], new["fencing_token"]],
        "old_claim_after_new_claim": answer(
            lambda: port.call(
                "state.transition", transition(r1, payload("f"), f"l27-{RUN}-fence", **fenced)
            )
        ),
        "no_claim_while_claimed": answer(
            lambda: port.call(
                "state.transition", transition(r1, payload("n"), f"l27-{RUN}-noclaim")
            )
        ),
        "record_unchanged": get(SCOPE, a)["state_ref"] == r1,
    }
    release(new, 2)

    # 4. a retry writes once
    same = transition(r1, payload("a2"), f"l27-{RUN}-a2")
    one, two = (port.call("state.transition", same) for _ in range(2))
    reused = transition(one["state_ref"], payload("other body"), f"l27-{RUN}-a2")
    lost: dict[str, Any] = {}
    for name, sent in (("committed_then_lost", True), ("never_sent", False)):
        before = get(SCOPE, a)["state_ref"]["revision"]
        broken = LostAnswer(port, sent=sent)
        store = backend.CtoStateStore(broken)
        outcome = store.put(SCOPE, a, "session", payload(name), label="l27.probe")
        lost[name] = {
            "calls": broken.log,
            "outcome": outcome.status,
            "revisions_added": get(SCOPE, a)["state_ref"]["revision"] - before,
        }
    OUT["4_retry"] = {
        "same_receipt_twice": one["receipt_id"] == two["receipt_id"],
        "receipt_id": one["receipt_id"],
        "revision_both": [one["state_ref"]["revision"], two["state_ref"]["revision"]],
        "same_operation_other_body": answer(lambda: port.call("state.transition", reused)),
        "lost_answer": lost,
    }

    # 4b. the same, past Gate's one-day response cache: the witness campaign's own create,
    # rebuilt from its retained first revision, under its original operation id.
    begun = get(SCOPE, "campaign", revision=0)
    again = create(
        "campaign",
        begun["payload"],
        "",
        schema_ref=begun["state_ref"]["schema_ref"],
        schema_digest=begun["state_ref"]["schema_digest"],
    )
    again["operation_id"] = backend._content_op("state.create", again)
    inspect = {**V, "scope_ref": SCOPE, "operation_id": again["operation_id"]}
    known = port.call("state.operation.inspect", inspect)
    at = get(SCOPE, "campaign")["state_ref"]
    if known["status"] == "found":
        other = {**again, "payload": {**begun["payload"], "campaign": "L27-OTHER-BODY"}}
        # The changed body goes first: Gate would cache the exact retry's answer.
        OUT["4b_retry_past_gate_cache"] = {
            "inspect": {k: v for k, v in known.items() if k != "payload"},
            "same_operation_other_body": answer(lambda: port.call("state.create", other)),
            "exact_retry": answer(lambda: port.call("state.create", again)),
            "record_unchanged": get(SCOPE, "campaign")["state_ref"] == at,
        }
    else:
        OUT["4b_retry_past_gate_cache"] = {"inspect": known["status"]}

    # 5. retention and scope
    b = f"work.L27-{RUN}-refused"
    kept = get(SCOPE, a, revision=0)
    cursor = port.call("state.events", {**events, "consumer_ref": who}).get("next_cursor")
    elsewhere = {**events, "scope_ref": backend.campaign_scope("L27-NO-SUCH"), "consumer_ref": who}
    OUT["5_retention_scope"] = {
        "unadmitted_retention_policy": answer(
            lambda: port.call(
                "state.create",
                create(b, payload("r"), f"l27-{RUN}-ret", retention_policy_digest="0" * 64),
            )
        ),
        "unadmitted_schema": answer(
            lambda: port.call(
                "state.create", create(b, payload("s"), f"l27-{RUN}-sch", schema_digest="0" * 64)
            )
        ),
        "nothing_was_created": answer(lambda: get(SCOPE, b)),
        "first_revision_still_readable": kept["state_ref"] == r0,
        "same_object_in_another_scope": answer(
            lambda: get(backend.campaign_scope("L27-NO-SUCH"), a)
        ),
        "cursor_from_this_scope_used_in_another": answer(
            lambda: port.call("state.events", {**elsewhere, "cursor": cursor})
        ),
    }
    OUT["final"] = get(SCOPE, a)["state_ref"]
    print(json.dumps(OUT, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
