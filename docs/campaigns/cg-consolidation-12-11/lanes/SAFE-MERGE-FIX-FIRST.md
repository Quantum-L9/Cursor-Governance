# Lane SAFE-MERGE-FIX-FIRST

Campaign: cg-consolidation-12-11. Assigned by the CTO (session_017xwbxvJ7QdzetnFhzKPGCJ), 2026-12-12.

## Defect

On 2026-12-12, `ops/autonomy/stack_safe_merge.py --run` merged #2037 into a stack base while that PR's Test Suite check was still `in_progress`.

- GitHub reported `mergeable_state` `unstable`.
- The base required no check, so `branch_rules_refusal` had no required context to judge.
- The tool returned AUTHORIZED and merged.

That violates FIX-FIRST (operator directive 2026-12-08): never merge over a pending or failing check, required or not.

## Acceptance (CTO brief)

1. Before any merge transport, `stack_safe_merge` reads every check run and commit status at the live head.
2. It refuses (exit 3, status `MERGE_PENDING`) when any check is:
   - queued or in_progress;
   - or concluded failure, cancelled or timed_out.

   The reason names each such check.
3. `skipped` and `neutral` do not block.
4. When `pr_board.py` computes `merge`, it applies the same rule, so the board and the executor agree.
5. Tests with faked check runs cover these cases:
   - pending blocks;
   - failure blocks;
   - cancelled blocks;
   - all-success passes;
   - skipped passes;
   - the #2037 regression: a stack base with no required checks plus one running check blocks.
6. Existing `stack_safe_merge` and `pr_board` tests stay green. Run targeted tests only.

## Implementation decisions (lane-local)

- **One classifier.** [`ops/autonomy/fix_first_checks.py`](../../../../ops/autonomy/fix_first_checks.py) is shared by both callers:
  - `success`, `skipped` and `neutral` pass;
  - `queued`, `in_progress`, `pending`, `waiting`, `requested` and `expected` are running;
  - anything else fails, including an unknown or empty state (L9-UNKNOWN-001);
  - comparison is case-insensitive, because REST and GraphQL spell states differently.
- **Executor.** `stack_safe_merge.fix_first_refusal` reads `_context_states` (check runs plus commit statuses at the bound head):
  - On `--run` it runs after `branch_rules_refusal` and before `merge_precondition`.
  - On `--queue` it runs before `merge_precondition`.
  - An unreadable check list refuses.
  - In probe mode it reads the entry's `check_states`, falling back to `required_statuses`.
- **Board.** `pr_board.decide` classifies non-required checks with the same function.
  - A running check on an `UNSTABLE` head is now WAIT, matching the executor's MERGE_PENDING. It used to be FIX.
  - A failing check is FIX, as before.
- **Fixtures that encoded the defect.** Two existing expectations recorded a merge over a failing non-required check. Neither was auditor-authored. Both now expect MERGE_PENDING:
  - the `org-only:unstable` golden in `test_stack_safe_merge_nonqueue_fixtures.py`;
  - `test_non_strict_repo_behind_with_unstable_state_*` in `test_stack_safe_merge_strict_rules.py`.
- **Seam tests.** Seam tests that stub every gate to model a green head now stub `fix_first_refusal` too (`test_stack_safe_merge_mqf.py`, `test_stack_safe_merge_queue_mqa.py`).

## Tests

- [`tests/ops/autonomy/test_stack_safe_merge_fix_first.py`](../../../../tests/ops/autonomy/test_stack_safe_merge_fix_first.py) covers:
  - the classifier;
  - `fix_first_refusal` over faked check runs;
  - the #2037 regression through `main --run` (exit 3, no merge transport);
  - board/executor agreement.
- `test_2037_base_requiring_no_check_with_a_running_check_is_refused` in `test_stack_safe_merge_strict_rules.py` repeats the regression end to end, against the faked `gh` transport.
