# CTO ASSIGN MEM-G4 to pool slot P3 (MEM-CG-A) — a session close never fabricates a zero source SHA

Defect, verified by the CTO at Cursor-Governance main. Re-verify it.
- `ops/graphiti/hydration/close_session.py:671` passes `source_sha=head or "0" * 40` to `capsule.to_governed_candidate(...)`.
- `ops/memory/session_contracts.py` (around 190-218) requires a non-empty `source_sha` because it "binds freshness to the checkout". A forty-zero SHA satisfies the check while asserting a checkout that does not exist. Resume readers then treat a fabricated freshness binding as real.

Required change:
1. When `head` cannot be resolved, do NOT ingest a continuation with a fabricated SHA. Record the close as incomplete:
   - add a report entry naming the reason ("head unresolved; continuation not written");
   - use the existing incomplete-close outcome, the same one a killed or unavailable close uses (`close_incomplete`, which SessionStart surfaces as CLOSE_GAP and `/end-session` repairs);
   - make no Memory call for that continuation.
   Cite the existing incomplete-close path you reuse. Do not add a new status.
2. Search the rest of `ops/graphiti/hydration/close_session.py` for any other `"0" * 40` or equivalent placeholder SHA and treat it the same way. Name each in the PR.
3. Tests, in the existing close-session test module (find it under `tests/`; name it in the PR) or in a new `tests/ops/graphiti/test_close_session_unresolved_head.py`:
   - head unresolved → no ingest_candidate call, and the report says incomplete with the reason;
   - head resolved → behaviour unchanged from main.
   Use fakes only.
4. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G4.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G4.md`
- `ops/graphiti/hydration/close_session.py`
- the existing close-session test module, or `tests/ops/graphiti/test_close_session_unresolved_head.py`

## NON-GOALS
- No change to session_contracts.py, hooks, envelopes, transport or relay. No change to the default-off switches of MEM-G11 (CG#1634, now merged). No new status value. No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the owning tests and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G4.md`
- With HEAD unresolved, close_session makes no continuation ingest and reports the close incomplete with its reason through the existing incomplete-close path, proven by a test.
- With HEAD resolved, close_session behaves exactly as on main, proven by a test.
- No placeholder SHA remains in close_session.py, and the PR diff touches only the WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main (fetch fresh). Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge.

## OPERATOR DECISIONS (binding)
Your launch brief's decision block still binds, plus MEM11–MEM22. MEM20: read-only repository attachment is pre-authorized.
