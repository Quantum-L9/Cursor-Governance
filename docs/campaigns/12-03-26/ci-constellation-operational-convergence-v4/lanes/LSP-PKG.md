<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# LSP-PKG — phase L, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-lsp`
- Base: `2f912a7dee0cdeba27f2d5479c310eedcc05fecb`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): LS-01, LS-07
- Acceptance cases: L11
- Findings: NF03

## Required behaviour

Resolve LSP schemas through `importlib.resources` so an installed wheel works from any cwd: replace `SCHEMA_ROOT` (`server.py:60`) and `def schema_root()` (`cli.py:22-23`). Keep `schemas/lsp/` where it is and include it in the wheel with hatchling `force-include`, so the 16 tests that read `schemas/lsp` stay unchanged.

## Allowed write scope

- src/l9_debt_lsp/server.py (SCHEMA_ROOT)
- src/l9_debt_lsp/cli.py (schema_root)
- pyproject.toml (hatch force-include)
- tests/publication/test_installed_wheel.py (new)

## Read-only dependencies

- vscode/

## Prohibited

- schema content changes
- moving schemas/lsp
- editing existing tests

## Witnesses

- Known-bad: server started from an empty temp cwd with the built wheel loads its schemas
- Known-good: in-repo behaviour unchanged

## Native validation (resolve from the target's Repo.mk before running)

- make check
- make test-fast
- make test
- pip install <checkout> into a fresh venv (declared hatchling backend), then run the smoke test from an empty temp directory

## Acceptance

Installed-wheel smoke test passes outside the checkout.

## Stop conditions

- Schema relocation conflicts with Intelligence-side schema vendoring

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
