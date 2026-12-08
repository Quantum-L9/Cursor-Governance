# PE-B — PE hardening: declared verify gates

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Issues: #1449, #1450, #1465, #1467.

## Task (restated from the CTO brief)

Four checks the Program Execution Controller evaluates at `pec verify`:

| Issue | Check | Rule |
|---|---|---|
| #1449 | `invariant_paths` (optional field) | Each declared golden is byte-identical to the task base. Checked before any validation command runs. |
| #1450 | `git_blob_equals` (optional field, `{path, source: git:<repo>@<rev>:<path>}`) | The worktree file hashes (`git hash-object`, no `-w`) to the blob the source names. An unresolved source is FAIL, never skipped. |
| #1465 | `pins_resolvable` (gate; optional field `declared_pins`) | A `sha256:` digest or `uses: …@<40-hex>` pin the change adds must exist in the base tree or in `declared_pins`. |
| #1467 | `scratch_paths` (gate) | A changed scratch-named file fails unless `writable_paths` names it exactly. |

The fields travel campaign source → `compile_campaign_source.py` → task card →
program lock task source → drafted Source Contract → rendered contract, and are
schema-owned at each stage (`campaign-source`, `task-cards`, `source-contract`,
`task-contract`). The verification receipt records each offending path in
`declared_check_findings`.

## Acceptance criteria

1. Each of the four checks has a pass test and a fail test.
2. A malformed field is rejected by the schema (test).
3. `compile_campaign_source` carries the new fields to task cards (test).
4. `validate_controller.py --mode template` passes.

## Decisions (lane-local)

- **Invariant failure blocks the suite.** When `invariant_paths` FAILs, the
  validation commands are not run and the `validation` gate reads `BLOCKED`
  (not `INCOMPLETE`: the verdict is a FAIL, and the receipt must not claim a
  validation run that did not happen). A path absent at the base is an
  unresolved invariant and FAILs.
- **Cross-repository blob sources.** The task's own repository resolves
  through the worktree's object store. A declared `git_sources` repository
  resolves only through `pec verify --source-checkout <repository_id>=<path>`,
  whose origin must match; without it the check FAILs as unresolved.
- **An own-repository source revision must be in the task base.** The worker
  moves the worktree's HEAD and branch refs, so `git:<own repo>@HEAD:<path>`
  would let a committed candidate define its own expected blob
  (L9-CORRECTNESS-001; auditor criterion on #1627). The revision must resolve
  to a commit that `git merge-base --is-ancestor` places in the task base;
  otherwise the check FAILs as unresolved.
- **Pins and scratch are always on.** Neither needs a declaration to run;
  `declared_pins` only widens what `pins_resolvable` accepts. A pin already in
  the same file at the base is not an addition. Deleting a scratch file is not
  a finding.
- **Scratch names.** A `scratch|scratchpad|tmp|temp|wip|untitled|junk` stem, a
  `_scratch/_tmp/_temp/_wip/_bak/_old/_orig/_copy/_backup` stem suffix, a
  `.tmp/.bak/.orig/.rej/.swp/.swo/~` ending, or a scratch-named directory
  segment. `template.py`, `temporal/`, `wipe.py`, `tmpl/` are not scratch.
- No change to `verification_mechanisms` or its `method` enum: the Source
  Contract must preserve the Blueprint's mechanisms exactly, so a new method
  would reach the Blueprint contract. The checks are separate fields.

## Tests

- `environment/program-execution/core/program-execution-controller-template/scripts/tests/test_declared_verify_checks.py`
- `environment/program-execution/scripts/tests/test_compile_declared_checks.py`
