# Lane REPLAY-TEST-COLLECT — campaign cg-consolidation-12-11

Copy of the CTO lane spec (`.l9/cto-mode/lanes/REPLAY-TEST-COLLECT.md`, CTO
workspace), carried in the lane's pull request. FIX-FIRST, top priority.

## Spec

- #2013 (merged `fa7ac2a4`) added `tests/test_trusted_replay_status_matrix.py`
  at the `tests/` root, which no required `pull_request` job collects. Two
  guards now fail on main and on every PR:
  `tests/ops/scripts/test_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_requests_or_is_pinned`
  and
  `tests/ops/scripts/test_required_ci_collects_all_tests.py::test_every_test_directory_is_collected_by_a_required_check`
  (seen in #2011 Analyze job 150299037304).
- Fix: move the test into a directory a required check already collects (next
  to the existing workflow guard tests), or add its path to
  `REPO_TEST_FAST_PATHS` in `Repo.mk` as the guard messages direct. Never touch
  the allowlist or baseline. Change only the path references; change no
  assertion.
- Both guards pass, and the moved test passes in its new location.

## Builder decision (lane-local)

Moved the file to `tests/ops/scripts/test_trusted_replay_status_matrix.py`,
beside the two guard tests; `tests/ops/scripts` is already in
`REPO_TEST_FAST_PATHS`. The only edit is the repository-root path
(`parents[1]` -> `parents[3]`). Moving rather than appending to `Repo.mk` keeps
the change off a protected root file. No assertion, allowlist or baseline
changed. `docs/campaigns/cg-consolidation-12-11/evidence/REPLAY-STARTUP-FAILURE.md`
still names the old path; it is #2013's dated evidence record and is left as
written.
