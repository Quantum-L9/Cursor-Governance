# P4a — pass the binding through; fail closed on ref mismatch

Campaign `scu-2026-12` (governance consumer). Lane P4a, builder spec. Closes census
finding F1 (`docs/campaigns/scu-2026-12/P4-census.md`, PR #1525) for the status reader
and the host binding. The mode path (`ops/autonomy/projection_mode.py`) is open on a
CTO-QUESTION; see [Open](#open).

## Finding

`ops/scripts/coding_projection_status.py` judged its hard-coded `BINDING_PATH`
(`governance/authority-bindings/coding-agent-execution.yaml`) whatever binding a caller
loaded views from. A caller holding a successor v3 binding therefore received the @1
verdict while the successor's views loaded unverified (silent acceptance).

## Contract

1. **`--binding <path>`** on `coding_projection_status.py` names the binding to judge.
   - With no flag the reader judges `BINDING_PATH` and its output is byte-identical to
     `main` (checked for `--format json`, `line` and `markdown` against the live
     authority checkout).
   - With the flag the result carries `binding: <path as given>`, so the verdict names the
     binding it judged.
2. **Profile-ref equality.** After reading the bundle lock, the reader requires
   `lock.projection_profile.ref == binding.upstream.profile_ref`. On a mismatch it returns
   `BLOCKED` with detail
   `PROFILE_REF_MISMATCH: the bundle lock pins <lock ref>, not this binding's <binding ref>`.
   `coding_verdict` never maps that verdict onto `ADMITTED_AND_CURRENT`.
3. **Host binding.** `ops/autonomy/host_binding.py` gets its own `run_verifier`, the
   default `verify` of `evaluate`:
   - For a coding-projection binding (schema
     `l9.cursor-governance.coding-projection-binding/v3`), it runs the binding's
     `status_reader` with `--format json --binding <entry binding>` against the
     detached authority main. It requires the reader's `binding` to equal the entry's
     binding; otherwise it returns `BLOCKED BINDING_NOT_JUDGED`. The verdict carries
     `binding`, and each domain record carries `judged_binding`.
   - For every other binding shape it delegates to the shared
     `projection_mode.run_verifier`, which already passes `--binding`.

## Lane decisions

- A binding whose `bundle.path` is not the committed coding bundle is still refused
  (`BLOCKED`, unchanged check), now with the binding named. Adopting a successor
  bundle path is a deliberate rebind, not part of this lane.
- `run_base` (the operating-plane adapter) is not a status reader and is unchanged.

## Acceptance

[`tests/ops/autonomy/test_p4a_binding_passthrough.py`](../../../tests/ops/autonomy/test_p4a_binding_passthrough.py):

- 9 of its 10 tests fail on `origin/main` `2ff6c4a` and all 10 pass on this branch. The
  one that passes on both is the baseline: no flag, the default binding still `BOUND`.
- They cover:
  - a successor binding that is never given the @1 verdict;
  - a successor binding with its own bundle path, refused by name;
  - a lock that pins another ref, refused;
  - the CLI passing `--binding` through;
  - host_binding passing the entry binding on every coding call (claude-code and manus);
  - a successor judged against itself;
  - a reader verdict about another binding, refused;
  - domain bindings left to the shared reader.
- The coding-agent, auditor, architect, planner, cto, lcto-pec, host-binding,
  projection-mode-reuse and coding-projection suites stay green (348 passed).

## Open

`projection_mode.run_verifier` still calls a coding binding's status reader without
`--binding`. That path serves coding-agent mode, and through it the coding binding of
every projection mode. Two guard tests require `projection_mode.py` to be byte-identical
to the merge base:

- `tests/ops/autonomy/test_projection_mode_reuse.py::test_5_projection_mode_itself_is_unchanged`
- the L4-P0 guard in `tests/ops/autonomy/test_lcto_pec_mode.py`

The minimal change is two lines in `run_verifier`, adding
`"--binding", str(binding)` to the coding command and carrying `binding` on the coding
verdict. It needs the CTO to authorize editing that file and both guards. It is raised as a
CTO-QUESTION, not worked around.
