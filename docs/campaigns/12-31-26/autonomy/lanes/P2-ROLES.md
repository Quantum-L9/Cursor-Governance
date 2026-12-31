Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-ROLES
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 5234f38dcdf33ddfe873dc8aabaf329dbdcd91a77bd9e1ce5bdc7587207e33ae

# P2-ROLES: every role uses the shared autonomy rules, and shows it in what it does

## CONTEXT
Phase 2 of the campaign, exits P2-01, P2-05 and P2-07. The rules are L9-AUTONOMY-001, -002 and -003, owned by Quantum-L9/.github. At main 0ac0f485 they are in three bundles: `generated/governance/operating_plane_v2` (bound by SessionStart for every session), `autonomy` and `architecture_intelligence`. Only CTO mode binds `autonomy@1` itself; the other modes name the operating plane as the separate default. `AGENTS.md` "Bounded decision autonomy (2026-12-10)" tells every agent to apply them. So the likely answer is that no new binding is needed. Find out whether that is true in practice.

## WRITE PATHS
- tests under `tests/ops/autonomy/` for the roles
- `commands/*.md` and `governance/*-mode/MODE.yaml`, except `cto-mode` and `lcto-pec-mode`, only where you prove that a role does not get the rules or contradicts them
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P2-ROLES.md` (this spec, and the table)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-ROLES.md`, with the `Brief-SHA256:` line in its header.

- For each role (CTO, Planner, Architect, Meta-planner, Coding Agent, Auditor) follow the real path from session start to what the agent reads: what loads the rules, whether it works without Program Execution, and what a session sees when it does not. Give file and line.
- Then test behaviour, not loading. For each role use the existing decision points in code: a determined decision goes on without a new approval, an unblocked lane goes on while another is blocked, and only the smallest open material decision is escalated. Name the existing test, or add a small one where a gap is proven. Where a role's behaviour is only instruction text for a model and no code decides, say so. Do not write a test that only proves that a text contains a phrase, and do not present one as proof of behaviour.
- Role limits: a coding agent does its scoped change; an auditor can give a verdict and cannot change the product; a CTO gets no specialist authority by assigning work. Name the existing test for each, positive and negative. Change no permission check. If one is missing or wrong, report it.
- If a role lacks the rules, bind the existing bundle in the way CTO mode does. Copy no rule text into a mode and edit no bundle by hand.

Acceptance criteria:
- One table: role, how the rules reach it, with and without Program Execution, behaviour proof, limit proof, and an honest "instruction only" or UNKNOWN where that is the truth.
- Every new test fails when the fault it is there for is planted; show which.
- No new startup step, gate, receipt, scheduler or lease.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Findings recorded by this lane

Read at main `0a7d18fb`. "The rules" are L9-AUTONOMY-001, -002 and -003.

**Result.** No role needs a new binding, and no mode or command file was changed. Every role gets the rules on the same two paths, with and without Program Execution. One test was missing and was added. Two auditor limits are weaker in code than in text; they are reported below, not changed.

## How the rules reach a session

| Path | Where | What it gives |
|---|---|---|
| Always-loaded rule | `rules/09-execute-as-instructed.mdc:41-54` (`alwaysApply: true`), projected to `environment/generated/llm-rules/`, mounted at `~/.claude/rules` by `ops/scripts/reconcile_llm_rule_adapters.py` | In the model's context at every start. It says what to do in one paragraph, names the three ids and gives the command that reads their text. |
| SessionStart binding | Claude Code: `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh:1248` and `:1308`. Cursor: `ops/hooks/session_start_bootstrap.sh:668`. Both run `ops/autonomy/host_binding.py`. | One report, BOUND or NOT BOUND, with the read command. It does not print the rules. |
| The rules' text | `ops/scripts/operating_plane_v2_projection.py --mode admitted --source-class invariants --record-id <id>` | The admitted statement, only when the agent runs it. |
| CTO mode only | `governance/cto-mode/MODE.yaml:67`, `ops/autonomy/cto_mode.py` `autonomy_statements` | All three statements, printed in the mode report. |

`AGENTS.md:3173` says the same as `rules/09`, but it is not loaded into a session. The other modes name the operating plane as separate and always on (`separate_from` in each `MODE.yaml`), and their own bound views hold none of the three rules.

**What a session does not see.** Whether an agent then runs the read command is the model's choice; no code checks it. In this lane's own Claude Code session the SessionStart text was 17.1 KB. The host kept a 2 KB preview in context and put the rest in a file, with the BOUND report at line 247 of that file. So in practice `rules/09` is what reached the model, and the binding report did not.

**When it does not work.** Without any authority checkout, the reader answers `UNVERIFIED: CANONICAL_AUTHORITY_CHECKOUT_NOT_AVAILABLE` and releases no text. SessionStart prints "NOT BOUND ... the session continues; cite no operating-plane semantics". All six modes report BLOCKED and name the missing authority. The paragraph in `rules/09` still stands.

