# FR-M2 — a lane's CTO-authorised remediation stays in its PR

Campaign FACTORY-RELIABILITY-01 · CTO DIRECTIVE FR-M2 (P0), M-FR01-017 (authorization binding) M-FR01-021 (the lane spec inside the PR) and CTO ANSWER Q1 (verified auditor commits) to lane GATE-EFFECT, CTO session `session_0144YsRzwidan5yND3hXgRHp` · Brief-SHA256: 17026f54c7a7 (GATE-EFFECT brief prefix)

## Defect

The ADR-0052 footprint check (`first_publication_gate.open_pr_update_decision`, shared by a raw push and `make pr`) refused the auditor's test-file pushes onto the lane PRs it audits (#1732, #1727, #1716, #1695: "the auditor test file is outside the PR's existing file scope"). The A3b contribution decision admits only new test modules, so an auditor test added to an existing file had no route, and the audit loop deadlocked.

## Authorization defect in the first fix (M-FR01-017)

The first fix (head `3f8f23b1`) admitted any path a lane spec's Acceptance section named on the remote branch. The lane's builder publishes that spec itself. A builder could publish a spec naming a file, then push that file: scope expanded in two publications. This is reproduced as `test_a_modified_spec_authorises_nothing_two_publication_bypass`, which fails at `3f8f23b1`.

## Fix

`_lane_remediation` admits an out-of-footprint file only when a CTO-issued grant authorises it. The grant must be in `docs/campaigns/<campaign>/cto-grants.json` (`l9.cto-grants/v1`) as committed at `refs/remotes/<remote>/main`. It counts only when all of these hold:
- the grantee is this session (its registered `remote_session_id` or `session_id`);
- the grantor is the CTO this session registered under (swarm child or auditor);
- it is not a self-grant;
- no commit of the grantee's own (`Claude-Session` naming it) added it.

Paths match as CTO-PATHS-GRANT does: `fnmatch`, or a granted directory prefix. A lane spec, any document on the lane branch, the working tree, and the auditor trailer authorise nothing. A read that fails admits nothing.

## Verified registered-auditor test commits (CTO ANSWER Q1)

A test path is also admitted when every outgoing commit that touches it is verified as the registered auditor's, by the binding gate's own reader (the check it applies to `git am`): `coding_agent_binding_gate.registered_auditors` reads the `auditors` field of the committed `cto-grants.json` at origin/main for this session's CTO, and an entry the auditor added itself counts for nothing. `verify_auditor_commit` then requires the auditor trailer, exactly one `Claude-Session` naming a registered auditor, the registered author, and test paths only. The trailer alone admits nothing.

## The lane's own spec (M-FR01-021)

SPEC-IN-PR/CL8 requires the lane spec inside the lane's PR, and the footprint check refused it as scope expansion (l9-ci-core#467 `docs/campaigns/ci-fr01/COST-JUDGE-467.md`, core#462). `_lane_spec_admission` admits exactly one lane-spec path, `docs/campaigns/<campaign>/<LANE>.md` or `docs/campaigns/<campaign>/lanes/<LANE>.md` (not `README.md`). It applies when the push adds exactly one such path and the PR carries no lane spec yet. Only the path is judged, never the content, so the spec's presence authorises no other file. Other files are authorised only by the CTO grant above.

## Where the grant is read (auditor findings F1, F3, F4)

Grants and the auditor registry are read at `verified_remote_main`, never at the local
`refs/remotes/<remote>/main`. That sha is the remote's own main tip (`ls-remote`), REST
`commits/main` on GitHub must confirm it, and anything unreadable fails closed (F1).
The repository read is the one the push writes to. The fetch URL and every push URL,
after `insteadOf` and `pushInsteadOf` rewrites, must name the same repository (F3).
Configuration the push command sets for its own run can also move it. That covers `-c`,
`--config-env`, and the `GIT_CONFIG_*` and `GIT_CONFIG_PARAMETERS` environment forms, on
the remote's URLs, URL rewrites or includes. With any such override, nothing is admitted
beyond the PR's own footprint (F4, `_destination_overrides`).

Later rounds narrowed further local forms. F5-F7 accept only a bare `git push` line
(`_line_destination_overrides`). F8 and F9 limit the remote's configured section to one
`url` and its `fetch` refspecs, refuse URL rewrites of it and a `push.default` beyond
`simple`/`current`, refuse named transport-changing environment, and read main without
those overrides. F10 resolves the remote of a push with no remote word as git does, and
reads history without replace refs, refusing while replace refs or grafts exist.

## Boundary

This gate is an accident barrier; the server-side ruleset and token scope are the
security boundary. It judges what it can read locally and makes no completeness claim.
Residual local forms remain, for example other configuration, environment or tooling that
changes transport or history, and processes outside the judged command. Closing those
belongs to the server-side rules, not to further local spelling checks.

## Acceptance

- Allow: `tests/ops/autonomy/test_fr_m2_lane_remediation.py::test_a_granted_auditor_test_file_is_admitted_on_the_lane_pr`, `test_a_file_under_a_granted_directory_is_admitted`, `test_an_auditor_session_is_admitted_by_its_own_grant`.
- Deny, the negative controls M-FR01-017 names:
  - a modified spec: `test_a_modified_spec_authorises_nothing_two_publication_bypass`;
  - a forged auditor trailer: `test_a_forged_auditor_trailer_authorises_nothing`;
  - a self-issued assignment: `test_a_self_issued_or_foreign_grant_authorises_nothing` (self-grant, foreign grantor), `test_a_grant_added_by_the_grantees_own_commit_authorises_nothing`, `test_a_grant_only_on_the_lane_branch_authorises_nothing`;
  - the wrong auditor identity: `test_the_wrong_auditor_identity_is_not_admitted`, `test_a_session_registered_under_another_cto_is_not_admitted`, `test_an_unregistered_session_is_not_admitted`;
  - unrelated implementation files: `test_unrelated_implementation_files_are_still_scope_expansion`, `test_an_unrelated_file_beside_an_admitted_one_is_still_refused`.
  - a spec-named implementation file: `test_an_implementation_file_the_spec_names_is_still_refused`;
  - a second spec path in the same lane: `test_a_second_spec_path_in_the_same_lane_is_refused`, `test_two_spec_paths_in_one_push_are_both_refused`, `test_a_path_outside_the_spec_layouts_is_not_a_spec`.
- Allow (M-FR01-021): `test_the_lane_spec_is_admitted_into_an_existing_pr` (both layouts).
- Allow (Q1): `test_a_verified_registered_auditor_test_commit_is_admitted`. Deny (Q1): `test_a_forged_or_unverified_auditor_commit_is_refused` (wrong author, unregistered session, no session, no trailer), `test_an_auditor_registered_for_another_cto_is_refused`, `test_a_self_registered_auditor_is_refused`, `test_an_auditor_commit_that_also_changes_code_is_refused`, `test_a_builder_edit_after_the_auditor_commit_is_refused`.
- The A3b / CA-Q3 controls (`tests/ops/autonomy/test_auditor_contribution_publication.py`, `test_auditor_contribution_publication_audit.py`, `test_w1_commissioning.py`) and CTO-PATHS-GRANT (`test_cto_paths_grant.py`, `test_cto_paths_grant_audit.py`) stay green unchanged.

## Operating consequence

To unblock an auditor's test-file push onto a lane PR, the lane's CTO commits a grant on main naming the auditor's session as grantee and the test path, by pull request. This is the same route CTO-PATHS-GRANT already uses for lane CTOs.
