# Lane CG-HOOK-HOSTED-READ — campaign cg-consolidation-12-11

Copy of the CTO lane spec (`.l9/cto-mode/lanes/CG-HOOK-HOSTED-READ.md`, CTO
workspace), carried in the lane's pull request. Priority HIGH.

## Acceptance

- Tests with a fake hosted transport show that hosted hydrate/search call
  `memory.hydrate` / `memory.search` and never spawn the local runtime.
- Local-carrier behaviour is unchanged (existing tests green).
- A `-32010` response surfaces as non-OK with the server's message, and nothing
  falls back to local.
- The plan-prefetch receipt carries the hosted receipt id.
- The existing `tests/ops/memory/**` hook suites stay green.
- Unknown argument fields are refused.

## Problem

The hook lane never reads hosted Memory (CG#1929: 0 TLS sessions to the hosted
memory endpoint, 0 records; CG#1957 retrieval-into-planning FAIL). Root cause at
main `97c7fb29`: in `ops/memory/hosted_hook_transport.py:108-112`,
`HOSTED_TOOLS` maps only `write`, `ingest_candidate` and `close`.
`ControlPlaneClient.hydrate` (`:897`) and `search` (`:966`) call `self._invoke`
(the local runtime) and never the remote path (`:360-410`,
`_carrier()` / `_hosted`). `plan_memory_prefetch.py` reaches those methods
through `ops.memory.cli --surface plan-prefetch hydrate|search`, and
`memory-hook-envelopes.json` already admits `hydrate` and `search` for
`plan-prefetch`.

## Change

1. Add `hydrate -> memory.hydrate` and `search -> memory.search` to
   `HOSTED_TOOLS`, shaping each call's arguments to the bound
   `l9_graphite_memory` 3.4.x `mcp_tools` schema. Read that schema from the
   installed package first; never guess field names. Refuse unknown fields.
   Reads never queue, batch, flush or relay. A hosted read failure is the
   outcome, never a silent local answer.
2. `ControlPlaneClient.hydrate` / `search`: when the carrier is HOSTED, call the
   hosted transport and parse with the existing `_checked` + `_read_status`.
   The local carrier, the relay and conflicts stay unchanged.
3. Change nothing in envelopes, writes, relay or identity; keep one token
   request per process.

## Write paths

`ops/memory/hosted_hook_transport.py`, `ops/memory/control_plane_client.py`,
`tests/ops/memory/**`, `docs/campaigns/mem-conv-12-10/**`, this file. Run the
targeted tests and the `tests/ops/memory` group only.

## Builder decisions (lane-local)

- `HostedHookTransport.read()` carries reads; `call()` (the record path the
  relay drain uses) refuses `hydrate` / `search`, so a read can never be queued.
- Argument sets are `HYDRATE_FIELDS` / `SEARCH_FIELDS`, asserted equal to the
  installed 3.4.7 `mcp_tools.CANONICAL_TOOLS` input schemas by test.
- `namespaces` is the read hints, else the write hint, matching the CLI's
  `--namespace` / `--group-id` rule.
- A refusal (`-32010`, `isError`, HTTP 403, undeclared field) is `REJECTED`
  with `hosted refusal: <server message>`; any other failure is
  `CANONICAL_UNAVAILABLE` with `hosted read unavailable: <reason>`. The relay
  carrier keeps reading locally, as before.
- The hosted receipt id reaches `OperationOutcome.integration_receipt`
  (`canonical_receipt_id`, `transport: hosted-mcp`). Surfacing it in the
  plan-prefetch file needs `ops/hooks/plan_memory_prefetch.py` and
  `ops/memory/hydration.py`, which are outside this lane's write paths: raised
  to the CTO as a CTO-QUESTION.
