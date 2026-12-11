Brief-Kind: builder

# Lane MEM-DEMO-RETRIEVAL — hosted memory retrieval reaching agent cognition through the existing plan-prefetch path

Campaign: mem-conv-12-10 (sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8), Convergence-Day MEMORY step 6.
Repository: Quantum-L9/Cursor-Governance (write: evidence docs only).

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. NO PEC. No new code, schema, adapter or retrieval
algorithm. Use only the existing `plan-prefetch` hook surface (`ops/config/memory-hook-envelopes.json` admits
resolve/health/capabilities/hydrate/search/conflicts) via `ops/hooks/plan_memory_prefetch.py`, on the hosted carrier.
Fabricated benefit is a FAIL. ACTIVE AUTONOMY DIRECTIVE (L9-AUTONOMY-001..003) applies.

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-DEMO-RETRIEVAL.md` (this brief verbatim plus
`Brief-SHA256: <hex>`). Evidence file: `docs/campaigns/mem-conv-12-10/evidence/MEM-DEMO-RETRIEVAL.md`.

1. Pick one REAL open engineering question in this campaign whose answer exists as a hosted memory record (for
   example the session-continuation records written by MEM-HOOK-CANARY-2's S7 canary — ingest
   `3170ef91-51d9-4559-b895-46cc323aac6c`, close receipt `c271705c-f7e8-4a2e-8bb1-c58b8e1484cc` — or any other hosted
   record in namespace `cursor-governance`). State the question and what you would have done WITHOUT memory.
2. Trigger the existing plan-prefetch path exactly as it runs in production (a planning route naming `l9-plan` or
   `l9-plan-simple`, or its documented explicit CLI invoke) so that it hydrates from the hosted store and writes
   `.l9/memory/plan-prefetch.json`. Record the command, exit code, carrier (must be hosted, not the container's
   local scratch store), record ids returned, and the receipt verbatim (no secrets).
3. Produce the plan the planning skill emits, citing `MEMORY_PREFETCH` with the record ids, and show the concrete
   difference the retrieved record made (a step added, removed or corrected versus step 1's no-memory answer).
4. If the hosted hydrate returns no records, or only the local scratch store answers, record FAIL/GAP with the exact
   output; never seed a record to make it pass, and never use the operator CLI `write`/`ingest`.

Acceptance criteria:
- Evidence shows hosted retrieval (record ids + carrier) and a plan whose content demonstrably depends on it.
- No file outside WRITE PATHS changes.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/lanes/MEM-DEMO-RETRIEVAL.md`
- `docs/campaigns/mem-conv-12-10/evidence/MEM-DEMO-RETRIEVAL.md`

## PUBLISH

Scoped commits, `l4_local.py begin --contract-id MEM-DEMO-RETRIEVAL`, `authorize-release`, then as a separate call
`PR_REMEDIATE=0 make pr`. Subscribe, drive green, report `CTO-STATUS: ready-to-merge
Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.

Brief-SHA256: a62e4a79af74a124d01f670f77770884f6025faafdd0e3ebbb5b95c648a6fa9e (sha256 of the brief text above this line, as dispatched in CTO ASSIGN MCV-A4; HTML entities decoded)
