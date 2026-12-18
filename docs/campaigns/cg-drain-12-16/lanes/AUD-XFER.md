# Lane AUD-XFER — automate the auditor-to-builder test-patch handoff; fix #2192

Campaign: cg-drain-12-16 · Master CTO: session_0144YsS2LFjbsxeV43XGghwv · Brief-Kind: builder
Founder direction: `eliminate_manual_auditor_patch_relay` (OPERATION_COMPOUNDING_NIGHT, DR22).
Decisions: DR13 finish what was started; DR1 activate and connect, not construct. Reuse
existing capabilities; add no service.

## Current state (verified on main)

- #2176 merged; `docs/campaigns/cg-drain-12-16/cto-grants.json` registers auditor AUD2
  (session_0144YsS1rKDF5qZaaU76qtjx).
- `ops/autonomy/first_publication_gate.py` already recognizes auditor commits applied by
  builders (registration, authorship, session identity, trailers, test-only scope).
- `ops/autonomy/session_role.py` tracks auditor-owned test content and acknowledges host
  attestation is unavailable (CA-Q7, #1623).
- Tonight's transport was manual: AUD2 printed `git format-patch` output, the master copied
  it, rebuilt it byte-identical against AUD2's sha256, sent it base64-encoded, and the builder
  ran `git am`. Three patches: MEM-G6 (387e56c3…), RECON-1 (7eb6cfde…), MC-A273 (55db39bd…).

## Spec

A. Census and select the smallest sufficient existing mechanism, in this order, with evidence:
   1. authenticated cross-session event retrieval (`get_event` / `list_events` by immutable
      session id + event uuid), provenance read from the registered auditor session id, never
      from payload claims;
   2. CTO orchestration forwarding the original bytes mechanically;
   3. existing authorized immutable artifact storage;
   4. a machine-readable GitHub PR comment, only if publication authority and provenance hold;
   5. a new service: defer, do not build.

B. Implement the selected route as a deterministic helper (e.g. `audit_patch.py
   export|fetch|apply`). Bind each transfer to campaign, finding_id, target repo, PR,
   audited_head, auditor session, source commit, source event id and the sha256 of the
   original patch bytes (base64 on the wire). Verify provenance independently of the payload
   (registered auditor in `cto-grants.json` on main; source session id read from the host).
   Reject stale heads, digest mismatches, unregistered auditors, non-test paths, replays and
   duplicate application. Apply with `git am`, unedited, preserving authorship and trailers.
   The existing `first_publication_gate` rules stay the enforcement; change none of them.

C. Fix #2192 (`session_role.py` commission-event parse): preserve the untrusted-data boundary
   and the single-event requirement; accept valid wrapped and unwrapped responses; reject
   malformed, ambiguous, forged and multi-event responses. Do not present this as resolving
   host attestation.

D. Reconcile and report, do not rewrite law: the l9-pr-audit skill requires auditor-owned
   stacked PRs, the AUD2 brief forbids auditor-owned PRs, and the gate recognizes
   builder-applied auditor commits. Record the conflict with file:line citations and propose
   the minimal canonical amendment as a CTO-QUESTION. No edit to CANONICAL_LAW, AGENTS.md or
   the skill contract unless the CTO answers yes.

E. Acceptance: tests for byte-identical receipt, preserved auditor authorship, rejection of
   tampering, replay, stale head, unregistered auditor and non-test files, and the #2192 parser
   cases; a procedure doc for future auditor–builder pairs; one live two-session demonstration
   if the host permits (else record the missing capability); targeted tests run; full suite
   reported NOT RUN (gate).

## Write paths

- the selected helper under `ops/autonomy/` and its tests under `tests/ops/autonomy/`;
- `ops/autonomy/session_role.py` (#2192 parse fix only) and its tests;
- `docs/campaigns/cg-drain-12-16/lanes/AUD-XFER.md`;
- a procedure doc under `docs/campaigns/cg-drain-12-16/`.

## Non-goals

No fabricated host attestation; no publication-gate bypass or weakening; no builder edits to
auditor tests; no new service; no change to merge authority; no reopening of the three patches
already delivered. `ops/autonomy/ci_triage.py` is owned by FIX-2187 and is not touched.

## Publish

Scoped commits, `.l9/pr/pr-intent.json`, `l4_local.py authorize-release` (own call), then
`PR_REMEDIATE=1 make pr` (own call). PR body says "Fixes #2192". Own the PR to green; never
merge (Founder merges Cursor-Governance).
