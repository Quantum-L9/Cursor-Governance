# Lane NIGHTLY-TEST-COLLECT — campaign cg-consolidation-12-11

CTO ASSIGN (CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`), a fix in the builder's current lane:
append `REPO_TEST_FAST_PATHS += tests/github_workflows/test_lint_test_nightly_concurrency.py` to
`Repo.mk`. Root files are append-only, and this is an append. Publish it as its own small PR.

## Failure

#2047 (on main, `665ba10e`) added `tests/github_workflows/test_lint_test_nightly_concurrency.py`,
which no required pull-request check collects.
`tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned`
fails on it in #2030's `Analyze (central Core)` (job 150469598547, `1 failed, 128 passed`). #2030
changes `.github/workflows/`, so Core's impact selection reaches the guard there. On #2047 itself
it did not, which is the gap recorded in `../evidence/REPLAY-TEST-COLLECT-cause.md`.

## Fix

One `REPO_TEST_FAST_PATHS +=` line appended after the last existing addition (`Repo.mk` is
`additive_only`). The coverage baseline and every assertion are unchanged.
`tests/ops/scripts/test_pr_ci_test_coverage.py`,
`tests/ops/scripts/test_required_ci_collects_all_tests.py` and the collected test: 40 passed.
