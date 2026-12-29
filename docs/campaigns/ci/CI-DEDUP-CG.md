# CI-DEDUP-CG — one owner per pull-request test and scan

Campaign `ci-core-analyze-01`, lane CI-DEDUP-CG. Owner direction (2026-12-02):
"Making ci more efficient is critical … No duplicate tests." Rulings: DEDUP-OWNER = A,
CI-DEDUP-WRITER = A — Core's required org-ci (`Analyze (central Core)`, Quantum-L9/l9-ci-core
`.github/workflows/org-ci.yml`, triggers `pull_request` and `merge_group`) is the single owner of
`make test-fast` and of CodeQL on pull requests. No ruleset or required-context change.

## Removals

| Removed (on `pull_request` / `merge_group`) | Proving pair of runs (same head, same work) | Surviving owner |
|---|---|---|
| `Test Suite` step `make --no-print-directory test-fast` ([`.github/workflows/l9-lint-test.yml`](../../.github/workflows/l9-lint-test.yml)) | PR #1347 head `de2ceb41`: Test Suite job 143188116033, 5805 passed in 320.37 s; Core `Analyze (central Core)` job 143188116434, step "Run repository verification contract", byte-identical pytest line, 5805 passed in 305.34 s. Train #1353 head `13938a44`: jobs 143193466675 and 143193466971, 5985 passed both. | Core `analyze` job (org-ci.yml L1744-1748), step `repository_verify` (L2092-2095), which runs the consumer's make targets including `test-fast` |
| `Test Suite` step `Install test tools` (the venv only that pytest step used) | same pair | not needed: no pytest runs in the job on those events |
| `governance-self-check` step "Skill plane suites" — `pytest ops/skill_routing/tests environment/agents/adapters/cursor/tests` ([`.github/workflows/governance-self-check.yml`](../../.github/workflows/governance-self-check.yml)) | Both paths are in `REPO_TEST_FAST_PATHS` ([`Repo.mk`](../../Repo.mk), the make-v2 test-fast leaf). PR #1347: self-check run 46801303644 (step 43 s) and Core job 143188116434; #1353: self-check run 46802866188 (step 36 s) and Core job 143193466971. A third run of the same tests beside Test Suite and Core. | Core `analyze` (`make test-fast`) |
| [`.github/workflows/codeql.yml`](../../.github/workflows/codeql.yml) `pull_request` trigger | #1353 head `13938a44`: CG `codeql / Analyze (python)` job 143193514467 (default suite, python only, tests excluded, not required, 97 s) versus Core org-ci `CodeQL` job 143188115639 on #1347 (security-extended; actions, python, javascript; new results block). | Core org-ci `codeql` job (L1116-1133): triggers `pull_request` + `merge_group` (L62-65); languages detected per revision, always `actions`, plus python / javascript / … (L1159-1168); security-extended (L1206) |

`codeql.yml` never had a `merge_group` or `schedule` trigger; nothing to remove there. Core line
numbers cite l9-ci-core `main` @ `c1f964d9`.

## What still runs

