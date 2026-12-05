<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# SDK-R1-COVERAGE — phase T, wave 1, READY_LOCAL

- Repository: `l9-ci-sdk`
- Base: `PR #160 head 7c5dbe4f319a0bf21ac89295c082a42167046566`
- PR ownership: existing PR #160 (finish in place)
- Order dependencies: none
- Work units (V3): SD-01, SD-09
- Acceptance cases: T05
- Findings: NF23
- Authority: CTO ruling from T-PROBE residual R1 (NF23); SDK #160 finishes it in place.

## Frontier (amendment A1)

- Rank: 4 (with SDK-R1-COVERAGE, CORE-CODEQL-OOM, LSP-CONSENT-REMEDIATION)
- Objective: Mid-campaign corrections ruled by the CTO or operator (coverage truth, CodeQL memory, consent)
- Unlocks: T05, S12, M05
- First real consumer: fleet PR checks and LSP telemetry
- Remaining blocker: audit and merge of SDK #160 and Core #431; audit of merged LSP #95 (owner: merge authority (D1); auditor)

## Required behaviour

A declared target that the run's language can analyse but that Semgrep did not scan (absent from `paths.scanned`, no error, no `paths.skipped` entry) is not COMPLETE coverage: `SemgrepProvider.normalize` counts it considered and not analyzed, coverage is PARTIAL, a limitation names it, and a required gate is INCOMPLETE. A declared target outside the run's language does not degrade coverage (D19: no new failure for consumers whose declared scope already mixes languages). Existing coverage model only: no new status, no schema change, rule IDs and identity resolution unchanged.

## Allowed write scope

- docs/architecture/semgrep-provider.md
- l9_ci/pipeline/runner.py
- l9_ci/providers/semgrep/provider.py
- l9_ci/providers/spi.py
- tests/fixtures/semgrep/report-declared-target-not-scanned.json
- tests/fixtures/semgrep/report-declared-target-not-scanned.provenance.yaml
- tests/providers/semgrep/test_declared_target_coverage.py

## Read-only dependencies

- .l9/public-api.yaml
- l9_ci/rulesets/semgrep/profiles.yaml

## Prohibited

- new coverage status or schema change
- native rule ID or identity changes
- degrading coverage for out-of-language targets (D19)

## Witnesses

- Known-bad: 7 declared targets, one with an unrecognised suffix (`.pyfixture`) that Semgrep 1.186.0 silently drops, 6 scanned: at the PR base coverage reports COMPLETE 6/6 and a required run can PASS
- Known-good: the same run reports PARTIAL with a limitation naming the unscanned target and the gate is INCOMPLETE; a declared out-of-language target leaves coverage COMPLETE; findings and identities are identical with and without the declared scope

## Native validation (resolve from the target's Repo.mk before running)

- ruff check .
- ruff format --check .
- mypy l9_ci
- pytest -q tests/providers/semgrep/test_declared_target_coverage.py
- make test-fast

## Acceptance

Both rules (in-language unscanned is not COMPLETE; out-of-language does not degrade) hold in the PR's tests and in a real Semgrep run at the PR head, repeated by an independent auditor (D23).

## Stop conditions

- The fix needs a new coverage status or a schema change
- A consumer's current required run would newly fail on an out-of-language target (D19)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
