<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# LSP-CONSENT-REMEDIATION — phase M, wave 1, PROOF_REQUEST

- Repository: `l9-ci-debt-lsp`
- Base: `PR #95 head 7a9ceea14077c3a64937e5d9f294a0374b661ebe (merged as 7bac1ac516f3211b56a7d84fc43c8781a82483ac)`
- PR ownership: merged: l9-ci-debt-lsp#95
- Order dependencies: none
- Work units (V3): LS-06
- Acceptance cases: M05
- Findings: NF04, NF25
- Authority: auditor-1's post-merge FAIL of LSP #93 (LSP-EMIT) on requirement (4) and LSP issue #94; remediated by LSP #95, merged as 7bac1ac5. This order is the audit of that merged work.

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-lsp#95: merged as `7bac1ac516f3211b56a7d84fc43c8781a82483ac` into main; PR head `7a9ceea14077c3a64937e5d9f294a0374b661ebe`, audited head `7a9ceea14077c3a64937e5d9f294a0374b661ebe`

## Frontier (amendment A3)

- Rank: 4 (with SDK-R1-COVERAGE, CORE-CODEQL-OOM, LSP-CONSENT-REMEDIATION)
- Objective: Mid-campaign corrections ruled by the CTO or operator (coverage truth, CodeQL memory, consent)
- Unlocks: T05, S12, M05
- First real consumer: fleet PR checks and LSP telemetry
- Remaining blocker: merged (SDK #160 e6db9e72, Core #431 a6e5b4ca, LSP #95 7bac1ac5); the post-merge meta-injector CodeQL run (S12) is UNKNOWN; T05 and M05 need an independent repeat (owner: independent auditor)

## Required behaviour

Consent gates every spooled event. `TelemetryService.emit` re-reads the policy per event and spools only when `TelemetryPolicy.spool_allowed` (mode not disabled and consent `granted` or `organization_required`). `emit_diagnostics_shown` re-checks consent per diagnostic, so revoking consent during a publication stops the remaining events. `l9/telemetry/report` classifies the event first, then refuses (`{status: refused}`) without creating telemetry state unless consent is held; a missing policy file is neither created nor read as consent.

## Allowed write scope

- src/l9_debt_lsp/packs/activation.py
- src/l9_debt_lsp/server.py
- src/l9_debt_lsp/telemetry/models.py
- src/l9_debt_lsp/telemetry/service.py
- tests/runtime/test_server_wiring.py
- tests/telemetry/test_attributed_emission.py
- tests/telemetry/test_consent_gate.py

## Read-only dependencies

- schemas/lsp/

## Prohibited

- weakening any consent state
- telemetry on by default
- editing auditor-1's tests

## Witnesses

- Known-bad: at 6e55a3ab (#93) with 5 diagnostics and consent revoked after the first, all 5 are spooled; a client report under any non-disabled mode is spooled whatever the stored consent (#94)
- Known-good: at 7bac1ac5 revocation after the first diagnostic spools exactly one event; a report under each non-granted consent spools nothing and creates no state; under `granted` it spools exactly one event

## Native validation (resolve from the target's Repo.mk before running)

- make check
- make test-fast
- python -m pytest tests/telemetry/test_consent_gate.py tests/telemetry/test_attributed_emission.py

## Acceptance

An independent auditor repeats both known-bad cases red at 6e55a3ab and green at 7bac1ac5, and LSP main CI is green after the merge (D23).

## Stop conditions

- Any consent state other than granted or organization_required spools an event at 7bac1ac5: reopen as a new remediation PR

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