- `Test Suite` keeps its required job name and has no job-level `if`: it always runs and
  concludes (never skipped, never pending — the PR #136 failure mode). On `pull_request` and
  `merge_group` it runs `python3 ops/scripts/validate_python_contract.py`, the fail-closed
  test-topology drift validator (registry structure and confinement, suite ownership, wrapper
  delegation, CI runner invocation, dev pins, requirements mirror, import map, `uv.lock`). It
  needs only the stdlib and runs in no other pull-request job: before this change it ran only
  inside the nightly full suite.
- `Test Suite` on `push` to main, and on a pull request whose base is not the default branch (a
  stacked PR: Core's organization ruleset does not run there), still runs `make test-fast` (a
  step-level `if:`; the job never has one); on `schedule` and
  `workflow_dispatch` the whole registry suite with coverage runs unchanged.
- `governance-self-check`: every non-pytest step, the Cursor skill projection validator and the
  Claude Code adapter suite (not in test-fast) are unchanged. The skill plane suites still run on
  `workflow_dispatch`, the one event neither Core nor Test Suite covers with `make test-fast`.
- `AGENTS.md` carries the append-only correction "One owner per pull-request test and scan
  (2026-12-02, CI-DEDUP-CG)" superseding the bullet that required Test Suite to run test-fast on
  `pull_request` and `merge_group`.
- `codeql.yml` on `push` to main (SARIF upload, code-scanning alerts on main) and
  `workflow_dispatch`; `codeql-nightly.yml` and `codeql-reusable.yml` untouched.
  Superseded 2026-12-29: `codeql.yml` no longer runs on `push`; `main` is analysed nightly
  (`AGENTS.md`, "CodeQL no longer runs on push to main").

## Expected saving

Baseline (CTO evidence): median 25.4 runner-min per pull-request head; about 169 runner-min per
PR across all pushes (7.5 pushes per PR).

| Removed work | Per head (measured) |
|---|---|
| Test Suite: install + test-fast (job 337 s → ~10 s) | ~5.5 min |
| governance-self-check skill plane suites | ~0.6-0.7 min |
| CG CodeQL python job (when the PR touches non-doc paths) | ~1.6 min |
| **Total** | **~7.7 min ≈ 30 % of 25.4 (≈ 58 of 169 per PR)** |

The 40 % target is **not** reached by this lane alone. On head `de2ceb41` the two largest
remaining jobs are Core-owned (`CodeQL` 545 s, `Analyze (central Core)` 335 s), and the rest of
`governance-self-check` (~3 min: locked venv build plus the Claude Code adapter suite) is not a
duplicate. Remaining levers are outside this lane and are listed in the PR body.

## Contract changes carried in this PR

`tests/ops/scripts/test_ci_changed_file_selector.py` encoded the superseded rule "Test Suite runs
`make test-fast` on pull_request and merge_group". It now asserts the new contract: bounded
selection only on `push`, the topology validator on `pull_request`/`merge_group`, the install
step not on those events, full suite only nightly/on demand. Every other assertion is unchanged.

`tests/ops/scripts/test_pr_ci_test_coverage.py` (the G30 guard: every collected test file runs in
some pull-request job or is on the shrink-only baseline) counted only this repository's
workflows as pull-request jobs. It now also counts Core's required check, derived from the
make-v2 phases declared in `.l9/repo-workflow.json` (`test-fast` in place of `test`) and the
same Makefile graph, with the check name read through `ops/scripts/core_contract.py`. It fails
closed (G30 red) when the sha-verified vendored Core contract is unreadable or no longer binds
the required check to both `pull_request` and `merge_group` (`entrypoint.ruleset_events`), or when
`.l9/repo-workflow.json` no longer declares make-v2 with `test-fast`. The guard, the baseline and
its shrink-only rule are unchanged (master ruling G30-CORE-OWNER, A+C).

Per head, every collected test file in `REPO_TEST_FAST_PATHS` runs once: on a default-branch PR
and on `merge_group` in Core's required check only; on a stacked PR in Test Suite only.

## Amendment 2026-12-20: MB-12 retired (founder, l9-ci-core CI-SELECTIVE-REUSE-01)

`Test Suite` no longer runs `make test-fast` on a pull request into the default
branch; Core's required check owns those tests, as it already owned the merge
group's. The job still runs and concludes there, with the test-topology
validator it alone runs. `make test-fast` stays on push and on a pull request
into another base, where Core does not run (ruling A+C condition 3).

Why: on 136 of 168 pull-request heads in two days (2026-12-18 to 12-20) the
same suite ran here and in Core, 18 to 26 minutes each; the second run was 23
percent of this repository's CI minutes
(l9-ci-core `docs/campaigns/ci-selective-reuse-01/lanes/L0-BASELINE.md`). The
#2128 mechanism MB-12 guarded against is closed: Core's fail-safe runs the
facade's whole suite with `L9_CORE_TEST_SCOPE=full` (f76b065, d7a0794).

## Amendment 2026-12-21 — L6 lint ownership, TEST-NIGHTLY on push

l9-ci-core campaign CI-SELECTIVE-REUSE-01, lane L6 (one verification owner per
obligation per event), and founder decision TEST-NIGHTLY (2026-12-21: no test phase
on a pull request, the merge queue or a push; the whole suite runs nightly).

| Step ([`.github/workflows/l9-lint-test.yml`](../../../.github/workflows/l9-lint-test.yml)) | Now runs on | Owner elsewhere, and why it is the same check |
|---|---|---|
| `Lint and Type Check` / `ruff check`, `ruff format --check` | push, schedule, dispatch, PR into another base | Core's required check runs `make check` on a default-branch PR and merge_group: [`Repo.mk`](../../../Repo.mk) `repo-check: lint-ruff-full` → [`ops/make/quality.mk`](../../../ops/make/quality.mk) `$(RUFF) check .` / `$(RUFF) format --check .`, the same commands in the same locked uv environment, on the same revision |
| `Lint and Type Check` / `uv lock --check` | same | `make validate`: `repo-validate: uv-lock-check` → `quality.mk` `uv lock --check` |
| `Test Suite` / `make test-fast`, and its `Install test tools` | PR into another base (and the install step on schedule and dispatch too) | push to main ran it as the landed revision's only test run; TEST-NIGHTLY moves that to the nightly full suite (this workflow's schedule, and l9-ci-core `nightly-full-suite.yml`) |
| `Test Suite` / topology contract | PR, merge_group and **push** | unique; now also the push event's Test Suite check |

Kept on every event, unique to this repository: the controller manifest guard, the
conflict-marker scan, and mypy (advisory: finding `cg-mypy-checks-nothing`, deferred).
Core does not run on a push to this repository's default branch (the last 100 runs
carry Organization CI on `pull_request` only), so push keeps lint and the contract.
Guards: `tests/ops/scripts/test_ci_changed_file_selector.py`
(`test_lint_steps_core_repeats_run_only_where_core_does_not`,
`test_the_lint_steps_core_owns_are_the_commands_core_runs`),
`tests/ops/scripts/test_required_contexts_merge_group.py`.

## The local nightly test run ended (2026-12-29)

`l9-lint-test.yml` no longer runs the registry suite on its schedule; l9-ci-core
`nightly-full-suite.yml` is the one nightly test run (founder decision, 2026-12-22). The
schedule keeps the whole-tree mypy, and `workflow_dispatch` still runs the suite.

Evidence: Core's leg passed on 2026-12-28 (run 52274056172) and 2026-12-29 (run
52499109446). On the 29th it collected every test the local run (52466870005) ran, about
36 minutes of repeated work. One test ran locally and was skipped in Core
(`test_live_container_has_no_dangling_managed_links`); it now runs in both layouts.
