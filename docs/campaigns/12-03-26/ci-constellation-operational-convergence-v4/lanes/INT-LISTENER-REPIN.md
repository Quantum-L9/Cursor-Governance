<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# INT-LISTENER-REPIN — phase E, wave 2, WAITS_ORDER

- Repository: `l9-ci-debt-intelligence`
- Base: `Intelligence main at execution`
- PR ownership: new branch
- Order dependencies: RES-FEEDBACK merged
- Work units (V3): RE-01, IN-04
- Acceptance cases: E02
- Findings: F08, F26

## Frontier (amendment A1)

- Rank: 4 (with INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT)
- Objective: Outcome attribution and packaging (independent of 1-3)
- Unlocks: M01-M06, L11, LSP-EMIT
- First real consumer: LSP installed wheel outside checkout
- Remaining blocker: LSP-EMIT waits LSP-PKG merge; repin waits RES-FEEDBACK merge (owner: merge authority (operator))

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
