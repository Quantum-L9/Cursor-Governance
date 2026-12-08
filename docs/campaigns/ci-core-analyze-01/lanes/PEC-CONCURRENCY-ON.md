# Lane PEC-CONCURRENCY-ON (P0) — PEC maximum concurrency inside each execution instance

Campaign `ci-core-analyze-01`, CTO ASSIGN `[M-89-B]` from `session_01X2K62HQm161oxvQHXctmSb`.
Lane repository `Quantum-L9/Cursor-Governance`. Operator directive "PEC Maximum Velocity"
(2026-12-08), relayed by the master. Follows PEC-VELOCITY (#1671, 8 containers per host).

## Task

Enable PEC maximum concurrency in
`environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml`:

```yaml
limits: {max_active_dispatches: 8, max_mutating_dispatches: 8, max_mutating_dispatches_per_target_lineage: 1}
scope_disjoint_mutation: {enabled: true, max_concurrent_per_lineage: 8}
```

- Eight concurrent coding workers must be usable for independent mutations inside each PEC
  execution instance.
- Keep the exclusive lineage fallback for overlapping or unproven write scopes.
- Use only what exists: scope-disjointness proofs, glob-aware ownership locks, sequence
  allocation, isolated worktrees, combined-head validation, governed publication. No new
  scheduler, concurrency framework, execution mode or coordination layer.

Principle: concurrency is the default wherever work is independently executable. Serialize
only on a demonstrated dependency, a resource constraint, an overlapping mutation scope or
an applicable authority restriction.

## Acceptance criteria (failing-first, through the existing suite)

All in `environment/program-execution/scripts/tests/test_pec_scope_disjoint_parallel.py`
`MaximumConcurrencyTests`, driven by the SHIPPED policy and the runner's REAL budget
(`_peer_concurrency_budget`, authority ceiling included); only the target repository path
is patched.

| Criterion | Test |
|---|---|
| Validators accept 8/8/1 + enabled/8; the runner's budget is 8/8 and the lineage limit 8 | `test_shipped_policy_is_eight_by_eight_with_scope_disjoint_on` |
| 8 independent mutating tasks with disjoint scopes are planned in one batch, with a recorded proof | `test_eight_disjoint_mutating_tasks_are_planned_in_one_batch` |
| …and execute simultaneously (an 8-party barrier opens only if all 8 run at once) | `test_eight_planned_tasks_execute_simultaneously` |
| Overlapping write scopes still serialize | `test_overlapping_write_scopes_still_serialize` |
| Unproven scopes fall back to the exclusive lineage | `test_unproven_scopes_fall_back_to_the_exclusive_lineage` |
| Combined-head validation still holds an 8-task batch | `test_combined_head_validation_still_holds_an_eight_task_batch` |
| No cross-campaign leakage | `test_no_cross_campaign_leakage` |
| No cross-repository leakage | `test_no_cross_repository_leakage` |
| Required CI green | the PR's checks |

On the previous policy (4/2, scope-disjoint off) six of the eight fail; the two that pass
there (exclusive fallback, cross-repository isolation) are invariants that must hold either
way.

## Lane-local decisions (recorded)

- `test_default_behaves_exactly_as_today` pinned the old shipped default. The directive
  changes that default, so the test became `test_opting_out_behaves_exactly_as_before`: the
  same assertions, now against an explicit opt-out (`enabled: false`), so switching the
  feature off still restores one writer per lineage exactly.
- `test_pe_smoke_campaign.py::test_mixed_batch_reconciles_every_child_before_raising`
  patched only the default planner seam (`_plan_peer_task_batch`). With scope-disjoint on by
  default the loop plans through `plan_peer_task_batch`, which reached the test's mocked
  `_load_script`. The test now patches both planner seams to the same batch; its assertions
  (reconciliation order) are unchanged. Fixture defect, not a product change.
- No other cap needed changing: the autonomy profile ceiling (480 / 128), the HX5 ceiling
  (8) and `ConcurrencyBudget` all admit 8/8. `pec-container.yaml` `workers.default: policy`
  now resolves to 8.

## Runtime qualification (the master's step)

Two CTO-PECs, each with an 8-task pool; the recipe is in the PR body.
