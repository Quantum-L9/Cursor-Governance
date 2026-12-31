Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-CI
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 4b1b8d7ef17f735041a73984cbc4d90932f59d37e98c24b366fc8ecd8675b794

# P1-CI: root tests, make targets and CI run without Program Execution

## CONTEXT
Root configuration lists PE's files as if they always exist: `ops/config/python-contract.json` (suite paths), `Repo.mk` (`REPO_TEST_FAST_PATHS` and the campaign include), `ops/make/campaign.mk`, `conftest.py`, `pyproject.toml` and the "Controller manifest guard" step in `.github/workflows/l9-lint-test.yml`. Listing an optional consumer's suites is allowed. Failing because the consumer is absent is not.

## WRITE PATHS
- `ops/config/python-contract.json` and its schema or reader, only where an absent optional suite must be handled
- `Repo.mk`, `ops/make/campaign.mk`, `ops/make/program-execution.mk`
- `.github/workflows/l9-lint-test.yml` (the Controller manifest guard step only)
- `conftest.py`, `pyproject.toml` only if absence breaks them; `conftest.py` and `Repo.mk` are append-only
- the scripts that read the contract, and the existing tests of these files under `tests/ops/scripts/`
- `docs/campaigns/12-31-26/autonomy/lanes/P1-CI.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-CI.md`.

- First measure. In a temporary copy without `environment/program-execution/`, find out which of these break and how: suite selection, the pytest suites runner, `make help`, `make campaign`, `make campaign-check-input`, the workflow step, and the validators that check the contract's paths. Put the table in the pull request. Fix only what breaks.
- A suite that belongs to PE is marked as belonging to an optional consumer. When that consumer's folder is absent, the runner reports the suite as absent and continues. When the folder is present and a listed path is missing, that is an error, as today. A suite can never go missing silently while PE is installed.
- `make campaign` and `make campaign-check-input` with PE absent print one plain line saying Program Execution is not installed, exit non-zero and start nothing. With PE present their commands do not change.
- The workflow step runs exactly as today when the validator exists. When the PE folder is absent it says so and passes. When the folder exists and the validator does not, it fails.
- Which tests CI runs while PE is present must not change: same suites, same selection.

Acceptance criteria:
- The selected suites and test paths with PE present are identical before and after. Show the comparison in the pull request.
- With PE absent in a temporary copy, the runner's selection, `make help`, and the contract validators succeed, and both campaign targets refuse honestly.
- With PE present and one listed path deleted, the runner or validator still fails. This is a test.
- The three states of the workflow step (present, absent, folder without validator) are tested or shown by running its script text.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.
