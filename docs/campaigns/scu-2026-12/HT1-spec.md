# HT1 — hook timing rotation leaks stderr on an unreadable ledger

Off-lane repair, filed under campaign `scu-2026-12-governance`. It addresses master
session-debt `hook-timing-rotate-stderr-flake`, the failure that ejected #1528 from the
merge queue: `merge_group` run 47579284233, `governance-self-check`,
`test_hook_timing_ledger.py::test_unwritable_ledger_changes_nothing`.

## Defect (product)

[`environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh`](../../../environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh)
`_l9_t_maybe_rotate` probed the ledger size with:

    size="$(wc -c < "$_L9_T_LOG" 2>/dev/null | tr -d ' ')"

Redirections apply left to right. When the ledger cannot be opened, the `<` fails first
and the shell writes its error to the hook's real stderr before `2>/dev/null` takes
effect. The probe runs only when `RANDOM % L9_HOOK_TIMING_ROTATE_EVERY == 0` (default
64), so `test_unwritable_ledger_changes_nothing` failed about 1 run in 64. That is a
product defect surfacing as nondeterminism, not a flaky test.

## Fix

    size="$({ wc -c < "$_L9_T_LOG"; } 2>/dev/null | tr -d ' ')"

The group's stderr is redirected before the inner `<` is evaluated, so an unopenable
ledger is silent. An empty `size` still returns 0 through the existing
`case "$size" in '' | *[!0-9]*)` guard. Only this one line in `_l9_t_maybe_rotate`
changes, so it stays clear of the hunks open PR #1503 edits in the same file.

## Acceptance

- New test `test_unwritable_ledger_with_forced_rotation_changes_nothing`
  (`L9_HOOK_TIMING_ROTATE_EVERY=1`, `L9_HOOK_TIMING_MAX_BYTES=0`, ledger path under a
  regular file, three runs). It asserts exit code, stdout and stderr equal the
  timing-disabled baseline, and that nothing is created or changed beside the blocker.
  It fails deterministically before the fix (stderr carries `Not a directory`) and
  passes after it.
- `test_unwritable_ledger_changes_nothing` is byte-unchanged and passes.
- Rotation of a readable, oversized ledger stays covered by the existing
  `test_ledger_rotates_and_keeps_one_previous` and
  `test_observer_still_names_a_timeout_after_the_ledger_rotates`.
- [`test_hook_timing_ledger.py`](../../../environment/agents/adapters/claude-code/tests/test_hook_timing_ledger.py):
  14 passed. Both unwritable-ledger tests ran 20 times in a row: 20/20 passed.
- `shellcheck -S warning` reports the same 7 lines for the file at `origin/main` and at
  this head.
