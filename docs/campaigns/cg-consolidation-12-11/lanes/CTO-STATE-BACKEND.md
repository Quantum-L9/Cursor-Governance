# Lane CTO-STATE-BACKEND — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Authority: master M-ASN-CG-36, narrowed by
M-ASN-CG-195. This file carries the lane spec as the CTO issued it, next to the code. It
grants no permission.

## Spec (as issued)

Authority: the operator, typed in the master session: "Now we need state to close the
persistence and continuity loop". Then, 2026-12-12: "Prepare the Cursor-Governance State
consumer concurrently, without making it an artificial prerequisite for Node qualification."

- A consumer contract in CG for the CTO record kinds: campaign, lane, pool member, decision,
  message. CG keeps the meaning, State owns the mechanics, and no new State semantics are
  added.
- An adapter: `cto_campaign.py` and `cto_claims.py` persist through l9-state's
  `StateClient`, via Gate and TransportPacket only. No direct State URL and no peer
  routing; every change is a new revision.
- One aggregate StateRecord per lane and one per campaign. Every change is a fenced
  conditional transition (`expected_revision` + `expected_state_digest`, full
  replacement). Messages and decisions live inside the aggregate, never as an unfenced
  `state.create`.
- Claims are fenced: `fencing_token` is monotonic per StateKey, and a stale holder gets
  `CLAIM_STALE_FENCE`.
- Inbox: one event scope per session inbox. Each `state.events` entry is followed by
  `state.get`. Resume reads from a per-session ack checkpoint as the same consumer
  principal. A successor on another account needs `ScopeAuthorizationPort` delegation,
  which is recorded as a consumer requirement.
- `.l9/cto-mode` stays as a local cache. Fallback order: State, then the memory cto-state
  snapshots, then local. It is never silent: every tick reports the backend in use.
- M-ASN-CG-195:
  - The State backend sits behind a config switch that defaults OFF. Off, behaviour is
    exactly today's.
  - It is green against l9-state's published contract.
  - It turns on with no code change once State is live, by flipping only the switch.
  - It is not a gate for State qualification: it never asks State to change and never
    blocks Campaign B.

## Implementation decisions (lane-local)

1. **Switch.** `L9_CTO_STATE_BACKEND` turns State on with `1`, `on`, `true` or `yes`; it is
   off by default. `L9_CTO_STATE_TENANT` names the tenant (default `quantum-l9`). Both are
   documented in `consumer-contract.yaml` `switch:`.
   - Off: `STATE_BACKEND memory` when a hosted memory door is configured, else
     `STATE_BACKEND local`. No State port is ever built.
   - On: `GateStatePort` is `StateClient(GateClient(get_gate_client_config_from_env()))`,
     taken from the platform's Gate environment, so there is no State URL in CG and no
     code change to turn it on.
   - A missing package or Gate configuration falls back with the reason named.
2. **Published contract, pinned.** CG CI does not install the private `l9-state` or
   Gate_SDK packages. Instead, l9-state's published v1.0 contract (reason codes, operation
   semantics, and the request and response JSON schemas this consumer uses) is copied byte
   for byte from l9-state main `2637c112` into `tests/ops/autonomy/fixtures/l9_state_contract`,
   with sha256 digests in `SOURCE.json` that a test verifies.
   - `PublishedContractState` is an in-process double implementing the pinned guards this
     consumer exercises.
   - Every consumer request is validated against the pinned request schema, every answer
     against the pinned response schema, and every reason code must exist in the pinned
     catalogue.
   - Re-pin by copying the same paths at a newer commit and updating `SOURCE.json`.
3. **Aggregates.** The campaign (scope `l9.cto.campaign/<campaign>`, object `campaign`)
   carries the pool and decisions, field for field the ledger's decision. Each lane
   (object `lane.<lane>`) carries builder, state, PRs and heads, and a blocker with its
   owner. Each session inbox (scope `l9.cto.inbox/<session>`, object `inbox`) carries
   messages.
   - Schema refs are repo paths, and their digests are sha256 of the schema files.
   - The retention ref is the contract's `retention:` section.
4. **Conflicts are reported, never forced.** These are surfaced as `STATE_CONFLICT` lines
   at tick; the next tick re-reads and re-derives:
   - `REVISION_CONFLICT` or `STATE_DIGEST_CONFLICT` (a stale read);
   - `CLAIM_REQUIRED` (a claimless write to a claimed lane);
   - `CLAIM_STALE_FENCE` (a stale holder).

   An unchanged payload sends no transition.
5. **Scope of this PR.**
   - On this PR: the State consumer (store, claims, inbox read/ack/resume), the tick
     integration (backend line plus campaign and lane aggregate sync when on), and the
     contract tests.
   - Not wired yet: the builder-side claim/inbox calls in `cto_claims.py` and child
     sessions. These replace the GitHub-comment claims only once State is live, behind the
     same switch, and are a follow-on.
