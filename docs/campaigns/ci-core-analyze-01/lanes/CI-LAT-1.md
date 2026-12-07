# CI-LAT-1 — Cursor-Governance `test-fast`: change-scoped selection under a runtime budget

Campaign `ci-core-analyze-01` (Quantum-L9/l9-ci-core
`docs/campaigns/ci-core-analyze-01/`), reopened 2026-12-07 with the P0
correction CL1. Builder lane, one PR in Quantum-L9/Cursor-Governance.

## Finding that reshapes the lane (measured)

The change-scoped selection this lane was asked to build already exists in
Core, and it is not running for Cursor-Governance.

- Core `tools/pr_test_scope.py` (`docs/pr-test-scope.md`, #424) selects, on a
  `pull_request`, every changed test file (so every auditor-authored test the
  PR carries), every test that transitively imports a changed module, every
  test under a changed `conftest.py`, and every test that names a changed
  file. It runs the whole phase on any unknown base, unreadable diff, parse
  failure, build-file change or more than 300 changed paths. It passes the
  result as `PYTEST_ADDOPTS=@argsfile` (`--ignore`/`--deselect`, `--no-cov`),
  so `REPO_TEST_FAST_PATHS` stays literal and the expense judge stays
  `BOUNDED_FAST`.
- Its rollout policy `.l9/pr-test-scope.json` is read from the **pinned action's
  own checkout**. Core #425 (`e59d14c`) set Cursor-Governance to `on` and, in
  the same commit, advanced `org-ci.yml:3066` to
  `run-repository-verification@6209f25` (#424), which predates the flip. At
  `6209f25` the policy says `shadow`.
- Baseline run 47861501060 (PR #1585, head `368ed52`), job 146776511678
  `Analyze (central Core)`, 14m10s. Log line 630:
  `pr-test-scope (shadow, nothing changed): would run 35 of 891 test file(s)
  (7 changed path(s) reach 35 test file(s)); coverage off`. Then
  `10886 passed, 30 skipped, 15 xfailed … in 811.71s`.

A second selector in Cursor-Governance would duplicate a Core capability, which
CL1 forbids ("no competing campaign or new CI framework"; "reuse and finish").
This lane therefore builds no selector. It builds what must be true before
Core's selector may move tests off the pull-request path, and it routes the
three Core changes to the CTO (CTO-QUESTION Q1–Q3 below).

## Selection rule (owner: Core)

As `docs/pr-test-scope.md` in l9-ci-core states it. Cursor-Governance adds
nothing to it. A critical-regression floor is not part of Core's rule today.
Adding one is a Core change and is not proposed here: every test that leaves
the PR path still runs on `merge_group` and nightly, and the floor's value
should be judged after Q1 has produced data.

## Budget (owner: Core)

Core's contract key `pr_test_budget_seconds` (1..120,
`tools/l9_repo/contract.py`) bounds `test-fast` on `pull_request`,
`merge_group` and `push` alike (`run.py` `FAST_TEST_EVENTS`,
`budgeted_phase`). Cursor-Governance cannot declare it while `merge_group` and
`push` run the full 811 s selection: every merge group would time out. The
budget is Q3. No local substitute is built; the brief forbids faking it.

## Fallback

Owned by Core and already fail-closed toward more tests (see above). On
`merge_group`, `push` and `schedule` the full phase runs.

## What this lane builds

1. **Nightly coverage proof**: `ops/scripts/fast_selection_nightly_coverage.py`.
   It is a static, file-level check that reads `Repo.mk`, `pyproject.toml`, the
   root `conftest.py` and `ops/config/python-contract.json`. It states, for every
   test file `make test-fast` collects, which nightly target collects it: the
   registry suite `repo-root`, another registry suite by `owned_paths`, or
   `REPO_TEST_NIGHTLY_PATHS`. Exit 0 PASS, 1 uncovered files, 2 unknown (a
   non-literal Make value or `collect_ignore`, an unreadable input): it fails
   closed. The check is static because the execution gate refuses a pytest
   collection over `.` in a chat turn, and because a file-level answer is what
   the claim needs.
2. **The gap the proof found, closed.** Measured on `ea11dc9`: the Program
   Execution roots `environment/program-execution/{tests,conformance,scripts/tests}`
   are named in `REPO_TEST_FAST_PATHS` (P-CI) but the root `conftest.py`
   `collect_ignore`s them, and no registry suite owns them. They run on every PR
   today and in no nightly. If Core's scope moved them off the PR path, they
   would run only in merge groups. `Repo.mk` gains `REPO_TEST_NIGHTLY_PATHS` and
   `repo-test-nightly-supplement`, a prerequisite of `repo-test`, which is what
   Core's `nightly-full-suite.yml` runs as `make test`. The change is append-only.
3. **Census**: `docs/campaigns/ci-core-analyze-01/CI-LAT-1-census.md`.

## Acceptance (as this lane can prove it)

| # | Criterion | State |
|---|---|---|
| 1 | PR run with the new selection, duration and counts next to 47861501060 | BLOCKED on Q1 (Core pin advance); the shadow line above is the measured prediction (35 of 891 files) |
| 2 | Expense judge verdict on the recipe, not UNKNOWN | `BOUNDED_FAST` on this PR's own run (the recipe is unchanged; the scope rides `PYTEST_ADDOPTS`) |
| 3 | Tests: changed tests selected; auditor tests selected; undeterminable selection falls back to full; budget fails an overrun | Selection and fallback: Core's tests own them (`tests/tools/test_pr_test_scope*.py` in l9-ci-core). Budget: Q3. This lane's tests cover the coverage proof |
| 4 | Coverage proof | `tests/ops/scripts/test_fast_selection_nightly_coverage.py`, and the proof passes on this head |
| 5 | Each census duplicate has an owner decision or is open with a reason | census |

## CTO questions (Core changes, not made here)

- **Q1**: a §16 pin advance of `run-repository-verification` (and its rendered
  copies) to a commit at or after `e59d14c`, so the `on` policy reaches
  Cursor-Governance.
- **Q2**: scope `merge_group` by `MERGE_GROUP_BASE..HEAD`, the base L10
  already designs; keep `push` and nightly whole. Without it the queue stays
  at about one merge per 10–15 minutes.
- **Q3**: `pr_test_budget_seconds` should bound only a scoped `pull_request`
  phase, or be adopted after Q2.

## Known residual

The repository's own nightly `L9 Lint and Test` (schedule) has been red since
at least run 47619312941 (2026-12-06) on registry suite
`program-execution-controller` (exit 123). A red nightly is weaker evidence than
a green one. That suite lives outside this lane's paths, so it is recorded as a
finding and not repaired here.
