# Lane AUDITOR-CONVERGE (P0): W3 auditor convergence

Campaign FACTORY-RELIABILITY-01. CTO session session_0144YsRzwidan5yND3hXgRHp.
Brief-SHA256: 3402121f3981 (prefix; full sha in the CTO's pool record)

This file carries the lane brief's SPEC, which was not on `origin/main` at the path the brief
names. It records where each item landed.

## Tasks

1. Remediate CG #1708 AUDITOR-ATTEST per master decision FR-M1: adopt the additive
   `--commission-event` flag plus a `governance/cto-mode/MODE.yaml` parent-event step. The PR
   description states that #1623 closes on merge only for commissioning, not for the broader
   observer or transcript-integrity closure.
2. Reconcile CG #1685 AUD-FRICTION and its stacked #1696 (F6): fix every audit finding, keep
   them stacked.
3. Land the auditor commits 122b4f46 (binary-lock fixture) and 0f3cfd75 (MEM-G6's 6 locked
   tests) unchanged through AUD-PATCH-ROUTE (#1647).
4. Revision-bound verdicts: ready-check voids a verdict whose head differs from the live head.

Out of scope: #1692/#1695 (lane SWARM-LAUNCH), #1681/#1690 (lane PROTO-SWARM).

## Acceptance

| Criterion | Where |
|---|---|
| An auditor whose parent is not a commissioned CTO is refused | #1708 `tests/ops/autonomy/test_auditor_launch_record.py::test_an_unregistered_sessions_self_launched_auditor_is_refused` |
| The commission event is accepted | #1708 `test_a_commissioned_ctos_launched_auditor_is_accepted` |
| MODE.yaml parent-event step | #1724 (stacked on #1708) `tests/ops/autonomy/test_auditor_commission_protocol.py` |
| #1685 and #1696 green at live heads, each audit finding covered by a test | #1685: the auditor's F1 tests in `test_git_guardrails_fresh_clone.py`. #1696: `test_ready_check_stack_base.py` |
| ready-check refuses an AUDIT PASS at a head other than the live head | this PR, `tests/ops/autonomy/test_ready_check_revision_bound.py` |
| An unauthorized edit of verification evidence is still refused | `tests/ops/autonomy/test_auditor_authored_gate.py::test_non_auditor_edit_of_auditor_file_is_denied` and `test_builder_bash_write_is_denied` (unchanged; run green beside this lane's tests) |

## Item 4 finding

`ready_check` already binds the verdict to the revision: `merge_policy.evaluate` calls
`audit_verdict.verify` with the live head, and `verify` refuses `HEAD_NOT_LIVE` when the head
moved, counting only verdicts that name that exact head. A PASS at an earlier head is refused
with `VERDICT_EARLIER_HEAD`, unless it is a proven pure merge of the base (B2). The
existing ready-check tests stub `evaluate`, so nothing proved that end to end. The new
tests run the real reader chain with faked GitHub reads only. They pass on `origin/main`
because this is a regression guard, not a product fix.
