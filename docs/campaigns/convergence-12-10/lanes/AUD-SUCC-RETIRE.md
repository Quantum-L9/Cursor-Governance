# Lane AUD-SUCC-RETIRE — replace, then retire, the legacy auditor publication routes

Campaign: convergence-12-10. Authority: master CTO relay "FOUNDATION ADMISSION COMPLETE:
REACTIVATION" (operator, binding) and the operator RECONVERGENCE directive (complete
existing convergence, no new architecture). Scope document:
[AUD](../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md)
(cited `AUD:<line>`), file map
[auditor-file-map.md](../../12-10-26/successor-prep/auditor-file-map.md) rows A5/A6. No PEC.
The legacy auditor stays suspended; this lane commissions nothing.

Two sequential PRs. The replacement lands first, so an auditor is never left without a
lawful contribution path.

## PR 1 — the replacement publication path

### Decision (`ops/autonomy/first_publication_gate.py`)

`contribution_admission(root, branch)` now judges the auditor's OWN verification branch,
stacked on the lane PR (AUD:278-314, :493):

| Case | Result |
|---|---|
| `branch` is the lane PR's head (the producer's branch) | **Denied**, whatever changes: `auditor mutation of the producer's branch … is denied` |
| own branch, changes since it forked from the lane tip (`<lane tip>...HEAD`) are new live test modules | admitted (subject to identity) |
| own branch modifies a test already auditor-authored at the lane tip | admitted (refreshing its own criterion) |
| own branch modifies or deletes anything else (implementation, builder test, configuration) | denied, named |
| own branch adds a non-test, collection config, or a self-skipping test | denied (`session_role.contribution_scope_reasons`, unchanged) |
| own PR open but targeting anything other than the lane PR's branch | denied |
| lane PR closed, unreadable, or in another repository | denied |
| any remote tip read moves during evaluation | denied (`re-evaluate`) |

- The lane PR is the one the session's assignment receipt names
  (`session_role.assigned_lane_pr`); it only selects. Identity is re-derived by
  `session_role.assignment_decision`, which verifies the #1905/#1917 commission chain.
- A first publication (no own PR yet) is judged the same way, so `make pr`'s local gate
  expected-red path (`run_pr_gate.sh`, unchanged) admits a red criterion: **publishable
  while red**.
- Every decision carries `merge_ready: False` and `AUDITOR_PR_NOT_MERGE_READY`: **never
  merge-ready**, red or green.
- `open_pr_update_decision` now routes every update by an auditor (a session holding an
  assignment receipt, or registered as an auditor) through this decision. So an auditor's
  in-footprint push onto the producer's branch, which the file-scope rule alone allowed, is
  refused. An auditor without a receipt updates no PR. Builders are unchanged.

### Decisions recorded

- The lane is taken from the receipt, not from the pushed branch, so a producer-branch
  push is recognised as such without trusting the branch name.
- Changes are read with a three-dot diff from the lane tip, so a later builder push is
  never attributed to the auditor (`test_a_later_builder_push_is_not_an_auditor_change`).
- The retired A3b body (auditor pushes onto the lane branch) is deleted, not kept.
- `_name_status` now uses `tip...HEAD`; it had no other caller.

### Open gaps

1. **`host_attestation` (CA-Q7) is unchanged.** Every real admission is still refused
   with `HOST_ATTESTATION_UNAVAILABLE`; admit-path tests patch it in-process, as before.
