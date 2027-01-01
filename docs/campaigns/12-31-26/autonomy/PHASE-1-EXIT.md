# Phase 1 exit: root governance with and without Program Execution

Lane P1-PROOF of `CG-AUTONOMY-DISENTANGLE-CONVERGE-01`. PE means Program Execution, the folder `environment/program-execution/`. The seams are in [DISPOSITION-LEDGER.tsv](DISPOSITION-LEDGER.tsv).

## Result

Measured on main `2bb87689881c99318b1e0d4e41d0e222ba183f4b`, unless a line names another commit. Work that later pull requests finished is named with its pull request; compared with main `b4e0e6204afb`.

| Proof | Result | In one sentence |
|---|---|---|
| P1-01 boundary | **holds** | The guard passes. The 14 references that root still requires are both groups BLOCKED, with reasons. |
| P1-02 root sessions | **holds in part** | Everything tested works in both states, but `make pr` without PE did not run to its end, and no SessionStart was seen on a host without PE. |
| P1-03 `/lcto` and lanes | **holds** | Every check passes in both states. Autonomous container fill is a PE feature; without PE it says so and launches nothing. |
| P1-04 PE installed | **holds in part** | All PE suites pass. Missing: no container was run, "no second writer" was checked by reading only, and two package names exist on both sides. |
| P1-05 PE entry points without PE | **holds** | Each refuses in one line, exits nonzero and starts nothing. |
| P1-06 root CI and manifests | **holds in part** | Validators and root CI tests pass without PE. The latest wide run has one failure, the same with PE, and #2560 repairs it. Missing: without PE, root-file protection ran only on an incomplete copy. |
| P1-07 ledger | **holds** | Every seam has a disposition, its proof and its revert point. No PE file was removed. |

**The latest wide run has no failure that depends on PE.** On main `181246691` one test failed in both states; #2560 repairs it. The run was not repeated after that; see [the full suite](#full-root-suite-without-pe).

## How the two states were made

**PE present:** the lane's worktree at `eba9034b0`. It is main `2bb87689` plus this lane's own files: these documents and one test.

**PE absent:** a copy of the same tree in a temporary folder, without `environment/program-execution/` and without the entry `program-execution-autonomy-consumer` in `environment/contracts/autonomy/MANIFEST.yaml`, with its own git repository and Python environment.

**The copy is not complete.** Test files that an auditor wrote are not in it. This lane's results without PE therefore cover the files named below, not the whole suite.

**Auditor 2's copy** has those tests. Where a line cites it, the source is the audit of #2503: the [verdict at `f6ed78f4`](https://github.com/Quantum-L9/Cursor-Governance/pull/2503#issuecomment-8267159463) and the [verdict at `ff3ff23b`](https://github.com/Quantum-L9/Cursor-Governance/pull/2503#issuecomment-8266762426). `f6ed78f4` has the same content as main `2bb87689`. This lane did not repeat those runs.

In the commands, `PY` is `$HOME/.cursor-governance/.venv/bin/python` and `T` is `tests/ops/autonomy`. Each runs from the root of the tree it tests.

## P1-01: boundary guard

| | Result | Kind |
|---|---|---|
| PE present | Guard and its audit tests: 46 pass | unit test |
| PE absent | Pass in auditor 2's run of the whole `tests/ops/autonomy` folder at `f6ed78f4`: 10,844 passed, 99 skipped, none failed. In this lane's copy a scratch script called the guard's functions and found no new reference | unit test; run in a copy |

```bash
$PY -m pytest -q $T/test_root_pe_boundary.py $T/test_root_pe_boundary_audit.py
jq '[.entries[]|select(.class=="required")|(.refs|add)]|add' $T/root_pe_boundary_allowlist.json   # 14
```

