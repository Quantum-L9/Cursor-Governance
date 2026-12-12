# Lane AUD-SUCC-VERDICT — Auditor successor: verdict and merge policy consume the verified skill verdict

Repository: Quantum-L9/Cursor-Governance. Brief-Kind: builder. Date: 2026-12-10.

The lane's authority is the master CTO relay "FOUNDATION ADMISSION COMPLETE: REACTIVATION" (operator, 2026-12-10). It runs after lane AUD-SUCC-SKILL (#1911) and is stacked on it, because #1911 defines the skill evidence this lane consumes. The architecture is frozen except this successor work. No PEC; the legacy auditor stays suspended.

The lane works from these inputs:
- the file map [`../../12-10-26/successor-prep/auditor-file-map.md`](../../12-10-26/successor-prep/auditor-file-map.md) §2, the rows for `audit_verdict.py`, `audit_verdict.schema.json` and `merge_policy.py`;
- the scope document [`../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md`](../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md), cited as `AUD:<line>`;
- #1911's `SKILL.md`, `swarm-auditor-profile.md` and `swarm-audit.schema.json` (`l9.pr-audit.swarm-audit/v2`).

The lane was governed by `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT at bundle `acbd296b0714`. The authority checkout was `Quantum-L9/.github` at `f45e1d3`, a deep checkout equal to its `origin/main`.

## Spec

| # | Requirement | Source |
|---|---|---|
| 1 | `audit_verdict.py` consumes the verified skill verdict and evidence from the #1911 lifecycle. The `l9.audit-verdict/v1` grammar stays here. No new verifier is added. | AUD:384, AUD:494 |
| 2 | `audit_verdict.schema.json` is extended only as far as the verification-PR and evidence lines require. Any version change is explicit and justified. | AUD:379-382 |
| 3 | `merge_policy.py` requires verified bound-skill evidence, no Unknown obligations, no weakened criteria and no subject mismatch. Every existing check is kept, and it fails closed. | AUD:390-406, AUD:495 |
| 4 | New tests fail on main for each new requirement. The existing verdict and merge-policy tests pass unmodified. | brief |
| 5 | The lane touches none of `session_role.py`, `cto_mode.py`, the MODE files, the #1911 skill files or the `auditor_mode` binding. | brief |

## Grammar added (optional lines; a verdict without them is unchanged)

```
Verification PR: <owner>/<repo>#<n>
Audit evidence: <owner>/<repo>:<path>/swarm-audit.json@<40-hex commit> sha256:<64-hex digest>
```

- **Verification PR** is the Auditor's own PR. It may not be the audited PR, and a verdict may carry only one such line.
- **Audit evidence** names the `swarm-audit.json` of a skill bundle published at a commit, plus that bundle's `evidence_binding.digest`. A verdict may carry only one such line.

## What `verify` checks (`audit_verdict.verify_skill_evidence`)

1. It reads `swarm-audit.json` at the cited commit, then every file named in its `evidence_binding.files`, into a scratch directory.
2. It re-verifies them with the skill's own `swarm_audit.verify` (#1911). That re-derives the census, the probes, the judgment, the conclusion and the binding. No second verifier is written.
3. It checks three things against the verdict:
   - the cited digest equals the bundle's own digest;
   - the bundle audits the same repository, PR and head;
   - the conclusion fits the verdict: a PASS needs `NO_FINDINGS`, and a FAIL may not rest on `NO_FINDINGS`.

| Refusal | When |
|---|---|
| `AUDIT_EVIDENCE_UNREADABLE` | a bundle file is absent at the commit, or the origin read fails |
| `AUDIT_EVIDENCE_UNVERIFIED` | the bundle is not JSON, binds another digest, names unsafe paths, or fails `swarm_audit.verify` |
| `AUDIT_EVIDENCE_SUBJECT_MISMATCH` | the bundle audits another repository, PR or head (AUD:405) |
| `AUDIT_EVIDENCE_UNRESOLVED` | a PASS over a bundle that still holds blockers, including `bind:F-AUD-DCB` (AUD:403) |
| `AUDIT_EVIDENCE_CONTRADICTED` | a PASS over `FINDINGS`, or a FAIL over `NO_FINDINGS` |
| `VERIFICATION_PR_MALFORMED`, `AUDIT_EVIDENCE_MALFORMED` | a line that does not match its form, or is repeated |

## What `merge_policy.evaluate` adds

| Finding | When |
|---|---|
| `SKILL_EVIDENCE_UNVERIFIED`, `SKILL_EVIDENCE_UNRESOLVED`, `SKILL_EVIDENCE_SUBJECT_MISMATCH` | `verify` refused the cited bundle (mapped from the refusals above) |
| `SKILL_EVIDENCE_MISSING` | the PASS cites no bundle (AUD:402). Unconditional: there is no switch (CTO REMEDIATE 1920) |
| `CRITERION_DROPPED` | a criterion that a FAIL on this PR established (an `expect:fail` audit test or a closure witness test) is absent from the PASS's `Audit tests:` (AUD:404) |
| `CRITERION_CHANGED` | the PASS names that criterion with other bytes than the latest FAIL that witnessed it (AUD:332, AUD:404) |
| `CRITERIA_UNREADABLE` | the earlier verdicts cannot be read, so a dropped criterion cannot be ruled out |

Every existing check is kept: live required checks, the audit tests re-read at the live head, the supersede refusal and pure-merge carry.

## Closed acceptance branches (CTO REMEDIATE 1920)

Every place where acceptance (an audit PASS, or a merge-policy acceptance resting on one) could be reached without verified bound-skill evidence. Line numbers are at this PR's head. Each branch has a test that fails on `main` (setup error: the evidence plumbing is absent there) and fails by assertion on the pre-remediation head `6129fbf0`, where the branch was still open.

| # | Branch (before) | Closed at | Test |
|---|---|---|---|
| 1 | `verify_skill_evidence` returned `None` for a verdict citing no bundle, so `verify()` accepted a PASS without evidence | [`ops/autonomy/audit_verdict.py:1147-1153`](../../../../ops/autonomy/audit_verdict.py) refuses a PASS citing none: `AUDIT_EVIDENCE_MISSING` | `test_audit_verdict.py::test_a_pass_without_evidence_is_never_accepted` |
| 2 | `merge_policy.evaluate(require_skill_evidence=False)`: the requirement was opt-in | the parameter is removed; [`ops/autonomy/merge_policy.py:1366`](../../../../ops/autonomy/merge_policy.py) refuses any accepted record without evidence, as a second layer behind branch 1. The refusal maps to `SKILL_EVIDENCE_MISSING` | `test_merge_policy.py::test_a_pass_without_a_bundle_is_never_met` |
| 3 | `pure_merge_carry` carried a parent PASS through `verify()`, which accepted it without evidence | closed by branch 1; [`ops/autonomy/merge_policy.py:328`](../../../../ops/autonomy/merge_policy.py) and `:1344` pass the evidence reader to that verify | `test_merge_policy.py::test_a_pure_merge_never_carries_a_parent_pass_without_evidence` |
| 4 | #1911 [`references/swarm-auditor-profile.md:157`](../../../../skills/l9-pr-audit/references/swarm-auditor-profile.md) let a verdict cite "the document's sha256" instead of the binding digest, an unverified reference form; [`SKILL.md:182`](../../../../skills/l9-pr-audit/SKILL.md) said "cites" without requiring it | `SKILL.md` now says a verdict **must** cite the binding digest on `Audit evidence:`. The profile line is changed in a stacked child PR, because the publication footprint check (ADR-0052, §6.2.10) refuses a file outside #1920's existing scope on this PR | `test_audit_verdict.py::test_citing_the_document_sha_instead_of_the_binding_digest_is_unverified` (code refusal and `SKILL.md`); the child PR adds the profile-text assertion |

Not acceptance branches, recorded so they are not mistaken for one:
- **The schema** keeps `audit_evidence` optional in the record shape, so a FAIL, or a PASS that `verify()` refuses, is still recorded faithfully. Acceptance is decided in `verify()`. The schema description now states that evidence is required for acceptance.
- **A FAIL without evidence** is still returned with `require_pass=False`. A FAIL is never acceptance, and dropping it would lose a red verdict (`test_a_fail_without_evidence_is_still_recorded`).
- **`swarm_audit.py`** (#1911) has no acceptance branch. Its `conclusion` cannot be `NO_FINDINGS` while `bind:F-AUD-DCB` is pending.

**Test fixtures.** A PASS fixture whose subject is not evidence (required CI, train members, head re-reads, criteria) now cites a marked synthetic `NO_FINDINGS` document, because no genuine bundle can conclude `NO_FINDINGS` until F-AUD-DCB. Only that marked document skips the skill's re-derivation. Presence, digest, subject and outcome are still checked, and every real bundle still goes through the real `swarm_audit.verify`. No assertion was changed. Removal trigger: F-AUD-DCB admitted and bound.

## Proof at actual acceptance (merge time), pending the operator's mode choice

At merge, the obligation "verified skill evidence is REQUIRED at actual acceptance" runs through `stack_safe_merge.merge_precondition` → `merge_policy.evaluate`, and the result binds only in `enforce` mode. The shipped `ops/config/merge-policy.json` puts Cursor-Governance in `report`, and `ops/config/merge-authority.json` is `disabled`, so no PR is routine and none is lifted to `enforce`. Neither file is changed here (CTO DIRECTIVE). Three tests in a stacked child PR prove the obligation and pin where it stands today:

| Test (`tests/ops/autonomy/test_merge_policy.py`) | Proves |
|---|---|
| `test_enforce_refuses_a_pass_without_verified_skill_evidence` | Under a tmp `enforce` policy (`L9_MERGE_POLICY_FILE`), an evidence-less PASS returns MERGE_PENDING naming `SKILL_EVIDENCE_MISSING` and no other finding |
| `test_enforce_accepts_the_same_pass_with_verified_skill_evidence` | The same PASS with verified evidence returns `None` (merge proceeds) |
| `test_shipped_report_mode_reports_an_evidence_less_pass_and_does_not_block` | Today's truth with the shipped files: the mode is `report`, the PR is not routine, and the evidence-less PASS is reported (`would refuse … SKILL_EVIDENCE_MISSING`) but not blocked |

The third test makes the gap explicit. It will fail when the operator sets Cursor-Governance to `enforce` (or scopes merge authority), and that failure is the signal to delete it. `main` has no `SKILL_EVIDENCE_MISSING` code, so the first and third tests cannot pass there.

## PR map

The lane is one stack. It has eight PRs because the ADR-0052 footprint check refuses a file outside a PR's existing scope, so each later file set is its own stacked child. Merge bottom-up.

| PR | Branch (`agent/claude-code/…`) | Carries |
|---|---|---|
| #1920 | `AUD-SUCC-VERDICT` (base `main`) | `audit_verdict.py`, `merge_policy.py`, the schema, `SKILL.md`, the lane spec, `test_audit_verdict.py`, `test_merge_policy.py` |
| #1930 | `AUD-SUCC-VERDICT-PROFILE` | closed branch 4: `references/swarm-auditor-profile.md` and its text test |
| #1939 | `AUD-SUCC-VERDICT-FIXTURES` | CTO ANSWER fixture-only edits: `test_ready_check_revision_bound.py`, `test_campaign_pack.py`, `test_audit_verdict_evidence.py` |
| #1941 | `AUD-SUCC-VERDICT-CNV25` | CNV-25a fixture-only edits: `test_audit_verdict_head_named_line_audit.py`, `test_audit_verdict_malformed_fail_audit.py`, `test_pr_p2_audit.py` |
| #1942 | `AUD-SUCC-VERDICT-LIVENESS` | CTO ANSWER fixture-only edit: `test_cto_audit_liveness.py::test_audit_state_reads_pass_and_fail_at_the_live_head` |
| #1943 | `AUD-SUCC-VERDICT-ENFORCE` | [merge-time proof tests](#proof-at-actual-acceptance-merge-time-pending-the-operators-mode-choice) and this map |
| #1952 | `AUD-SUCC-VERDICT-PATCHES` | the staged auditor-fixture patches as documents, not applied (see below) |
| (child of #1952) | `AUD-SUCC-VERDICT-W1` | CNV-25a-ext (c): fixture-only edit to `test_w1_commissioning.py::test_w1_a_pass_with_all_required_evidence_verifies`, and the red-to-green id lists for patches (a) and (b) |

**Red list by PR** (unique failing test ids in CI's full run):

| PR | Head | Escalated, waiting on an operator ruling | Fixed by a PR higher in the stack |
|---|---|---|---|
| #1920 | `559ccd59` (Analyze, `make test-fast`) | 112 | 9: `test_audit_verdict_evidence` 1, `test_campaign_pack` 2, `test_ready_check_revision_bound` 2 (#1939); `head_named_line` 1, `malformed_fail` 1, `pr_p2` 1 (#1941); `test_cto_audit_liveness` 1 (#1942) |
| #1930 | `58193b7c` | 112 | the same 9 |
| #1939 | `f3fc8e0e` | 112 | 4 (#1941, #1942) |
| #1941 | `8191f154` | 112 | 1 (#1942) |
| #1942 | `cfa671dd` | 112 | none |

The 112 escalated ids (exact node ids, counted with a pytest report hook; an earlier count of 67 for item a cut parametrized ids at spaces):
- `test_merge_policy_audit_tests.py`: 92 ids. Auditor-authored; the founder applies patch (a).
- `test_supersede_verify.py`: 19 ids. Auditor-authored and outside the four granted files.
- `test_w1_commissioning.py::test_w1_a_pass_with_all_required_evidence_verifies`: 1 id. The acceptance positive control.

No red at any head falls outside these two columns.

**Staged fixture patches, for the operator (CTO DIRECTIVE).** They are committed as documents under [`AUD-SUCC-VERDICT/`](AUD-SUCC-VERDICT/), in the `AUD-SUCC-VERDICT-PATCHES` child PR (the footprint check keeps new files off #1943), and are **not applied**. Each one is fixture-only: a synthetic-evidence fixture plus an `Audit evidence:` line on PASS fixtures. No assertion or expected outcome changes.

| Patch | Target | sha256 | `git apply --check` at the stack top |
|---|---|---|---|
| `merge-policy-audit-tests.patch` | `test_merge_policy_audit_tests.py` (item a, 92 ids) | `ad592bd567aadfb86979020c846aa71d7b9932094165bd2a1c4b6d687c0a1aee` | applies |
| `supersede-verify.patch` | `test_supersede_verify.py` (item b, 19 ids) | `aaff8b252b6b0685f23dc612581e5d835846630c5360dc8d98b49ccbcce761c0` | applies |
| `w1-positive-control.patch` | `test_w1_commissioning.py::test_w1_a_pass_with_all_required_evidence_verifies` (item c, 1 id) | `64ce96df5dbede49ba05fd89e0653c515e5fe1928040f492db0a4dcd6f6003da` | applies |
| `cnv25-auditor-fixtures.patch` | the original 5-file staged patch | `c6567b9b6f174cb583070efc019b45f52b769e3b2027ff4218f2be3a4a582dbd` | does not apply here: its 3 CNV-25a files already landed in #1941 |

The first two are byte-for-byte the corresponding sections of the original patch. The w1 patch is new: the original patch held no change for the positive control.

**CNV-25a-ext (founder decision, ledger CG-CNV25a-ext=A).** Founder's words: "CNV-25a extended to test_supersede_verify.py and the test_w1 positive control, fixture-only. Preserve the actual assertions, verification behavior and existing authority boundaries."

- **(c) w1 positive control: applied** in `AUD-SUCC-VERDICT-W1`. `test_w1_commissioning.py` is not auditor-authored (`session_role.auditor_authored` is False). The change is `w1-positive-control.patch` exactly: an opt-in synthetic-evidence fixture and the `Audit evidence:` line on that one PASS. The only lines removed are the decorator, which gains the fixture, and the `verify` call, which gains the evidence line. Its assertion is unchanged. All 33 tests in the file pass.
- **(a) and (b): patch only.** Both files are auditor-authored and under the byte-identity gate, so they are neither edited here nor routed around. The founder applies them:

| Patch | sha256 | Red-to-green ids (exact pytest node ids) | ids sha256 |
|---|---|---|---|
| `merge-policy-audit-tests.patch` (a) | `ad592bd567aadfb86979020c846aa71d7b9932094165bd2a1c4b6d687c0a1aee` | [`merge-policy-audit-tests.red-to-green.txt`](AUD-SUCC-VERDICT/merge-policy-audit-tests.red-to-green.txt): 92 | `04962ca63e500c6d23a4ea5eeb7c585f4ce7980c65e879934060730dc4767766` |
| `supersede-verify.patch` (b) | `aaff8b252b6b0685f23dc612581e5d835846630c5360dc8d98b49ccbcce761c0` | [`supersede-verify.red-to-green.txt`](AUD-SUCC-VERDICT/supersede-verify.red-to-green.txt): 19 | `4dbc4492faae9f2371bcb4d00878fa0509236ddf01936ac299ac433df3601c99` |

  Method: `git archive` of the `AUD-SUCC-VERDICT-W1` head went into a scratch directory. Before the patches, those 92 and 19 ids fail. After `patch -p1` of both, both files pass in full: 126 passed, 0 failed. Patch (a) removes no line. Patch (b) removes one fixture line, `body += [...]`, and restores it with the evidence line in front. Neither patch changes an assertion.

  The original names stand (`merge-policy-audit-tests.patch`, `supersede-verify.patch`), because renaming them on #1952 would be a new-path footprint expansion. Apply each with `git apply docs/campaigns/convergence-12-10/lanes/AUD-SUCC-VERDICT/<name>.patch` from the repository root.

## Decisions (lane-local)

- **The schema stays `l9.audit-verdict/v1`.** `verification_pr` and `audit_evidence` are optional properties, added in place exactly as lane A4 added `closures`, `audit_tests` and `obligations`. Every v1 record validates unchanged, so a breaking version is not warranted. The existing exact-record test (`test_a_pass_line_parses_into_a_schema_valid_record`) still passes unmodified.
- **`VERDICT_GRAMMAR` is unchanged.** It lists the lines verdicts most often get wrong, and `test_audit_friction_verdict.py` (outside this lane) pins it in the module docstring. The two new lines are documented in their own docstring block.
- **Superseded: `require_skill_evidence` (default `False`).** The first version kept the requirement behind that flag, under a CTO ANSWER for option (b). **CTO REMEDIATE 1920 (2026-12-11) carries an operator ruling that supersedes that answer:** "verified skill evidence must be REQUIRED at final acceptance; no optional-evidence path may reach acceptance." The flag is removed, not flipped. See [Closed acceptance branches](#closed-acceptance-branches-cto-remediate-1920).
- **The interim merge bar is not touched.** CTO verification while no auditor is commissioned is operator policy and does not go through `audit_verdict` acceptance. No code implements it, and with no auditor there are no `AUDIT PASS` comments for it to rest on. The merge policy is also `report` mode for Cursor-Governance, so `stack_safe_merge` never blocks on a finding. Closing these branches therefore refuses no merge under that bar.
- **Criteria checks apply to every PASS, with or without evidence.** A criterion a FAIL established may not be dropped or rewritten silently. A refresh is accepted only through a new FAIL that witnesses the new bytes. Adding this changed no existing test outcome: 871 coupled tests passed before the tests were added.
- **Pure-merge carry-forward is unchanged.** AUD:406 forbids carry-forward unless admitted independent-audit law permits it. The same CTO ANSWER (#1920, 2026-12-11) keeps B2's `pure_merge_carry` unchanged.
- **`GhRestTree` reuses `audit_verdict.GhRestFiles`.** One REST file reader now serves both audit tests and skill evidence, so the two cannot drift. Its behavior is unchanged, and `test_rest_tree_client` passes unmodified.
- **The scratch directory is not a write to the subject.** `verify_skill_evidence` writes the fetched bundle only into a `tempfile` directory, because `swarm_audit.verify` reads from a directory. Nothing is written to any repository.

## Verification

| Check | Result |
|---|---|
| `tests/ops/autonomy/test_audit_verdict.py` and `test_merge_policy.py` (after CTO REMEDIATE 1920) | 146 passed |
| The 4 closed-branch tests against `main` / against the pre-remediation head `6129fbf0` | 4 error / 4 fail by assertion, as required |
| New tests against the stack base (`git archive fc634688`) | 31 fail, as required. The 2 positive controls pass on both. |
| Coupled suites (all `test_audit_verdict*`, `test_merge_policy*`, `test_require_audit`, the readiness, supersede, CTO and stack-safe-merge suites) plus `tests/skills/l9_pr_audit/`, with the new tests | 1060 passed |
| `ruff check`, `ruff format --check` on the changed Python | clean |
| Full suite | NOT RUN (gate); CI owns it |

## Residual

- **NO_FINDINGS is unreachable** until F-AUD-DCB is admitted and bound (#1911). Until then, a PASS that cites evidence is refused `AUDIT_EVIDENCE_UNRESOLVED`, which is correct per AUD:146-148.
- **Tests that encode the superseded rule (open, CTO-QUESTION).** Closing branch 1 supersedes 119 expectations, each asserting that a PASS without evidence verifies or is ready. They sit in files this lane may not edit:
  - auditor-authored, which a builder never edits (the binding gate refuses it): `test_merge_policy_audit_tests.py` (92), `test_audit_verdict_head_named_line_audit.py` (1), `test_audit_verdict_malformed_fail_audit.py` (1), `test_pr_p2_audit.py` (1);
  - outside the write paths: `test_supersede_verify.py` (19), `test_ready_check_revision_bound.py` (2), `test_campaign_pack.py` (2), `test_audit_verdict_evidence.py` (1), `test_w1_commissioning.py` (1).

  Each needs the same fixture change as above (no assertion changes). Until that is ruled on, CI on this PR stays red.

  **CTO ANSWER (2026-12-11).** The CTO granted fixture-only edits to the five non-auditor files and reserved the auditor-authored ones. Outcome:
  - Edited, fixture lines only (the synthetic-evidence fixture plus an `Audit evidence:` line on PASS fixtures; no assertion or expected outcome changed): `test_ready_check_revision_bound.py`, `test_campaign_pack.py`, `test_audit_verdict_evidence.py`. These land in a stacked child PR, because the ADR-0052 footprint check refuses files outside #1920's existing scope on #1920 itself.
  - `test_supersede_verify.py` (19) turned out to be auditor-authored as well; the binding gate refused the edit, so it stays with the reserved decision.
  - `test_w1_commissioning.py` (1): its only failure is `test_w1_a_pass_with_all_required_evidence_verifies`, a positive control for acceptance. The grant excludes tests about acceptance, so it is not edited.

  The synthetic-evidence fixture's removal trigger is F-AUD-DCB admitted and bound. Production code never honours its marker.
- **Pure-merge carry-forward (AUD:406)** is unchanged by CTO ANSWER, pending admitted independent-audit law.

## Lane AUD-STACK-CONVERGE (campaign cg-consolidation-12-11)

Copy of the CTO lane spec `.l9/cto-mode/lanes/AUD-STACK-CONVERGE.md`. It is carried here, not at
`docs/campaigns/cg-consolidation-12-11/lanes/AUD-STACK-CONVERGE.md`: the §6.2.10 / ADR-0052
footprint check refuses a new path on #1920 (`scope_expansion`), and this file is already in the
PR's footprint.

### Spec

- **#1920**: merge `origin/main` into `agent/claude-code/AUD-SUCC-VERDICT`
  (merge commit, no rebase), push, and get CI fully green on the new head. The
  111 previously failing tests in `tests/ops/autonomy/test_merge_policy_audit_tests.py`
  and `test_supersede_verify.py` pass after the operator's patch commit
  `de8db4029`.
- **Each child in stack order** (#1930, #1939, #1941, #1942, #1943, #1952,
  #1954): merge its parent's current branch head (merge commit) and push. CI is
  fully green on each new head, with no cancelled checks left. A cancelled job
  is re-run once through `rerun-failed-jobs` if pushing does not re-run it.
- Auditor-authored files stay byte-identical to their newest auditor or
  operator commit. That check is recorded per PR.
- Holds preserved: `ops/config/merge-policy.json` stays in report mode,
  merge-authority stays disabled, and the legacy auditor stays suspended.
  NO_FINDINGS is never claimed; F-AUD-DCB stays upstream in `.github`.
- If the coding-agent binding gate refuses bringing auditor-trailered commits
  into history, stop and report CTO-BLOCKER with the exact refusal text.

### Stack

Each PR's base is the branch below it (all under `agent/claude-code/`):

| PR | Branch | Base |
|---|---|---|
| #1920 | `AUD-SUCC-VERDICT` | `main` |
| #1930 | `AUD-SUCC-VERDICT-PROFILE` | #1920 |
| #1939 | `AUD-SUCC-VERDICT-FIXTURES` | #1930 |
| #1941 | `AUD-SUCC-VERDICT-CNV25` | #1939 |
| #1942 | `AUD-SUCC-VERDICT-LIVENESS` | #1941 |
| #1943 | `AUD-SUCC-VERDICT-ENFORCE` | #1942 |
| #1952 | `AUD-SUCC-VERDICT-PATCHES` | #1943 |
| #1954 | `AUD-SUCC-VERDICT-W1` | #1952 |

One fresh worktree per branch; each push is `git push origin HEAD:<branch>` as
its own command; targeted tests only, never the full suite. Never merge.

### Report

One `CTO-STATUS` line per PR as it goes green (new head, CI, byte-identity
result), then `CTO-STATUS: ready-to-merge` for #1920 and each child in order,
then `CTO-STATUS: idle`.
