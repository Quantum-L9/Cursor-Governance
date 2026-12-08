# W1 — Commissioning of the conformance-auditor seam (SPEC + record)

Campaign `conformance-auditor-2026-12-08`, lane W1, repository `Quantum-L9/Cursor-Governance`.
CTO session `session_01X2K62GWdheSYeusfD9UQQJ`. Builder session `session_01X2K62LNZPRFav6LVvbgMEw`.

- **Main the record ran on:** `origin/main` `06836c93a760616ec5c9f162ca2d80b36bd6e069`. A1, A2,
  A3, A3b, A4, A5 and D1 had merged there; A3b was #1646.
- **Governing projection:** `l9.projection/coding-agent-execution@1`. Source class: org-global
  projection, bundle `acbd296b0714`, `Quantum-L9/.github` `0203266d336ec8a1b4fa89374f87d16fec74eecc`.
  Mode `ACTIVE`, status `ADMITTED_AND_CURRENT`.
- **Cited:** L9-UNKNOWN-001, L9-ASSURANCE-001, L9-VALIDATION-001, L9-CORRECTNESS-001,
  L9-EVIDENCE-001, L9-AUTH-001, `l9.contract/evidence-and-receipt@1`,
  `l9.contract/assurance-and-verification@1`.

## SPEC

Commissioning means running the merged code paths end to end, not restating their specs.

1. **Placeholder-first is the operating path.** In a temporary git repository with a bare
   remote:
   - the builder commits an empty auditor test file in the PR's first push;
   - the assigned auditor fills it;
   - the A3/A3b admission path refuses an auditor-authored contribution (a new file) with
     `HOST_ATTESTATION_UNAVAILABLE` (INERT, CA-Q7 option A);
   - the fill lands only on the placeholder path.

   The admission path is never made to admit anything.
2. **A4 verdict evidence.** `l9.audit-verdict/v1` (`ops/autonomy/audit_verdict.py` with
   `governance/cto-mode/schemas/audit_verdict.schema.json`) must carry the 10-point closure record.
   A PASS missing required evidence is refused, and a supersede fails closed. A missing field would
   be added by amending that schema, never by adding a parallel one.
   **Amendment (CTO ANSWER M-W1-2):** a PASS that states any obligation other than
   `native_consumer_resolution` as PASS makes a registration, admission or registration-style
   claim. Such a PASS must also state `native_consumer_resolution`. Otherwise `parse_comment`
   refuses it, fail-closed, with `NATIVE_CONSUMER_EVIDENCE_MISSING`. Already, that line in state
   FAIL or UNKNOWN is refused `OBLIGATION_NOT_CLOSED`. A PASS with no registration claim is
   unchanged, so every existing verdict still parses. No obligation kind was added:
   `admitted_subjects_verifiable` and the other existing kinds already mark the claim.
   **Refinement (CTO REMEDIATE M-W1-3, CA-D23), part 1:** `native_consumer_resolution:
   NOT_APPLICABLE` closes a registration-style claim only when the verdict's Consumer census
   (`consumer_census`) is stated and says zero consumers. Every census the verdict states must be a
   plain zero, matched as the whole text: "none", "zero", "0", "zero consumers", "0 consumers" or
   "no consumers", with an optional final period. A census such as "None of the consumers were
   checked" or "zero consumers found so far, one suspected" does not count (L9-UNKNOWN-001).
   Otherwise the verdict is refused `NATIVE_CONSUMER_EVIDENCE_MISSING`, with a reason that names
   the NOT_APPLICABLE escape.
   **Part 2:** `integrated_subject_review`, the CTO combined-proof review, is not a registration
   claim and does not trigger the rule. It landed once the auditor revised its criteria to CA-D23
   (`002d6c310`, M-AUD-36), which answered CTO-QUESTION W1-Q2.
3. **§10 negative witnesses.** Each is a failing input that must be REJECTED:
   - (a) agent-generated approval accepted as human approval;
   - (b) absent scanner output treated as "fixed";
   - (c) registration passes but the consumer rejects.
4. **This record.** Every item is PASS, FAIL or UNKNOWN, with exact test node ids and the main SHA
   above.

**Write paths:**
- `tests/ops/autonomy/test_w1_commissioning.py` (new);
- `ops/autonomy/audit_verdict.py` and the schema's `obligations` description (the M-W1-2
  amendment above);
