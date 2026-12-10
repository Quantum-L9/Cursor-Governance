<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->
# INT-EMIT — phase K, wave 3, WAITS_ORDER

- Repository: `l9-ci-debt-intelligence`
- Base: `Intelligence main at execution`
- PR ownership: merged: l9-ci-debt-intelligence#126
- Order dependencies: T-PROBE, SDK-EVAL-API accepted
- Work units (V3): IN-06, IN-07, IN-12
- Acceptance cases: K01, K02, K08
- Findings: F22, F25, AR03
- Authority: CTO ruling 2026-12-05 on builder-intel's INT-EMIT prep (route Path A; pack identity pending operator decision D14)

## Lane state

- State: MERGED (as of 2026-12-08; evidence `evidence/RECONCILE-2026-12-08.md`)
- l9-ci-debt-intelligence#126: merged as `31a8da77e98926837f8e96258891038b92110779` into main; PR head `ad64fee77acc7608bda8cb2cc002083b749b9da5`

## Frontier (amendment A4)

- Rank: 5 (with INT-EMIT)
- Objective: Executable, evidence-selected prevention candidates (never fingerprints, D22)
- Unlocks: K01/K02/K08 -> signed pack -> LSP detection
- First real consumer: LSP-EMIT
- Remaining blocker: in progress (builder-intel), Path A per operator decision D14=C; K01/K02/K08 BLOCKED on its merge, NF24 deferred under operator decision D12=B, and I-READBACK (owner: builder-intel; Ingress host owner)

## Required behaviour

Candidates reference an existing executable SDK rule (canonical id + ruleset digest) selected by evidence; regression runs the rule on held-out source; a fingerprint-only candidate is emitted as `not_executable` and never packed.

## Allowed write scope

- src/l9_debt_intelligence/compilation/emitters.py
- src/l9_debt_intelligence/compilation/regression.py
- tests/compilation/
- src/l9_debt_intelligence/compilation/candidates.py
- src/l9_debt_intelligence/compilation/builder.py
- src/l9_debt_intelligence/compilation/verify.py
- src/l9_debt_intelligence/publication/assembler.py
- schemas/intelligence/candidate-rule.schema.json (kind enum only)
- schemas/intelligence/defense-pack.schema.json (kind enum only)
- pyproject.toml (dev dependency on l9-ci for the public l9_ci.evaluation, and semgrep)

## Read-only dependencies

- SDK rule catalog

## Prohibited

- placeholder rules presented as prevention
- blocking mode

## Witnesses

- Known-bad: placeholder/decoy candidate refused by verify-compilation
- Known-good: AST-ROUTING candidate detects held-out positive

## Native validation (resolve from the target's Repo.mk before running)

- ruff check .
- mypy
- pytest -q

## Acceptance

K01, K02, K08.

## Stop conditions

- No corpus-supported class (T03 BLOCKED)

## Completion receipt

Return: base and head SHAs, commands run with exit codes, the known-bad red before and green after, PR number and head (only when published through `make pr`), CI run ids, residual blockers and the next owner. All acceptance cases stay NOT_RUN until that evidence exists.
