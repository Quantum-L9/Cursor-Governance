<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# INT-DEEP — phase I, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-intelligence`
- Base: `3838b5a6f41a00a056aab55a220fc94041874282`
- PR ownership: merged: l9-ci-debt-intelligence#120
- Order dependencies: none
- Work units (V3): IN-01
- Acceptance cases: S07, S11
- Findings: F05, DX01, NF02

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-intelligence#120: merged as `c4350c3dc6b09001cb99907fde1e5fee60305baa` into main; PR head `abf7bf2710753eaa652793cbef3b2d3732ea99d4`, audited head `abf7bf2710753eaa652793cbef3b2d3732ea99d4`

## Frontier (amendment A4)

- Rank: 1 (with INT-DEEP)
- Objective: Trustworthy Intelligence deep-suite verdict (red x10 since 2026-11-24 on one test defect)
- Unlocks: every Intelligence order's deep certificate; removes the V3 false-positive nightly certificate
- First real consumer: Intelligence nightly (Deep nightly workflow) and INT-OUTCOME / INT-EMIT reviewers
- Remaining blocker: none: merged (#120 c4350c3d); S07 and S11 PASS_INDEPENDENT on deep-apply run 47474901131 at 76cdc5ea (owner: none (closed))

## Required behaviour

Enumerate repository files from `git ls-files -z` (tracked inventory) instead of `ROOT.rglob('*')`; when git is unavailable fall back to rglob excluding `.git` and `.venv` and say so in the failure text. Keep the suffix set .pem/.key/.p12/.pfx unchanged.

## Allowed write scope

- tests/architecture/test_publication_boundary.py

## Read-only dependencies

- Repo.mk
- .github/workflows/deep-plan.yml

## Prohibited

- Repo.mk (.venv location)
- any .pem/.key suffix allowlist
- Core files

## Witnesses

- Known-bad: tracked `fixtures/x.pem` (also under an ignored-looking path, force-added) fails the test; at base the untracked `.venv/.../certifi/cacert.pem` fails it in all 10 deep-apply runs 45567577233..47288645832 (`1 failed, 278 passed`)
- Known-good: untracked `.venv/lib/x/cacert.pem` does not fail the test (reproduced red at 3838b5a6 in scratch)

## Native validation (resolve from the target's Repo.mk before running)

- make setup
- make test-fast
- make test (full suite = the failing deep profile)

## Acceptance

Deep-apply dispatch on the fixed head passes `make test` (run id recorded); targeted test red at base, green at head.

## Stop conditions

- Fix needs Repo.mk or Core change
- Any secret-scanning or publication-boundary weakening

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