| Still `required` | Count | State |
|---|---|---|
| `ops/scripts/run_pr_gate.sh`, PE manifest step | 12 | BLOCKED: the file is frozen for this campaign. It skips the step when PE is absent. |
| `ops/autonomy/operator_merge_instruction.py`, PE decision state | 2 | BLOCKED: it is a permission check, and grant work is excluded from this campaign. |

All references that the allowlist holds, by class, on main `b4e0e6204afb`:

| Class | References |
|---|---|
| `required` | 14 |
| `optional-registered` | 430 |
| `historical-or-test` | 744 |
| `stale` | 4 |
| `invalid` | 4 |

```bash
jq -r '[.entries[]|{c:.class,n:(.max // ([.refs[]]|add))}]|group_by(.c)[]|"\(.[0].c) \(map(.n)|add)"' \
  $T/root_pe_boundary_allowlist.json
```

The three follow-ups from the audit of #2506 are finished with #2522 (merge `a7565cd59bd0`, revert point `0eea37f57b79`):

- The definition of `required` matches the classes.
- The three entries that hold 75 references of `/lcto-pec` also name `test_without_the_runner_off_and_status_still_work`.
- `test_the_gate_and_the_briefs_need_only_roots_own_files` runs `session_debt.py` with root's own files only.

## P1-02: root sessions

| Check | PE present | PE absent | Kind |
|---|---|---|---|
| Role registration, coding-agent mode, allowed and denied actions, L4, session debt | 180 pass | 180 pass | unit test |
| SessionStart hook tests | 69 pass | 69 pass | unit test |
| `l4_local.py begin`, then `authorize-release` | exit 0, exit 0 | exit 0, exit 0 | run in a worktree; run in a copy |
| Publish gate's own tests | 256 pass | 256 pass | unit test |
| `OPEN_PR=0 make pr` | passes, publishes nothing | **did not finish**, see below | run in a worktree; run in a copy |
| SessionStart on a real host | seen several times on 2026-12-31 in the coordinator's session | **none seen** | real host |

```bash
$PY -m pytest -q $T/test_session_role.py $T/test_coding_agent_mode.py $T/test_l4_local.py \
  $T/test_l4_local_pr_state_dir.py $T/test_coding_agent_binding_gate.py $T/test_session_debt.py
$PY -m pytest -q environment/agents/adapters/claude-code/tests/test_hook_exec_failclosed.py \
  environment/agents/adapters/claude-code/tests/test_session_start_partial_emit.py \
  environment/agents/adapters/claude-code/tests/test_session_start_hosted_truth.py
$PY -m pytest -q tests/ops/scripts/test_pr_gate_core_phases.py tests/ops/scripts/test_pr_gate_failure.py \
  tests/ops/scripts/test_pr_gate_surface_scope.py tests/ops/scripts/test_pr_gate_undeterminable_change_set.py \
  tests/ops/scripts/test_pr_gate_pytest_workspace_scope.py tests/ops/scripts/test_open_pr_generated_heal_commit.py \
  $T/test_publish_path_gate.py $T/test_run_pr_gate_expected_red.py
$PY ops/autonomy/l4_local.py begin --contract-id <id>
$PY ops/autonomy/l4_local.py authorize-release
OPEN_PR=0 make pr
```

### `make pr` without PE is a partial result, not a pass

With PE present the run is from the lane's commit `eba9034b0` (main `2bb87689`). Without PE it is from an earlier copy, `f63fa3276` plus the plan hook of #2493, and was not repeated.

- **Ran without failure:** preflight, governance validators, pre-commit writers, ruff, generated files, local-activation heal. The PE manifest step ran and skipped, as it should.
- **Stopped by:** the overlap check. It needs a GitHub origin and the copy had none. Its override is for a human and was not used.
- **NOT RUN inside `make pr` without PE:** pre-commit readers, uv lock, pytest, root-file protection, skill activation, projection, wiring, security.

Separate evidence, which does not replace the missing steps: the pytest groups on this page ran without PE on their own.

