Brief-Kind: builder

# Lane MEM-HOOK-CANARY — live hook-write canaries S5/S7 (Claude SessionEnd) and P5/P6 (make pr)

Campaign: mem-conv-12-10 (Convergence Day 2026-12-10, sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8),
MEMORY sequence step 4 (resume the Dec 7 memory-hook qualification campaign).
Repository: Quantum-L9/Cursor-Governance (write: evidence docs only). Quantum-L9/l9-graphiti-memory (read).

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. NO PEC (Claude Code only). This lane writes
NO code. It runs the existing hooks, records real observed outcomes, and never fabricates evidence: a row you
cannot prove stays GAP/UNKNOWN with the reason. ACTIVE AUTONOMY DIRECTIVE (L9-AUTONOMY-001..003) applies.

Start gate: the CTO sends `GATE` once MEM-REBIND-347 (CG pin 3.4.7) has merged. Bound revisions are then
Cursor-Governance origin/main at that merge, and l9-graphiti-memory v3.4.7 (f7e3df4) deployed on C1
(`https://memory.quantumaipartners.com/readyz` package_version 3.4.7).

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-HOOK-CANARY.md` (this brief verbatim
plus `Brief-SHA256: <hex>`). Evidence file: `docs/campaigns/mem-conv-12-10/evidence/MEM-HOOK-CANARY.md`.

Authority: the plan `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md` (rows S5, S7, P5,
P6) and the reconciliation `docs/campaigns/MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md` (gap G1). The
plan states the Memory CTO runs or authorizes one canary per surface; the CTO authorizes exactly these two:

1. **S7 / S5 — Claude SessionEnd canary.** In your session only, set `L9_MEMORY_SESSION_END_WRITES=1` for one
   invocation of the existing Claude SessionEnd close hook
   (`environment/agents/adapters/claude-code/hooks/session_end_close.py`) through its normal entry point, on the
   hosted carrier SessionStart reports (`hook_carrier=hosted`). Record: the hosted receipt (status, record id,
   namespace, class, tags incl. `carrier:hosted` and `hook-surface:*`), the number of hook tokens issued in the
   window (§8.15: at most one per SessionEnd; a refused token is not retried in-process). Unset the switch
   immediately after.
2. **P6 / P5 — make pr canary.** Your own lane PR's first publication IS the canary: run
   `L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr` for that one publish only. Record the queued
   publication, the flush, its hosted receipt and the token count per window (§8.15 item 2: a publish queues and
   does not send; the flush uses one token per window). Every later publish of the PR runs with the switch unset.
3. **Read back by id.** Read each canary record back by its receipt id through a sanctioned read route. If the
   only sanctioned read route is the agent-lane L9-Memory connector and it is not present in your session
   (operator item CNV-6), record read-back as GAP naming CNV-6. Never use the operator CLI `write`/`ingest`, and
   never read the provider directly.
4. The Cursor SessionEnd canary stays GAP (no Cursor surface in this campaign; master ruling).

Acceptance criteria:
- The evidence file gives, per row (S5, S7, P5, P6): command, exit code, receipt JSON (redacted of secrets),
  observed token count, read-back result, and verdict PASS / FAIL / GAP with the reason.
- Both switches are unset in every command outside the one canary invocation each (show it).
- A FAIL is reported as evidence, never retried into a PASS by changing inputs; a hook defect found is a
  CTO-QUESTION naming file:line, not a fix in this lane.
- No file outside WRITE PATHS changes.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/lanes/MEM-HOOK-CANARY.md`
- `docs/campaigns/mem-conv-12-10/evidence/MEM-HOOK-CANARY.md`

## PUBLISH

Scoped commits, `l4_local.py begin --contract-id MEM-HOOK-CANARY`, `authorize-release`, then (separate call)
the canary publish in item 2 (`L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr`); every later update of the
PR is plain `PR_REMEDIATE=0 make pr`. Subscribe to the PR, drive it green, report `CTO-STATUS: ready-to-merge
Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.

Brief-SHA256: 67333c78a3d4d672addcbf7d5b338f9abf3bd21f419bbe7812637d20698f7436 (sha256 of the brief text above this line, as dispatched)
