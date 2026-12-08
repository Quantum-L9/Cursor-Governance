# GATE-FX-2 — CTO gate follow-ups to GATE-FX (P2)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Coordinator: CTO session `session_01X2K62HQm161oxvQHXctmSb`. Auditor: auditor-2.

## Spec (CTO ASSIGN GATE-FX-2, 2026-12-08, binding)

1. Register the Stop backstop `coding_agent_scope_backstop_wrap.py` in
   `environment/agents/adapters/claude-code/settings.template.json` (hooks section only).
   Auditor-2 owns the hook-inventory pins in `ops/scripts/tests/test_user_scope_settings.py`
   (lines 115-136); their update arrives as a `git am` patch through the AUD-PATCH-ROUTE route.
2. `coding_agent_binding_gate` false positive: a CTO session's
   `git merge --ff-only origin/main` in its own clean clone was refused as an "undeterminable
   write". Classify it by effect and allow exactly that form; a non-ff merge, a dirty tree or
   another target keeps its classification.
3. A session's own scratchpad is an allowed write target for redirected command output only
   (`cmd > $SCRATCHPAD/x`). Every other scratchpad write keeps its classification; other paths
   stay denied for a CTO.
4. Origin-forgery residual from #1647 in `verify_auditor_commit` /
   `session_role.auditor_commits` (see Open item).

## Acceptance tests (`tests/ops/autonomy/test_gate_fx_2.py`)

| Criterion | Test |
|---|---|
| (1) backstop registered as a Stop observer | `test_the_scope_backstop_is_registered_as_a_stop_observer` |
| (2) ff-only sync allowed in the own clean clone | `test_a_cto_ff_only_merge_of_origin_main_in_its_own_clean_clone_is_allowed[*]`, `..._named_by_dash_c_is_allowed`, `test_ignored_files_do_not_make_the_tree_dirty` |
| (2) every other merge form refused | `test_every_other_merge_form_keeps_its_classification[*]`, `..._dirty_tree_is_refused`, `..._untracked_file_is_refused`, `..._in_another_clone_is_refused` |
| (3) redirected output into the scratchpad allowed | `test_a_cto_may_redirect_command_output_into_its_scratchpad[*]` |
| (3) every other scratchpad write refused | `test_every_other_scratchpad_write_keeps_its_classification[*]`, `test_a_redirect_outside_the_scratchpad_stays_refused`, `test_without_a_known_scratchpad_the_redirect_stays_refused`, `test_the_claude_code_scratchpad_layout_is_this_users_scratchpad` |

Every test of items 2 and 3 that expects an allow failed on `origin/main` before this lane;
the refusal controls passed before and after.

## Lane decisions

- **D1 — the backstop is an observer.** It joins the one parallel Stop group (timeout 30). Its
  own `decision: block` still reaches the host; a broken brain never blocks a stop.
- **D2 — the ff-only sync (`cto_ff_sync`).** Exactly `git [-C <dir>] merge --ff-only
  origin/main`, optionally with `-q`/`--quiet`, option order free. The repository is the
  session's own clone: its toplevel equals the toplevel of the session's working directory
  (both resolved). `refs/remotes/origin/main` must exist and `git status --porcelain
  --untracked-files=all` must be empty (ignored files such as `.l9/` do not count). Any other
  word (`-c`, an environment assignment, `--squash`, `--no-ff`, `-s`, `-m`, a second target)
  makes it not this form, so it keeps the undeterminable classification. Only the segment is
  exempted: `… && echo x > ops/x.py` is still judged. The AUD-PATCH-ROUTE history-entry rule
  is unchanged and still judges what the merge brings.
- **D3 — the session scratchpad (`in_session_scratchpad`).** A root named by
  `git_guardrails.SCRATCH_ROOT_ENV` (`L9_SCRATCH_ROOT`, `CLAUDE_SCRATCHPAD`,
  `CLAUDE_SCRATCHPAD_DIR`), or the Claude Code layout `<tmp>/claude-<uid>/s/<id>/scratchpad`
  of this OS user (`<tmp>` is `/tmp`, `/private/tmp` or the interpreter's temp directory). A
  path is inside only when both its normalised and its resolved form are, so `..` and a
  symlink out of the scratchpad do not count. The scratch-root variables are read from the
  hook's environment, so `$CLAUDE_SCRATCHPAD/x` is judged on its value.
- **D4 — redirected output only (`_scratch_redirects`).** A segment's `>`/`>>`/`2>`/`&>`
  targets qualify, once per redirect, so the same path written another way in the segment
  (`tee x > x`) is still judged. A segment fed a heredoc or a here-string authors the text it
  writes and gets no exemption. `cp`, `tee`, `touch`, `sed -i`, interpreters and every other
  writer into the scratchpad keep their classification.
- **Fence.** No change to `cto_mode.py`, `first_publication_gate.py`, `ops/memory/**` or the
  memory hooks. Auditor sections and auditor-authored tests are untouched.

## Open item (CTO-QUESTION)

Item 4 needs a ruling: what makes a verdict "by that auditor" when every session posts as one
GitHub account; what records "the lane PR it was applied to through the git am route" once
`git am` has given the commit a new sha; and whether the gate and `session_role` may read
GitHub at decision time. The registered `author` is identical for every Claude session
(`Claude <noreply@anthropic.com>`), so the author check in `verify_auditor_commit` is not a
discriminator; the `Claude-Session` trailer plus provenance must carry it.