## P1-03: `/lcto`, commissioning, lanes and State

| Check | PE present | PE absent | Kind |
|---|---|---|---|
| Launch-spec for a coding agent, an auditor and a CTO | pass | pass: `test_without_the_runner_lcto_and_its_launches_are_unchanged` builds its own tree without PE and compares the output | unit test |
| Launch-spec tests written by auditors, `/lcto` mode | pass | pass in auditor 2's run at `f6ed78f4` | unit test |
| Commissioning, lane graph, qualification, State and campaign commands against test doubles | 425 pass | 425 pass | unit test |
| Directed admission | pass | pass: `test_f2503_1_directed_work_waits_for_a_qualified_dependency`, in auditor 2's run at `f6ed78f4` | unit test |
| Autonomous admission | pass: `test_directed_and_autonomous_work_get_identical_admission` | does not apply: PE does the autonomous fill, so the test is skipped. `pec-fill` says it is unavailable and launches nothing (P1-05) | unit test; run in a copy |

`test_cto_lane_admission.py` runs in both states since #2503; without PE its two tests that need the fill are skipped. Live State was not used.

```bash
$PY -m pytest -q $T/test_cto_lane_ownership.py $T/test_cto_lane_qualification.py $T/test_lane_graph.py \
  $T/test_lane_graph_r13_sequencing.py $T/test_w1_commissioning.py $T/test_cto_state_backend.py \
  $T/test_cto_state_contract.py $T/test_cto_mode_bounded_replanning.py $T/test_cto_mode_campaign_binding.py \
  $T/test_cto_mode_launch_spec_acceptance.py $T/test_cto_mode_launch_spec_placeholders.py \
  $T/test_cto_mode_publish_remediate_on.py $T/test_session_state.py $T/test_session_state_campaign.py \
  $T/test_cto_campaign.py
$PY -m pytest -q $T/test_cto_lane_admission.py
# written by auditors, so not in this lane's copy; 193 pass with PE present:
$PY -m pytest -q $T/test_cto_mode.py $T/test_cto_mode_launch_spec_auditor_role.py \
  $T/test_root_guards_without_consumer_audit.py
```

## P1-04: PE installed

PE absent does not apply to this proof.

| Check | Result | Kind |
|---|---|---|
| `/lcto-pec` on, launch-spec and refusals | 79 pass | unit test |
| Container fill, consumer registry, release receipts, lane admission | 226 pass, in the run listed under P1-06 | unit test |
| PE container, campaign, conformance and hardening suites | 2311 pass, 15 expected failures already marked in those suites | unit test |
| PE adapters, integrations, peer execution, mission, core | 449 pass | unit test |
| PE compiler | 147 pass | unit test |
| PE controller template | 339 pass | unit test |
| PE peer autonomy | 22 pass | unit test |
| PE manifest, controller and pair validators | pass | run in a worktree |
| `make campaign-check-input` on a plan | `SUPPORTED`, exit 0 | run in a worktree |
| `make campaign-check-input` on a completed campaign's source | rejected with its reason, "nothing_executed: true", exit 2 | run in a worktree |

```bash
E=environment/program-execution
$PY -m pytest -q $T/test_lcto_pec_mode.py $T/test_lcto_pec_mode_audit.py $T/test_lcto_pec_multi_sub_cto.py
$PY -m pytest -q -n 2 tests/environment/program-execution tests/environment/program_execution \
  $E/conformance $E/scripts/tests $E/tests
$PY -m pytest -q -n 2 --import-mode=importlib $E/adapters $E/campaigns/scripts $E/core/tests \
  $E/integrations $E/mission/tests $E/peer_execution/tests
$PY -m pytest -q --import-mode=importlib $E/compiler/tests
$PY -m pytest -q -n 2 --import-mode=importlib $E/core/program-execution-controller-template/scripts/tests
(cd $E/peer_execution && $PY -m pytest -q autonomy/tests --import-mode=importlib -o addopts=)
make campaign-check-input INTENT=skills/l9-plan/fixtures/plan_campaign.json
make campaign-check-input INTENT=$E/campaigns/bounded-replanning-v1/CAMPAIGN_SOURCE.yaml
```

