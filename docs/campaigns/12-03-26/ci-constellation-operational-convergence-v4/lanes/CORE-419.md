<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# CORE-419 — phase S, wave 1, READY_LOCAL

- Repository: `l9-ci-core`
- Base: `PR #419 head 91bf5d1282fbe043601375fc00315afe9e64d36d`
- PR ownership: merged: l9-ci-core#419
- Order dependencies: none
- Work units (V3): CO-02, CO-03
- Acceptance cases: S03, S05
- Findings: F02, DX05

## Lane state

- State: MERGED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- l9-ci-core#419: merged as `a52254e48c272bb02ea2c339246ace91d11bf233` into main; PR head `9000d3a31ca3252e3544176e1240b92b646fd0e7`, audited head `9000d3a31ca3252e3544176e1240b92b646fd0e7`

## Frontier (amendment A4)

- Rank: 4 (with CORE-419, CORE-SHADOW, SDK-154, S-MYPY)
- Objective: Core/SDK stabilization, no consumer ripple (D19)
- Unlocks: S03-S05, S09, S10
- First real consumer: fleet PR checks
- Remaining blocker: CORE-419 (#419 a52254e4) and SDK-154 (#154 6156ce9c) merged; CORE-SHADOW (#428) is merged into Core #420's branch, not main, and #420 is open; S-MYPY not started (owner: Core #420 owner (builder-d); CTO dispatch for S-MYPY)

## Required behaviour

Escape CR/LF and other control characters when rendering paths into declarations and reasons (e.g. `repr`-style or `\n` escapes), keeping selection and the underlying path set unchanged.

## Allowed write scope

- tools/pr_expense_guard.py (declare_selection / changed_selection presentation only)

## Read-only dependencies

- tests/workflows/test_pr_expense_guard.py (the PR's own failing test is the oracle)

## Prohibited

- selection semantics
- path identity
- check names
- any change requiring consumer repin (D19)

## Witnesses

- Known-bad: path containing `\n` or `\r` adds no summary line (3 subcases at test line 2211)
- Known-good: ordinary paths render byte-identically to current output

## Native validation (resolve from the target's Repo.mk before running)

- python -m pytest tests/workflows/test_pr_expense_guard.py
- make test (Core make-v1 facade)

## Acceptance

`Unit tests` green at the new head, and a D19 statement over #419's full diff against main: it ships the whole DEEP-GUARD feature fleet-wide (new `L9_PR_SELECTION*` inputs, new `UNKNOWN_SCRIPT` hits); show per consumer that no required check fails or needs a repin, or stop.

## Stop conditions

- Change alters selection of any real path
- Downstream consumer would need a repin (D19)
- Any consumer's current PR would newly fail the expense guard under #419's full diff

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
