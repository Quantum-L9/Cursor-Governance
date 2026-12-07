# scu-2026-12 lane M-PEC1: PEC container target for l9-graphiti-memory

Lane CTO: memory-lcto-pec, under the master CTO. Authority: operator decision
D8 (2026-12-05, verbatim):

> I have 4th parallel lane for you to run concurrently. It shouldn't overlap
> with the others. I want this one ran in cto-pec mode so launch one cto that
> is to utilize multiple docker containers. CTO-pec must repair pec itself as
> failures are identified improving pec without changing cto-pec while its
> coding agents make progress on https://github.com/Quantum-L9/l9-graphiti-memory

## Write scope

Granted `cto_paths` (master directive, 2026-12-05T22:06Z):
`docs/campaigns/12-05-26/scu-2026-12/lanes/M*`, `environment/program-execution/**`,
`ops/make/program-execution.mk`, `tests/environment/program-execution/**`.
Excluded: lcto-pec mode files, every file of open PRs #1502 and #1503, and any
path a live owner claims. This lane touches only `environment/program-execution/container/`
and its test; the overlapping pec-hardening-2026-12 L3-P2A claim is stale (its
CTO has been failed since 2026-12-04, per the master CTO).

## Failure and classification

A dry run of the lane M-activation container
(`make -f ops/make/program-execution.mk pec-container DRY_RUN=1`) selected the
`default` target for `Quantum-L9/l9-graphiti-memory`: `jsonschema`, `PyYAML`
and an absent `requirements-ci.txt`. Every worker validation
(`python -m pytest ...`) would fail for missing pytest and the package's
dependencies. Class: environment defect (rule 95, class 4). The repository is a
`src` layout with no requirements file; its CI runs tests with `PYTHONPATH=src`,
which a container target could not express.

## Repair

- `targets.<repo>.pythonpath` (optional): relative import roots, exported as
  `PYTHONPATH` after the toolchain step, for the baseline and the campaign.
  Relative entries resolve per process working directory, so each validation
  imports its own task worktree.
- `Quantum-L9/l9-graphiti-memory` target: pins equal to its `uv.lock` at
  `7e6568b` (`dev`, `server`, `postgres`, `active`, `graph-intelligence`
  extras, plus `build`), `pythonpath: [src]`, baseline = its test-fast set.

## Evidence

- `tests/environment/program-execution/`: 84 passed.
- With exactly these pins and `PYTHONPATH=src`, memory main `7e6568b`
  `tests/unit tests/regression tests/security`: 2942 passed, 160 skipped
  (PostgreSQL-backed, no DSN). Without `PYTHONPATH`, 10 subprocess-starting
  tests fail with `ModuleNotFoundError: l9_graphite_memory`.

## Work packages this unblocks

Activation (M0, M1), Native-first (M2, M3, M4), Intelligence (M5, M6); campaign
sources in PR #1529.