- **Package names:** `autonomy` and `scripts` exist both in root and in PE. PE's control-plane code appends its paths instead of putting them first, so root's packages win (`integrations/autonomy-control-plane/grant.py`, `program_authority.py`). The suites pass, but no test aims at this overlap.
- **Second writer:** none was found by reading and searching the source. PE runs root's own autonomy runtime on a database inside its campaign workspace, and no PE code was found that writes root's surface profile. This is static evidence only.
- **Live container run:** NOT DONE. It would show that Docker starts, that the DeepSeek route answers, that a worker stays inside its container, and that a campaign publishes from it.

## P1-05: PE entry points without PE

Run in the copy without PE. PE present does not apply: the entry points then work as in P1-04.

| Entry point | Line it prints | Exit |
|---|---|---|
| `make campaign <plan>`, `make campaign-check-input` | `Program Execution is not installed: environment/program-execution is absent; nothing was started` | 2 |
| `make -f ops/make/program-execution.mk` with `pec-container`, `pec-publish`, `pec-retry`, `campaign-architecture` or `campaign-architecture-check` | `Program Execution is not installed: its container runner is absent; nothing was started` | 2 |
| Campaign renderer | `REFUSED: Program Execution is not installed, so no campaign was rendered or admitted and the plan file was not changed` | 1 |
| `cto_mode.py launch-spec` and `child-prompt` with `--mode lcto-pec` | `{"mode": "REFUSED", "reason": "LCTO_PEC_RUNNER_UNAVAILABLE: no registered consumer provides 'container-runner'"}` | 4 |
| `cto_campaign.py pec-fill` | `cto_campaign: pec-fill unavailable, nothing launched: optional consumer program-execution-autonomy-consumer: no registered consumer provides 'container-fill'` | 1 |

After these runs the workspace was empty. `make` adds its own `Error 2` line.

PE's own maintenance targets in `program-execution.mk`, for example `pe-smoke`, still fail with a raw error without PE. They start no campaign.

`/lcto-pec on` was not run by hand, because it would start a mode in the session that runs it. `test_without_the_runner_each_starting_command_refuses_and_writes_nothing` covers it: that test runs `on` without PE and checks that nothing is written.

```bash
make campaign docs/x.plan.md
make campaign-check-input INTENT=skills/l9-plan/fixtures/plan_campaign.json
make -f ops/make/program-execution.mk pec-container CAMPAIGN=x WS=<empty folder>   # and the other four targets
$PY skills/l9-plan/scripts/render_campaign_source.py skills/l9-plan/fixtures/plan_campaign.json --out <file>
$PY ops/autonomy/cto_mode.py launch-spec --cto-session <this session> --lane-repo acme/lane --model m \
  --role cto --mode lcto-pec --workspace <empty folder>
$PY ops/autonomy/cto_mode.py child-prompt --cto-session <this session> --mode lcto-pec --workspace <empty folder>
$PY ops/autonomy/cto_campaign.py pec-fill --queue <file>
# in an unchanged tree; these tests build their own trees without PE:
$PY -m pytest -q $T/test_lcto_pec_multi_sub_cto.py tests/ops/scripts/test_makefile_capability_graph.py \
  tests/skills/l9_plan/test_not_installed.py
```

## P1-06: root CI, manifests and validators