**Without Program Execution.** In a temporary copy without its folder and manifest entry, all three rules read CURRENT, the Claude Code and Cursor bindings are BOUND, and all six modes go ACTIVE, the same as in the checkout. The Manus and ChatGPT bindings were not run: UNKNOWN.

## The table

"Reach" is the same for every role: `rules/09` and the SessionStart binding. CTO mode adds the statements themselves. Every test named here also passes in a copy without Program Execution (18 files, 1032 tests).

Three behaviours were looked for: (A) a determined decision goes on without a new approval, (B) an unblocked lane goes on while another is blocked, (C) only the smallest open material decision is escalated.

| Role | With / without Program Execution | Behaviour proof | Limit proof |
|---|---|---|---|
| CTO | Yes / yes | (A) `test_an_assign_is_consumed_once_and_confirmed_from_the_host_result`: an approved item is dispatched with no second approval. (B) `test_graph_reports_owner_state_ready_and_blocked`, `test_item5_frontier_is_derived_item_for_item`, and new: `test_an_open_decision_does_not_hold_an_approved_dispatch_that_needs_none`. (C) The frontier test shows an open decision blocking only the lane bound to it. Whether a question is the smallest one is instruction only. | Assigning work opens no code path: `test_e_cto_writes_only_l9_and_committed_grant_paths`, `test_a_cto_bash_write_outside_its_scope_is_refused`. Positive: `test_a_cto_bash_write_under_l9_is_allowed`. |
| Planner | Yes / yes | (A) `test_with_a_verified_revision_the_named_goal_must_be_a_goal_of_it`: supported work is labelled ADVANCE. (B) `test_without_fetched_evidence_the_lanes_stand_and_dependents_wait_inside_them`. (C) `test_a_material_change_escalates_even_when_everything_else_is_named`: ESCALATE names only the material subjects. The agent states the facts and acts on the label: instruction only. | It cannot admit its own Plan: `test_no_operator_instruction`. Positive: `test_cli_emits_when_every_condition_holds`. |
| Architect | Yes / yes | (A) and (C) in one operation only, comparing alternatives: `test_only_feasible_survivors_are_appraised_and_eliminated_ones_pass_through`. A constraint settles an alternative without a question, and an open answer stays UNKNOWN by name without stopping the rest. (B) and everything else: instruction only. | The same record carries `action_permission: false`. Nothing in code stops an architect session from editing: instruction only. |
| Meta-planner | Yes / yes | Instruction only. No code decides anything for this role. | Its mode is not planner mode (`test_state_is_isolated_from_sibling_modes`), and without that no Plan is admitted (`test_planner_mode_not_active`). Its other limits are contract text. |
| Coding agent | Yes / yes | (A) `test_begin_authorize_allows_push`: a finished tree is released without a human approval; `test_child_with_active_mode_for_this_session_is_allowed`. (B) and (C): instruction only. | Positive: `test_builders_own_test_and_code_stay_writable`. Negative: `test_child_without_mode_is_denied_with_the_fix`, `test_non_auditor_edit_of_auditor_file_is_denied`, `test_a_swarm_child_is_denied_every_merge_transport`. Staying inside the lane's path list is instruction only while editing. |
| Auditor | Yes / yes | (A) `test_pure_merge_of_the_base_carries_the_audited_pass`: a settled verdict is not asked for again. (B) and (C): instruction only. | Verdict: `test_the_verdict_check_accepts_a_pass_and_refuses_a_malformed_verdict`. Product: `test_auditor_writes_only_test_paths`, `test_an_auditor_changing_the_lane_implementation_is_denied`. Two gaps below. |

## Planted faults

Each fault was planted alone in a temporary copy, and the test files named for it were run before and after.

| Fault | Noticed by |
|---|---|
| Any open decision holds every dispatch | No test before this lane (242 passed in ten CTO test files). Now the new test, and only it. |
| An approved item needs a second approval | 11 tests |
| One blocked lane blocks every lane | 5 |
| One open decision blocks every lane in the frontier | 4 |
| Planner: everything escalates / a material change does not | 13 / 4 |
| Planner: one waiting target stops every lane | 3 |
| Architect: an open answer refuses the determined result | 10 |
| Coding agent: the finished tree needs a further approval / active mode may not write | 22 / 9 |
| Auditor: a pure merge needs a new audit / may write product files | 3 / 1 |
| CTO: may write code | 49 |

## Reported, not changed

Both are permission checks, which this lane may not change.

1. **An auditor's shell can write product files.** `Write` and `Edit` are refused outside test paths, but `bash_auditor_decision` (`ops/autonomy/coding_agent_binding_gate.py:2096`) returns early for the auditor role, so `sed -i` on `ops/x.py` is allowed. Such a change stays local: publishing it is refused.
2. **The merge gate does not refuse an auditor as such.** `ops/autonomy/merge_gate.py` refuses a registered swarm child whatever the switch says, and an auditor is not registered as one (`session_role.is_child`). With merge authority `disabled`, as shipped, `stack_safe_merge.py --run` from an auditor session passes this gate. With `strict` it needs a human authorization. The auditor's instructions forbid merging. No test covers it.
