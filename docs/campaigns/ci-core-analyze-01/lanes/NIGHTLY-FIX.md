# NIGHTLY-FIX ([M-149]-3 and -4): Core nightly full-suite reds caused by consumers

Campaign `ci-core-analyze-01`. Builder lane, assigned by the CTO on
2026-12-08. Lane repositories: `Quantum-L9/Cursor-Governance` (sub-lane A, this
spec and the fix) and `Quantum-L9/Enrichment.Inference.Engine` (sub-lane B).
This spec is committed in the Cursor-Governance lane PR.

## Evidence source

`Quantum-L9/l9-ci-core` run `48038205167` ("Nightly full suite (Core)",
`schedule`, 2026-12-08T10:17:44Z, Core head `a4f5df5e8864`). Jobs:

| Job | Id | Conclusion |
|---|---|---|
| Full suite Quantum-L9/Cognitive.Engine.Graphs | 147380440243 | success |
| Full suite Quantum-L9/l9-ci-sdk | 147380440290 | success |
| Full suite Quantum-L9/Cursor-Governance (`c8ffbcb48963`) | 147380440323 | failure |
| Full suite Quantum-L9/Enrichment.Inference.Engine (`d7f7b810c35a`) | 147380440410 | failure |

The same workflow failed on each of the five scheduled runs listed
(2026-12-04 to 2026-12-08).

## A. CG-PYCACHE-RESIDUE: diagnosis confirmed, Cursor-Governance defect

Log, job 147380440323:

```text
[skill-contracts] RUN skills/l9-pr-audit/scripts/self_test.py
AssertionError: skill tree contains bytecode/cache residue before validation:
  scripts/__pycache__/build_audit_bundle.cpython-312.pyc, scripts/__pycache__
[skill-contracts] FAIL skills/l9-pr-audit/scripts/self_test.py exit=1
[runner]   repo-root: PASS ... skill-contracts: FAIL(exit=1)
```

At this point the repo-root suite had passed (13576 passed, 37 skipped).

**Classification (rules/95):** a test defect plus an environment defect in
Cursor-Governance's own test contract. It is not a Core defect and not a
product defect.

- `ops/config/python-contract.json` runs the suites in order. `repo-root`
  pytest comes first, over `.`, with bytecode writing on. `skill-contracts`
  comes later and runs each pack's `self_test.py`.
- `skills/l9-pr-audit/scripts/self_test.py` refuses any `*.pyc` or
  `__pycache__` in its pack. That check is intentional and is kept.
- These root tests load pack scripts with bytecode writing on:
  - `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py` loads
    `swarm_audit.py`, which imports `build_change_ledger` and
    `deterministic_closure`, at import time. Its
    `test_deep_assembler_refuses_a_swarm_bundle` runs `assemble_audit.py` in a
    subprocess, which imports `build_audit_bundle`. That subprocess is the file
    named in the nightly log.
  - `tests/ops/autonomy/test_w1_commissioning.py` loads `swarm_audit.py` at
    import time.
  Sibling tests in the same pack already use the no-bytecode pattern
  (`test_audit_pipeline.py`, `test_canonical_authority_binding.py`).
- The other two suites with a no-bytecode self-check (`skill-contracts` and
  `program-execution-controller`) already set `PYTHONDONTWRITEBYTECODE=1`.
  `repo-root` did not.
- Local runs did not reproduce the failure because hosted sessions export
  `PYTHONDONTWRITEBYTECODE=1`. Unsetting it reproduces it: after
  `test_swarm_auditor_profile.py` the pack holds `build_audit_bundle`,
  `build_change_ledger`, `swarm_audit` and `deterministic_closure` `.pyc`.

**Fix (in Cursor-Governance):**

1. The `repo-root` suite env sets `PYTHONDONTWRITEBYTECODE=1`. The runner
   applies suite env to pytest and to every subprocess it starts, so it covers
   the next test that does the same thing.
2. The two loaders use `sys.dont_write_bytecode`, and the `assemble_audit.py`
   subprocess gets `PYTHONDONTWRITEBYTECODE=1`. A raw `pytest` run outside the
   runner then stays clean too.
3. Regression test `tests/ops/scripts/test_suite_bytecode_isolation.py`:
   - every suite whose `owned_paths` cover `skills/` must set
     `PYTHONDONTWRITEBYTECODE=1`;
   - collecting the pack-loading root tests with bytecode writing on must
     write nothing into `skills/l9-pr-audit`.
   On an `origin/main` (`50310a75`) snapshot both fail: offenders `['repo-root']`,
   and 4 `.pyc` files leaked. With the fix both pass.

**Collateral repair:** a main-red check found while verifying.
`tests/ops/scripts/test_pr_ci_test_coverage.py` failed on `main`. Commit
`9ace7848` added `tests/governance/test_ci_core_pec_campaign_sources.py` without
putting it in any pull-request job, and this PR's required CI would run that
check. `Repo.mk` now adds the literal file to `REPO_TEST_FAST_PATHS`, the same
way its sibling `tests/governance` files are listed.

## B. EIE stale test lists: diagnosis confirmed, already fixed at the owner

Log, job 147380440410 (EIE `d7f7b810c35a`):

- `tests/ci/test_repo_execution_contract.py::test_every_script_a_phase_runs_exists[test-fast]`:
  `Repo.mk` `test-fast` named eight test files that no longer exist
  (`tests/integration/test_consensus_enrichment.py`,
  `tests/services/test_inference_rule_registry.py`,
  `tests/services/test_llm_clients.py`,
  `tests/services/test_outcome_delegator.py`, `tests/test_grade_engine.py`,
  `tests/test_simulation_bridge.py`, `tests/test_waterfall_autoregister.py`,
  `tests/test_waterfall_enrichment.py`).
- `tests/ci/test_pr_test_coverage.py`: four failures. Six integration files in
  `tests/ci/pr_service_bound_tests.json` were reported as "listed as
  service-bound but a pull_request job runs it". The cause was the guard
  counting the selection-plugin `changed-integration` run as running every
  integration file.

**Classification:** a test-list defect (stale lists) in EIE, owned by EIE.

**Owner fix already on EIE `main`:** `Quantum-L9/Enrichment.Inference.Engine`
#569, `3763140`, merged 2026-12-08T11:58:45Z, after the 10:17Z nightly. It
drops the eight deleted paths from `Repo.mk`, and the guard now treats a
selection-plugin run as covering no file whole. At `3763140`,
`tests/ci/test_pr_test_coverage.py` and
`tests/ci/test_repo_execution_contract.py` pass (41 passed), and all 39 check
runs on that head are green. Nothing in EIE needs changing, so this lane opens
no EIE PR.

## Core nightly re-run

NOT RUN. `nightly-full-suite.yml` takes `workflow_dispatch`, but dispatching
it writes to `Quantum-L9/l9-ci-core`, which is outside this lane's write set,
and the run only shows a green result once this PR is merged. The next
scheduled run (`13 10 * * *` UTC) after merge is the confirmation.

## Validation

Targeted only:

- `tests/ops/scripts/test_suite_bytecode_isolation.py`,
  `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py` and
  `tests/ops/autonomy/test_w1_commissioning.py`, run with bytecode writing on:
  83 passed, no `.pyc` left in the pack.
- `ops/scripts/validate_python_contract.py`: OK.
- `ops/scripts/test_python_contract.py` and the coverage/selection tests: pass.

Full suite NOT RUN (gate; CI owns it).
