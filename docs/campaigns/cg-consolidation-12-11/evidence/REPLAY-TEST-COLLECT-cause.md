# REPLAY-TEST-COLLECT — why #2013's checks did not catch the uncollected test (2026-12-11)

Companion evidence to lane REPLAY-TEST-COLLECT. The fix merged as #2021, which moved
`tests/test_trusted_replay_status_matrix.py` to `tests/ops/scripts/`. #2021's lane doc does not
record why #2013 passed its own checks; the lane spec asked for that cause, and it is recorded here.

## Failure

#2013 (merged `fa7ac2a4`) added `tests/test_trusted_replay_status_matrix.py` at the `tests/` root.
No required pull-request check collected it, so two guards failed on main and on every stacked PR:

- `tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned`
- `tests/ops/scripts/test_required_ci_collects_all_tests.py::test_every_test_directory_is_collected_by_a_required_check`

They first appeared in #2016's `Test Suite` (job 150298999937): `2 failed, 14724 passed`.

## Why #2013 was green (22 success at `861838a2`)

On a pull request to main, Core's required check `Analyze (central Core)` owns the pytest
selection; this repository's `Test Suite` job only validates the test topology there
(`l9-lint-test.yml`, CI-DEDUP-CG). Core then narrows `make test-fast` by impact. Its log for #2013
at `861838a2` (job 150288046260):

- `pr-test-scope: run 4 of 1036 test file(s) (4 changed path(s) reach 4 test file(s)); coverage off`
- phase report: `collected 220, executed 77, passed 77, failed 0, errored 0, skipped 0, deselected 143`

The impact selection missed both problems:

1. The two guards are static. They read `Repo.mk`, the workflows and the file tree, and import no
   module. A changed path reaches a test through imports and paths, so adding a new test file never
   reaches the guards that check test collection, and they were deselected.
2. The new test file was under no `REPO_TEST_FAST_PATHS` entry, so the selection never ran it.

A stacked PR (base not main), such as #2016, runs the bounded selection in its own `Test Suite`
job without impact narrowing, which is where the failure surfaced.

## Owner of the gap

The impact selector should always select the two collection guards when a test file is added or
`Repo.mk` changes. That lives in Core's `pr-test-scope` (Quantum-L9/l9-ci-core) or in this
repository's selection inputs (lane L26-TEST-SELECT). It is recorded here, not changed.
