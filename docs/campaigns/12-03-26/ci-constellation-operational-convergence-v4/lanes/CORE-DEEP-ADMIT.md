<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-DEEP-ADMIT — phase P, wave 2, WAITS_ORDER

- Repository: `l9-ci-core`
- Base: `Core main at execution`
- PR ownership: new branch
- Order dependencies: PR-ACTIVATE merged, Sibling campaign reservation of Core admission files
- Work units (V3): CO-01
- Acceptance cases: PR05
- Findings: NF10

## Frontier (amendment A1)

- Rank: 4 (with PR-ACTIVATE, CORE-DEEP-ADMIT)
- Objective: Standalone PR Repair CI (bounded proof)
- Unlocks: PR01, PR05, S08; NF18 pr-repair L9 Analysis
- First real consumer: pr-repair nightly
- Remaining blocker: D21 sibling reservation; U11 owner decision (owner: PR Repair owner / sibling campaign)

## Required behaviour

Admit l9-pr-repair's deep entrypoint the way the 11 existing entries in `.github/nightly/deep-entrypoints.json` are admitted, and list it in the consumer contract document.

## Allowed write scope

- .github/nightly/deep-entrypoints.json (one l9-pr-repair row; only if absent)
- docs/nightly-deep-consumer-contract.md (one admission section)

## Read-only dependencies

- none

## Prohibited

- any other repository's row
- D19 ripple

## Witnesses

- Known-bad: validator rejects a malformed row
- Known-good: scheduled deep run dispatches l9-pr-repair

## Native validation (resolve from the target's Repo.mk before running)

- make test

## Acceptance

After PR-ACTIVATE merges and this row lands: Core dispatches `deep-plan.yml` in l9-pr-repair and the full suite runs (run id) — PR05.

## Stop conditions

- Row already present (close as satisfied)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
