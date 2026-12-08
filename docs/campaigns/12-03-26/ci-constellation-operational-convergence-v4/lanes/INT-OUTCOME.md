<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# INT-OUTCOME — phase M, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-intelligence`
- Base: `3838b5a6f41a00a056aab55a220fc94041874282`
- PR ownership: merged: l9-ci-debt-intelligence#122, l9-ci-debt-intelligence#124
- Order dependencies: none
- Work units (V3): IN-11, IN-08
- Acceptance cases: M01, M02, M03, M04, M06
- Findings: F24, AR05, AR06, U15

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-intelligence#122: merged as `256b4448f1aa0a036afe266b36cbf1cb10373921` into main; PR head `225131095daba6d13d99370d639653110216df53`, audited head `225131095daba6d13d99370d639653110216df53`
- l9-ci-debt-intelligence#124: merged as `76cdc5ea510bfd90b485c7eef8a016159f39ddae` into main; PR head `965ff6f36a6159d89544d70c5daf94eea4be0be9`, audited head `800827188705fb0cc5c92704a13675134b3fb59c` (the PR head is a merge of main onto the audited commit; nothing else)

## Frontier (amendment A3)

- Rank: 4 (with INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT)
- Objective: Outcome attribution and packaging (independent of 1-3)
- Unlocks: M01-M06, L11, LSP-EMIT
- First real consumer: LSP installed wheel outside checkout
- Remaining blocker: all merged (#122/#124, LSP #92, #121/#123, LSP #93); M01-M06, L11 and E02 need an independent repeat on live records, and durable readback is BLOCKED (I-READBACK) (owner: independent auditor; Ingress host owner)

## Required behaviour

Deterministic corpus→Outcome materializer: admit only events whose pack id/version/canonical rule id resolve in the catalog the pack assembler builds (`publication/assembler.py`); everything else is `not_eligible` with a reason; idempotent on replay.

## Allowed write scope

- src/l9_debt_intelligence/effectiveness/outcomes.py (new)
- src/l9_debt_intelligence/cli.py (one subcommand)
- tests/effectiveness/test_outcomes.py (new)

## Read-only dependencies

- src/l9_debt_intelligence/ingestion/lsp_telemetry.py
- src/l9_debt_intelligence/ingestion/http_ingress.py
- src/l9_debt_intelligence/effectiveness/validation.py
- src/l9_debt_intelligence/publication/assembler.py

## Prohibited

- new telemetry service
- inferring efficacy from exposure or dismissal
- pooled attribution across pack versions

## Witnesses

- Known-bad: unknown pack, version rollover, latency-only, dismissal → not_eligible
- Known-good: matching event → one Outcome, replay → no duplicate

## Native validation (resolve from the target's Repo.mk before running)

- ruff check .
- ruff format --check .
- mypy
- pytest -q

## Acceptance

M01-M04, M06 pass locally; live attribution proven only in L.

## Stop conditions

- Pack catalog identity not available (wait for K)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
