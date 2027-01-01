# Lane STATE-GATE-SDK: State calls through the public Gate SDK

Campaign: L9-CONSUMPTION-12-31. Assigned by the CTO, session_01X2K62LPs1QWoDYU3XjrXYi, on 2027-01-01.

## Context

A session keeps its work record in State and reaches State through Gate. The public Gate SDK
(`constellation-node-sdk`, locked in `uv.lock`) carries the call. With this change it is the only
package a State call needs.

## Write paths

- `ops/autonomy/cto_state_backend.py`
- `ops/autonomy/session_state.py`
- `ops/scripts/emit_claude_readiness.py`
- `tests/ops/autonomy/test_cto_state_backend.py`, `test_session_state.py`, `test_planner_state.py`,
  `test_session_state_campaign.py`
- `tests/ops/scripts/test_emit_claude_readiness.py`
- this file

## Specification

1. Every State call gives the same answer as before: State reachable, refused, timed out, an
   unreadable answer, a missing identity.
2. A State that cannot be reached is unknown. It is never read as "no record" or as a write.
3. The call before and the call after this change read and write the same record under the same
   revision rule, in either order.
4. The installer and its workflow stay as they are.

## What was built

- `GateStatePort` calls `GateClient.execute` itself. The request, the tenant and the idempotency key
  are the ones sent before.
- `_wire()` holds the published v1.0 shape of each message this consumer sends or reads. A request
  outside its shape is not sent. An answer outside its shape is `StateUnavailable`.
- The session hook and the readiness receipt look for the pinned public SDK. When it is missing, the
  advice is to rebuild the locked environment.

## Tests

- Each shape is compared, field by field, with the published schemas pinned in
  `tests/ops/autonomy/fixtures/l9_state_contract`.
- With the locked client present, a State that refuses or fails is named as such; the advice to rebuild
  the environment does not appear.
- One test per error: unreachable, timeout, refusal, server error, untrusted answer, not a packet,
  an empty answer, another shape, half a problem, a commit without its revision, a missing identity.
