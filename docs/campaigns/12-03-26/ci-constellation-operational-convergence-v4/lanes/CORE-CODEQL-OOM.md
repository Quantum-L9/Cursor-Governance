<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-CODEQL-OOM — phase S, wave 1, READY_LOCAL

- Repository: `l9-ci-core`
- Base: `PR #431 head 9baa91e8543f9945c29ea3fbea90940bc30e1ac0`
- PR ownership: merged: l9-ci-core#431
- Order dependencies: none
- Work units (V3): CO-04
- Acceptance cases: S12
- Findings: NF26
- Authority: Operator decision D13 in the CTO decisions record (decisions.json, numbered apart from this pack's V3 D13); Core #431 (supersedes #430) finishes it in place.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-core#431: merged as `a6e5b4ca7b8f646e08750f32b2c21b4e87f13c98` into main; PR head `9baa91e8543f9945c29ea3fbea90940bc30e1ac0`, audited head `9baa91e8543f9945c29ea3fbea90940bc30e1ac0`
- Note: A post-merge meta-injector CodeQL run is UNKNOWN (S12).

## Frontier (amendment A2)

- Rank: 4 (with SDK-R1-COVERAGE, CORE-CODEQL-OOM, LSP-CONSENT-REMEDIATION)
- Objective: Mid-campaign corrections ruled by the CTO or operator (coverage truth, CodeQL memory, consent)
- Unlocks: T05, S12, M05
- First real consumer: fleet PR checks and LSP telemetry
- Remaining blocker: merged (SDK #160 e6db9e72, Core #431 a6e5b4ca, LSP #95 7bac1ac5); the post-merge meta-injector CodeQL run (S12) is UNKNOWN; T05 and M05 need an independent repeat (owner: independent auditor)

## Required behaviour

The org-required CodeQL job (org-ci.yml `codeql`) sizes CodeQL memory to the runner: `codeql_analyze` passes `--ram` (MemTotal minus 1536 MB, minimum 2048 MB) to `database create` and `database analyze`, as the CodeQL Action does. Every query suite is kept (security-extended), CodeQL stays required and blocking, no input, output, check name or runner changes, and no consumer repins (D19; org ruleset 21895545 applies Core main). `paths-ignore` is allowed only for committed generated output, and #431 uses none.

## Allowed write scope

- .github/workflows/org-ci.yml (codeql_analyze memory sizing)
- .github/workflows/nightly-sink.yml (re-rendered by its tool)
- .github/workflows/promotion-canary.yml (re-rendered by its tool)
- tests/workflows/test_org_ci_codeql_job.py
- tests/tools/test_advance_core_action_pins.py

## Read-only dependencies

- .l9/pr-classes.json
- .github/nightly/deep-entrypoints.json

## Prohibited

- dropping or narrowing any query suite
- making CodeQL advisory or continue-on-error
- any breaking input/output change or consumer repin (D19)
- paths-ignore for anything but committed generated output
- a larger runner

## Witnesses

- Known-bad: every JavaScript analysis of Quantum-L9/l9-meta-injector at the base fails with 'Query evaluation ran out of Java heap' (exit 99) on a 2-CPU/8 GB runner with a ~1.1 GB heap (runs 47399178536 job 145272659514, 47445556508, 47397818075, 47250332034)
- Known-good: after the change the meta-injector CodeQL job completes with security-extended and the same blocking threshold (the meta-injector witness), and every other consumer's CodeQL verdict is unchanged

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/workflows/test_org_ci_codeql_job.py
- python -m pytest tests/tools/test_advance_core_action_pins.py
- make test (Core make-v1 facade)

## Acceptance

A post-merge Organization CI (Core) CodeQL run on l9-meta-injector completes without a heap failure under unchanged suites and threshold, with a D19 statement over #431's whole diff; repeated by an independent auditor (D23).

## Stop conditions

- The fix needs a dropped suite, an advisory CodeQL, a larger runner or a consumer repin
- paths-ignore would cover anything but committed generated output

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