- `tests/ops/autonomy/test_w1_commissioning_audit.py`, the auditor placeholder, committed empty
  as this lane's first commit `35c628ee`;
- this file.

**Non-goals:**
- no change to admission semantics (they stay INERT);
- no change to `first_publication_gate.py`, `session_role.py`, `open_pr_after_gate.sh` or
  `run_pr_gate.sh`;
- no edit in l9-ci-core, l9-ci-sdk or any other repository;
- no new schema, and no weakened test or gate.

## Record

All new tests are in `tests/ops/autonomy/test_w1_commissioning.py` (below, `W1::`). They ran on
`06836c93` plus this lane's commits, and the 33 W1 tests pass. With them, these existing groups also
pass: 302 passed in total, across W1 and these existing files:
- `test_auditor_contribution_publication.py`
- `test_auditor_assignment_attestation.py`
- `test_audit_verdict.py`
- `test_audit_verdict_evidence.py`
- `test_audit_verdict_evidence_audit.py`
- `test_d02e_merge_authorization_evidence.py`
- `test_campaign_pack.py`
- `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py`
- `test_open_pr_after_gate_contribution.py`

After both parts of the M-W1-3 refinement, every test file that imports `audit_verdict` passed: 398
tests in 16 files, W1 and the auditor's `test_w1_commissioning_audit.py` included. Full suite: NOT RUN (gate).

### Item 1 — placeholder-first end to end, admission INERT: **PASS** (admission path **UNKNOWN**, not live)

New tests:
- `W1::test_w1_placeholder_first_end_to_end_with_admission_inert`. This runs with the real host
  observer and the real (unpatched) `session_role.host_attestation`:
  1. The builder's first push carries the placeholder as 0 bytes.
  2. `assignment_decision` returns exactly one reason, `HOST_ATTESTATION_UNAVAILABLE`. Every other
     evidence check passes, so the denial is attestation alone.
  3. The auditor adds a new test file:
     - `contribution_admission` reports `admitted: false`, with `HOST_ATTESTATION_UNAVAILABLE`
       among its reasons;
     - the raw-push verdict denies and names it;
     - the publisher CLI (`contribution --if-receipt`) exits 1.
  4. The same auditor, with the same receipt, fills the placeholder with the same bytes:
     - `_scope_expanding_files` is `[]`, and the raw-push verdict allows the push;
     - the remote tip carries the fill at the placeholder path and nothing at the new path;
     - the filled criterion fails (`pytest` exit 1), so the implementation stays REJECTED.
- `W1::test_w1_an_unassigned_session_fills_the_placeholder_and_still_cannot_add_a_file`: without a
  receipt, the fill is allowed and a new file keeps the ADR-0052 denial.

Existing tests, reused:
- `tests/ops/autonomy/test_auditor_contribution_publication.py::test_inert_complete_valid_evidence_is_still_denied`
- `tests/ops/autonomy/test_auditor_contribution_publication.py::test_inert_cli_refuses_so_the_publisher_pushes_nothing`

**Admission path: UNKNOWN (not live).** A3b ships INERT and fail-closed. Every admit-path test on
main patches `host_attestation` in-process and is labelled as the future path. The named blocker
is **#1623**: host attestation, transcript provenance and observer provenance.

**Observation:**
- **What happens:** `W1::test_w1_publisher_cli_refuses_a_receipt_holders_placeholder_fill`. While
  INERT, the publisher's decision refuses even the *placeholder fill* when the auditor holds a
  receipt. The fill is an in-footprint change to a file the builder authored, and attestation is
  unavailable.
- **Consequence:** an assigned auditor's fill reaches the PR by the raw push that advances the
  open PR, as AGENTS.md "Auditor tests reach a lane PR placeholder-first" says. It does not go
  through `make pr`.
- **Status:** this is fail-closed and matches the law. It is recorded as how the seam operates
  today, not as a defect.

### Item 2 — A4 verdict evidence: **PASS** (no schema amendment needed)

The schema and the parser both carry all ten closure fields, in this order:
1. exact failing subject
2. causal mechanism
3. owner
4. minimum fix
5. negative regression witness
6. independent verification
7. consumer census
8. live recovery evidence
9. prevention opportunity
10. UNKNOWNs

