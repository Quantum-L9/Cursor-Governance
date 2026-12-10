<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# LSP-EMIT — phase M, wave 2, WAITS_ORDER

- Repository: `l9-ci-debt-lsp`
- Base: `LSP main after LSP-PKG merges`
- PR ownership: merged: l9-ci-debt-lsp#93
- Order dependencies: LSP-PKG merged
- Work units (V3): LS-06
- Acceptance cases: M05
- Findings: F24, NF04

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-lsp#93: merged as `6e55a3abf2c3d86dcaa0f911ee3af3d4a26f7949` into main; PR head `6a290d92e2b4a213cedffef24fa276793657f658`, audited head `6a290d92e2b4a213cedffef24fa276793657f658`

## Frontier (amendment A4)

- Rank: 4 (with INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT)
- Objective: Outcome attribution and packaging (independent of 1-3)
- Unlocks: M01-M06, L11, LSP-EMIT
- First real consumer: LSP installed wheel outside checkout
- Remaining blocker: all merged (#122/#124, LSP #92, #121/#123, LSP #93); M01-M06, L11 and E02 need an independent repeat on live records, and durable readback is BLOCKED (I-READBACK) (owner: independent auditor; Ingress host owner)

## Required behaviour

Emit `pack_activated`/`pack_rollback` from activation and `diagnostic_shown` server-side on publish, each carrying pack id/version and canonical rule id, through the existing spool only when policy consent is granted; set `rule_outcomes` capability to what is actually emitted.

## Allowed write scope

- src/l9_debt_lsp/packs/activation.py (or ActivationManager module)
- src/l9_debt_lsp/server.py (publish path)
- src/l9_debt_lsp/runtime/capabilities.py
- tests/telemetry/

## Read-only dependencies

- schemas/lsp/telemetry-event.schema.json
- telemetry/policy.py

## Prohibited

- changing the consent default
- raw identity in events
- a new transport

## Witnesses

- Known-bad: consent `not_granted` → zero spooled events
- Known-good: consent granted → schema-valid events with attribution fields

## Native validation (resolve from the target's Repo.mk before running)

- make check
- make test

## Acceptance

Schema-valid attributed events in the spool for a fixture activation; capability claim matches emission.

## Stop conditions

- Telemetry policy change needed (owner decision)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
