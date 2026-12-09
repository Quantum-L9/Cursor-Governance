# MEM-G6 — hook envelopes admit no operation the memory server forbids for hook principals (RECONSTRUCTED)

Campaign memory-12-07-26 (continued under MEM-FR01). Repository: Quantum-L9/Cursor-Governance.
Coordinator: Memory CTO session_0144YsS1PeqpLHhHQpgMJLRH. Approved by master CTO ANSWER M-MEM-002
(decision MEM-FR01-D2: A).

## RECONSTRUCTED — provenance

The original MEM-G6 lane spec, the auditor commit `0f3cfd75` (blob `c96f4156` of
`tests/ops/memory/test_hook_envelope.py`) and the builder branch `agent/p3-mem-cg-a/MEM-G6`
(`3b61a45`, `3a2c6efd`) were lost with their container and are on no pushed ref. The previous
Memory CTO, auditor and builder sessions are not readable from this account. This spec is
reconstructed from the surviving record and the code:

- MEM9 (l9-graphiti-memory#197 / Cursor-Governance#1198): "G6 envelope vocabulary drift, distill on
  hook surfaces is server-forbidden".
- MEM23 (same registries): MEM-G6 "narrows hook envelopes (server forbids distill for hook
  principals)"; the doctrine amendment (rule 03, ADR-0033) is the CG CTO's separate PR after MEM-G6.
- Server: `Quantum-L9/l9-graphiti-memory` `src/l9_graphite_memory/authz/hook_principal.py`
  `HOOK_FORBIDDEN_OPERATIONS` contains `distill` and `phase_lock` (a binding listing one is refused by
  name at startup); `HOOK_OPERATION_TOOLS` has no `distill` or `phase_lock`.
- Client: Cursor-Governance `ops/config/memory-hook-envelopes.json` lists `distill` and `phase_lock`
  in `write_operations` (around line 28) and `distill` in the `cursor-session-end` and
  `claude-session-end` `allowed_operations` (around lines 76 and 103); `max_bytes_note` /
  `record_class_note` (around lines 160-161) describe distill as a hook operation.
  `ops/graphiti/hydration/close_session.py` calls `distill` on the hook lane;
  `ops/memory/control_plane_client.py` `distill` (around line 1335) guards it as a hook operation.

## Required change

1. `ops/config/memory-hook-envelopes.json`: no surface's `allowed_operations` contains `distill` or
   `phase_lock`; `write_operations` no longer lists them. Update the two notes so they no longer
   describe distill as a hook-lane operation. Nothing else in the file changes.
2. The hook-lane client refuses `distill` and `phase_lock` on every hook surface as
   `REJECTED:envelope` before any spawn, relay or network call (whatever the binding or carrier).
3. A session-end close (`close_session`, Claude and Cursor surfaces) still completes: the close
   record is written as on main, and distill is reported as skipped (not run, not a fault, not
   `ok`), never as a failure that fails the close.
4. Every other operation and surface behaves exactly as on main.
5. Commit this spec verbatim at `docs/campaigns/memory-12-07-26/lanes/MEM-G6.md` (first commit).

## Locked tests

The Memory auditor (session_0144YsS3gHmnZQ2j8WiV3svX) authors 6 tests in
`tests/ops/memory/test_hook_envelope.py` from this spec, delivered as a signed commit through the
AUD-PATCH-ROUTE `git am` route. The builder never edits them.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G6.md`
- `ops/config/memory-hook-envelopes.json`
- `ops/memory/hook_envelope.py`
- `ops/memory/control_plane_client.py`
- `ops/graphiti/hydration/close_session.py`
- `tests/ops/memory/test_hook_envelope.py` (auditor-locked; builder applies the auditor patch only)
- `tests/ops/memory/test_close.py`, `tests/ops/memory/test_hosted_hook_carrier.py`,
  `tests/ops/memory/test_hook_relay.py` (only where they assert the old behaviour this spec reverses)

## NON-GOALS
- Doctrine files (`rules/03-*.mdc`, ADR-0033, CANONICAL_LAW) are out of scope (MEM23).
- No change to the memory server, grants, namespaces, the agent lane (`memory.write_agent`,
  `write_governed`), or the switches `L9_MEMORY_SESSION_END_WRITES` / `L9_MEMORY_PR_PUBLISH_WRITES`.
- No weakened, skipped or deleted test; an existing assertion of the reversed behaviour is changed
  to the new contract and named in the PR.

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G6.md`
- No hook surface in `ops/config/memory-hook-envelopes.json` admits `distill` or `phase_lock`, and `write_operations` lists neither, proven by a test.
- The hook-lane client refuses `distill` and `phase_lock` as `REJECTED:envelope` before any spawn, relay or network call, proven by tests.
- A session-end close still writes its close record and reports distill as skipped, not failed, proven by a test.
- Every other surface and operation behaves as on main (existing tests pass unchanged except the named reversed assertions).
