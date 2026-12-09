# Lane PEC-GENERATORS-3 (P0) — generator exec-env, output-pin attribution, origin base

Campaign `ci-core-analyze-01`, CTO `[M-141]` (with `[M-123]`, `[M-127]`) from
`session_01X2K62HQm161oxvQHXctmSb`. Stacked on #1691 (PEC-GENERATORS-2, items (a) and (b)).
Blocks SEMGREP-PIN-3, SDK-157C-P, SDK-156R.

## Task

- **(c) [M-123]** Evidence: run `20261208T202535Z-3dbb62`, gate `generators_reproducible`.
  Route run-generator and the verify replay through `pec.exec_env`, exactly as
  `run_declared_validations` does: the target's interpreter and environment, the same on both
  sides. No second environment builder.
- **(d) [M-127]** `pins_resolvable` failed every hash in a declared generator's reproduced
  output (364 findings on SEMGREP-PIN-3's semgrep lock). Attribute pins inside a declared,
  reproducible generator's outputs to that generator in the receipt (generator id + output
  path). A pin added by hand outside any generator output still fails, as does a pin in an
  output that did not reproduce.
- **(e) [M-127]** The verify replay's `_materialize_clean_checkout` had no origin refs, so a
  generator reading `origin/main` exited 2 (`promotion_canary.py`'s render). Materialize
  `origin/<base>` read-only at the run's recorded `base_sha`. Never fetch the live tip.
- **Audit #1691 (b).** `_restore_refused_run` restored a clean path from the index, so a
  refused generator that staged its edit kept it (auditor test
  `tests/environment/program-execution/test_pec_generators_2_restore_audit.py`). It is
  fixed here, because the coding-agent binding gate refused every route to bring the
  auditor's commit `1198584c` into the #1691 branch. The CTO-BLOCKER names each refusal.

## Acceptance criteria (failing-first)

| Criterion | Test |
|---|---|
| (c) a generator needing a module importable only from the target's venv passes run-generator and the replay | `environment/program-execution/scripts/tests/test_pec_mediated_writes.py::test_a_generator_needing_the_targets_dependencies_passes_run_and_replay` |
| (c) both sides resolve one environment | `test_pec_mediated_writes.py::test_both_generator_sides_resolve_one_environment` |
| (d) pins in a reproduced generator output are attributed (`pin_attributions`) | `.../scripts/tests/test_generator_reproducibility.py::GeneratorOutputPins::test_pins_in_a_reproduced_generator_output_are_attributed` |
| (d) a hand-added pin outside any generator output still fails | `GeneratorOutputPins::test_a_hand_added_pin_outside_any_generator_output_still_fails` |
| (d) pins in an output that did not reproduce still fail | `GeneratorOutputPins::test_pins_in_an_output_that_did_not_reproduce_still_fail` |
| (d) a hand-written file under the output pattern is not attributed | `GeneratorOutputPins::test_a_hand_written_file_under_the_output_pattern_is_not_attributed` |
| (e) a generator reading `origin/<base>` reproduces at `base_sha` (the live repo moved on) | `GeneratorReadsOriginBase::test_a_generator_reading_origin_base_reproduces_at_base_sha` |
| Audit #1691 (b) | `test_pec_generators_2_restore_audit.py` (auditor's, unchanged), plus `test_pec_mediated_writes.py::test_a_refused_run_that_staged_a_new_file_is_restored` |

## Lane-local decisions (recorded)

- **(d) Reproduced means written by the generator.** `_generator_replay` returns the
  findings plus `reproduced`: each changed path that a declared generator rewrote in the
  clean checkout with the worker's exact bytes. "Rewrote" means its ctime, mtime or inode
  moved. The generator also has to have exited 0, asked for no undeclared host, declared
  outputs that match the path, and have no finding naming the path. A hand-written file
  that merely matches the pattern is not attributed.
- **(d) Gate order.** The replay now runs before `pins_resolvable`. Gate results are
  unchanged otherwise. The attributions go in the new receipt key `pin_attributions`
  (`generator_index`, `command`, `path`, `pins`, sorted). The verification-receipt schema
  gains the property.
- **(e) The base branch.** It is the repository's recorded `current_branch` from reconcile.
  `git update-ref refs/remotes/origin/<branch> <base_sha>` runs inside the throwaway
  checkout, and the objects are borrowed through its alternates. Nothing is fetched. Under
  campaign lineage, `base_sha` is the run's recorded base (the `campaign/<id>` tip), which is
  what the worker built on.
- **Audit fix.** `_snapshot_dirty` also saves the worktree's git index, and
  `_restore_refused_run` puts it back before restoring paths. A staged edit and a staged new
  file are both undone.
- **Test defect fixed in my own test.** The first `GEN_LOCK` held its pins as literals, so
  `pins_resolvable` found them in the base tree. The test generator now computes them, as a
  real lock tool does.
