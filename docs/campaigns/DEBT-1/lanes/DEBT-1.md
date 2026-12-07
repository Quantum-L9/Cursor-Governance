# Lane DEBT-1 — generated-allowlist drift on docs/decisions/README.md

Campaign: DEBT-1 · Repository: Quantum-L9/Cursor-Governance · One PR, based on fetched
`origin/main`. Builder: coding agent v0 (worktree `agent/v0/debt-1-allowlist-drift`).
Coordinator: CTO session_01FYrDGW2Q8cMDHfRpVvLxCH (CTO ASSIGN DEBT-1).

## Brief, as received

One small PR that closes the recorded finding `generated-allowlist-decisions-readme-drift`.
Write paths: the generated-allowlist source that owns `docs/decisions/README.md`, plus that
README if it is generated. Regenerate through the owning generator; never hand-edit
generated output. Leave the three Program Execution findings alone.

## Finding (witness)

`generated-allowlist-decisions-readme-drift`, recorded by coding agent v0 in lane PR-G
(#1560): `python3 ops/scripts/validate_generated_allowlist.py` fails on `origin/main`:

    prefix 'docs/decisions/README.md' is in GENERATED_PATH_PREFIXES but not declared as an
    output_prefix of sync-generated-artifacts in the hook contract

`docs/decisions/README.md` is in `GENERATED_PATH_PREFIXES` for the merge driver and the
overlap exemption, but `ops/scripts/validate_adr_identity.py --write` generates it, not
`sync_generated_artifacts.py` (`ops/autonomy/git_guardrails.py`
`DELIBERATELY_NOT_GENERATED` already records this). The validator assumed every prefix is
an output of the sync writer.

## Acceptance

- `docs/campaigns/DEBT-1/lanes/DEBT-1.md` (this file) is committed in the PR.
- The allowlist validator passes on the PR and fails on `origin/main` for the
  `docs/decisions/README.md` drift. A test pins that behaviour.
- The session_debt finding `generated-allowlist-decisions-readme-drift` is closed with
  `--evidence` naming the PR head.
- No test is skipped, weakened or deleted.

## Change

- `ops/scripts/sync_generated_artifacts.py`: `GENERATED_ELSEWHERE` maps each member of
  `GENERATED_PATH_PREFIXES` that another generator owns to that generator's check argv
  (`docs/decisions/README.md` → `ops/scripts/validate_adr_identity.py`).
- `ops/scripts/validate_generated_allowlist.py`: a prefix passes when it is an output of the
  sync writer, or when it is `GENERATED_ELSEWHERE` and its generator's check exits 0 (the
  committed file is current). A `GENERATED_ELSEWHERE` path outside the prefix list, a path
  with two generators, a missing generator and a stale file each fail. Every other undeclared
  prefix still fails as before.
- The hook contract is unchanged: declaring the README an output of the sync writer would be
  false.
- `docs/decisions/README.md` is unchanged: its generator reports it current.

## Tests

`tests/ops/scripts/test_debt1_generated_allowlist.py`: 8 tests, all failing on
`origin/main`.
