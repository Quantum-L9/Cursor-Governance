Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-REST
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-REST: the last references between root and Program Execution get their true class

## CONTEXT
The first pass of P1-PROOF at 6b399916 found 128 references that the boundary guard still classes `required`. 105 belong to `/lcto-pec`, which P1-MODE (#2499) makes optional. 12 stand in the frozen `run_pr_gate.sh` and 2 in a permission check that reads Program Execution's (PE) decision state; both groups stay and are recorded as BLOCKED by P1-PROOF. The others, and two small defects, have no owner. This lane takes them.

## WRITE PATHS
- `ops/make/program-execution.mk` (target `pec-container` only)
- `environment/contracts/autonomy/MANIFEST.yaml` (the two `consumed_by` lines, 27 and 40)
- `tests/ops/autonomy/root_pe_boundary_allowlist.json` and the ceiling in `tests/ops/autonomy/test_root_pe_boundary.py`, only to move existing entries to a truer class and to lower the ceiling
- the existing tests of these files under `tests/ops/`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P1-REST.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-REST.md`.

1. `make pec-container` with PE absent refuses in one line that says PE is not installed, exits nonzero and starts nothing, before it looks for anything else. Its sister targets already do this; use the same way.
2. `consumed_by` in the autonomy manifest names PE as a reader of two contracts. Decide by what reads the field: if nothing does, it is documentation and may stay, with its class recorded; if a validator or a tool does, a manifest without the consumer entry must not name it. Say which, with file and line.
3. References that only recognise a PE worker or a campaign command, and work without PE: `session_start_claude_governance.sh` in both copies (6), `ops/autonomy/capability_evidence.py` (2), `ops/hooks/plan_kernel_gate.py` (1). P1-MODE tested the first two with PE absent; #2493 tested the third. Root does not need PE there, so `required` is the wrong class. Move each to the class that is true, with the proof named in its reason. Do not edit these files; `capability_evidence.py` came from the operator's own session.
4. The `/lcto-pec` references: after #2499 every start of the mode refuses honestly without PE, and the restrictions on a session that holds its receipt work without PE. Check that for each group, then move it to the class that is true. A reference that root still cannot do without stays `required`; name it.
5. Lower the ceiling to what is left. Nothing is added to the allowlist, no count goes up in total, and no entry gets wider.

Acceptance criteria:
- For every group that changes class there is a test or a run with PE absent that shows root working or refusing honestly; give its name in the reason.
- The total number of allowed references is the same or lower, and the scanner is unchanged.
- A planted new `required` reference still fails the ceiling, and a planted new reference of any kind still fails the guard.

If auto mode or a gate refuses an edit of the allowlist, leave it, do not try another form, and write a CTO-BLOCKER with the exact change. Finish items 1 and 2 in any case.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The audit is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26`; do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 1 LANE
- Not yours to change: grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, and the boundary guard and its allowlist, which lane P1-GUARD (#2481) owns. When #2481 has merged, merge main into your branch and check that your change passes the guard.
- No new framework, registry, startup check, decision engine or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout.
- Failing tests are evidence. Never skip, weaken or delete one to get green.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Findings recorded by this lane

## `consumed_by` in the autonomy manifest (item 2)

Documentation; both lines stay. No code, script or test in the repository reads the field: a search for `consumed_by` finds only the two contract manifests that declare it. The three readers of this manifest use other keys: `ops/autonomy/consumer_registry.py:131-145` (`artifact_id`, `provides`, `generates`), `ops/scripts/validate_autonomy_contracts.py:125-196`, and the tests of both. With the consumer entry and the Program Execution folder removed in a temporary copy and both lines left in, `validate_autonomy_contracts.py` passes. Both references were already `optional-registered`; the allowlist reason now says so.

## References that only recognise a worker or a campaign command (item 3)

All nine move from `required` to `optional-registered`, whose definition covers "a filter or label that then changes nothing". None of the four files was edited.

| Reference | Evidence with Program Execution absent |
|---|---|
| `session_start_claude_governance.sh`, both copies, worktree path | `test_without_the_runner_session_start_still_leaves_a_worker_alone` (P1-MODE, #2499) |
| `session_start_claude_governance.sh`, both copies, `L9_PE_WORKER` and `L9_PROGRAM_TASK_ID` | Run below |
| `ops/autonomy/capability_evidence.py`, both variables | Run below; the path rule by `test_without_the_runner_capability_evidence_still_knows_a_worker` (P1-MODE, #2499) |
| `ops/hooks/plan_kernel_gate.py`, `run_campaign` | `test_a_campaign_is_refused_without_naming_a_repair` and `test_an_earlier_campaign_latch_frees_other_plans_until_the_consumer_returns` (P1-LATCH, #2493) |

The run: a temporary copy holding `ops/autonomy`, `ops/config`, `governance`, the autonomy manifest and both hook copies, with no Program Execution folder, its own `HOME`, and a workspace whose path marks no worker.

| Set | Both hook copies | `is_pe_worker` |
|---|---|---|
| `L9_PE_WORKER=1` | exit 0, "PE worker isolate: SessionStart bootstrap skipped", nothing written | True |
| `L9_PROGRAM_TASK_ID=TASK-001` | the same | True |
| neither | not run: that is the full bootstrap | False |

## The `/lcto-pec` references (item 4)

All 105 move from `required` to `optional-registered`. Root needs Program Execution for none of them: the mode's Program Execution paths are compared with its contract as text and never opened, and the restriction a receipt carries is root's own.

| Group | References | Evidence with Program Execution absent |
|---|---|---|
| `governance/cto-mode/MODE.yaml` | 9 | `test_without_the_runner_lcto_and_its_launches_are_unchanged`, `test_without_program_execution_root_works_and_says_what_is_missing` |
| `governance/lcto-pec-mode/MODE.yaml` | 55 | `test_without_the_runner_each_starting_command_refuses_and_writes_nothing` |
| `ops/autonomy/cto_mode.py` | 24 | the same, `test_without_the_runner_a_receipt_holder_keeps_every_restriction`, `test_without_the_runner_off_and_status_still_work` |
| `ops/autonomy/swarm_role_gate.py` | 8 | `test_without_the_runner_the_role_gate_decides_the_same` |
| `ops/autonomy/session_debt.py` | 8 | `test_lcto_pec_session_gets_the_cto_protocol_brief`, run in a copy (below) |
| `ops/autonomy/session_role.py` | 1 | the same test, whose mode comes from `session_role.cto_session_mode` |

The copy: the tracked tree of this branch with main at `7086109d` merged, without the Program Execution folder and its manifest entry. `test_session_debt.py` and `test_session_role.py` pass there, 75 tests.

## What stays `required` (item 5)

Fourteen references, and the ceiling is 14: twelve in `ops/scripts/run_pr_gate.sh`, two in `ops/autonomy/operator_merge_instruction.py`. P1-PROOF records both as BLOCKED.
