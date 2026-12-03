# Governance friction brief: CG-GOV-FRICTION-2026-12-03-v2

Consolidated from the CTO and six pool agents (gv2-b1..b5, gv2-auditor), deduplicated. Every item was checked
against `origin/main` `5387a909` (2026-12-03 14:55Z): items already fixed there are omitted (the stale
`contracts-conformance@1` / `operating_plane_v2` bundles and the `NOT BOUND` default projection binding, fixed by
#1402). Items whose fix sits only in an open campaign PR are kept and name that PR. "Observed" means a tool output,
message or `file:line` seen in a session; line numbers are as reported at `62b1a635`/`5387a909`. Ordered by cost.

## F1. Pinned semantic compiler cannot be installed by an agent session

- **Observed.** The auto-mode classifier refused `pip install "pyyaml>=6.0,<7" <git archive of
  l9-semantic-compiler-engine@eeac5d28>` into a scratchpad venv as "Undermining Oversight": twice in the CTO session
  (allowed only after the operator approved it) and twice in gv2-b1, which never got approval.
- **Cost.** GV2-01's core deliverable (bundle, binding, tests) blocked for the whole campaign; every bundle refresh
  (G28, future successors) depends on one session the operator personally unblocks.
- **Fix.** A sanctioned producer path that is not an ad hoc install: provision the pinned compiler venv in the
  environment setup, or add a project permission rule scoped to that exact install, or a `workflow_dispatch`
  producer that commits bundle bytes to a branch (today `l9-projection-bundle-trusted-replay.yml` only replays and
  verifies). Seen by: CTO, gv2-b1.

## F2. Merge needs the operator's literal words even with the merge-authority switch disabled

- **Observed.** `ops/config/merge-authority.json` says `"enforcement": "disabled"`, yet the classifier refused
  `stack_safe_merge.py --repo Quantum-L9/Cursor-Governance --pr 1402 --head-sha 9d41527e… --run` ("Destructive or
  Unwanted Actions") because the operator's instruction ("just get it done") named no merge.
- **Cost.** Every lane ended at ready-to-merge overnight; the campaign could not close.
- **Fix.** State in `commands/lcto.md` and `governance/cto-mode/MODE.yaml` that an unattended campaign needs an
  explicit merge grant in the operator's own words at launch ("merge each lane when CI and audit pass"), and have the
  CTO's pre-launch batched question ask for it. Seen by: CTO.

## F3. Lane specs contradicted the code or each other (pack-authoring defects)

The largest source of round trips: seven CTO-QUESTIONs, three audit FAILs and two post-hoc spec amendments.
- **Acceptance vs existing tests.** "Existing tests pass unchanged" conflicted with the change itself: GV2-04 (pytest
  `tmp_path` lies under `gettempdir()`; 5 tests in `test_segment_target_root.py`, `test_gate_heredoc_data.py`),
  GV2-05 (`test_cto_campaign.py::test_mirror_failure_keeps_the_local_answer_and_exits_4` encodes the old behaviour),
  GV2-02 widening (`test_pr_lifecycle.py:110` asserts the removed `make improve` text).
- **Write paths too narrow for the acceptance list.** GV2-01 required `l9-projection-bundle-verify` and fail-closed
  behaviour but omitted the workflow, the status reader, the verifier and `projection_mode.py` (v1 G26 amendment M15
  had listed them). GV2-03 named a new test under `ops/scripts/tests`, which no pull-request job collects
  (`test_pr_ci_test_coverage.py` failed, CI job 144031358640); fix needed `Repo.mk`.
- **Prescribed mechanism not sound.** GV2-03 prescribed `git check-attr --source=<base>`, which still reads
  `$GIT_DIR/info/attributes` (filled from the working tree by `ensure_git_merge_drivers.sh:135-143`): audit FAIL.
  GV2-04 listed `-C/--git-dir/--work-tree` but not `GIT_DIR`/`GIT_WORK_TREE`/`GIT_COMMON_DIR`/`-c core.worktree`:
  audit FAIL.
- **Too-permissive authority in the spec.** Found by Cursor's review of #1403 after implementation: GV2-05 let a
  gitignored local `adopted_from` authorize a claim transfer; GV2-04 exempted all of `gettempdir()`. #1406/#1407
  implement the original text.
- **Inconsistent base instructions.** GV2-06 brief said `origin/main`, the spec "after GV2-02 merges", the ASSIGN
  "stack on #1405"; GV2-01 brief prescribed `PR_STACK=auto`, which the live PR set made ambiguous (F7).
- **Fix.** A pack lint (`ops/autonomy/campaign_pack.py` or a new `cto_mode.py lint-pack`) run before launch:
  (1) run every test file a lane's write paths touch, plus tests that grep-match the strings or behaviour the lane
  changes, against `main` and list those that encode the old behaviour as write paths; (2) require each new test path
  to be collected by a pull-request job (reuse `test_pr_ci_test_coverage.py`'s map); (3) require write paths to cover
  every file an acceptance item names; (4) render the base and the stacking command from `LANE_MATRIX.md` hard edges
  into the brief; (5) forbid a local untracked file as an authority source in a spec. Seen by: all six agents, CTO,
  Cursor review.

## F4. Auditor cannot add its own test file to a lane PR

- **Observed.** `git -C <audit worktree> push origin HEAD:refs/heads/agent/gv2-b3/GV2-03` refused: "push touches
  files outside 'agent/gv2-b3/GV2-03''s existing PR scope: ['…/test_pr_overlap_declared_generated_audit.py']"
  (`ops/autonomy/first_publication_gate.py:933`, ADR-0052). No auditor or `session_role` path exists in the gate.
- **Cost.** Both first FAIL verdicts held ~10 min, a CTO ruling, and every auditor test appended into the builder's
  own file (helper-name collisions, `_audit_` prefixes, the builder's file becoming auditor-authored).
- **Fix.** In `first_publication_gate.py`, allow a session registered as auditor (`session_role.py`) to add new files
  under `tests/` or `*/tests/` on an open lane PR when every commit carries the `L9-Session-Role: auditor` trailer.
  Seen by: auditor, CTO.

## F5. Byte-identity invariant is per file, so a shared file defeats it

- **Observed.** On #1405 the builder's in-scope `SOURCES` line (`d61dbfa`) and the auditor's commit (`048b791`) landed
  in the same file within two minutes; the whole-file sha256 changed while the auditor's section stayed identical
  (`3bd5806a…`). The verdict was held for a CTO ruling.
- **Fix.** Define byte identity per auditor section (marker plus sha256) in the auditor role and
  `governance/cto-mode/MODE.yaml` `one_pr_per_lane`, or make F4's auditor-owned files the norm. Add "builder freeze
  while CTO AUDIT is open" to the relay. Seen by: auditor, CTO.

## F6. Coding-agent binding gate: false positives and missing carry-over

`ops/autonomy/coding_agent_binding_gate.py` (`bash_auditor_decision` :599-630, `_patch_writes_auditor_files` :529):
- Paths inside heredoc text count as writes: `cat > <scratchpad>/c.md <<'EOF' … REPO_TEST_FAST_PATHS += ops/scripts/tests/… EOF`
  refused as changing an auditor-authored path, resolved against the primary checkout, not the worktree (gv2-b2, gv2-b3).
- A no-op `sed -i <expr> /dev/null` in a compound command was refused as changing the unrelated
  `tests/test_coding_projection_evaluator_unavailable_audit.py` (CTO).
- Writes to the session scratchpad are refused: "coding-agent mode is not on above …/scratchpad" (gv2-b2, gv2-b3).
- Mode bound in the primary checkout does not cover a worktree created afterwards by `agent_worktree_start.sh`;
  Write is refused there while Bash edits are not gated (gv2-b3).
- **Fix.** Judge only redirect and write targets, never heredoc or argument text; exempt non-repository paths
  (scratchpad); have `agent_worktree_start.sh` bind the mode into the new worktree, or tell briefs to run `on` inside
  the worktree. Cost: about 5 refused calls and workarounds across the pool.

## F7. `PR_STACK=auto` cannot start or publish when sibling chains exist

- **Observed.** `agent_worktree_start.sh` with `PR_STACK=auto` failed: `FAIL: sibling open-PR chains target main:
  #1325, #1402, #1403` (`ops/scripts/resolve_stack_tip.py:186`); the campaign's own pack PR was one of the chains.
  Same defect as C9 friction 13 (2026-12-01), still open.
- **Fix.** Briefs name the base explicitly; `resolve_stack_tip.py` accepts `--prefer <branch>` or a base recorded for
  the lane in the campaign's registry claim. Seen by: gv2-b1, gv2-b5.

## F8. A second runtime-class projection binding gets the coding-agent verdict

- **Observed.** `ops/scripts/coding_projection_status.py:62` hard-codes `BINDING_PATH` and
  `tools/authority/verify_coding_projection.py:32` hard-codes `BUNDLE_PATH`; `projection_mode.run_verifier` passes no
  `--binding`. Separately `projection_mode.py:713` resolves a declared verifier as `REPO / verifier`, so a skill
  binding (`skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`, `scripts/verify_canonical_authority.py`)
  fails `BINDING_VERIFIER_UNDECLARED`.
- **Fix.** Parameterize both scripts by binding and pass `--binding`; resolve skill-relative verifiers from the
  skill root (implemented on #1408 as `projection_mode.resolve_verifier`, not on main). Seen by: gv2-b1.

## F9. `make pr` does not subscribe the session to its PR on the cloud surface

- **Observed.** Every publish printed `NOTE: skip subscribe … SURFACE_UNSUPPORTED_GRAPHQL` and a `subscribe_pr_activity`
  call to make by hand (`ops/scripts/lib/gh_subscribe_pr.sh:172-173`).
- **Fix.** Emit a "subscribe required" marker that the swarm-child post-publish duty checks, and print the exact host
  tool call as the last line. Seen by: gv2-b1, gv2-b4, gv2-b5, CTO.

## F10. Publish-path refusals print commands the gate refuses

- **Observed.** `open_pr_after_gate.sh:211-216,273,280,596-598` and `pr_preflight.sh:43,54,64` print `make improve`,
  kernel steps, `authorize-release && make pr` and `git checkout -b … && make pr`; `:75`/`:79` say "check out a
  branch". The comment at `pr_preflight.sh:69-71` still says a kernel latch fires inside `make pr`.
- **Fix.** #1405 (GV2-02), except the `pr_preflight.sh:69-71` comment. Not on main.

## F11. Generated heal spends the L4 release receipt

- **Observed.** The first `make pr` auto-committed the generated heal of `commands/COMMANDS_MANIFEST.yaml`, then
  refused `L4 receipt stale: authorized tree 110ecac8e69f, this worktree is e35813e02b5c` and pointed at
  `make improve`.
- **Fix.** Extend the receipt over a gate-committed generated heal, or run the heal before the receipt check
  (`ops/scripts/open_pr_after_gate.sh` / `ops/make/publish.mk`). Seen by: gv2-b1.

## F12. Post-publish handoffs demanded after every publish

- **Fix.** #1409 (GV2-06): `make pr` writes both handoffs from `session_debt.py handoff`; the Stop hooks already key
  on `pr_number`. Not on main. (Also C9 friction 6.)

## F13. Overlap gate blocks repository-regenerated files; its base probe can be self-exempted

- **Fix.** #1404 (GV2-03): exemption read from the base tree only through an isolated bare reader. Not on main.
  (Also C9 friction 12.)

## F14. Shared-worktree gate: scope and parsing gaps

- Raw `git worktree add` is refused for any repository, including a read-only clone such as
  `/home/user/l9-semantic-compiler-engine` that is not a governance or consumer workspace (CTO). #1406 exempts only
  temp-directory clones; Cursor's amended spec narrows that further.
- `env GIT_DIR=<outside>/.git git switch other` is not parsed as a git segment and returns no violation, on main and
  on #1406 (auditor).
- `local_execution_gate.evaluate()` allows every git command through its workflow checks; the isolation verdict
  comes later (`local_execution_gate.py:782`), so a caller of `evaluate` alone cannot judge a branch switch (gv2-b2).
- **Fix.** In `ops/autonomy/worktree_isolation_gate.py`, treat a leading `env [VAR=…]` as a prefix and scope the
  worktree-add rule to governed checkouts; document or merge the two verdicts in `local_execution_gate.py`.

## F15. Guardrail and publication-gate command parsing

- `S=<literal path> && mkdir -p $S && … ; rm -rf $S` refused: "target '$S' contains an unresolved or empty expansion"
  (`ops/autonomy/git_guardrails.py:2047`) although `S` is assigned a literal earlier in the same command (gv2-b4).
- `cd <worktree> && git push …` refused as a first publication because "a leading cd could not be resolved"
  (`first_publication_gate.py:909`); `git -C <path> push` resolved (auditor).
- A command substitution with nested quotes (`$(… | python3 -c "import json,sys; …")`) is refused
  `GATE_WRAPPER_UNPARSEABLE` (fail closed by design); agents must move such pipelines into script files (CTO).
- **Fix.** Resolve literal same-command assignments and a literal leading `cd <path> &&` before judging.

## F16. Audit-verdict tooling

- `ops/autonomy/audit_verdict.py` has no CLI (`--help` prints nothing); verdicts were validated with a Python
  one-liner around `parse_comment`.
- `required_ci` is ambiguous on a stacked PR: #1409's base `agent/gv2-b2/gv2-02` has no rules and CodeQL does not run
  on a non-main base, so "5/5" names no set.
- **Fix.** Add `parse` and `verify` subcommands; bind `required_ci` to the final integration base's required set in
  `governance/cto-mode/schemas/audit_verdict.schema.json` and `audit_verdict.py`. Seen by: auditor.

## F17. CTO tooling: launch roles and transcript digest

- `cto_mode.py launch-spec --role` offers `coding-agent` and `cto` only; the auditor is launched as a coding agent and
  must also run `session_role.py register-auditor` from its brief (CTO).
- `cto_campaign.py digest --events <dump>` fails `Expecting value: line 1 column 1` on the host's saved `list_events`
  output, which wraps the JSON in an `<other-session …>` envelope; `list_events` pages also exceed the tool-output
  limit, so the CTO read briefs with ad hoc extraction (CTO).
- **Fix.** Add `--role auditor` to `launch-spec` (v1 lane G03a/G26 dependency); make `digest` strip the envelope.

## F18. PR body cannot carry a note after the first publish

- **Observed.** A rewritten `.l9/pr/pr-intent.json` `problem` did not reach the open PR's body on the second
  `make pr`; rule 48 forbids PATCHing the body, so the "Spec contradiction resolved" note went into a comment.
- **Fix.** `ops/scripts/compose_pr_body.py` re-applies intent fields while the intent `head` matches, or the body gets
  a sanctioned notes region. Seen by: gv2-b2.

## F19. Test double ignores the repository

- **Observed.** `FakeRest.get` in `tests/ops/autonomy/test_cto_claims.py` filters by label and issue number only, so
  with two repositories one registry silently serves both; gv2-b5 wrote a per-repository router.
- **Fix.** Key `FakeRest.issues`/`comments` by owner/name. Seen by: gv2-b5.

## F20. Upstream semantics block two Cursor-Governance bindings

- `architecture_intelligence` unproducible at `acbd296` (`AMBIGUOUS_SEMANTICS`, `gate-sdk` in two `.github` sources
  since `.github` #254); its non-required verify check is red on every PR. Fix: admitted `.github` change (#288).
- `coding-agent-domain-binding.yaml` must stay on `contracts-conformance@1` until `.github` publishes successor
  consumer bindings for `coding-agent@1`/`gar@1`.

## Host and account friction (no repository fix)

- Permission denials with no rule named (a compound `rm -rf <scratch>; ruff …; pytest …` and a scratch `.git/info`
  probe), costing a retry each (gv2-b4, auditor).
- Codex review usage limit reached on every lane PR, so no bot review ran (gv2-b3, gv2-b4). Operator account setting.

No gate was bypassed and no bypass variable was set by any agent. `L9_TASK_BASE_AUTHORIZED` was used twice, each on the
CTO's directive with a stated reason, for the stacked GV2-01 and GV2-06 bases.
