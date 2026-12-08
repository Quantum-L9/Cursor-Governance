# FOOTPRINT-1616 — `make pr` enforces the PR footprint on open-PR updates

Builder lane, one PR in Quantum-L9/Cursor-Governance. Issue #1616, priority P2.
CTO ASSIGN, 2026-12-08.

## Defect (re-verified on origin/main @ c393268)

`first_publication_gate.first_publication_verdict` refuses a raw `git push` to an
open PR's branch when the push adds non-generated files outside the PR
(`_scope_expanding_files`). This is CANONICAL_LAW §6.2.10 item 2, ADR-0052.

`open_pr_after_gate.sh _push_with_bounded_recover`, the push site `make pr`
uses, did not apply that check. Its only check was lane A3b's
`contribution --if-receipt`. That call exits 3 ("no receipt") for every session
without an auditor assignment receipt, and the publisher treated 3 as "push
unchanged". As a result, `make pr` could add files to an open PR that a raw push
of the same commits would be refused.

## Fix: one decision, two transports

| Piece | Where |
|---|---|
| `open_pr_update_decision(root, branch, remote, label=)` returns `{allowed, kind, reason}` for an update to an open PR. It runs `_scope_expanding_files`. An undeterminable footprint is refused (E6). An auditor receipt holder is judged by A3b's `contribution_admission`, as before. Any other out-of-footprint file is refused and routed to a stacked child PR. No second footprint implementation exists. | `ops/autonomy/first_publication_gate.py` |
| The raw-push verdict now reads that decision. Its refusal text is unchanged. | `first_publication_verdict` |
| A `footprint` CLI subcommand exits 0 only when the decision allows. | `first_publication_gate._main` |
| `_refuse_out_of_footprint_update` (formerly `_refuse_unadmitted_contribution`) calls `footprint` before every push attempt, for every session. Any non-zero exit refuses with nothing pushed and prints the stacked-PR route as `Run:` lines. No open PR number means a first publication, which is not judged. | `ops/scripts/open_pr_after_gate.sh` |

`contribution` (A3b) and its `--if-receipt` form are unchanged. The expected-red
call in `run_pr_gate.sh` still uses them.

## Tests

- `tests/ops/autonomy/test_open_pr_footprint_1616.py` (new, 10 tests). These
  fail on main, where there is no `open_pr_update_decision` or `footprint`, and
  the publisher pushed a new file to an open PR.
  - The decision refuses a new file, passes an in-footprint update, refuses an
    unreadable footprint, and routes an auditor receipt holder to
    `contribution_admission`.
  - The raw-push verdict carries the decision's own reason.
  - The CLI exit codes are checked.
  - End to end, against the real decision with a stub `gh`: `make pr`'s push
    site refuses an open-PR update that adds a file (nothing reaches the
    remote), pushes an in-footprint update, and leaves a first publication
    unchanged.
- `tests/ops/autonomy/test_open_pr_after_gate_contribution.py` (A3b's builder
  test) now expects the publisher's new call (`footprint`, for every session),
  and expects exit 3 to refuse like any other non-zero exit. Its other
  behaviours (decision asked before every attempt, refusal pushes nothing,
  retry judged again, no PR number means no decision) are kept.

## Blocked: auditor-authored harnesses (CTO-BLOCKER)

`tests/ops/scripts/test_open_pr_after_gate_queue.py` (7 tests) and
`tests/ops/scripts/test_pr_lifecycle.py::test_push_recovery_aborts_a_conflicted_merge`
drive `_push_with_bounded_recover` with an open PR number. They push a file the
PR does not contain, against a `gh` stub that cannot serve the PR's files. On
main they passed because the old call exited 3. With the fix, the real decision
correctly refuses: the footprint is undeterminable, or the update is
scope-expanding. These files are auditor-authored, and a builder may not edit
them. The needed change is fixture-only: replace the decision CLI with an
admitting stand-in, as the A3b publisher test already does. The tests concern
the merge queue and push recovery, not the footprint.

## Not in scope

Full suite: NOT RUN (it runs in CI). Mypy reports two errors in
`ops/autonomy/session_role.py:425,445` on main, reached through this module's
import. That file is fenced, so they are reported, not fixed.
