<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# SDK-R1-COVERAGE — phase T, wave 1, READY_LOCAL

- Repository: `l9-ci-sdk`
- Base: `PR #160 head 7c5dbe4f319a0bf21ac89295c082a42167046566`
- PR ownership: merged: l9-ci-sdk#160
- Order dependencies: none
- Work units (V3): SD-01, SD-09
- Acceptance cases: T05
- Findings: NF23
- Authority: CTO ruling from T-PROBE residual R1 (NF23); SDK #160 finishes it in place.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-sdk#160: merged as `e6db9e7281e370b50ad0b26fb329b2b4a1b18031` into main; PR head `4887a4d5add67d30a6877c182b4cdaeda1a3e50f`, audited head `4887a4d5add67d30a6877c182b4cdaeda1a3e50f`

## Frontier (amendment A4)

- Rank: 4 (with SDK-R1-COVERAGE, CORE-CODEQL-OOM, LSP-CONSENT-REMEDIATION)
- Objective: Mid-campaign corrections ruled by the CTO or operator (coverage truth, CodeQL memory, consent)
- Unlocks: T05, S12, M05
- First real consumer: fleet PR checks and LSP telemetry
- Remaining blocker: merged (SDK #160 e6db9e72, Core #431 a6e5b4ca, LSP #95 7bac1ac5); the post-merge meta-injector CodeQL run (S12) is UNKNOWN; T05 and M05 need an independent repeat (owner: independent auditor)

## Required behaviour

A declared target that the run's language can analyse (a suffix Semgrep maps to that language, such as `.py` for Python) but that Semgrep did not scan (absent from `paths.scanned`, no error, no `paths.skipped` entry) is not COMPLETE coverage: `SemgrepProvider.normalize` counts it considered and not analyzed, coverage is PARTIAL, a limitation names it, and a required gate is INCOMPLETE. A declared target outside the run's language is neither considered nor missing and does not degrade coverage (D19): per the CTO ruling, `.pyfixture` is out of language because Semgrep maps no language to the suffix, like README, LICENSE or JSON. Otherwise the SDK's own required Python run would be permanently INCOMPLETE. Existing coverage model only: no new status, no schema change, rule IDs and identity resolution unchanged.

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

- Known-bad: at the PR base, an in-language declared target (a mapped `.py` file) that is absent from `paths.scanned`, with no error and no `paths.skipped` entry, still gives coverage COMPLETE and a required run can PASS
- Known-good: at the PR head that run gives PARTIAL with a limitation naming the unscanned `.py` target, and the gate is INCOMPLETE; an out-of-language declared target (a suffix Semgrep does not map, such as README, LICENSE or JSON) is neither considered nor missing and leaves coverage COMPLETE; the SDK's own required Python run stays complete; findings and identities are identical with and without the declared scope

## Native validation (resolve from the target's Repo.mk before running)

- ruff check .
- ruff format --check .
- mypy l9_ci
- pytest -q tests/providers/semgrep/test_declared_target_coverage.py
- make test-fast

## Acceptance

The in-language rule (an unscanned mapped target makes coverage PARTIAL and the gate INCOMPLETE) and the out-of-language rule (an unmapped suffix is neither considered nor missing) hold in the PR's tests and in a real Semgrep run at the PR head, and the SDK's own required Python run stays complete; repeated by an independent auditor (D23).

## Stop conditions

- The fix needs a new coverage status or a schema change
- An out-of-language target (a suffix Semgrep does not map) degrades coverage, or the SDK's own required Python run becomes INCOMPLETE (D19)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
