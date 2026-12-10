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
   test file `make test-fast` collects, which nightly registry suite collects it:
   `repo-root`, or another `pytest` suite whose argv collects the file under every
   profile it declares. `owned_paths` alone is not evidence (auditor finding F1,
   CTO REMEDIATE R-CL-005). A file that only a `command` or `command_sequence`
   suite claims is unproven, and the verdict is UNKNOWN. Exit codes: 0 PASS;
   1 uncovered files; 2 unknown, meaning a non-literal Make value,
   `collect_ignore` or suite argv, an unreadable input, or unproven files. It
   fails closed. The check is static because the execution gate refuses a
   pytest collection over `.` in a chat turn, and because a file-level answer is
   what the claim needs. It was checked against real collection: the static
   `test-fast` set equals pytest's (511 files against 512, the extra one an empty
   auditor module), and its `repo-root` verdict equals pytest's collection of
   `tests environment ops skills autonomy`.
2. **The gap the proof found, closed (CTO answer A-CL-001, Q4).** Measured on
   `ea11dc9`: `environment/program-execution/{conformance,scripts/tests,tests}`
   (125 files) are named in `REPO_TEST_FAST_PATHS` (P-CI), but the root
   `conftest.py` `collect_ignore`s them and no registry suite owned them. They ran
   on every PR and in no nightly. `ops/config/python-contract.json` now has the
   pytest suite `program-execution-fast-roots`, which owns the three roots. Core's
   `nightly-full-suite.yml` (`make test`) and the repository's own nightly
   (`--profile ci`) both run the registry. Its `PYTHONPATH` names
   `environment/program-execution` explicitly, because that is the import root of
   the conformance tests' `adapters` package; in `test-fast` it is reached only
   because scripts/tests modules insert it into `sys.path` first. Run through the
   registry runner: 1744 passed, 15 xfailed, 145 s. The guard's frozen
   shrink-only list is now empty: the live proof must PASS, and the three roots
   must stay owned by that suite.
   Decision, recorded: in local `make pr` changed-file mode, a change under these
   roots now runs the whole suite (about 2.5 min), as `claude-code-autonomy`
   already does for its root. The repo-root suite no longer runs them
   file-by-file there. An earlier `Repo.mk` target was withdrawn:
   `test_makefile_capability_graph` pins the root's own rules, and suite
   topology belongs in the registry.
3. **Census**: `docs/campaigns/ci-core-analyze-01/CI-LAT-1-census.md`.

## Acceptance (as this lane can prove it)

| # | Criterion | State |
|---|---|---|
| 1 | PR run with the new selection, duration and counts next to 47861501060 | **Gated on Q1** (operator-reserved Core pin advance, §16; A-CL-001). This PR's own run 47881005053 is the "before" on an unchanged recipe: 11,016 passed in 835.6 s (Analyze 14m35s), with the shadow line `would run 1 of 898 test file(s)` as the measured prediction. On #1585 the line read 35 of 891 |
| 2 | Expense judge verdict on the recipe, not UNKNOWN | `BOUNDED_FAST`, `selected_suite=bounded:6`, on this PR's run 47881005053 (the recipe is unchanged; the scope rides `PYTEST_ADDOPTS`) |
| 3 | Tests: changed tests selected; auditor tests selected; undeterminable selection falls back to full; budget fails an overrun | Selection and fallback: Core's tests own them (`tests/tools/test_pr_test_scope*.py` in l9-ci-core). Budget: Q3. This lane's tests cover the coverage proof |
| 4 | Coverage proof | `tests/ops/scripts/test_fast_selection_nightly_coverage.py`: PASS, 513 `test-fast` files, 388 owned by `repo-root` and 125 by `program-execution-fast-roots`, none uncovered. It runs on every PR |
| 5 | Each census duplicate has an owner decision or is open with a reason | census |

## CTO questions and answers (A-CL-001)

- **Q1**: a §16 pin advance of `run-repository-verification` (and its rendered
  copies) to a commit at or after `e59d14c`, so the `on` policy reaches
  Cursor-Governance. *Answer:* reserved for the operator (activation, §16;
  D2 condition 2 needs canary evidence). Criterion 1 is gated on it.
- **Q2**: scope `merge_group` by `MERGE_GROUP_BASE..HEAD`, the base L10
  already designs; keep `push` and nightly whole. Without it the queue stays
  at about one merge per 10–15 minutes.
- **Q3**: `pr_test_budget_seconds` should bound only a scoped `pull_request`
  phase, or be adopted after Q2.
  *Answer (Q2, Q3):* Core changes, assigned as lane CI-LAT-2 in
  Quantum-L9/l9-ci-core.
- **Q4** (scope of this lane): add `ops/config/python-contract.json` to this
  lane's write paths for one pytest suite owning the three frozen roots. Q1 must
  not land before Q4, or those 125 files run only in merge groups. *Answer:*
  approved. Done in this PR (item 2).

## Known residual

The repository's own nightly `L9 Lint and Test` (schedule) has been red since
at least run 47619312941 (2026-12-06) on registry suite
`program-execution-controller` (exit 123). A red nightly is weaker evidence than
a green one. That suite lives outside this lane's paths, so it is recorded as a
finding and not repaired here. The CTO carries it as a campaign finding (A-CL-001).
