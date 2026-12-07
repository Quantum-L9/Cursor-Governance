# Lane PR-G — CTO gates and merge/CI tooling false positives

Campaign: CTO-PROTO · Repository: Quantum-L9/Cursor-Governance · One PR (#1560), based on
fetched `origin/main`. Builder: coding agent v0 (worktree `agent/v0/cto-proto-gates`).
Coordinator: CTO session_01FYrDGW2Q8cMDHfRpVvLxCH. Committed at the CTO's request
(CTO REMEDIATE #1560) so the auditor can audit the PR against its spec.

## Brief, as received (CTO ASSIGN PR-G)

One PR in Quantum-L9/Cursor-Governance that fixes the CTO gates and the merge/CI tooling.
Every change names its witness, a session and an incident, from the end-session briefs on
PR #1518 (and, for addendum 1, the batched briefs PR #1558 stacked on it).

Files in scope: `ops/autonomy/coding_agent_binding_gate.py`;
`ops/autonomy/local_execution_gate.py` and its repository-scope resolver; the owner of the
ADR-0052 file-scope rule (`ops/autonomy/first_publication_gate.py`);
`ops/scripts/pr_overlap_check.py`; `ops/autonomy/pr_board.py`;
`ops/autonomy/stack_safe_merge.py`; `ops/autonomy/ci_triage.py`;
`ops/autonomy/cto_claims.py`; the #1505 force-push classifier (`ops/autonomy/merge_gate.py`);
tests for all of them. Never PR-P's files: `governance/cto-mode/MODE.yaml`,
`commands/lcto*`, `skills/l9-end-session`, `session_debt.py`, `cto_campaign.py`,
`cto_mode.py`, `session_role.py`.

- **B5 — CTO role gates.** The coding-agent binding gate applies builder heuristics to a
  CTO and judges paths in the hook's cwd, not the command's.
- **B6 — ADR-0052 versus the briefs PR.** The file-scope rule refuses a session's own
  end-session briefs on the declared briefs PR (#1518). The README's "push to the shared
  branch" text on #1518 is reported, not edited. Close the compound
  `cd <dir> && … git push …` gap (master push a501948 to #1518).
- **B7 — #1505.** An auditor's fast-forward push is classified as a force push.
- **B8 — five items.** (1) G-OVL: the overlap gate excludes descendant PRs. (2) `pr_board`
  resolves workflows by name. (3) `stack_safe_merge --queue` re-reads merged status before
  reporting REFUSED (#1455). (4) `ci_triage` signature `REPO_TEST_FULL` → `gate_config`,
  owner `l9-ci-core`. (5) A Core rollout that tightens required checks emits
  `cto_claims.py notice --kind gate-change`.

### Addendum 1 (master, 17:40 EST; witnesses in the sce, EIE and PEC-hardening briefs, #1558)

- **5-ext (binding gate).** Quote-aware segment splitting; never rglob outside the
  workspace (EIE: `//` became `rglob('/')` and failed closed on every jq command); do not
  fail closed on the 4 s budget for read-only git; launch-spec judges the target lane's
  repository, not the cwd (gate path only; `cto_mode.py` belongs to PR-P). Tests for each.
- **12 — stack merges.** `stack_safe_merge.py --run` retargets dependent open PRs before
  merging a stack parent, or squashes where merge commits are forbidden (EIE #531 and #542
  returned HTTP 405). Tests.
- **14 — generated digest manifests out of the conflict path.** Every PEC lane conflicts on
  three MANIFESTs, which forced wave 2 into one chain. Attribute them `merge=l9-generated`
  through the existing driver and prefix list, or regenerate them in CI; prefer the driver.
  `.gitattributes` is a root file: use the mechanism in
  `ops/config/root-file-protection.json`; no protected-root rewrite.

## Acceptance (CTO REMEDIATE #1560)

- `coding_agent_binding_gate` no longer applies the builder Bash write heuristic to
  ROLE_CTO, and it resolves paths against the command's own cwd. A CTO may write
  `docs/roadmap/end-session-briefs/<own-session-id>/**`, and every other refusal is
  unchanged. Tests prove each of these.
- Segment splitting is quote-aware. The gate never rglobs outside the workspace. A
  read-only git command never fails closed on the 4 s budget. launch-spec judges the target
  lane's repository. Each has a test.
- For a compound `cd <dir> && git push`, the gate either resolves the repository for the
  scope check or denies the command; it never passes it. Test with the a501948 shape.
- An auditor fast-forward is not classified as a force push (#1505). A real force push is
  still classified as one.
- G-OVL excludes descendant PRs. `pr_board` resolves workflows by name.
  `stack_safe_merge --queue` re-reads the merged status before REFUSED (#1455). `--run`
  retargets dependent open PRs before merging a stack parent, or squashes where merge
  commits are forbidden. `ci_triage` has the Core expense-guard signature. A Core rollout
  that tightens required checks emits `cto_claims.py notice --kind gate-change`.
- The three PEC MANIFESTs merge via the existing `l9-generated` driver, or are regenerated
  in CI. The root file changes are append-only.
- No test is skipped, weakened or deleted.

## Where each criterion is met

| Criterion | Code | Tests |
|---|---|---|
| CTO skips the builder heuristic; command cwd; own briefs | `coding_agent_binding_gate.py` (`judge_programs`, `_leading_cd`, `role_scope_decision`) | `tests/ops/autonomy/test_pr_g_cto_gates.py` |
| Quote-aware split; no walk around the workspace; read-only git; launch-spec | `coding_agent_binding_gate.py` (`_tolerant_words`, `_check_expansion`) | `tests/ops/autonomy/test_pr_g_binding_gate_paths.py` |
| Compound `cd && git push` resolved or denied | `first_publication_gate.py` (`_unwrapped_publications`) | `tests/ops/autonomy/test_pr_g_publication_gate.py` |
| Briefs in scope on the declared briefs PR | `first_publication_gate.py` (`in_declared_briefs_scope`) | same |
| #1505 fast-forward vs real force | `merge_gate.py` (`_forces_push`) | `tests/ops/autonomy/test_pr_g_force_push.py` |
| G-OVL descendants | `pr_overlap_check.py` (`descendant_prs`) | `tests/ops/scripts/test_pr_g_overlap_descendants.py` |
| pr_board names; `--queue` re-read; REPO_TEST_FULL | `pr_board.py`, `stack_safe_merge.py` (`watch_step`), `ci_triage.py` | `tests/ops/autonomy/test_pr_g_merge_tooling.py` |
| `--run` retarget or squash | `stack_safe_merge.py` (`merge_commit_plan`) | `tests/ops/autonomy/test_pr_g_stack_merge_405.py` |
| gate-change notice | `cto_claims.py` (`gate_change`, `required_gates`) | `tests/ops/autonomy/test_pr_g_gate_change.py` |
| PEC MANIFESTs on the driver; append-only root change | `.gitattributes` (managed tier, lines added only) | `tests/ops/scripts/test_pr_g_pe_manifests_generated.py` |

## Lane decisions (builder)

- **Walks outside the workspace.** A write naming a directory that contains the workspace
  (`/`, `//`, an ancestor) is refused without a walk. Another plain directory outside the
  workspace keeps the existing bounded walk, because
  `test_a_nested_repository_inside_a_plain_directory_is_scanned` protects auditor tests in a
  repository nested there; not walking it would weaken that test. Raised to the CTO.
  `test_unreadable_walk_refuses_with_its_reason` now names `/proc/1` instead of `/`; its
  assertion is unchanged.
- **Read-only git and launch-spec.** Already true on the gate path since #1487
  (2402a702); pinned by tests. The EIE budget refusal came through the interpreter-program
  heuristic, which B5 skips for a CTO.
- **gate-change.** The rollout itself runs in `l9-ci-core`; this repository observes its
  effect. `cto_claims.py gate-change` compares the base branch's required gates (ruleset
  and classic status checks, ruleset-required workflows) with a workspace snapshot and
  records a `gate-change` notice on `**` when they grew. The CTO's check-in runs it.
- **Item 14.** `.gitattributes` only: #696's `test_generic_sync_has_no_program_execution_surface`
  forbids a Program Execution surface in the generic sync. The overlap gate exempts paths
  the base declares `merge=l9-generated`. The stale manifests on `main` are left to the PEC
  chain; regenerating them here overlapped it.
