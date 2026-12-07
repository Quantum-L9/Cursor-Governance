<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# SDK-EVAL-API — phase B, wave 1, READY_LOCAL

- Repository: `l9-ci-sdk`
- Base: `e9407b71054eca7d2c1c2fdef9e63e6dbf268a02`
- PR ownership: merged: l9-ci-sdk#159
- Order dependencies: none
- Work units (V3): SD-04, LS-02
- Acceptance cases: B01, B02
- Findings: F11, U06, AR04

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-sdk#159: merged as `6faf06a0da43cd4aab0de36cc7495ed1a7c6eb90` into main; PR head `f4f4b700f8a69c0cac1d4af394db71e472686c65`, audited head `f4f4b700f8a69c0cac1d4af394db71e472686c65`

## Frontier (amendment A2)

- Rank: 3 (with SDK-EVAL-API)
- Objective: Proposed ADR for the public evaluator API; acceptance at the owner boundary
- Unlocks: B01/B02, INT-EMIT, real LSP binding
- First real consumer: INT-EMIT and LSP-EMIT
- Remaining blocker: none: merged (#159 6faf06a0, operator decision D10); B01/B02 PASS_INDEPENDENT (owner: none (closed))

## Required behaviour

Draft one Proposed ADR (status Proposed) for the smallest public source evaluator: a versioned `evaluate_source(path, content, ruleset)` built on the existing `SemgrepProvider` over a private temp tree, returning `l9.finding-bundle/v1` findings — the shape the LSP `AnalysisSession` protocol needs. Owner accepts or amends; implementation is a follow-on order.

## Allowed write scope

- docs/adr/ (one new Proposed ADR file)
- docs/adr/README.md (one ledger row)
- MANIFEST.md (regenerated: `PYTHONPATH=$PWD python -m l9_ci manifest generate --repository-root . --output MANIFEST.md --tracked-only --exclude-dir memory-bank`)

## Read-only dependencies

- .l9/public-api.yaml
- l9_ci/providers/spi.py
- l9-ci-debt-lsp analysis/sdk_protocol.py

## Prohibited

- implementation before acceptance
- private-module imports from the LSP

## Witnesses

- Known-bad: an ADR that requires LSP private imports or a second scanner is rejected by review
- Known-good: the ADR's interface satisfies the LSP `AnalysisSession` protocol as read from `analysis/sdk_protocol.py`

## Native validation (resolve from the target's Repo.mk before running)

- make validate

## Acceptance

ADR published as Proposed through `make pr`. Its acceptance is the SDK owner's decision (README blocked table); INT-EMIT waits for it.

## Stop conditions

- Owner prefers a different boundary: record and re-plan B

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
