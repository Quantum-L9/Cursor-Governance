# CI-LAT-1 census — Cursor-Governance test, lint and scan execution

Measured 2026-12-07 from GitHub Actions run and job records (REST), Cursor-Governance
`main` `ea11dc9`, Core action pin `6209f25`. Durations are job wall time (start to
completion) unless a step is named.

## Pull request (baseline: run 47861501060, PR #1585, head `368ed52`)

| Where | Job / step | Scope | Duration |
|---|---|---|---|
| Core `org-ci.yml` | `Analyze (central Core)` (job 146776511678) | setup, validate, check (`lint-ruff-full`), `make test-fast` | **14m10s** (critical path) |
| | step `Run repository verification contract` | setup+validate+check 22 s; `test-fast` 10,886 passed / 30 skipped / 15 xfailed in 811.71 s with `--cov=.` | 13m59s |
| | step `Judge pull-request test expense` | static | 1 s, `BOUNDED_FAST`, `selected_suite=bounded:6` |
| | pr-test-scope line | `shadow, nothing changed: would run 35 of 891 test file(s)` | — |
| Core | `CodeQL` | Python/JS analysis | 4m02s (parallel) |
| Core | `pip-audit`, `gitleaks`, `npm-audit`, `sha-pins`, `no-bytecode`, `actionlint`, `Biome` | static | 9–17 s each |
| `l9-lint-test.yml` | `Lint and Type Check` | ruff check, ruff format --check, mypy (advisory), uv lock --check, conflict markers | 9 s (ruff steps ≤1 s) |
| `l9-lint-test.yml` | `Test Suite` | `validate_python_contract.py` only (CI-DEDUP-CG) | 7 s |
| `governance-self-check.yml` | `governance-self-check` | pytest `ops/skill_routing/tests environment/agents/adapters/cursor/tests`; pytest `environment/agents/adapters/claude-code/tests` | 27 s |
| `memory-cross-repo.yml` | proof | pytest `tests/ops/memory/test_cross_repo_lifecycle.py` | 85 s (run 47861501191) |
| `claude-preservation.yml` | contract | pytest `.../test_claude_preservation_contract.py` | 22 s |
| `repo-hygiene.yml`, `root-file-protection.yml`, `governance.yml`, `supply-chain.yml` | static | — | 12–20 s |

## Merge group (run 47871057104, `ea11dc9`)

| Where | Job | Duration |
|---|---|---|
| Core | `Organization CI (Core)` (full `test-fast`; scope never applies to `merge_group`) | **11m04s** |
| local | `governance-self-check` | 1m38s |
| local | `L9 Lint and Test`, `repo-hygiene`, `root-file-protection` | ≤15 s |

Earlier groups: 47869866706 9m11s, 47864662610 8m29s.

## Push to `main` (`ea11dc9`)

| Where | Job | Duration |
|---|---|---|
| `l9-lint-test.yml` | `Test Suite`, `make test-fast` (run 47873414164) | 14m26s |
| `codeql.yml` | CodeQL | 2m10s |
| local | governance-self-check 1m46s, memory-cross-repo 1m27s, others ≤25 s | — |

No Core `Organization CI` run is recorded on push for this repository.

## Nightly

| Where | What | State |
|---|---|---|
| Core `nightly-full-suite.yml` 10:13 UTC | `make test` (`repo-test`: registry suites) | — |
| `l9-lint-test.yml` schedule 06:37 UTC | registry runner `--profile ci` (whole suite with coverage) | **red**: 47767718327 (12m07s) and 47619312941 (14m58s), suite `program-execution-controller` exit 123 |
| `codeql-nightly.yml` | security-extended | green, about 2m |

## Duplicate pairs and owner decisions

| # | Pair | Evidence | Decision |
|---|---|---|---|
| D1 | Ruff check + format: Core `Analyze` `repo-check` (`lint-ruff-full`) and local `Lint and Type Check` | both ran on 47861501060; ≤1 s each | **Open.** Single owner should be Core `repo-check`. The cost is about 1 s, so it does not drive latency. The local job is a required context, and removing its steps means editing `.github/workflows/l9-lint-test.yml`, outside this lane's paths. |
| D2 | pytest `ops/skill_routing/tests`, `environment/agents/adapters/cursor/tests`: in `REPO_TEST_FAST_PATHS` and in `governance-self-check` | judge lists both `BOUNDED` lines | **Open.** Once Core's scope is on (Q1), `test-fast` runs these only when affected, so `governance-self-check` becomes their always-on PR owner and the pair stops being a duplicate on most PRs. Removing either before Q1 needs proof that coverage is equivalent, and that proof is not available yet. |
| D3 | `tests/ops/memory/test_cross_repo_lifecycle.py`: in `test-fast` (`tests/ops/memory`) and in `memory-cross-repo.yml` | judge lists both | **Open, same reasoning as D2.** The workflow also uploads a junit receipt, which `test-fast` does not produce. |
| D4 | Whole suite nightly twice: local `l9-lint-test.yml` schedule (`--profile ci`) and Core `nightly-full-suite.yml` (`make test`) | — | **Open.** Core is the declared owner (`docs/nightly-full-suite.md`). The local nightly is the only one with coverage XML. Retiring it is a workflow edit outside this lane's paths. |
| D5 | `test-fast` on push: local `l9-lint-test.yml` push step | no Core push run recorded | **Not a duplicate.** It is the sole push owner. |
| D6 | Program Execution roots: in `test-fast`, absent from every nightly | `fast_selection_nightly_coverage.py` on `ea11dc9`: FAIL, 125 of 512 files uncovered (21 conformance, 77 scripts/tests, 27 tests) | **Open, Q4.** The owner should be a registry suite in `ops/config/python-contract.json`, which is outside this lane's paths. Frozen shrink-only in the guard test meanwhile. Run alone with the PE import root on `PYTHONPATH`: 1744 passed, 15 xfailed, 139 s. |

## Counts

- `REPO_TEST_FAST_PATHS`: 25 literal paths, 512 test files (static proof; real collection 511, the extra one is
  an empty auditor module that collects no test).
- Core's scope universe on #1585: 891 tracked test files.
- Measured growth: 3,117 tests in 150 s (2026-11-23) to 10,886 tests in 812 s (2026-12-07).
