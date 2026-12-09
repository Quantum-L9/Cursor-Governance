# MP2-FIX — a base-declared disabling option applied by PR code is refused

Campaign `FACTORY-RELIABILITY-01`, CTO session `session_0144YsRzwidan5yND3hXgRHp`, lane
added by CTO ANSWER (P0) after #1718 merged at 00:01:43Z (head 196e1554) over the
campaign auditor's AUDIT FAIL.

## Defect (auditor finding F1 on #1718)

The CG-MP2 scoped node:test scan (`merge_policy._node_disabled`) reads only the
top-level chunks a PR adds or changes. A chunk already on the base that declares a
disabling options value (`const off = () => ({ skip: "NOT_RUN" })`,
`const pending = { todo: "…" }`) and a changed chunk that applies it to an audit test
(`test("AUDIT-1", off(), …)`) escaped: the changed chunk carries no `skip`/`todo`
token, yet node:test skips the test. Decision (1) of CG-MP2 promised the scan "errs
toward refusing".

## Fix

`_base_disabling_reference`: a name bound by an unchanged base chunk (declaration or
assignment) that carries a disabling form is tainted, and taint follows references
between base bindings to a fixpoint. A changed chunk that refers to a tainted name
(as an identifier, not a property or longer name) is refused AUDIT_TEST_DISABLED,
naming it. A base chunk that binds nothing (a foreign `todo` witness test) taints
nothing, so CG-MP2's Website-Bot #450 case still holds.

## Acceptance

- The auditor's 3 tests from commit `16ade4d8` (in
  `tests/ops/autonomy/test_merge_policy_audit_tests.py`, AUDITOR-SECTION) green,
  applied byte-identically, never edited by the builder.
- The existing 92 tests in that file still green.
- Builder tests: `tests/ops/autonomy/test_merge_policy_base_disabling_option.py`.
