# Phase 1 exit: root governance with and without Program Execution

Lane P1-PROOF of `CG-AUTONOMY-DISENTANGLE-CONVERGE-01`. PE means Program Execution, the folder `environment/program-execution/`. The seams are in [DISPOSITION-LEDGER.tsv](DISPOSITION-LEDGER.tsv).

## Result

Measured on main `0ac0f485fab78a54c514fe1bd0f50cae4fc25604`, unless a line names another commit.

| Proof | Result | In one sentence |
|---|---|---|
| P1-01 boundary | **holds** | The guard passes. The 14 references that root still requires are both groups BLOCKED, with reasons. |
| P1-02 root sessions | **holds in part** | Everything tested works in both states, but `make pr` without PE did not run to its end, and no SessionStart was seen on a host without PE. |
| P1-03 `/lcto` and lanes | **holds in part** | Everything that ran passes in both states. The tests of directed and autonomous admission cannot load without PE; that waits for #2503. |
| P1-04 PE installed | **holds in part** | All PE suites pass. Two package names exist on both sides, and no container was run. |
| P1-05 PE entry points without PE | **holds** | Each refuses in one line, exits nonzero and starts nothing (measured with #2510). |
| P1-06 root CI and manifests | **holds in part** | 18 validators and the publish gate's own tests pass in both states. The root tests that read the whole tree wait for #2503. |
| P1-07 ledger | **OPEN** | Waits for #2503. |

The full root suite without PE: **OPEN**, waits for #2503.

## How the two states were made

**PE present:** the lane's worktree. It is main `0ac0f485` plus this lane's own files: these documents and one test.

**PE absent:** a copy of the same tree in a temporary folder, without `environment/program-execution/` and without the entry `program-execution-autonomy-consumer` in `environment/contracts/autonomy/MANIFEST.yaml`, with its own git repository and Python environment.

**The copy is not complete.** Test files that an auditor wrote are not in it, because the coding-agent binding gate lets no builder copy them. Results without PE therefore cover the files named below, not the whole suite.

In the commands, `PY` is `$HOME/.cursor-governance/.venv/bin/python` and `T` is `tests/ops/autonomy`. Each runs from the root of the tree it tests.

## P1-01: boundary guard

| | Result | Kind |
|---|---|---|
| PE present | Guard and its audit tests pass, as part of the 667 tests in P1-03 | unit test |
| PE absent | The guard's own functions find no new reference. A scratch script called them, because the guard's test file could not be copied | run in a copy |

```bash
$PY -m pytest -q $T/test_root_pe_boundary.py $T/test_root_pe_boundary_audit.py
jq '[.entries[]|select(.class=="required")|(.refs|add)]|add' $T/root_pe_boundary_allowlist.json   # 14
```

| Still `required` | Count | State |
|---|---|---|
| `ops/scripts/run_pr_gate.sh`, PE manifest step | 12 | BLOCKED: the file is frozen for this campaign. It skips the step when PE is absent. |
| `ops/autonomy/operator_merge_instruction.py`, PE decision state | 2 | BLOCKED: it is a permission check, and grant work is excluded from this campaign. |

Open follow-ups from the audit of #2506. None is a failure:

- The definition of `required` still says "branches on its worker or mode by name", which no longer matches the new classes.
- Three entries (75 references) should also name `test_without_the_runner_off_and_status_still_work`.
- The proof for `session_debt.py` is a one-time run, not a committed test.

## P1-02: root sessions

| Check | PE present | PE absent | Kind |
|---|---|---|---|
| Role registration, coding-agent mode, allowed and denied actions, L4, session debt | 180 pass | 180 pass | unit test |
| SessionStart hook tests | pass | pass | unit test |
| `l4_local.py begin`, then `authorize-release` | exit 0, exit 0 | exit 0, exit 0 | run in a worktree; run in a copy |
| Publish gate's own tests | pass | 256 pass | unit test |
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

With PE present the run is from the lane's commit `4a88c7ed6` (main `8da9b974`). Without PE it is from an earlier copy: `f63fa3276` plus the plan hook of #2493.

- **Ran without failure:** preflight, governance validators, pre-commit writers, ruff, generated files, local-activation heal. The PE manifest step ran and skipped, as it should.
- **Stopped by:** the overlap check. It needs a GitHub origin and the copy had none. Its override is for a human and was not used.
- **NOT RUN inside `make pr` without PE:** pre-commit readers, uv lock, pytest, root-file protection, skill activation, projection, wiring, security.

**Known limit.** A clone with a GitHub origin was made at `c5dc9e88`. The binding gate refused to uninstall PE in it, because the PE folder holds tests that an auditor wrote and no builder may delete those, even in a scratch clone. The step was not tried another way or given to another agent.

Separate evidence, which does not replace the missing steps: the pytest groups on this page ran without PE on their own.

## P1-03: `/lcto`, commissioning, lanes and State

| Check | PE present | PE absent | Kind |
|---|---|---|---|
| Launch-spec for a coding agent, an auditor and a CTO | pass | pass: `test_without_the_runner_lcto_and_its_launches_are_unchanged` builds its own tree without PE and compares the output | unit test |
| Commissioning, lane graph, qualification, State against test doubles | pass | 262 pass | unit test |
| Session State and campaign commands against test doubles | pass | 163 pass | unit test |
| Directed and autonomous admission, `test_cto_lane_admission.py` | pass | **OPEN**: the file loads a PE module at import; waits for #2503 | unit test |

With PE present, these groups and the boundary guard are one run: 667 pass. Live State was not used.

```bash
$PY -m pytest -q $T/test_cto_lane_ownership.py $T/test_cto_lane_qualification.py $T/test_lane_graph.py \
  $T/test_lane_graph_r13_sequencing.py $T/test_w1_commissioning.py $T/test_cto_state_backend.py \
  $T/test_cto_state_contract.py $T/test_cto_mode_bounded_replanning.py $T/test_cto_mode_campaign_binding.py \
  $T/test_cto_mode_launch_spec_acceptance.py $T/test_cto_mode_launch_spec_placeholders.py \
  $T/test_cto_mode_publish_remediate_on.py
$PY -m pytest -q $T/test_session_state.py $T/test_session_state_campaign.py $T/test_cto_campaign.py
# PE present only:
$PY -m pytest -q $T/test_cto_lane_admission.py $T/test_cto_mode.py $T/test_cto_mode_launch_spec_auditor_role.py
```

## P1-04: PE installed

PE absent does not apply to this proof.

| Check | Result | Kind |
|---|---|---|
| `/lcto-pec` on, launch-spec and refusals; container fill; consumer registry; release receipts | 206 pass | unit test |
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
$PY -m pytest -q $T/test_lcto_pec_mode.py $T/test_lcto_pec_mode_audit.py $T/test_lcto_pec_multi_sub_cto.py \
  $T/test_pec_fill.py $T/test_consumer_registry.py $T/test_l4_gate_writer_rebind.py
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
- **Input check:** it accepts any Markdown file as a "brief", `README.md` included, so exit 0 does not show that a file is a campaign.
- **Live container run:** NOT DONE. It would show that Docker starts, that the DeepSeek route answers, that a worker stays inside its container, and that a campaign publishes from it.

## P1-05: PE entry points without PE

Run in the copy without PE, with `ops/make/program-execution.mk` from main `a19cf6fcfb48` (#2510); the other files are the same at both commits. PE present does not apply: the entry points then work as in P1-04.

| Entry point | Line it prints | Exit |
|---|---|---|
| `make campaign <plan>`, `make campaign-check-input` | `Program Execution is not installed: environment/program-execution is absent; nothing was started` | 2 |
| `make -f ops/make/program-execution.mk` with `pec-container`, `pec-publish` or `pec-retry` | `Program Execution is not installed: its container runner is absent; nothing was started` | 2 |
| Campaign renderer | `REFUSED: Program Execution is not installed, so no campaign was rendered or admitted and the plan file was not changed` | 1 |
| `cto_mode.py launch-spec` and `child-prompt` with `--mode lcto-pec` | `{"mode": "REFUSED", "reason": "LCTO_PEC_RUNNER_UNAVAILABLE: no registered consumer provides 'container-runner'"}` | 4 |
| `cto_campaign.py pec-fill` | `cto_campaign: pec-fill unavailable, nothing launched: optional consumer program-execution-autonomy-consumer: no registered consumer provides 'container-fill'` | 1 |

After these runs the workspace was empty and the copy had no new file. `make` adds its own `Error 2` line.

`campaign-architecture` and `campaign-architecture-check` in the same file refuse the same way (tested in #2510). PE's own maintenance targets there, for example `pe-smoke`, still fail with a raw error without PE. They start no campaign.

`/lcto-pec on` was not run by hand, because it would start a mode in the session that runs it. `test_without_the_runner_each_starting_command_refuses_and_writes_nothing` covers it: that test runs `on` without PE and checks that nothing is written.

```bash
make campaign docs/x.plan.md
make campaign-check-input INTENT=skills/l9-plan/fixtures/plan_campaign.json
make -f ops/make/program-execution.mk pec-container CAMPAIGN=x WS=<empty folder>   # also pec-publish, pec-retry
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
| Root tests that read the whole tree: suite registry, shards, fast selection, make graph | not run in this lane | **OPEN**: waits for #2503 | unit test |
| Root-file protection | runs in `make pr` | NOT RUN: it compares with `origin/main`, which the copy does not have | |

Without PE, five of the 842 failed at first: four looked for release tests that were not in the copy, and one needed the copy's Python environment. Both were supplied, and those files then passed.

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
git diff --quiet bec7bf96 -- ops/scripts/run_pr_gate.sh ops/scripts/open_pr_after_gate.sh; echo $?   # 0
```

The two frozen publish files are unchanged since `bec7bf96`.

## P1-07: ledger

**OPEN: waits for #2503.** The ledger already names, for every seam, its disposition, its tests, its merged pull requests and their revert points. The row for the test suites needs #2503.

No PE file was removed from the repository between `bec7bf96` and `0ac0f485`:

```bash
git diff --diff-filter=D --name-only bec7bf96 -- environment/program-execution   # prints nothing
```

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
| #2503 root suites without PE | **OPEN** | **OPEN** |

Merged in the same campaign, but not a PE seam: #2496 (`c5dc9e883a0f`, revert point `8da9b9743ab0`), #2507 (`b4fd55d9a6a6`, revert point `b59afa3d4b1c`) and #2500 (`0ac0f485fab7`, revert point `b4fd55d9a6a6`).
