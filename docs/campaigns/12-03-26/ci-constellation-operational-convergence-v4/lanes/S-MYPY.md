<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# S-MYPY — phase S, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-resolver`
- Base: `l9-ci-debt-resolver 4da3302d8f2aa9fad35d47ac589c216fd9627ed5; l9-ci-debt-lsp 2f912a7dee0cdeba27f2d5479c310eedcc05fecb; l9-ci-debt-intelligence 3838b5a6f41a00a056aab55a220fc94041874282`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): CO-09
- Acceptance cases: S10
- Findings: NF07

## Lane state

- State: NOT_STARTED (as of 2026-12-05; evidence `evidence/RECONCILE-2026-12-05.md`)
- Note: No receipt on 2026-12-05.

## Frontier (amendment A2)

- Rank: 4 (with CORE-419, CORE-SHADOW, SDK-154, S-MYPY)
- Objective: Core/SDK stabilization, no consumer ripple (D19)
- Unlocks: S03-S05, S09, S10
- First real consumer: fleet PR checks
- Remaining blocker: CORE-419 (#419 a52254e4) and SDK-154 (#154 6156ce9c) merged; CORE-SHADOW (#428) is merged into Core #420's branch, not main, and #420 is open; S-MYPY not started (owner: Core #420 owner (builder-d); CTO dispatch for S-MYPY)

## Required behaviour

Measure `mypy` at each head; report counts. A follow-on per-repo order removes `-@mypy` (Resolver Repo.mk:29-32, LSP Repo.mk:32) or adds mypy to Intelligence repo-check only after the count is zero or fixed in the same PR.

## Allowed write scope

- none in wave 1: measurement receipt only

## Read-only dependencies

- Repo.mk of each

## Prohibited

- silent gate changes

## Witnesses

- Known-bad: a type error fails `make check` after the follow-on
- Known-good: clean tree passes

## Native validation (resolve from the target's Repo.mk before running)

- resolver and lsp: `mypy src --show-error-codes --pretty --install-types --non-interactive` (the Repo.mk `repo-check` line, run without its `-` prefix)
- intelligence: `mypy` (pyproject `[tool.mypy]`: files=src, strict)

## Acceptance

Count receipt per repo.

## Stop conditions

- mypy cannot run at a repository pin without changing that repository (missing stubs or config): record the error, do not fix it in this lane
- The mypy version differs from the Core toolchain lock: record both versions and stop

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
