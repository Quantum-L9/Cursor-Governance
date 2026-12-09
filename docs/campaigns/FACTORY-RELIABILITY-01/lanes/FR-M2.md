# FR-M2 — a lane's own remediation stays in its PR

Campaign FACTORY-RELIABILITY-01 · CTO DIRECTIVE (P0) to lane GATE-EFFECT, CTO session `session_0144YsRzwidan5yND3hXgRHp` · Brief-SHA256: 17026f54c7a7 (GATE-EFFECT brief prefix)

## Defect

The ADR-0052 footprint check (`first_publication_gate.open_pr_update_decision`, shared by a raw push and `make pr`) refused the auditor's test-file pushes onto the lane PRs it audits (#1732, #1727, #1716, #1695: "the auditor test file is outside the PR's existing file scope"). The A3b contribution decision admits only new test modules, so an auditor test added to an existing file the lane's acceptance names (#1732: `tests/ops/autonomy/test_merge_policy_audit_tests.py`) had no route, and the audit loop deadlocked.

## Fix

`_lane_remediation`: an outgoing out-of-footprint file is admitted when the Acceptance section of a lane spec (`docs/campaigns/<campaign>/lanes/<LANE>.md`) that the PR already carries names it. The spec is read at the remote branch tip (as published before this push), so a push cannot admit files by naming them in the same push. Every other out-of-footprint file is still scope expansion. A read that fails admits nothing.

## Acceptance

- Allow: `tests/ops/autonomy/test_fr_m2_lane_remediation.py::test_an_auditor_test_file_the_acceptance_names_is_admitted`, `test_a_file_the_lane_spec_acceptance_names_is_admitted`.
- Deny: `test_an_unrelated_non_test_file_is_still_scope_expansion`, `test_an_unrelated_file_beside_an_admitted_one_is_still_refused`, `test_files_outside_the_remediation_rule_are_still_refused` (a test file without the trailer, an auditor-trailer test file the spec does not name, a non-test file with the trailer, paths named outside Acceptance), `test_a_push_cannot_name_its_own_files_in_the_spec`.
- The A3b / CA-Q3 controls in `tests/ops/autonomy/test_auditor_contribution_publication.py`, `test_auditor_contribution_publication_audit.py` and `test_w1_commissioning.py` stay green unchanged.

## Decision recorded

The directive also asked to admit any test file carrying the auditor trailer. That would fail 11 existing A3b/CA-Q3 negative controls (a self-registered builder, a forged receipt, a contribution forged in a relocated tree). In those tests the trailer is forgeable text, and a session without an auditor assignment receipt must not widen what it publishes. Trailer-only admission is therefore not implemented; it is raised as a CTO-QUESTION. Residual risk: the lane spec is published by the lane's builder, so its Acceptance section is trusted as the CTO wrote it.