2. **"Never merge-ready" is enforced in the decision only.** The merge tooling
   (`pr_board.py`, `stack_safe_merge.py`, `merge_policy.py`) does not read it; those files
   are outside this lane (and `merge_policy.py` belongs to #1920). Raised to the CTO.
3. **AGENTS.md placeholder-first.** An assigned auditor's fill of the builder's placeholder
   is a producer-branch mutation and is now refused. AGENTS.md (outside this lane) still
   describes that fill. Raised to the CTO.

### Tests

Converted from the retired A3b form to the own-branch form, intent and assertions kept
(classification: test defect against the changed contract, rule 95):

| Test | Disposition |
|---|---|
| `test_auditor_contribution_publication.py` positive witnesses, negative controls, CLI, relocated home, INERT | auditor work moved to its own stacked branch; builder controls stay on the lane branch |
| `…::test_a_valid_auditor_of_another_lane_is_denied` | now refused because its PR targets another lane's branch (the lane comes from the receipt) |
| `…::test_an_unreadable_pr_file_list_is_not_admission` | renamed `…_unreadable_lane_pr_or_pr_file_list_…`: both unreadable inputs refuse |
| `…::test_a_builder_forged_receipt_and_transcript_are_denied` | the forged receipt now also names the right lane, so only identity fails (stronger) |
| `test_w1_commissioning.py::test_w1_placeholder_first_end_to_end_with_admission_inert` | step 3 on the own branch; step 4 **reversed**: the placeholder fill onto the producer branch is refused |
| `test_w1_commissioning.py::test_w1_publisher_cli_refuses_a_receipt_holders_placeholder_fill` | the raw push is now refused too (producer's branch) |

New (each fails on `origin/main`): producer-branch criterion push denied; in-footprint
producer change by an auditor denied; registered auditor without a receipt updates no PR;
never merge-ready red or green; first publication judged without its PR; own PR targeting
`main` denied; closed lane PR admits nothing; later builder push not attributed; auditor
commissioned through a verified chain admitted; forged chain refused. A builder's
in-footprint update is unchanged (control).

## PR 2 — retire the superseded behaviour

Delivered 2026-12-30 by L9-AUDITOR-SUCCESSOR-CONVERGENCE-01, after Cursor-Governance #2458 moved
the auditor to `l9.domain-consumer-binding/pr-audit@2`.

| Superseded item | Reader found | Disposition |
|---|---|---|
| Placeholder-first (`AGENTS.md`, 2026-12-03; `CANONICAL_LAW.md` 6.2.22 item 9) | instruction text only; the gate has refused it since PR 1 | superseded by `PLACEHOLDER_FIRST_RETIRED_V1` in both files; the old text stays (append-only) |
| `session_role.host_attestation` reason text | shown in every refusal | names the builder-applied transfer |
| `test_w1_commissioning.py` header | text only | says the path is refused; no assertion changed |
| `generated/governance/pr_audit/` and `governance/projection-bindings/pr-audit.yaml` | producer row, one CI leg, two workflow path filters, one replay row, two parity tests | deleted with those entries |
| the CI leg's check of the whole audit binding | `verify_projection_bundles.py` | kept, now a third step of the `domain_contracts_conformance_v3` leg |
| the two parity tests | read the deleted bundle | kept, against its 198 records frozen in `tests/skills/l9_pr_audit/fixtures/pr_audit_v1_records.json` |

Kept: the patch transfer (`audit_patch.py`), auditor-authored test protection, and the refusal of
the auditor's own stacked pull request (`HOST_ATTESTATION_UNAVAILABLE`).

Acceptance: held for one live audit of this pull request by a commissioned auditor.

### Live audit of `4df39399` (2026-12-30): FAIL, one low finding

Auditor session `session_0144YsS49sxBn5fFuxWznw9d`; no verdict comment was posted.

| Item | Disposition |
|---|---|
| AUD-SUCC-RETIRE-F1: the audit's binding still named the replay status `pr_audit`, which this pull request stops publishing | repaired: it names the six domain statuses, each in the workflow's status matrix |
| Observation: the producer-branch refusal in `first_publication_gate.py` sent an auditor to its own stacked pull request, which is refused too | repaired: it names `audit_patch.py export` |
| The auditor's test `test_trusted_replay_status_matrix_audit.py` (sha256 `5d52f1ba993ff518b84cedb7adb15b8d6783118f62e0ec2479f78cf727f0b768`) | not in this tree. Only a builder registered to the auditor's CTO may receive it, and the auditor is in no `cto-grants.json` |
| Verified evidence: `audit_verdict.py` reads a cited bundle from a GitHub commit, and an auditor has no admitted way to put one there | closed by #2464 (`87bb4f0f`): `ops/autonomy/audit_evidence.py` lets a session that wrote no commit of this pull request commit the auditor's bundle unchanged; not yet used between two live sessions |
