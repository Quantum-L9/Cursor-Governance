<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# LSP-PKG — phase L, wave 1, READY_LOCAL

- Repository: `l9-ci-debt-lsp`
- Base: `2f912a7dee0cdeba27f2d5479c310eedcc05fecb`
- PR ownership: new branch
- Order dependencies: none
- Work units (V3): LS-01, LS-07
- Acceptance cases: L11
- Findings: NF03

## Frontier (amendment A1)

- Rank: 4 (with INT-OUTCOME, LSP-PKG, INT-LISTENER-REPIN, LSP-EMIT)
- Objective: Outcome attribution and packaging (independent of 1-3)
- Unlocks: M01-M06, L11, LSP-EMIT
- First real consumer: LSP installed wheel outside checkout
- Remaining blocker: LSP-EMIT waits LSP-PKG merge; repin waits RES-FEEDBACK merge (owner: merge authority (operator))

## Required behaviour

Resolve LSP schemas so both install modes work: first the packaged resource (`importlib.resources.files('l9_debt_lsp') / 'schemas' / 'lsp'`) when it is a directory, else the repository `schemas/lsp` located from the package source path (never the cwd). Apply it to `SCHEMA_ROOT` (`server.py:60`) and `def schema_root()` (`cli.py:22-23`). Keep `schemas/lsp/` in place and include it in the wheel with hatchling `force-include`, so the 16 tests that read `schemas/lsp` stay unchanged.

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

- Known-bad: at the pin, `schema_root()` from an empty temp cwd returns a nonexistent directory (both for an installed wheel and an editable install)
- Known-good: after the change: wheel install and `pip install -e .` (what `repo-setup` uses) both resolve 28 schema files from an empty temp cwd; in-repo runs unchanged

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
