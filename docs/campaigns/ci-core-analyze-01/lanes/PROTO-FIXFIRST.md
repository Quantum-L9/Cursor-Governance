# PROTO-FIXFIRST — fix-first is the default

Campaign `ci-core-analyze-01`. Builder lane (P1), one PR in
Quantum-L9/Cursor-Governance, stacked on #1636 (PROTO-READ) because both edit
`governance/cto-mode/MODE.yaml`.

## Operator directive (verbatim, 2026-12-08)

> "fix-first is the default - update cto protocol and fix l9-ci-core#444"

## Task (restated from the lane brief)

- When a PR fails any check, including one that fails identically at base
  ("pre-existing", "kept", "red at base pins"), the default is FIX FIRST.
- The failure becomes a lane in the same campaign.
- The PR is not offered for merge, and not routed to the operator as
  merge-or-fix, until it is green.
- A CTO never offers accepting a known failure as an option. Only the operator
  may raise it, unprompted.

Fixing l9-ci-core#444 itself is a separate lane (another repository). This lane
encodes the protocol.

## Acceptance (tests/ops/autonomy/test_cto_fix_first.py)

| Criterion | Tests |
|---|---|
| The rendered CTO, child and auditor prompts carry the rule | `test_rendered_prompts_carry_fix_first[child,auditor,cto]`, `test_lcto_pec_prompt_and_commands_carry_fix_first` |
| ready-check refuses a head with any failing check, base-red included | `test_a_non_required_check_red_at_base_still_refuses`, `test_every_failing_conclusion_refuses[*]`, `test_a_pending_check_refuses_and_unreadable_checks_refuse`, `test_ready_when_every_check_is_green` |
| No accept-known-failure bypass a CTO can select | `test_ready_check_offers_no_accept_known_failure_bypass` (signature and CLI help) |
| Operator-raised acceptance is never offered | `test_decisions_never_offer_a_known_failure_and_still_validate`, `test_mode_yaml_cites_the_directive_and_its_date` |
| PROTO-READ and the `.github` rules are unchanged | `test_proto_read_and_github_rules_unchanged` |
| Auditor-prompt contract (#1611) holds | `test_auditor_prompt_contract_still_holds` |
| Merge-bar texts require every check green | `test_merge_bar_texts_require_every_check_green` |

## Where a known failure could be merged over (cited)

- `ops/autonomy/cto_campaign.py` `ready_check`: the CTO's ready-to-merge gate.
  It delegated to `merge_policy.evaluate`, which reads required checks only, so a
  failing non-required check, or one red at base, did not refuse the ready line.
  **Fixed here:** it now also reads every check run and commit status at the live
  head (`live_head_checks`, REST, paged). Anything not success, neutral or skipped
  refuses with `FIX_FIRST_CHECK_RED` or `FIX_FIRST_CHECK_PENDING`, and unreadable
  checks refuse. There is no parameter or CLI flag that accepts a known failure.
  `TRANSFER_MERGE_BAR` and the CLI help say the same.
- `ops/autonomy/pr_board.py` (`verdict["board"] = MERGE` with reason
  `non-required checks red: UNSTABLE`): the merge tool's board ignored a red
  non-required check. **Fixed here**, as the brief lists it and a CTO ANSWER
  confirmed: `decide` now returns FIX when any non-required check is red (or
  GitHub reports UNSTABLE), and WAIT while one is still running. It also records
  `failing_other` and `pending_other`. A declared leftover (human decision) is
  decided before this, unchanged. Existing tests that encoded the superseded
  contract were updated to assert the new one: in `test_pr_board.py`, the
  optional-red test and the CLI/receipt test; in `test_pr_board_queue.py`, the five
  `unstable` golden rows (merge to fix, new reason digest; every other row is
  byte-identical) and the unresolvable-workflow test, split into clean (merge) and
  unstable (fix). Tests that only needed a green state for reason wording now use
  CLEAN.
- `ops/autonomy/merge_policy.py` and `ops/autonomy/audit_verdict.py`: no
  known-failure or "kept" exemption exists. A PASS is carried only across a pure
  merge of the base onto an audited head, which is not a failure acceptance.
- No operator-raised acceptance path exists in code. The protocol states that only
  the operator may raise one, unprompted, as their own recorded instruction.

## Protocol text

- `governance/cto-mode/MODE.yaml`:
  - `invariants.fix_first` (new), citing the directive verbatim with its date;
  - `decisions.known_failure_never_offered` (new; `check_decisions` still
    validates);
  - the ready definition in the auditor-flow invariant, check-in item 2, and
    `coordinator.converged.merge_bar`;
  - the child prompt (OWN YOUR PR), the auditor prompt (AUDIT; the #1611 binding
    is untouched) and the reporting-CTO prompt (MERGE).
- `commands/lcto.md`: a **Fix first** item under merge readiness.
- `commands/lcto-pec.md`: a **Fix first** row.
- `governance/lcto-pec-mode/MODE.yaml`: the sub-CTO MERGE line.
- `cto_mode.py` and `projection_mode.py` are untouched: the prompt text lives in
  the MODE files.

Disjointness: no hunk touches `invariants.pool_legibility` or the check-in
"keep the pool legible" step (#1642, ARCHIVE-CHECK). The check-in bullet that
sits directly above #1642's bullet is deliberately left as it is: the invariant
and item 2 carry the rule, so the two hunks stay apart.

## Test fixture update (not a weakening)

`tests/ops/autonomy/test_cto_campaign_liveness.py`: the two `ready_check` tests
now pass `all_checks=_all_green`. Under fix-first, ready also needs the head's
full check list; without it the fixture reached a live `gh` call. Every assertion
is unchanged.

## Not run

The full suite is CI's (`full suite NOT RUN (gate)`).