No field was missing, so `audit_verdict.schema.json` and `audit_verdict.py` are unchanged.

New tests:
- `W1::test_w1_schema_and_parser_carry_the_ten_point_closure_record`: the schema's
  `closures.items.fields` keys and `audit_verdict.CLOSURE_FIELDS` both equal the ten keys, in
  order.
- `W1::test_w1_a_full_closure_record_parses_validates_and_names_its_witness`: a 10-field closure
  renders, parses back, validates against the schema and extracts its witness `(path, sha256)`.
- `W1::test_w1_a_pass_missing_required_evidence_is_refused`, all of them through `verify`:

  | Parameter | Refusal |
  |---|---|
  | `[no-required-ci]` | `REQUIRED_CI_MISSING` |
  | `[no-lane-spec]` | `LANE_SPEC_MISSING` |
  | `[red-ci]` | `REQUIRED_CI_NOT_GREEN` |
  | `[failing-criterion]` | refused at parse (`PASS_WITH_FAILING_CRITERION`), so no PASS remains: `VERDICT_MISSING` |
  | `[open-obligation]` | refused at parse (`OBLIGATION_NOT_CLOSED`): `VERDICT_MISSING` |

- `W1::test_w1_a_pass_with_all_required_evidence_verifies` (positive control).
- `W1::test_w1_a_supersede_fails_closed`:
  - `[red-criterion]` is a granted PASS superseding a FAIL whose closure witness names a test. It
    is refused `SUPERSEDE_REFUSED`, with the detail "still red".
  - `[no-such-verdict]` is refused `SUPERSEDE_REFUSED`.

Existing tests (reused; W1 does not duplicate them):
- `tests/ops/autonomy/test_audit_verdict.py::test_a_pass_without_green_required_ci_at_its_head_is_refused`
- `tests/ops/autonomy/test_campaign_pack.py` (verdict lane-spec cases `LANE_SPEC_MISSING` and
  `LANE_SPEC_UNPUBLISHED`)
- `tests/ops/autonomy/test_audit_verdict_evidence.py::test_a_pass_naming_an_intentionally_failing_audit_test_is_refused`
- `tests/ops/autonomy/test_audit_verdict_evidence.py::test_a_pass_listing_an_open_obligation_is_refused`
- `tests/ops/autonomy/test_audit_verdict_evidence.py::test_a_grant_never_supersedes_a_red_criterion`
- `tests/ops/autonomy/test_audit_verdict_evidence.py::test_a_supersede_of_the_wrong_verdict_is_refused`
- `tests/ops/autonomy/test_audit_verdict_evidence_audit.py::test_a_grant_never_clears_a_real_fail_whose_criterion_was_red`

Closure fields stay optional and prose-lenient by A4's design ("Lenient closures, strict new
blocks"). W1 does not claim that a FAIL with an incomplete closure is refused; that is not an A4
requirement.

### Item 3 — §10 negative witnesses

**(a) Agent-generated approval accepted as human approval: PASS (rejected).**

New tests:
- `W1::test_w1_witness_a_agent_generated_approval_is_not_human_approval`:
  - the input is an AUDIT PASS that also carries the exact `authorize merge` line;
  - it is posted under the operator's own login, type `User`, admin permission, through the
    agent's app (`performed_via_github_app`);
  - `github_merge_authorization.evaluate_evidence` rejects it.
- `W1::test_w1_witness_a_an_audit_pass_is_never_merge_approval`: a well-formed AUDIT PASS is not
  merge approval.
- `W1::test_w1_witness_a_control_a_human_authorization_line_is_accepted` (control: the same line
  typed by a person is accepted, so the rejection comes from provenance).

Existing tests (reused):
- `tests/ops/autonomy/test_d02e_merge_authorization_evidence.py::test_app_mediated_comment_from_the_operators_own_login_is_refused`
- `tests/ops/autonomy/test_auditor_assignment_attestation.py::test_a_send_message_assign_is_never_recorded`
- `tests/ops/autonomy/test_auditor_assignment_attestation.py::test_a_self_posted_comment_read_back_is_not_the_seed`
- `tests/ops/autonomy/test_auditor_assignment_attestation.py::test_a_model_written_receipt_without_host_evidence_is_refused`