| Check | PE present | PE absent | Kind |
|---|---|---|---|
| 18 validators, listed below | all exit 0 | all exit 0 | run in a worktree; run in a copy |
| Surface profile, capability evidence, plan skill, hooks, commands, contracts, workflows, publish gate, SessionStart hooks | 842 pass | 842 pass | unit test |
| The root tests #2503 changed for this, group A | 226 pass | 137 pass, 89 skipped | unit test |
| The same, group B, with the plan skill's campaign tests | 192 pass | 150 pass, 38 skipped, 2 fail because the copy is incomplete | unit test |
| Root tests that read the whole tree, group C: suite registry, shards, fast selection, make graph | 145 pass | 132 pass, 4 skipped, 9 fail because the copy is incomplete | unit test |
| Root-file protection | exit 0 | exit 1 with one finding: `.mcp.json` is not in the copy. No finding names PE | run in a worktree; run in a copy |

**The 11 failures in the copy** look for things it does not have: auditor-written tests such as `tests/ops/memory`, files under `reports/`, a GitHub origin, and at least 1,000 Python files. In auditor 2's complete copy the changed test files pass without PE (10,844 and 512 passed at `f6ed78f4`). The unchanged ones are in the earlier wide run, which has no failure there.

**Skipped tests** test PE itself. #2503 marks them `optional_consumer`, and they are skipped only when the PE folder and its manifest entry are both gone.

```bash
for v in autonomy_contracts python_contract surface_profile_authority git_denial_residue \
  governance_contract_surface commands_manifest rules_manifest max_velocity legacy_doctrine_residue \
  memory_egress_boundary precommit_hook_contract workflow_action_pins cto_grants cto_write_effect \
  commit_verification_contract ci_governance_projection generated_allowlist adr_identity; do
  $PY ops/scripts/validate_$v.py >/dev/null 2>&1; echo "$v $?"; done
$PY -m pytest -q $T/test_surface_profile.py $T/test_capability_evidence.py $T/test_operator_merge_instruction.py \
  tests/skills/l9_plan tests/ops/hooks tests/commands tests/contracts tests/github_workflows
$PY -m pytest -q ops/scripts/tests/test_run_skill_self_tests.py \
  ops/scripts/tests/test_validate_governance_contract_surface.py \
  ops/scripts/tests/test_validate_legacy_doctrine_residue.py ops/scripts/tests/test_merge_driver_generated.py
# the publish gate and SessionStart hook commands are under P1-02
S=tests/ops/scripts
# group A
$PY -m pytest -q $T/test_cto_lane_admission.py $T/test_consumer_registry.py $T/test_l4_gate_writer_rebind.py \
  $T/test_autonomy_contracts_validate.py $T/test_publish_authority.py $T/test_regen_refresh.py $T/test_pec_fill.py
# group B
$PY -m pytest -q tests/skills/l9_plan_simple tests/skills/test_l9_plan_campaign_source.py \
  tests/skills/test_l9_plan_simple_embedded.py $S/test_controller_fast_guard.py \
  $S/test_gen_class_pe_template_manifests.py $S/test_optional_consumer_collection.py \
  $S/test_pr_g_pe_manifests_generated.py $S/test_scoped_program_execution_imports.py \
  $S/test_validate_git_denial_residue.py
# group C
$PY -m pytest -q $S/test_fast_selection_nightly_coverage.py $S/test_makefile_capability_graph.py \
  $S/test_required_ci_collects_all_tests.py $S/test_scoped_dedicated_suites.py $S/test_repo_root_shards.py \
  $S/test_every_test_runs_nightly.py $S/test_runner_root_suite_ignores.py $S/test_ci_changed_file_selector.py
$PY ops/scripts/validate_root_file_protection.py   # in the copy: --base HEAD~1
git diff --quiet bec7bf96 -- ops/scripts/run_pr_gate.sh ops/scripts/open_pr_after_gate.sh; echo $?   # 0
```

The two frozen publish files are unchanged since `bec7bf96`, on main `b4e0e6204afb` too.

## P1-07: ledger

This is a check by reading. Every seam in the ledger has a disposition, its tests or the word documentation, its merged pull requests, and their revert points. CUT-04 and one part of CUT-01 are BLOCKED, with the reasons under P1-01.

