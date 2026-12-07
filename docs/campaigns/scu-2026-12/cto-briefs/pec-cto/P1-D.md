# Lane P1-D — scope-disjoint parallel mutation on one target lineage (owner D2 = A)
Brief-Kind: builder

## EVIDENCE
Ledger D4, C1 and G6b; issues #1439 and #1475.
- `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml:11` sets `max_mutating_dispatches_per_target_lineage: 1`. Lines 5-7 say "1 is the only enforceable value", and lines 2-3 forbid silent no-op fields.
- The same check is duplicated in `peer_execution/autonomy/validate_autonomy.py:45-79` and `scripts/run_campaign.py:3359-3388`.
- `_plan_peer_task_batch` (run_campaign.py ~3440-3490) gives each mutating task an exclusive `ResourceLock("target-lineage:<target>")` plus `path:<output>` locks.
- Conflicts need exact key equality (`peer_execution/autonomy/resource_locks.py:18-33`, `models.py:38-60`); nothing is glob-aware. `autonomy/runtime/claims.py:68` `resource_keys_overlap` is glob-aware.
- Batch tasks fork from the same campaign HEAD and are cherry-picked one at a time (pec/controller.py:4003-4146).
- Nothing re-validates the combined head after fan-in.
- `writable_paths` are never expanded against a tree.

Reference helper C1 (scope_disjoint.py, from the master): it expands each campaign's scope against `git ls-tree -r --name-only <base>` and checks pattern-vs-pattern overlap. It emits `l9.campaign-scope-disjointness.v1` {base_sha, scopes, intersection_existing_files, intersection_patterns, disjoint}. Its matcher copied the right-anchored bug; use the fixed root-anchored matcher (L1-P1A, now on main, pec/contracts.py path_allowed).

## OWNER DECISION (D2 = A, verbatim from decisions.json)
D2: adopt: opt-in scope_disjoint_mutation N<=8, recorded disjointness proof at base tree, fail-closed fallback to lineage lock, glob-aware per-scope locks, combined-head re-validation after each batch; default 1 unchanged. Owner verbatim "1C 2A" (2026-12-03 ~22:20Z), relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW.

## WRITE PATHS
- `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml` (add the opt-in; the default stays 1)
- `environment/program-execution/peer_execution/autonomy/{validate_autonomy.py,resource_locks.py,models.py,scheduler.py}`
- `environment/program-execution/scripts/run_campaign.py` (the batch planner, the concurrency budget and the post-batch re-validation only; lane P1-B edits the mediation gate in the same file, so keep your hunks away from it)
- new module `environment/program-execution/peer_execution/autonomy/scope_disjoint.py` (C1 made permanent)
- G6b: the sequential-number allocator that parallel lanes collide on (find it, for example ADR numbering; name it in a CTO-STATUS before editing)
- new test `environment/program-execution/scripts/tests/test_pec_scope_disjoint_parallel.py` and the empty placeholder `..._audit.py` (module docstring only) in your first push
- `docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md`
- Policy: `max_mutating_dispatches_per_target_lineage: 1` stays the default and behaves exactly as today. A new opt-in `scope_disjoint_mutation: {enabled: bool, max_concurrent_per_lineage: N}` with 1 ≤ N ≤ 8 (owner HX5) is enforced by BOTH validators. An unknown key or an out-of-range value is refused; there are no silent no-op fields.
- Admission: under the opt-in, two mutating tasks may share one lineage in a batch only when a proof shows their write scopes are disjoint at the batch base sha. Each scope is expanded against `git ls-tree` at that sha with the root-anchored matcher, and pattern-vs-pattern overlap is checked so new files cannot collide. The proof (`l9.campaign-scope-disjointness.v1`) is written to the program receipts and cited in each task's dispatch record. An unprovable pattern (for example `**`), an expansion error or a missing base falls back to today's exclusive lineage lock.
- Locks: under the opt-in, the exclusive lineage lock is replaced by per-scope write locks with glob-aware overlap (reuse `autonomy/runtime/claims.py` `resource_keys_overlap`) plus a shared lineage read lock. A task without a proof keeps the exclusive lock.
- Fan-in: after each batch's cherry-picks, the campaign-level validation re-runs on the combined head before the next batch is claimed. A failure blocks the next batch; a cherry-pick conflict still refuses the batch.
- G6b: parallel tasks can no longer collide on a sequential number (such as an ADR number); allocation is unique per lineage and recorded. Covered by a test.
- Tests: two disjoint tasks run in one batch; overlapping scopes serialize; `**` serializes; a missing proof serializes; default 1 behaves exactly as today; a combined-head validation failure blocks the next batch; N=9 is refused by both validators.
