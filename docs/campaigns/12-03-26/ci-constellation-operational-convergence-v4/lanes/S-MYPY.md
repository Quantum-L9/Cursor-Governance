<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# S-MYPY — phase S, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-resolver, l9-ci-debt-lsp, l9-ci-debt-intelligence`
- Base: `l9-ci-debt-resolver 4da3302d8f2aa9fad35d47ac589c216fd9627ed5; l9-ci-debt-lsp 2f912a7dee0cdeba27f2d5479c310eedcc05fecb; l9-ci-debt-intelligence 3838b5a6f41a00a056aab55a220fc94041874282`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): CO-09
- Acceptance cases: S10
- Findings: NF07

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

- mypy src (or configured target) per repo

## Acceptance

Count receipt per repo.

## Stop conditions

- none

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
