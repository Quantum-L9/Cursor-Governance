Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-DOCTRINE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 1cdfc012350d819403cc17302ed8dde5abf11f8cc162c1fa3d54a6fe08d37a59

# P2-DOCTRINE: texts about autonomy that no longer match the law or the code

## CONTEXT
Phase 2 of the campaign, exit P2-06 and the doctrine half of P2-08. Phase 1 is closed (#2516, main 0a7d18fb). Known:
- Several texts still name `cursor-governance-operating-plane@2`, while the bound bundle is `@3`: `commands/README.md:16`, `commands/auditor.md:12`, `commands/coding-agent.md:12`, `commands/start-session.md:19`, the README files of the Claude Code and Cursor adapters, and comments in the two copies of `session_start_claude_governance.sh`.
- `tests/ops/autonomy/root_pe_boundary_allowlist.json`: the definition of `required` still says "branches on its worker or mode by name", which contradicts the classes since #2506. Three of its entries (75 references) should also name `test_without_the_runner_off_and_status_still_work`.
- The proof that `ops/autonomy/session_debt.py` works without Program Execution is a one-time run, not a committed test.

## WRITE PATHS
- the texts named above, and others of the same kind that you find
- the description and `reason` texts in `tests/ops/autonomy/root_pe_boundary_allowlist.json`; entries or counts that the guard itself reports as no longer needed (it names `test_lcto_pec_mode.py`) may be removed or lowered; nothing is added, raised or reclassified
- not `commands/lcto.md` and `ops/autonomy/cto_campaign.py`: another CTO is changing them (#2511). List what you find there and leave it
- one small test for `session_debt.py` under `tests/ops/autonomy/`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P2-DOCTRINE.md` (this spec, and the list)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-DOCTRINE.md`, with the `Brief-SHA256:` line in its header.

- Search the active texts (`rules/`, `commands/`, `skills/`, `governance/`, README files, comments in hooks) for statements about autonomy, escalation, continuation, replanning, publication and merging that contradict a later dated section of `CANONICAL_LAW.md` or `AGENTS.md`, `ops/config/merge-authority.json` as shipped, or what the gate does. List each with file, line, the law or code that is right, and what you did.
- Correct only texts that are plainly out of date. Where two sources of law contradict each other, or a correction would change what an agent may do, change nothing and report it as a CTO-QUESTION with your recommendation.
- Dated records stay as they are: old campaign documents, receipts, and superseded law that the later section already names.
- If auto mode refuses an edit to the allowlist file, stop there and tell me; do not look for another way.
- Reserved actions: name the existing tests that show that a merge, a force push, a deploy and a secret still need what the law asks for today, and that the operator's emergency override is unchanged. Run them. Change none of them.

Acceptance criteria:
- No behaviour changes: the diff holds texts, comments and one test. Show how you checked that for the two hook copies, which must stay identical to each other.
- The new test fails when `session_debt.py` is made to need Program Execution.
- The list names every contradiction found, also the ones you did not change.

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

---

# Record of this lane

Line numbers are those of main `0a7d18fb`. "Law" is `CANONICAL_LAW.md` unless another file is named.

## How the search was done

Tracked files under `rules/`, `commands/`, `skills/`, `governance/`, `kernels/`, `hooks/`, `ops/`, `environment/`, `autonomy/`, the root documents and the undated files in `docs/` were searched for eleven groups of terms: the operating plane version, kernels before publishing, `pr-check`, stacking, merge authorization, who may invoke Program Execution, campaign bases, asking before a push, raw publication, scope of a remediation, session-start and session-end sync, and autonomy, replanning and escalation. Each hit that could contradict the law was read in context. Not searched line by line: `kernels/L9 Coding Control Plane/`, archives, and the content of old campaigns.

## Corrected: plainly out of date

| Where | What it said | What is right |
|---|---|---|
| `commands/README.md:16`, `commands/auditor.md:12`, `commands/coding-agent.md:12`, `commands/start-session.md:19` and `:83`, `environment/agents/adapters/claude-code/README.md:59`, `environment/agents/adapters/cursor/README.md:25`, `ops/autonomy/README.md:26`, `ops/hooks/README.md:25`, `ops/autonomy/host_binding.py:14` (docstring), `ops/hooks/session_start_bootstrap.sh:637` and both copies of `session_start_claude_governance.sh:1065` (comments), `rules/45-pre-action-verification.mdc:84` | operating plane `@2`; rule 45 also an old bundle revision | `@3`: `governance/authority-bindings/operating-plane-v2.yaml` |
| `environment/agents/adapters/ADAPTER_CONTRACT.md:52-74` | `local_execution_gate.py` denies every raw `git push`, `gh pr create` and `gh pr edit`; startup feeds the gate a raw `git push` | §6.2.4, §6.2.8, §6.2.24: only a first publication is denied, by `first_publication_gate.py`; `ops/scripts/bootstrap_agent_environment.sh` probes `make push` |
| `environment/agents/adapters/generic/README.md:71` | raw `git push` is prohibited | the same |
| `INVARIANTS.md:20` | a raw first publication is not a hook denial | §6.2.8 |
| `INVARIANTS.md:29` | `make pr` with remediation on is the finish | law of 2026-12-06, item 4: `authorize-release`, then `PR_REMEDIATE=0 make pr`; rule 48 for swarm children |
| `skills/l9-code-maintenance/SKILL.md:67`, `skills/l9-incident-response/references/rollback-playbook.md:60` | publish with `make push` | §6.2.4: denied at every phase |
| `skills/l9-git-work-preserve/references/harvest-workflow.md:69` | kernels and `make precommit-repo` come before `make pr` | AGENTS.md 2026-08-29 (one finish) and 2026-10-06 (no kernel in publication) |
| `rules/06-governance-ssot-paths.mdc:35`, `ops/scripts/resolve_governance_paths.sh:7`, `ops/scripts/governance_sync.sh:5`, `ops/scripts/backup_to_github.sh:3` | session start syncs or swaps the clone | law of 2026-12-06, item 4: catch-up only through `/ff` |
| `README.md:131`, `commands/governance-backup.md:59` | session end runs the backup | §5.1 (2026-09-13) |
| `rules/75-bounded-session-autonomy.mdc:25` | a Claude runtime under the Claude adapter | AGENTS.md 2026-10-06 item 5: root `autonomy/` |
| `skills/l9-bounded-autonomy/SKILL.md:28`, `environment/agents/PEER_EXECUTION.md:72`, `environment/agents/cursor-subagents/README.md:47` | only the operator invokes Program Execution | law of 2026-12-08 (`PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1`) |
| `skills/l9-bounded-autonomy/SKILL.md:35`, `:63`, `:68`, its `references/doctrine-map.md:20`, `:48` and `references/join-and-merge-gate.md:3`, `:31` | a merge always needs a human authorization per head | §6.2.16: checked only in `strict`; `ops/config/merge-authority.json` ships `disabled`. One note at the top of each page; the strict text stays |
| `docs/CLAUDE_SURFACE_PARITY.md:34`, `skills/l9-issue-remediation/references/handoff-to-pr-remediation.md:81`, `skills/AUTONOMY_MANIFEST.yaml:100`, `skills/l9-pr-remediation/expertise_model.yaml:25` and its line in `skill_intelligence_report.yaml`, `environment/agents/adapters/claude-code/web/environment.env.example:120`, `ops/autonomy/surface_profile.yaml:24`, `:562`, `:610` | the same | the same |
| `docs/CLAUDE_SURFACE_PARITY.md:32` | this adapter still runs tree kernels in `make pr` | AGENTS.md 2026-10-06 |
| `ops/autonomy/surface_profile.yaml:12` (comment) | Cursor asks before it publishes | law of 2026-12-06, item 4 |
| `ops/autonomy/surface_profile.yaml:596` | L4 denies `git push` and `gh pr create` until release | §6.2.4, §6.2.8 |
| `skills/l9-pr-remediation/`: `expertise_model.yaml:11`, `:18`, `:26`, `skill_intelligence_report.yaml` (two lines), `references/merge-advise.md:119`, `:175`, `references/signal-ingestion.md:84`, `:132`, `references/validation-gates.md:42`, `:49`, `references/remediation-plan.md:99`, `:151`, `references/fix-engine.md:37` | a fix outside the PR's files goes to a stacked PR, or is deferred | §6.2.24 item 1: it lands on the same PR unless it conflicts with another open PR |
| `skills/l9-pr-remediation/expertise_model.yaml:32` and its line in `skill_intelligence_report.yaml` | never edit workflows or actions | §6.2.24 item 2 |
| `skills/l9-pr-remediation/agents/meta.yaml:6` | `make precommit-repo`, then a stacked `make pr` | §6.2.24; AGENTS.md 2026-08-29 |
| `skills/l9-pr-remediation/references/converge-laws.md:98`, `defaults-and-failures.md:62`, `run-contract.md:46`, `validation-gates.md:43` | `make improve` runs kernels | `ops/scripts/run_improve.sh`: L4 `begin` and `authorize-release` only |
| `environment/agents/adapters/claude-code/web/environment.env.example:131` | Cursor keeps 4/2 lane defaults | AGENTS.md 2026-09-10 |

Generated copies follow from their own generators: `environment/generated/llm-rules/`, `rules/RULES-MANIFEST.*` and both `skill-registry.json`.

## Not changed: a decision is needed

| | Where | Contradiction | Recommendation |
|---|---|---|---|
| Q1 | `skills/AUTONOMY_MANIFEST.yaml:278` (route note for `/l9-pr-remediation`) | It gives the strict merge rules as current (§6.2.16). The note is injected into Claude sessions, and `test_claude_preservation_contract.py` attests it as behaviour: changing it needs a new baseline | Say in its first sentence that the authorization text is for strict mode, and re-attest with `claude_projection_snapshot.py --write-baseline` |
| Q2 | AGENTS.md 2026-08-28 (`/l9-pr-remediation` publish is not `make pr`), `ops/autonomy/surface_profile.yaml:421` and `:566`, `skills/AUTONOMY_MANIFEST.yaml:100` and `:279` against `skills/l9-pr-remediation/references/converge-laws.md:89-100` and `:113` | The law publishes a remediation with `make precommit-repo` and `git push`; the skill publishes with `make pr` and forbids the first command. The gates allow both | A dated AGENTS.md section that names `make pr`, then align the two texts |
| Q3 | `skills/l9-bounded-autonomy/SKILL.md:34`, its `references/doctrine-map.md:49`, `commands/gmp.md:174` | At most 4 tasks, 2 of them writing. AGENTS.md 2026-09-10 forbids that cap and sets 480 and 128 | Name the execution profile instead of a number. It raises what an agent may launch, so it is not a text correction |
| Q4 | `skills/l9-pipeline-orchestrator/SKILL.md:52-71`, `README.md:30-97`, `branch_protection.example.yaml:24` | The pack turns on GitHub auto-merge and calls a merge tool. §6.2.17 item 2 denies auto-merge without a merge queue and names `stack_safe_merge.py` as the enqueue route; `merge_gate.py` refuses it | Mark that part unavailable, or move it to `stack_safe_merge.py` |
| Q5 | `skills/l9-repository-renovation/SKILL.md:59` and `references/authority-and-scope.md:34`, `skills/l9-e2e-blocker-resolution/SKILL.md:55`, `skills/l9-structured-reasoning/references/capability-adapters.md:27`, `skills/l9-bounded-autonomy/references/campaign-authorization-packet.md:36` | Each asks for its own approval of a commit or a push. The 2026-12-06 finish and AGENTS.md 2026-12-10 ask for none on authorized work | Decide per pack: keep it as a deliberate limit, and say so, or drop it |
| Q6 | AGENTS.md §4.1 ("else wait"), `skills/l9-git-work-preserve/references/harvest-workflow.md:72` ("or wait") against `INVARIANTS.md:98`, `rules/07-max-velocity-research.mdc:44` and `rules/53-pr-overlap-guardrail.mdc:84` | Whether waiting for another pull request is allowed on an overlap | A dated AGENTS.md section that drops "else wait" |

## Not changed: reported only

- `commands/lcto.md:219` and `governance/cto-mode/MODE.yaml:633` predate the merge switch of §6.2.16. Another CTO is changing the command (#2511), and the contract must stay equal to it.
- `commands/lcto.md:461` is superseded in the same file at `:546`. `ops/autonomy/cto_campaign.py` holds no contradiction.
- `environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml:55` has the value `stage: manual`; the stage in force is `registered`. It is a value, not a comment.
- `environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml:46-55` names the strict merge rule. It is Program Execution's own policy file.
- `kernels/Diagnose First Kernel.md:208-374` asks for approval of every medium-risk plan; §11.1 already says when an accepted plan is that approval.
- `Repo.mk:40` says `make improve IMPROVE_RECORD=1` records kernel results; it authorizes the release. The file is append-only.
- `ops/scripts/check_governance_wiring.sh:362` prints "sessionEnd governance backup hook"; the hook only parks files. The line is program output.
- `docs/DEGRADED_MODE_CONTRACT.md:50` is a dated row that the same file corrects at `:660`.
- `skills/l9-plan-simple` stacks by default. AGENTS.md 2026-09-19 names that as a deliberate choice, so it is no contradiction.

## The boundary allowlist

Texts only: the class `required` no longer says "branches on its worker or mode by name", and the three `/lcto-pec` entries (55, 1 and 19 references) also name `test_without_the_runner_off_and_status_still_work`. Two maxima for `test_lcto_pec_mode.py` fall to what the guard counts: 8 to 7, and 38 to 36. Nothing was added, raised or reclassified.

## The new test

`test_session_debt.py::test_the_gate_and_the_briefs_need_only_roots_own_files` runs the gate and the CTO brief from a temporary copy of `ops/autonomy`, `ops/config`, `ops/memory` and `governance`. In a scratch clone with Program Execution present, `session_debt.py` was changed to read one of its files, to ask the consumer registry for its runner, and to require its folder. Each time only this test of the file failed; unchanged, all 52 pass.

## Only text changed

Each changed file was compared with main: shell files without their comment lines and `host_binding.py` without its docstrings are equal, and the only values that differ in YAML and JSON are prose, digests and the two maxima above. The two copies of `session_start_claude_governance.sh` are byte-identical.

## Reserved actions

None of these tests was changed. All pass on this branch: 1,224 tests in the files below, `tests/ops/autonomy/` where no folder is given.

| Action | Tests |
|---|---|
| Merge | `test_merge_authority_switch.py` (`test_shipped_switch_is_disabled`, `test_disabled_merge_still_refuses_a_moved_head`, `test_disabled_gate_denies_auto_merge_without_the_breakglass`, `test_disabled_gate_still_denies_the_never_waive_set`), `test_merge_gate_swarm_child.py` (`test_a_swarm_child_is_denied_every_merge_transport`), `test_dotgithub_protected_paths.py` |
| First publication | `test_gate_effect.py`, `test_publish_path_gate.py`, `test_conflict_free_expansion.py` |
| Force push | `test_git_guardrails.py` (`test_t019_force_with_lease_on_protected_branch_denied`, `test_t020_force_push_to_normal_remote_branch_denied`), `test_merge_gate.py` (`test_hard_reset_and_admin_merge_stay_never_waived`) |
| Release and deploy | `tests/skills/l9_release_publication/test_release_publication.py` (`test_dispatch_is_authorized_and_approvals_are_human_steps`, `test_the_skill_never_touches_a_host_or_requests_a_deploy_itself`), `test_queue_train.py` (`test_a_merge_that_starts_a_release_is_left_to_the_operator`), `test_merge_release_dispatch.py` |
| Secrets | `tests/ops/secrets/`: `test_capability_bind.py` (`test_check_cli_prints_source_never_value`, `test_bind_refuses_bootstrap_names`), `test_capability_exec.py`, `test_vault_access.py`, `test_operator_only_iam.py` |
| The operator's emergency override | `test_merge_gate.py` (`test_breakglass_allows_merge`, `test_env_authorization_never_waives_admin_merge`), `test_breakglass_receipt.py`, `test_dotgithub_protected_paths.py` (`test_the_session_breakglass_does_not_waive_the_rule`) |
