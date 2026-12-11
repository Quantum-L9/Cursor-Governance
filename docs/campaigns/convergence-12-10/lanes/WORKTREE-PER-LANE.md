# WORKTREE-PER-LANE: every lane starts in a fresh worktree

Lane: builder. Repository: Quantum-L9/Cursor-Governance. Authority: master CTO
ANSWER (2026-12-11 07:16Z) approving one bounded lane, founder direction
(archive-then-fresh is "just a bandaid"; the structural fix belongs in the shared
protocol), founder promotion §10 (reduce operator intervention). Architecture is
frozen, no PEC, and there is no new mechanism: the change requires the existing
`ops/scripts/agent_worktree_start.sh`.

## Defect

A reused pool session could carry a previous lane's dirty tree into its next lane, then
sit on unpushed work when `make pr` or the L4 check refused on that dirt. Nothing made a
lane start in a fresh worktree:

- `governance/cto-mode/MODE.yaml`: the CONCURRENT JOBS (AUD-FRICTION F8) paragraph in the
  launch prompts requires a fresh worktree only for *concurrent* jobs.
- `ops/autonomy/cto_mode.py` `assign-spec`: the CTO ASSIGN message carried the brief and
  no worktree instruction.

## Change

One sentence. It is the brief's wording, with the governance scripts named by their
absolute SSOT path (CTO ANSWER 2026-12-11 07:34Z, see below):

> START EVERY LANE, including one received by CTO ASSIGN, in its own fresh worktree
> branched from fetched origin/main via bash
> "$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" --agent-id <id>
> --task-id <lane>, run from the lane repository; never reuse a previous lane's checkout;
> when make pr or the L4 check refuses on dirt, commit your own paths, regenerate
> generated churn, park your own scratch with "$HOME/.cursor-governance/.venv/bin/python"
> "$HOME/.cursor-governance/ops/scripts/scratch_hold.py", and move your commits to a
> fresh worktree by cherry-pick when the dirt is foreign; never stash, reset, delete dirty
> files or bypass hooks.

Path form (Codex P1, PR #2004 thread 4884539738; CTO ANSWER 07:34Z). The brief's
relative `ops/scripts/...` paths exist only in a Cursor-Governance checkout. Both scripts
take their target from the current directory: `agent_worktree_start.sh` via
`git rev-parse --show-toplevel` (line 66) and `scratch_hold.py` via `WS` or the cwd
(line 34). So for a consumer-repository lane the relative command finds no script, and
changing into governance first would make a worktree of the wrong repository. The
sentence therefore names both scripts under the sanctioned SSOT root `$HOME/.cursor-governance`
(rule 06), the form the child prompt already uses for every governance script, and adds
"run from the lane repository". No machine-specific path is used.

| Where | What |
|---|---|
| `governance/cto-mode/MODE.yaml` `operating_protocol.child_system_prompt` | the sentence as its own line, directly after CONCURRENT JOBS |
| `governance/cto-mode/MODE.yaml` `operating_protocol.auditor_system_prompt` | the same line, directly after its CONCURRENT JOBS |
| `ops/autonomy/cto_mode.py` | constant `LANE_WORKTREE_START`; `assign-spec` sends `CTO ASSIGN <lane>`, a blank line, the sentence, a blank line, then the brief body |

Decisions:

- The two CONCURRENT JOBS copies the brief names (MODE.yaml ~:674 and ~:693) are the
  child prompt and the **auditor** prompt. Both received the sentence, as the brief
  directs. An auditor also commits to lane branches, so the rule applies to it too.
- `assign-spec` reads the sentence from one constant. Test (a) pins the constant equal to
  the MODE.yaml line, so the prompt and the ASSIGN message cannot drift apart.
- The brief record still hashes the brief file bytes only (`brief.sha256`). The sentence is
  prepended to the message, never to the brief. `launch-spec` is unchanged, so its
  create_session prompt still carries the brief byte for byte.
- No generated projection of MODE.yaml exists. `sync_generated_artifacts.py
  --print-generated-prefixes` names none under `governance/cto-mode/`, so there was
  nothing to regenerate.
- The launch-prompt checkers (`projection_mode.check_child_system_prompt`,
  `check_auditor_system_prompt`) accept the new line. It names no send tool, no second
  bootstrap path and no other role's registration.

## Tests

`tests/ops/autonomy/test_cto_mode.py`:

- (a) `test_launch_prompts_start_every_lane_in_a_fresh_worktree[child_system_prompt|auditor_system_prompt]`:
  the sentence is a line of each prompt, directly after CONCURRENT JOBS, and equals
  `cto_mode.LANE_WORKTREE_START`.
- (b) `test_assign_spec_prepends_the_fresh_worktree_sentence`: the message starts with
  `CTO ASSIGN Y\n\n<sentence>\n\n`, carries the sentence once, and ends with the brief.
- (c) `test_assign_spec_brief_sha_excludes_the_worktree_sentence`: `brief.sha256` is the
  sha256 of the brief file bytes.

Results on the lane worktree (base origin/main 33fb926c):

| Suite | Result |
|---|---|
| `tests/ops/autonomy/test_cto_mode.py` | 152 passed |
| `test_swarm_launch_seed_and_budget.py`, every `test_cto_mode_launch_spec_*.py`, every `test_lcto_pec_*.py`, `test_cto_protocol_cp.py`, `test_cto_fix_first*.py`, `test_auditor_launch_record.py`, `test_swarm_role_gate_launch.py`, `test_launch_record_fixture_isolation.py`, `test_cto_reports_to_master.py`, `test_auditor_commission_protocol.py`, `test_cto_mode_read_only_preauth.py`, `test_cto_mode_bounded_replanning.py`, `test_cto_paths_grant.py`, `test_g28_contracts_conformance_v2_rebind.py` | 553 passed |

After the path-form revision, the same two sets re-ran together: 705 passed.

No existing test was changed. The full suite is NOT RUN (gate). It belongs to CI.

Governing coordinates: coding-agent mode ACTIVE,
`l9.projection/coding-agent-execution@1`, bundle @acbd296b0714, authority checkout
`Quantum-L9/.github` @8dfbd788.
