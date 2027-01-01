# ARCHIVE-CHECK — archive on a real branch inventory, not the host flag

Campaign `ci-core-analyze-01`. Builder lane (P2), one PR in
Quantum-L9/Cursor-Governance.

## Finding (conformance-auditor CTO)

The CTO archive sweep ("archive idle agents whose work is pushed", an operator
directive) trusts the host `unpushed_work` flag. That flag counts a merged local
branch whose remote was deleted as unpushed: a false positive, confirmed on
session_01X2K62GCmude1UGE8b6cdPV.

## Task (restated from the lane brief)

1. Find where the sweep and archive readiness are checked. If no check exists,
   add a small child-side command that emits a machine-readable clean/unclean
   report.
2. The inventory covers every local branch and worktree:
   - commits reachable from no origin ref are UNPUSHED;
   - a branch whose upstream is gone is CLEAN only if its tip is reachable from
     origin's default branch (merged) or from another origin ref;
   - uncommitted tracked changes are DIRTY;
   - untracked files are listed but do not block (scratch).
3. The CTO's archive rule becomes: archive only on a clean report from this
   inventory. The host flag is advisory only.
4. Update the CTO protocol text. Keep `MODE.yaml` hunks disjoint from PROTO-READ's
   read-only rule and from LCTO-D9's lane-lifecycle text (around :740).

Fence: `cto_mode.py`, `session_role.py`, `first_publication_gate.py` and
`coding_agent_binding_gate.py` are not edited.

## Where readiness was checked

- No code gated the sweep. `invariants.pool_legibility` and the check-in step
  told the CTO to archive "a finished slot", so the CTO read the host flag.
- The one consumer of host-reported unpushed work in code is
  `cto_campaign.py pool reconcile` (B9 stand-down). It required the child's final
  line to name every branch the host reported, so the false positive also blocked
  stand-down.
- `session_debt.py publish_debt` checks only the current branch's HEAD, so it is
  not an inventory.

## Changes

- `ops/autonomy/branch_inventory.py` (new): `branch_inventory.py [ROOT...]`
  prints `l9.branch-inventory/v1` JSON and exits 0 when clean, 1 when not, 2 when
  it cannot run.
  - Origin is mirrored with `git fetch --prune` into `refs/l9/inventory/origin/*`,
    so a cloud clone's single-branch refspec or a stale `refs/remotes/origin/*`
    cannot decide the answer.
  - Every local branch, and every worktree's detached HEAD, is checked with
    `git rev-list <tip> --not --glob=refs/l9/inventory/origin/*`: any commit
    listed is UNPUSHED.
  - Every worktree's tracked changes are DIRTY; untracked files are listed and
    never block.
  - Every local tag whose commit is reachable from no origin branch or tag, and
    every stash entry, is UNPUSHED. Origin tags are mirrored into
    `refs/l9/inventory/origin-tags/*`, so a pushed tag never blocks. (Auditor
    finding on #1642 @ adf70d4e: a stash and a local-only tag read clean.)
  - Every other local ref naming a commit (for example rule 49's SessionEnd
    preserve refs, `refs/l9/preserved/session/<id>`) is checked the same way;
    only remote-tracking refs and the inventory's own mirror are exempt.
    (Auditor finding, round 2 @ 414ee8d1.)
  - An unreachable origin gives `origin.status: UNKNOWN` and `clean: false`
    (fail closed).
  - The output is sorted, carries no clock, and is byte-identical across runs.
- `ops/autonomy/cto_campaign.py`: `pool reconcile --inventory FILE` and
  `reconcile_stand_down(inventory=...)`. The report must be clean. A host-reported
  branch the inventory proves CLEAN is listed under
  `host_unpushed_cleared_by_inventory` instead of counting as a gap. Without
  `--inventory`, behaviour is unchanged.
- `governance/cto-mode/MODE.yaml`: `invariants.pool_legibility` and the
  check-in "keep the pool legible" step now say archive only on a clean
  inventory, with the host flag advisory. No other section is touched.

## Acceptance (tests/ops/autonomy/test_branch_inventory.py)

| Criterion | Test |
|---|---|
| A merged branch with its remote deleted is CLEAN (the false positive) | `test_merged_branch_with_its_remote_deleted_is_clean` |
| A branch with commits on no origin ref is UNPUSHED | `test_branch_with_commits_on_no_origin_ref_is_unpushed`, `test_upstream_gone_and_unmerged_is_unpushed`, `test_detached_worktree_with_an_unpushed_commit_is_unpushed` |
| An uncommitted tracked change is DIRTY | `test_uncommitted_tracked_change_is_dirty` |
| Untracked scratch does not block | `test_untracked_scratch_is_listed_and_does_not_block` |
| Machine-readable and deterministic | `test_report_is_machine_readable_and_deterministic`, `test_cli_exit_codes` |
| Another origin ref carrying the tip is CLEAN | `test_branch_carried_by_another_origin_ref_is_clean` |
| Fail closed on an unreachable origin | `test_unreachable_origin_fails_closed` |
| A stash entry, or a commit carried only by a local tag, is not clean; a pushed tag never blocks (auditor) | `test_audit_a_stash_entry_is_not_clean`, `test_audit_a_commit_carried_only_by_a_local_tag_is_not_clean`, `test_audit_a_pushed_tag_does_not_block` |
| Work held only by a preserved-session ref is not clean; one already on origin never blocks (auditor, round 2) | `test_audit2_work_held_only_by_a_preserved_session_ref_is_not_clean`, `test_audit2_a_preserved_ref_already_on_origin_does_not_block` |
| The archive gate uses the inventory, with the host flag advisory | `test_reconcile_clears_a_host_false_positive_on_a_clean_inventory`, `test_reconcile_refuses_an_unclean_inventory_whatever_the_host_says`, `test_reconcile_cli_takes_the_inventory_file`, `test_cto_protocol_archives_only_on_a_clean_inventory` |

## Residual (stated, not hidden)

A squash merge leaves the branch's commits reachable from no origin ref. A
squash-merged branch whose remote was deleted therefore reads UNPUSHED. This
errs toward keeping a session, never toward archiving unpushed work.

Closed on 2026-12-31 by lane ARCHIVE-SQUASH
(`docs/campaigns/12-31-26/autonomy/lanes/ARCHIVE-SQUASH.md`): such a branch is CLEAN when
its tip is the head commit of a merged pull request in origin's repository.

## Not run

The full suite is CI's (`full suite NOT RUN (gate)`).
