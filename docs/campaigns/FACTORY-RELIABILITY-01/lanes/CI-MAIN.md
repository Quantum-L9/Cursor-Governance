# CI-MAIN — W7 CI convergence

Campaign `FACTORY-RELIABILITY-01`; CTO session `session_0144YsRzwidan5yND3hXgRHp`.
Brief-SHA256: 104c2e71486b (prefix; full sha in the CTO's pool record)

## Task

1. `tests/ops/scripts/test_core_binary_lock.py` dangling-symlink failure (#1693 was
   partial): reproduce on origin/main, fix at the root cause.
2. `tests/governance/` is not collected by any required check: add it to
   `REPO_TEST_FAST_PATHS` (Repo.mk) or the correct required job, and prove it runs.
3. session-role mypy errors (`ops/autonomy/session_role.py` and callers).
4. Remediate CG #1697 NIGHTLY-FIX (root pytest leaving bytecode in skill packs).
5. CORE-IDENTITY-REFRESH-CHECK: the canonical identity projection check must use
   `project_canonical_identity.py --check`, not a byte diff; stale projection
   evidence goes to the CTO as a finding.

One PR per item where footprints differ; stack where they share files. Items already
satisfied at 57ddc30 or later are reported with evidence instead of changed.

## Acceptance

- `L9 Lint and Test` is green on the PR head including test_core_binary_lock and
  tests/governance.
- A test or CI log proves tests/governance runs in a required check.
- mypy on `ops/autonomy/session_role.py` reports no errors.
- #1697 is green at its live head.

## Triage at origin/main 57ddc309 (2026-12-08)

| Item | State at 57ddc309 | Evidence |
|---|---|---|
| 1 | reproduces | main `Test Suite` job 147893567879: `FileExistsError ... /bin/grub-ntldr-img`; reproduced locally with a dangling `/usr/bin` link |
| 2 | reproduces | `tests/governance/policy/*` on `ops/config/pr-test-coverage-baseline.json`, absent from `REPO_TEST_FAST_PATHS` |
| 3 | reproduces | `mypy ops/autonomy/session_role.py`: 2 union-attr errors (lines 425, 445) |
| 4 | already satisfied | #1697 @da8afecb: 23 check runs, none failing, mergeable_state clean, 0 unresolved threads |
| 5 | reproduces | refresh job failed 8/8 scheduled runs since 2026-12-07 on its byte diff; `--check` reports provenance-equivalent (@7ed3ac56, inputs unchanged through @575ed15e), so no stale projection |