No PE file was removed from the repository between `bec7bf96` and `2bb87689`, nor up to main `b4e0e6204afb`:

```bash
git diff --diff-filter=D --name-only bec7bf96 -- environment/program-execution   # prints nothing
```

## Full root suite without PE

The latest wide run was made on main `181246691`, in both states:

| State | Passed | Skipped | Failed |
|---|---|---|---|
| PE absent | 18,807 | 186 | 1 |
| PE present | 19,284 | 11 | 1, the same test |

The test is `test_the_hook_with_state_unreachable_exits_0_with_one_line_in_time` in `tests/ops/autonomy/test_session_state.py`. It took a time budget from the environment of the run. #2560 (merge `b4e0e6204afb`, revert point `94d9db5ff8ed`) lets it set the normal budget itself. The latest wide run was not repeated after that.

**Not covered by this run:** `tests/campaigns`, `tests/commands`, `tests/contracts`, `tests/org_policy`, `tests/scripts`, `tests/tools`, and the single test files directly under `tests/`.

Auditor 2's earlier runs without PE, made for #2503:

| Commit | Scope | Passed | Skipped | Failed |
|---|---|---|---|---|
| `f6ed78f4`, the audited head of #2503 | all of `tests/ops/autonomy` and `autonomy/tests` | 10,844 | 99 | 0 |
| `f6ed78f4` | the other changed test files, `tests/environment` and the make tests | 512 | 75 | 0 |
| `ff3ff23b` plus auditor 2's patch | an earlier wide run | 19,106 | 180 | 3 |

The three failures were in `ops/scripts/tests/test_fixture_wrapper_reentry_guard.py` and also happened with PE. Tests left git processes behind. #2513 (merge `246d2d0a6c28`, revert point `bf9d76d314d0`) closes those processes after each test.

## Merged in Phase 1

The revert point is the main commit before the merge.

| Pull request | Merge | Revert point |
|---|---|---|
| #2483 campaign roster | `bbcad6fa1cf7` | `e8ce2f74c9b8` |
| #2490 plan skill | `c184f5e745a0` | `db9d5a2f60fd` |
| #2491 suites, make targets, CI | `514e3c31dce0` | `c184f5e745a0` |
| #2485 container fill | `923a8745623b` | `514e3c31dce0` |
| #2481 boundary guard | `1204421e0886` | `923a8745623b` |
| #2495 manifest generators | `c7a4c816b0f3` | `425d81b3e58a` |
| #2493 plan hook | `6b39991637c3` | `f63fa32761bf` |
| #2499 `/lcto-pec` | `7086109d716e` | `c5dc9e883a0f` |
| #2506 reference classes, `pec-container` | `b59afa3d4b1c` | `bed6e2acb6e1` |
| #2510 `pec-publish` and its sister targets | `a19cf6fcfb48` | `a5736c9ba8ae` |
| #2503 root suites without PE | `2bb87689881c` | `a19cf6fcfb48` |

Merged in the same campaign, but not a PE seam: #2496 (`c5dc9e883a0f`, revert point `8da9b9743ab0`), #2507 (`b4fd55d9a6a6`, revert point `b59afa3d4b1c`) and #2500 (`0ac0f485fab7`, revert point `b4fd55d9a6a6`).

Merged after Phase 1, for follow-ups on this page:

| Pull request | Merge | Revert point |
|---|---|---|
| #2513 no git process left by a test | `246d2d0a6c28` | `bf9d76d314d0` |
| #2522 definition of `required`, allowlist entries, `session_debt.py` test | `a7565cd59bd0` | `0eea37f57b79` |
| #2560 a session-state test sets its own time budget | `b4e0e6204afb` | `94d9db5ff8ed` |

The pull requests that settled rows of the runtime list are named in [RUNTIME-LEDGER.tsv](RUNTIME-LEDGER.tsv).
