# Lane SAFE-MERGE-CHAIN — campaign cg-consolidation-12-11

Copy of the CTO lane spec (`.l9/cto-mode/lanes/SAFE-MERGE-CHAIN.md`, CTO
workspace), carried in the lane's pull request.

## Spec

- `ops/autonomy/stack_safe_merge.py` recognises only ONE pure base merge after
  the audited head. #2014 had two (`5e82ce66`, `31550a2a`) after audited head
  `30bc3d24`, and the tool reported `VERDICT_EARLIER_HEAD` although the lane
  files were byte-identical.
- Accept a chain of base merges after the audited head when every commit in it
  is a first-parent merge whose second parent is on the base branch, and the
  diff between the audited head and the live head is zero on the lane's own
  files (the paths of the audited PR diff). Refuse everything else as today.
- Tests cover: a chain of 2 or more pure base merges is accepted; a chain with a
  non-merge commit is refused; a merge that changes a lane file is refused; the
  existing single-merge case is unchanged.

## Builder decisions (lane-local)

- The carry lives in `ops/autonomy/merge_policy.py` (`pure_merge_carry`), which
  `stack_safe_merge.py` calls through `merge_policy.evaluate`; the fix is there,
  not in `stack_safe_merge.py`.
- The single-merge test runs first and is unchanged (`_single_merge_carry`,
  same reasons). The chain (`base_merge_chain_carry`) is tried only when neither
  parent of the live head holds a PASS.
- The chain walks first parents from the live head, at most
  `MAX_BASE_MERGE_CHAIN` (20) merges, until a first parent holds a PASS that
  `audit_verdict.verify` accepts at that sha. Each link must be two-parent with
  its second parent on the base branch.
- Each link also passes the existing per-merge test: no path changed on both
  sides of the merge (a conflict resolution is not a pure merge).
- Lane files are the audited PR diff: `changed_paths(merge_base, audited)`,
  with the merge base from `MergeFacts.merge_base`. An unproven merge base or an
  empty lane carries nothing. Then `changed_paths(audited, live) ∩ lane` must be
  empty.
- Any read failure is unproven and carries nothing; required checks are still
  read at the live head.
