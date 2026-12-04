# Lane P1-D — scope-disjoint parallel mutation on one target lineage (owner D2 = A)

## SPEC
Spec file: docs/campaigns/pec-hardening-2026-12/lanes/P1-D.md
- Policy: `max_mutating_dispatches_per_target_lineage: 1` stays the default and behaves exactly as today. A new opt-in `scope_disjoint_mutation: {enabled: bool, max_concurrent_per_lineage: N}` with 1 ≤ N ≤ 8 (owner HX5) is enforced by BOTH validators. An unknown key or an out-of-range value is refused; there are no silent no-op fields.
- Admission: under the opt-in, two mutating tasks may share one lineage in a batch only when a proof shows their write scopes are disjoint at the batch base sha. Each scope is expanded against `git ls-tree` at that sha with the root-anchored matcher, and pattern-vs-pattern overlap is checked so new files cannot collide. The proof (`l9.campaign-scope-disjointness.v1`) is written to the program receipts and cited in each task's dispatch record. An unprovable pattern (for example `**`), an expansion error or a missing base falls back to today's exclusive lineage lock.
- Locks: under the opt-in, the exclusive lineage lock is replaced by per-scope write locks with glob-aware overlap (reuse autonomy/runtime/claims.py `resource_keys_overlap`) plus a shared lineage read lock. A task without a proof keeps the exclusive lock.
- Fan-in: after each batch's cherry-picks, the campaign-level validation re-runs on the combined head before the next batch is claimed. A failure blocks the next batch; a cherry-pick conflict still refuses the batch.
- G6b: parallel tasks can no longer collide on a sequential number (such as an ADR number); allocation is unique per lineage and recorded. Covered by a test.
- Tests: two disjoint tasks run in one batch; overlapping scopes serialize; `**` serializes; a missing proof serializes; default 1 behaves exactly as today; a combined-head validation failure blocks the next batch; N=9 is refused by both validators.

## Lane decisions

Approved by the CTO (session_01FYrDGZjJbJujMWivKHEk5R), 2026-12-04.

- **Proof citation.** Each task in a scope-disjoint batch is cited by a per-task
  receipt, `receipts/scope-disjointness/dispatch/<task_id>.json` (proof path and
  digest, base sha, the tasks sharing the lineage), plus a
  `TASK_SCOPE_DISJOINT_BATCH` trace event. The provider dispatch record itself is
  front-door code outside this lane and is not changed.
- **Fan-in validation.** No program-level validation exists, so "the
  campaign-level validation" is the union of the shared batch's declared
  `validation_commands`, run on a detached checkout of `campaign/<id>` after the
  batch's cherry-picks. A failure, or a missing integration branch, blocks the
  next batch.
- **G6b allocator.** No sequential-number allocator existed: ADR numbers were
  chosen by hand and only `ops/scripts/validate_adr_identity.py` caught a
  duplicate after the fact. `peer_execution/autonomy/sequence_allocator.py`
  allocates ADR numbers per target lineage above the highest number in the batch
  base tree, records them in `runtime/sequence-allocations.json` behind a file
  lock, refuses a number another task holds, and cites each task's numbers in
  `receipts/sequence-allocations/dispatch/<task_id>.json`. A scope naming an
  existing ADR is an edit, not an allocation. Two tasks naming the same new
  number never share a batch.
