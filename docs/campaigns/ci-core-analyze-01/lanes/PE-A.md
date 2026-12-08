# PE-A — Program Execution hardening: registry families + intake scope

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Issues #1457 #1458 #1459 #1460 #1461 #1462
(ledger G1), #1468 (G3), #1474 (G6).

## Task (restated from the CTO brief)

1. `environment/program-execution/registry/TARGET_VALIDATION_DEFAULTS.yaml`
   declares validation **families** — `lint`, `typecheck`, `generated`,
   `golden`, `governance_tests`, `static_analysis`, `consumer_tests` — for every
   registered target. Each family is either commands mapped to a named required
   CI check, or an explicit waiver with a reason.
2. `environment/program-execution/scripts/campaign_input.py` intake refuses an
   incomplete registry, and a task that omits a command its target's families
   owe for a path it may write.
3. Intake refuses a writable scope under `.l9/`, `.cursor-commands/`, `.git/`,
   `.venv/`, `node_modules/` or `__pycache__/` (#1468).
4. Intake refuses a task scope that omits a derived manifest its generator
   rewrites (#1474).
5. Waivers stay honest: Cursor-Governance mypy is advisory, so `typecheck` is a
   waiver. CodeQL has no local equivalent; `bandit -lll` is recorded as a
   **stand-in**, never as equivalent.
6. Regenerate any MANIFEST the edits digest.

## Acceptance criteria

- Intake refuses a registry target that lacks any family declaration (test).
- Intake refuses a writable scope under each excluded prefix (test).
- Intake refuses a task scope that omits a derived manifest its generator
  rewrites (test).
- Program Execution manifest validators pass.

## Live verification against origin/main (a1c2544)

All eight issues were open and unfixed: the registry was
`l9.pe-target-validation-defaults/v1` with a single `required` lint list for
`Quantum-L9/l9-graphiti-memory`, Cursor-Governance was unregistered, no scope
entry was checked against control directories, and no derived artifact was
tied to its sources.

Cursor-Governance required checks were read from the rulesets on 2026-12-08:
`main-protection` (Lint and Type Check, Test Suite, Root-file append-only gate,
governance-self-check, repo-hygiene) and `L9 canonical CI required` (Analyze
(central Core)).

## Lane-local decisions

- **Registry schema v2.** A family is `waiver: <reason>` or
  `required_check: <name>` + `rules`. A rule has `paths` (fnmatch, `*`
  crosses `/`), optional `exclude_paths`, `commands` (with `{path}` formatted
  to the entry's lint target, or verbatim), `exact_path_commands`, and
  `outputs` (derived artifacts that must be inside the task scope). The
  registry restates the family list; intake refuses a mismatch, so neither can
  drop a family alone.
- **An incomplete registry refuses every campaign**, not only the defective
  target's: an incomplete registry is an unreadable registry (fail closed,
  L9-UNKNOWN-001).
- **Unregistered targets stay unaffected**, as on main. The brief's design hint
  also suggested refusing a target with no entry; the spec criteria do not, and
  that would refuse every campaign for a repository not yet registered.
  CTO ANSWER (2026-12-08): unregistered targets stay unaffected; refusing them
  is recorded as a deferred finding outside this lane.
- **Glob directory overlap.** A glob scope now owes a rule only when its literal
  prefix and the rule pattern's could name the same path (`docs/**` owes
  `*.py`, not `rules/*`). The pre-existing extension filter is unchanged.
- **l9-graphiti-memory families other than `lint` are waivers reading "not
  verified from Cursor-Governance"**: that repository is outside this lane's
  repository set, so its required checks could not be read. They are not
  claims that no such check exists.
- **Cursor-Governance obligations** (per task, for the paths it may write):
  `*.py` owes `ruff check`, `ruff format --check` (exact paths),
  `python3 ops/scripts/validate_python_contract.py` (the Test Suite's topology
  contract) and `bandit -lll -q` (CodeQL stand-in). PE paths outside `core/` owe
  `MANIFEST.json` in scope plus `validate_manifest.py`; `rules/`, `skills/`,
  `commands/` owe their manifests plus their check-only validators;
  `peer_execution/` and `autonomy/` owe their golden suites. `consumer_tests`
  is waived (consumers run their own CI).
- **Fixture repairs.** Four accepted-scope tests in `test_pec_path_anchoring.py`
  and `test_pec_path_anchoring_audit.py` used a Cursor-Governance source with a
  Python scope and no lint validation. They now declare the owed commands; their
  assertions (the scope is accepted) are unchanged. The two
  `test_campaign_input_target_validation_defaults.py` assertions that read the
  v1 shape now read the `lint` family, and the "unregistered target" case names
  a repository the registry lacks.
