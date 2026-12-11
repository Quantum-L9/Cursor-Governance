# MEM-LIFECYCLE-QUAL — lane spec

The CTO brief below is verbatim as received from session_01X2K62JGXC5EbPGMKJzDqH8 on 2026-12-11T02:49:17Z (its `&lt;`/`&gt;` relay entities are decoded to `<`/`>`). Evidence: [`../evidence/MEM-LIFECYCLE-QUAL.md`](../evidence/MEM-LIFECYCLE-QUAL.md).

Brief-SHA256: 7d294a9a59be7009977d5434d6963adf6424e3861c9459ee223b116321f17728

```text
CTO ASSIGN MEM-LIFECYCLE-QUAL

Brief-Kind: builder

# Lane MEM-LIFECYCLE-QUAL — prove the hook lifecycle on main after CG#1946 + CG#1948, reconcile the friction issues

Campaign: mem-conv-12-10 (sub-CTO MEMORY session_01X2K62JGXC5EbPGMKJzDqH8). Master REALLOCATION 2026-12-11:
Memory owns CG Memory-path qualification and remediation.
Repository: Quantum-L9/Cursor-Governance (write: evidence docs only; issue comments/closures listed below).
Quantum-L9/l9-graphiti-memory (read).

Operator mandate (binding): ARCHITECTURE FROZEN. NO NEW FEATURES. NO PEC. This lane writes NO code. It runs the
existing hooks on current main, records real observed outcomes, and never fabricates evidence: a row you cannot
prove stays GAP/UNKNOWN with the reason. ACTIVE AUTONOMY DIRECTIVE (L9-AUTONOMY-001..003) applies.

Start gate: OPEN. Bound revisions: Cursor-Governance origin/main at your start, which must contain c589e838
(CG#1946 MEM-CHILD-DRAIN: swarm-child Stop drains owed hook records) and 45f3e356 (CG#1948 MEM-PROBE-ORDER:
SessionStart probe ordering / interpreter choice). l9-graphiti-memory v3.4.7 (f7e3df4) deployed on C1
(`https://memory.quantumaipartners.com/readyz` package_version 3.4.7). Prior runs stand as recorded:
CG#1903 (canary 1) and CG#1926 (canary 2: S5/S7 PASS; P6 FAIL and P5 flush FAIL on the swarm-child skip;
F0 FAIL `health=UNBOUND` 6 s before session-deps installed 3.4.7). Read both evidence files first and record
the new results beside them.

You are a RESUMED session reused with fresh context and you are a swarm child of the Memory CTO, which is
exactly the case CG#1946 fixed.

## SPEC

Lane spec file the PR carries: `docs/campaigns/mem-conv-12-10/lanes/MEM-LIFECYCLE-QUAL.md` (this brief verbatim
plus `Brief-SHA256: <hex>`). Evidence file: `docs/campaigns/mem-conv-12-10/evidence/MEM-LIFECYCLE-QUAL.md`.

Authority: `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md` (rows S5, S7, P5, P6) and
`docs/campaigns/MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md`. The CTO authorizes exactly these runs:

1. **F0 — binding proof.**
   - Resumed row: quote verbatim this session's latest SessionStart memory lines (`health=...`,
     `transport=...`, `hook_carrier=...`) and the `l9_graphite_memory-*.dist-info` version in
     `$HOME/.cursor-governance/.venv` and in the workspace `.venv`. PASS only if SessionStart itself reported
     health OK at 3.4.7, with no UNBOUND.
   - Fresh row: you are not a fresh container. Record it as GAP "needs a fresh container; supplied by the
     next fresh Memory launch". Never synthesize it.
   - Name which interpreter the probe chose and show that it matches CG#1948's intended order (file:line).
2. **S7 / S5 — Claude SessionEnd canary (rerun on main).** Set `L9_MEMORY_SESSION_END_WRITES=1` for one
   invocation of `environment/agents/adapters/claude-code/hooks/session_end_close.py` through its normal entry
   point, on the carrier SessionStart reports. Record the hosted receipt (status, record id, namespace, class,
   tags incl. `carrier:*` / `hook-surface:*`) and the number of hook tokens in the window (§8.15). Unset the
   switch immediately after.
3. **P6 / P5 — make pr canary from a swarm child.** Your lane PR's first publication IS the canary: run
   `L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr` for that one publish only. Record the queued
   publication, then the Stop-hook flush. The flush is now expected to drain via CG#1946 instead of
   `skipped_swarm_child`. Record its hosted receipt and the token count per window. Every later publish runs
   with the switch unset.
4. **Close-conflict evidence (CG#1953).** The MEM-CHILD-DRAIN builder's `/end-session` repair-write for prior
   session b79638a9-f1ca-4238-8b48-5045b1a1efa5 admitted continuation 852848b3 but the close returned
   `close_conflicted` / `IDEMPOTENCY_CONFLICT` (op 5e1d00bb). Read the code path only and classify it per
   rules/95: expected idempotent re-close vs defect. Name file:line. If it is a defect, write it as a
   CTO-QUESTION. Do not retry the close, and do not fix it in this lane.
5. **Read back by id.** Read each canary record back by its receipt id through a sanctioned read route. If the
   only route is the agent-lane L9-Memory connector and it is absent (operator item CNV-6), record GAP naming
   CNV-6. Never use operator CLI `write`/`ingest`, and never read the provider directly.
6. **Reconcile issues #1938, #1932, #1922, #1909.** For each: read it, map its claimed failure to the rows
   above, then post one comment with the evidence (rows, receipts, commit SHAs) plus the footer from your
   system prompt.
   - Close the issue (`state_reason: completed`) ONLY when your evidence directly proves its failure no longer
     reproduces on main.
   - Otherwise leave it open and say what is still unproven (for example, the fresh-container row).
   - Do not close anything on reasoning alone.

Acceptance criteria:
- The evidence file gives, per row (F0-resumed, F0-fresh, S5, S7, P5, P6, close-conflict, read-back): command,
  exit code, receipt JSON (redacted of secrets), token count where applicable, and verdict PASS / FAIL / GAP with
  the reason, beside the CG#1903 / CG#1926 results.
- Both switches are unset in every command outside the one canary invocation each (show it).
- A FAIL is reported as evidence, never retried into a PASS by changing inputs. A hook defect found is a
  CTO-QUESTION naming file:line, not a fix in this lane.
- Issue actions are listed in the evidence file (comment URL, closed or open + reason).
- No file outside WRITE PATHS changes.

## WRITE PATHS

- `docs/campaigns/mem-conv-12-10/lanes/MEM-LIFECYCLE-QUAL.md`
- `docs/campaigns/mem-conv-12-10/evidence/MEM-LIFECYCLE-QUAL.md`

## PUBLISH

Start from a fresh worktree off origin/main (`agent_worktree_start.sh`). Scoped commits, then
`l4_local.py begin --contract-id MEM-LIFECYCLE-QUAL`, then `authorize-release`. Then, as a separate call, the
canary publish in item 3 (`L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr`). Every later update of the PR
is plain `PR_REMEDIATE=0 make pr`. Subscribe to the PR and drive it green. Then report
`CTO-STATUS: ready-to-merge Quantum-L9/Cursor-Governance#<n> <head>` and `CTO-STATUS: idle`. Never merge.
```
