# Lane GATE-EFFECT — gates judge effect, not command text

Campaign: FACTORY-RELIABILITY-01 · CTO session `session_0144YsRzwidan5yND3hXgRHp` · W2 governance friction (P1; P0 where it deadlocks)

Brief-SHA256: 17026f54c7a7 (prefix as relayed; the full digest is in the CTO's pool record)

Coding-agent mode: ACTIVE, `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT, bundle `@acbd296b0714`, authority `Quantum-L9/.github@575ed15e5345` (contracts read: `authority-boundary@1`, `monotonic-subordination@1`, `validation-and-correctness@1`, `unknown-and-degradation@1`).

## Acceptance (from the brief)

1. Each fixed false refusal has an allow test, paired with a deny test for the prohibited operation it resembles — `tests/ops/autonomy/test_gate_effect.py`.
2. No allowlist or exception list is added; each change is in the gate's existing classifier.
3. Every friction issue in the corpus is listed below as fixed / already-satisfied / routed / blocked, with evidence.

## Fixes (all in existing classifiers)

| # | Gate | False refusal (witness) | Fix | Allow test → paired deny test |
|---|---|---|---|---|
| F1 | `coding_agent_binding_gate._leading_cd` | CTO `cd .l9/cto-mode/briefs && cat a b > PE-HARDEN.md` judged as writing `<hook cwd>/PE-HARDEN.md` (brief witness) | A literal **relative** leading `cd <dir> &&` is resolved against the hook cwd, the way `cd` resolves it; the `&&`-only / no-return-to-start rules are unchanged. All six callers pass `cwd`. | `test_cto_relative_cd_into_its_briefs_writes_there`, `test_a_builder_relative_cd_judges_paths_where_the_command_runs` → `test_a_cto_repository_write_is_still_refused` (6 forms: `..` escape, `;`, `\|\|`, `cd -`, missing dir, no cd), `test_a_builder_relative_cd_into_the_auditor_test_is_still_refused` |
| F2 | `coding_agent_binding_gate.evaluate` (child-mode precondition) | A swarm child's `Write` into its own session scratchpad refused: "coding-agent mode is not on above /tmp/…/scratchpad/probe" (this lane) | The precondition is skipped only for a file-tool target that `in_session_scratchpad` (existing predicate, judged as written and resolved) places in the session scratchpad. | `test_a_swarm_child_writes_its_scratchpad_before_mode_is_on` → `test_a_swarm_child_repository_write_still_needs_mode` (repo path; `scratch/../lane` escape) |
| F3 | `coding_agent_binding_gate._names_store` | A program writing one repository file refused because its text mentioned `.l9/cto-mode/…` ("it names the assignment store", this lane) | `.l9/cto` counts as naming the store only as a whole path component (`.l9/cto(?![\w.-])`), so `.l9/cto-mode` is no longer read as `~/.l9/cto/assignments`. | `test_a_program_mentioning_cto_mode_is_not_judged_as_the_store` → `test_an_undeterminable_write_naming_the_store_is_still_refused` (`.l9/cto/assignments`, `~/.l9/cto`, `.l9/cto/`) |
| F4 | `coding_agent_binding_gate._patch_writes_auditor_files` | `git apply --check <patch>` of a patch touching an auditor test refused as a write to it (#1679) | A patch that is only read (`git apply --check/--stat/--numstat/--summary` without `--apply`, `patch --dry-run`) changes nothing; reuses the existing `_GIT_APPLY_READS`. | `test_git_apply_check_of_an_auditor_test_patch_only_reads` → `test_git_apply_of_an_auditor_test_patch_is_refused` |
| F5 | `merge_gate._never_waive_command` | `git reset --hard` / `git clean -fd` / `gh pr merge --admin` matched as regex over the whole line: a heredoc note, a `gh api` body, a `session_debt` friction note or `git log --grep` that *mentions* them was refused "Autonomy Surface Profile never waives …" (this lane, verbatim) | Judged per executed command (`unwrap_command(strip_heredoc_bodies(...))`), as `_forces_push` already judges a push (#1505). Unparseable text and non-builtin git words (aliases) keep the text patterns (fail closed). Strengthened in passing: `git -C x reset -q --hard` and an inline alias `reset --hard` are now refused (the old regex missed both). | `test_a_mentioned_never_waived_operation_is_not_refused` (5 forms) → `test_an_executed_never_waived_operation_is_still_refused` (7 forms), `test_a_reset_alias_is_judged_by_its_text` |
| F6 | `first_publication_gate._scope_expanding_files` | Merging main into a stacked PR read main's own changes to a file the parent PR also changed as scope expansion (#1705) | A file counts only when the outgoing commits **author** it: commits already on the published main are excluded, a non-merge commit authors what it changes, a merge authors only the files its combined diff (`--cc`) still shows (conflict resolutions, evil merges). Applied as a further narrowing of the existing filters; unreadable history keeps the old result. | `test_merging_main_into_a_stacked_pr_is_in_footprint` → `test_an_evil_merge_of_main_is_still_scope_expansion`, `test_a_commit_after_the_merge_outside_the_pr_is_still_refused` |
| F7 | `first_publication_gate._classify_push` / footprint | An open-PR push judged by HEAD's diff, not the revision its refspec sends (#1702) | Each push form carries `source` (the refspec's `src`; `HEAD` normalised to the default); the footprint is computed from that revision. | `test_the_footprint_is_judged_on_the_revision_the_refspec_sends` (in-scope `sha:branch` allowed; `HEAD:branch` and bare push with out-of-scope HEAD refused) |
| F8 | `worktree_isolation_gate.command_violates_worktree_isolation` | `git checkout` in a repository the same command had just created with `git init` (its directory did not exist at hook time) was judged by the lane worktree's dirt (this lane) | `_fresh_repository_segments`: a segment that runs in a directory an earlier `git init` of the same command creates where nothing existed holds no foreign work. Not applied with `--git-dir`/`--work-tree` or any `GIT_*=` assignment, nor to an existing directory (re-init). | `test_a_checkout_in_a_repository_the_command_creates_is_allowed` → `test_a_checkout_in_the_dirty_checkout_is_still_refused` (dirty root, `--work-tree`, `export GIT_DIR`, re-init) |
| F11 | `coding_agent_binding_gate.auditor_trailer_forge_decision` | `git commit -F <file>` and `git commit -F - <<'MSG'` refused "cannot read the message" because the message contained a code span (a backtick), which `_RUNTIME_TEXT` read as a command substitution (this lane) | The runtime-text check applies only to text the shell expands: `-m` values and an unquoted heredoc or here-string on stdin. A message file and a quoted heredoc are literal; the auditor-trailer check still reads the whole message. | `test_a_commit_message_file_with_code_spans_is_read`, `test_a_quoted_heredoc_commit_message_with_code_spans_is_read` → `test_a_commit_message_the_shell_expands_is_still_refused` (`-m "$(…)"`, `-m "$X"`, unquoted heredoc, `<<< "$X"`), `test_a_message_file_carrying_the_auditor_trailer_is_still_refused` |
| F9 | `session_role._seed_event` / `_session_record` | mypy `union-attr` at session_role.py:425/445, reached through `first_publication_gate` imports (#1680) | Narrow `ccr` with `isinstance` before use; behaviour identical. | mypy on `session_role.py`: 2 errors → 0 |
| F10 | `merge_gate` | mypy `union-attr` on `match.group` (pre-existing on main) | `match is not None` instead of `bool(match)`; behaviour identical. | mypy on `merge_gate.py`: 1 → 0 |

Regression locks for behaviour already right on main: `test_read_only_git_and_gh_queries_are_allowed` → `test_the_writing_git_and_gh_forms_are_still_refused`; `test_a_docs_heredoc_naming_an_auditor_test_is_allowed` → `test_a_heredoc_into_an_auditor_test_is_refused`; `test_an_editable_install_elsewhere_is_allowed` → `test_an_editable_install_chained_to_an_auditor_test_write_is_refused`; `test_a_redirect_is_not_a_refspec_or_a_force`.

Failing-first evidence: the new file was run against `git archive origin/main ops` — 16 failed (every allow test above, plus the two strengthened deny forms), 25 passed; on this branch 49 passed.

Interface note: `_scope_expanding_files` gained an optional `source` keyword; four test stubs that pinned the old 3-argument seam (`test_publish_path_gate.py`, `test_pr_g_publication_gate.py`, `test_l4_local.py`, `test_git_execution_exemption.py`) now accept it, and one exact push-form dict gained `"source": "feat-a"`. No assertion was weakened.

## Corpus disposition

| Issue | Friction id | Disposition | Evidence |
|---|---|---|---|
| #1678 | red-locked-harness-blocks-first-pr | **routed** | The refusal is `run_pr_gate.sh`'s local gate over locked red tests plus the auditor-lock relay, not one of this lane's gate classifiers; the CL20 route (#1647) is the standing ruling. Needs its own lane on the publish gate. |
| #1679 | binding-gate-false-match-on-command-text | **fixed** (F4, F3, F5) / **already-satisfied** (docs heredoc, `session_debt` note) | `git apply --check` was still refused on main (F4 failing-first). A docs heredoc naming a locked test is allowed on main (regression lock). Text mentions in the assignment-store and merge gates fixed (F3, F5). |
| #1680 | session-role-mypy-union-attr | **fixed** (F9) | mypy 2 → 0 on `ops/autonomy/session_role.py`. |
| #1688 | push-gate-redirect-as-refspec | **already-satisfied** | `_strip_redirections` (#710) and `_forces_push` (#1505) on main; locked by `test_a_redirect_is_not_a_refspec_or_a_force` with the `+HEAD:` force as its deny pair. |
| #1689 | binding-gate-wrong-cwd | **already-satisfied** (`cd <abs> && pip install -e .`) / **fixed** (relative `cd`, F1) | Absolute leading `cd` handled on main; the relative form was the remaining case. |
| #1698 | ci-core-canary-private-token-403 | **routed** | l9-ci-core promotion canary / `L9_GITHUB_READ_TOKEN`; not a Cursor-Governance gate. |
| #1699 | cto-grants-brief-digest-required | **routed (CTO)** | `cto-grants.schema.json` requires `brief_sha256` for auditors: a contract/schema decision, outside a builder lane. |
| #1700 | merged-branch-delete-needs-human | **routed** | `git_guardrails` refuses an authenticated REST `DELETE` (no local recovery). Proposed effect rule for a follow-up lane: allow deleting `refs/heads/<b>` of the session's own origin when `ls-remote` tip is an ancestor of `refs/remotes/origin/main`; a squash-merged or unreadable tip stays refused. Needs a remote probe inside the guardrail; not attempted here. |
| #1701 | builder-merge-of-auditor-commit | **already-satisfied** (merge no longer undeterminable; builder-only merges allowed) / **fixed** (relative `cd` form, F1) / **routed (CTO)** | A merge bringing a *registered* auditor's commit still requires a published verdict naming a head that contains it (GATE-FX-2 item 4, CTO ANSWER A+C), while `git cherry-pick` of the same verified commit does not: that asymmetry is a ruling, not a classifier bug. |
| #1702 | push-scope-adr0052 | **fixed** (F7) | Footprint is judged on the pushed revision. A genuinely scope-expanding fold-in still routes to a stacked child PR (ADR-0052 unchanged). |
| #1703 | canary-read-token-403 | **routed** | Same as #1698 (l9-ci-core). |
| #1705 | footprint-stacked-base | **fixed** (F6) | Integrated main commits no longer count as the push's footprint. |
| #1706 | auditor-file-authorship-deadlock | **routed (CTO)** | `session_role.auditor_authored` whole-file vs. AUDITOR-SECTION ownership is a builder/auditor contract question. |
| #1707 | flaky-core-binary-lock | **routed** | Test-defect fix (`os.path.lexists`) in an auditor-trailered test file; needs an auditor-owned lane. |

Handoff brief `02-governance-friction-handoff.md` (branch `agent/claude-code/CTO-HANDOFF-ci-core-analyze-01`): item 2 (CTO Bash writes refused when the gate cannot resolve a path) — the relative-`cd` case is F1; `$n`/`$p` loop variables and `python -c` writes stay refused by design (fail closed on an undeterminable target). Items 1, 3-8 are host capacity, `launch-spec` UX, ready-line staleness, `gh` log flags and PEC capacity: **routed**, none is a gate classifier.

## Duplicate enforcement

`merge_gate` refuses every executed `git reset --hard` / `git clean -fd` ("never waived"), while `git_guardrails` (rule 54) judges the same commands by effect and allows them on a clean or disposable tree. F5 keeps merge_gate's rule and only stops it firing on text. Whether merge_gate should defer to the guardrail verdict is a policy relaxation raised as a CTO-QUESTION, not made here.

## Residual

- `coding_agent_binding_gate.py` carries 10 mypy errors identical on `origin/main`; CI mypy is advisory (`l9-lint-test.yml`, "mypy debt" in `TODO.md`). Not changed here.
- `tests/ops/autonomy/test_merge_gate.py` fails 149 tests when pytest runs from `tests/ops/autonomy` (its subprocess resolves the workspace from cwd) and passes from the repository root; identical on main. Not a gate change.
