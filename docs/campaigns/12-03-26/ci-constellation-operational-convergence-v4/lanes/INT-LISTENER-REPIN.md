<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# INT-LISTENER-REPIN — phase E, wave 2, WAITS_ORDER

- Repository: `l9-ci-debt-intelligence`
- Base: `Intelligence main at execution`
- PR ownership: merged: l9-ci-debt-intelligence#121, l9-ci-debt-intelligence#123
- Order dependencies: RES-FEEDBACK merged
- Work units (V3): RE-01, IN-04
- Acceptance cases: E02
- Findings: F08, F26

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-debt-intelligence#121: merged as `e273256d56e442518fbcc276b7972c69e853a444` into main; PR head `a095d11270469fddc563d89356f1e66e7cbb8ae0`, audited head `a095d11270469fddc563d89356f1e66e7cbb8ae0`
- l9-ci-debt-intelligence#123: merged as `b2ab3c66868ac161b642a0b17cb9e54c9b253357` into main; PR head `60890a89cab159c02f304a2feef9a6f09ffa83d6`, audited head `60890a89cab159c02f304a2feef9a6f09ffa83d6`

## Frontier (amendment A2)

- Rank: 4 (with INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT)
- Objective: Outcome attribution and packaging (independent of 1-3)
- Unlocks: M01-M06, L11, LSP-EMIT
- First real consumer: LSP installed wheel outside checkout
- Remaining blocker: all merged (#122/#124, LSP #92, #121/#123, LSP #93); M01-M06, L11 and E02 need an independent repeat on live records, and durable readback is BLOCKED (I-READBACK) (owner: independent auditor; Ingress host owner)

## Required behaviour

Move the `resolver-feedback.yml@<sha>` pin to the RES-FEEDBACK merge commit.

## Allowed write scope

- .github/workflows/resolver-feedback-listener.yml (reusable-workflow pin only)

## Read-only dependencies

- none

## Prohibited

- secrets: inherit scope changes
- trigger list changes

## Witnesses

- Known-bad: pin not an ancestor of resolver main fails review
- Known-good: next listener run publishes one event per evidence bundle

## Native validation (resolve from the target's Repo.mk before running)

- make validate
- make test-fast

## Acceptance

First listener run after merge uses the RES-FEEDBACK merge commit and publishes one event per bundle (run id).

## Stop conditions

- RES-FEEDBACK not merged

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