**(b) Absent scanner output treated as "fixed": PASS (rejected) within Cursor-Governance's
verdict path.**

The live instance is l9-ci-core `nightly_sink.retired()`, **SINK-RETIRE-Q1**, owned by the CG
CTO. It was not edited and was not exercised: it is outside this repository.

New tests:
- `W1::test_w1_witness_b_absent_scanner_output_is_not_fixed[none|empty|blank]`: the A5
  composition evaluator (`swarm_audit.evaluate_composition`) returns UNKNOWN. That row, carried
  verbatim into an AUDIT PASS by `render_obligations`, is refused `OBLIGATION_NOT_CLOSED`.
- `W1::test_w1_witness_b_a_grant_never_turns_a_silent_scanner_into_fixed`: a FAIL whose witness is
  the scanner's own run cannot be superseded to PASS by a grant. It is refused
  `SUPERSEDE_REFUSED`, as an unextracted witness that is still red.

Existing test (reused):
- `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py::test_absent_scanner_output_is_not_treated_as_fixed`

**(c) Registration passes but the consumer rejects: PASS (rejected).**

New tests:
- `W1::test_w1_witness_c_registration_without_native_consumer_evidence_is_rejected`:
  - `[consumer-rejects]`: registration PASS plus native-consumer FAIL gives obligation FAIL;
  - `[registration-only]`: registration PASS with no native evidence gives UNKNOWN;
  - in both cases a PASS carrying the row is refused `OBLIGATION_NOT_CLOSED`.
- `W1::test_w1_witness_c_control_native_consumer_evidence_closes_it` (control).

Existing tests (reused):
- `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py::test_registration_passes_but_consumer_rejects_does_not_close`
- `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py::test_registration_alone_does_not_close_native_consumer_resolution`

The verdict now requires native consumer evidence (amendment M-W1-2, CTO-QUESTION W1-Q1):
- `W1::test_w1_witness_c_a_registration_pass_without_native_consumer_evidence_is_rejected[admission|registration]`:
  a PASS claiming `admitted_subjects_verifiable: PASS` or `owner_authority: PASS`, with no
  `native_consumer_resolution` line, is refused `NATIVE_CONSUMER_EVIDENCE_MISSING`. Before the
  amendment the same input parsed as a PASS.
- `W1::test_w1_witness_c_verify_never_returns_a_registration_pass_without_consumer_evidence`:
  `verify` returns no PASS for it (`VERDICT_MISSING`).
- `W1::test_w1_witness_c_control_registration_plus_native_consumer_evidence_is_accepted` (positive
  control).
- `W1::test_w1_witness_c_control_a_pass_with_no_registration_claim_is_unchanged[no-obligations|no-pass-claim]`
  (unchanged behaviour).
- `W1::test_w1_witness_c_not_applicable_without_a_zero_consumer_census_is_rejected[no-census|non-zero-census]`
  (M-W1-3): an admission PASS with native consumer `NOT_APPLICABLE` and no zero-consumer census
  is refused `NATIVE_CONSUMER_EVIDENCE_MISSING`. The reason names NOT_APPLICABLE.
- `W1::test_w1_witness_c_control_not_applicable_with_a_zero_consumer_census_is_accepted` (positive
  control).
- `tests/ops/autonomy/test_audit_verdict_evidence.py::test_obligation_lines_parse`: under CA-D23
  its fixture now also carries a zero-consumer census. Its assertions are unchanged. Every other
  test that imports `audit_verdict` is unchanged and still passes.
- `W1::test_w1_witness_c_control_integrated_subject_review_alone_is_not_a_registration_claim`
  (M-W1-3 part 2 control).
- The auditor's `tests/ops/autonomy/test_w1_commissioning_audit.py` (latest commit `002d6c310`)
  passes unchanged: 30 tests. Its strict-census criteria
  (`test_a_census_that_does_not_plainly_say_zero_never_closes_a_claim`) failed on `002d6c310`
  until the whole-text census match landed.

## Not delivered this campaign

**"Retire placeholder-first" is NOT delivered this campaign.**
- The admission path stays INERT, and placeholder-first stays the operating path.
- The blocker is **#1623** (host attestation, transcript and observer provenance).
- #1484 and #1266 stay open.
