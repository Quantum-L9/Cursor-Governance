# Lane PEC-GENERATORS-2 (P1, fix-first) — pip cache residue and refused-run restore

Campaign `ci-core-analyze-01`, CTO ASSIGN `[M-118]` from `session_01X2K62HQm161oxvQHXctmSb`.
Lane repository `Quantum-L9/Cursor-Governance`. Follows #1673 (PEC-GENERATORS, merged).

## Evidence

Run `pec-campaign_source-20261208T201059Z-c4ee65`, ledger `MEDIATED_WRITE_REFUSED`.

## Task

(a) `controller.py` `_outside_writes` counted every file left under the generator's private
HOME/TMPDIR as an outside write. pip always leaves `$HOME/.cache/pip/http-v2/...`, so every
pip-backed generator was refused. Discard private-HOME cache residue (pip, uv,
`XDG_CACHE_HOME`) or set `PIP_NO_CACHE_DIR` / `UV_NO_CACHE` / `XDG_CACHE_HOME` in the
sandbox: choose one and record why. Worktree writes outside the declared patterns are still
refused.

(b) A refused generator run left its worktree outputs behind, and they then failed the task
as unmediated writes. A refused run restores every worktree output it wrote to the pre-run
state.

## Acceptance criteria (failing-first)

All in `environment/program-execution/scripts/tests/test_pec_mediated_writes.py`, section
`PEC-GENERATORS-2 [M-118]`, against the real `pec run-generator` CLI:

| Criterion | Test |
|---|---|
| A pip-backed generator leaving cache residue is admitted (residue counted) | `test_a_pip_backed_generator_leaving_cache_residue_is_admitted` |
| The sandbox points pip and uv caches into the discarded cache root | `test_the_sandbox_points_pip_and_uv_caches_into_the_discarded_cache_root` |
| A write elsewhere in the private HOME is still refused | `test_a_write_elsewhere_in_home_is_still_refused_beside_cache_residue` |
| An undeclared worktree path is still refused | `test_a_generator_writing_an_undeclared_worktree_path_is_still_refused` |
| After a refused run the worktree is byte-identical to its pre-run state | `test_a_refused_run_leaves_the_worktree_byte_identical`, `test_a_refused_run_that_exits_non_zero_also_restores` |
| The reproducibility re-run stays intact | `test_the_reproducibility_rerun_stays_intact_for_a_pip_backed_generator` (plus the unchanged `test_generator_reproducibility.py`) |
| Required CI green | the PR's checks |

## Lane-local decisions (recorded)

- **(a) Discard, not disable.** The sandbox's cache root (`$HOME/.cache`, which is
  `XDG_CACHE_HOME`) is excluded from `_outside_writes`, and `PIP_CACHE_DIR` / `UV_CACHE_DIR`
  point into it. pip and uv read those before XDG, and macOS pip otherwise uses
  `~/Library/Caches`. Reason: a cache is reproducible from its source by definition, and
  this one lives in the private sandbox that is deleted with the run, so it cannot carry an
  unattributed output out of it. Unlike `PIP_NO_CACHE_DIR` / `UV_NO_CACHE`, it also covers
  every XDG-honouring tool, and it does not change how pip or uv behave. The residue is
  counted in the ledger record (`cache_residue_discarded`), never silent. Every other file
  under the private HOME or TMPDIR is still an outside write.
- **(b) Restore.** Before the run, the controller saves the bytes and mode (or link
  target) of every changed or untracked path in the worktree fingerprint, plus the set of
  directories. On refusal (a non-zero exit, an out-of-scope or outside write, or an
  undeclared network host), each output goes back:
  - a path that was clean comes back from git (tracked) or is removed (new);
  - a path that was dirty comes back from its snapshot;
  - directories the run created are removed once empty.

  The record lists `restored`.
- **Ignored files.** These are stat-fingerprinted and never snapshotted, because ignored
  trees can be large. An ignored file that existed before and that a refused run rewrote
  cannot be restored, so it is named in the refusal (`NOT restored: [...]`) and in the
  record's `unrestorable`.
- **Existing test adjusted.** `test_gate_names_the_generator_that_wrote_a_refused_path`
  relied on a refused run leaving its output behind, which is the defect fixed in (b). It
  now models the remaining case: the output appears again, unmediated, after the restored
  refusal, and the gate still names the generator from its ledger refusal. A new
  `test_gate_passes_once_a_refused_run_is_restored` pins that a restored refusal leaves the
  gate nothing to refuse.
