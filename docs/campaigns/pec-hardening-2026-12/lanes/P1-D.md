# Lane P1-D — scope-disjoint parallel mutation on one target lineage (owner D2 = A)

## SPEC
Spec file: docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md
- Policy: `max_mutating_dispatches_per_target_lineage: 1` stays the default and behaves exactly as today. A new opt-in `scope_disjoint_mutation: {enabled: bool, max_concurrent_per_lineage: N}` with 1 ≤ N ≤ 8 (owner HX5) is enforced by BOTH validators. An unknown key or an out-of-range value is refused; there are no silent no-op fields.
- Admission: under the opt-in, two mutating tasks may share one lineage in a batch only when a proof shows their write scopes are disjoint at the batch base sha. Each scope is expanded against `git ls-tree` at that sha with the root-anchored matcher, and pattern-vs-pattern overlap is checked so new files cannot collide. The proof (`l9.campaign-scope-disjointness.v1`) is written to the program receipts and cited in each task's dispatch record. An unprovable pattern (for example `**`), an expansion error or a missing base falls back to today's exclusive lineage lock.
- Locks: under the opt-in, the exclusive lineage lock is replaced by per-scope write locks with glob-aware overlap (reuse autonomy/runtime/claims.py `resource_keys_overlap`) plus a shared lineage read lock. A task without a proof keeps the exclusive lock.
- Fan-in: after each batch's cherry-picks, the campaign-level validation re-runs on the combined head before the next batch is claimed. A failure blocks the next batch; a cherry-pick conflict still refuses the batch.
- G6b: parallel tasks can no longer collide on a sequential number (such as an ADR number); allocation is unique per lineage and recorded. Covered by a test.
- Tests: two disjoint tasks run in one batch; overlapping scopes serialize; `**` serializes; a missing proof serializes; default 1 behaves exactly as today; a combined-head validation failure blocks the next batch; N=9 is refused by both validators.
