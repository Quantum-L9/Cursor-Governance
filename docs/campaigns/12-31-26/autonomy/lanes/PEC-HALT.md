Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: PEC-HALT
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 8d8153f4535f7b1a48cb37b550008f7c63896dc81d3253c3cc71ce0cb8c18263

# PEC-HALT: `pec halt` stops a campaign, with no setting needed

## CONTEXT
The operator approved this change on 2027-01-01. `pec halt` is the one stop of a Program Execution campaign. After this lane it runs directly, and a halted campaign gives its tasks no further actions until it is resumed.

## WRITE PATHS
- `environment/program-execution/core/program-execution-controller-template/scripts/pec/cli.py` and `controller.py`
- `environment/program-execution/integrations/autonomy-control-plane/program_authority.py` and `grant.py`
- `environment/program-execution/core/program-execution-controller-template/references/AUTONOMY_BRIDGE.md`: how to stop and resume
- tests of these parts, and `CHANGELOG.md` under `[Unreleased]`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/PEC-HALT.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/PEC-HALT.md`, with the `Brief-SHA256:` line in its header.

1. `pec halt` runs without any environment variable. Every other command of the campaign entrance keeps its present guard, `resume` and `start` included.
2. While a campaign is halted: no new claim, no new grant and no renewal of an existing one, and every action that a running task asks for is refused with a reason that names the halt. The check reads the Controller's own record, at the place where every action is authorised already. No second flag, file or switch. If that record cannot be read, the action is refused.
3. `pec resume` gives back exactly what the halt took: a task whose lease is still valid goes on, one whose lease expired goes the normal way.
4. Halting one campaign does not touch another campaign, root's runtime used by others, or a root session. Root work needs nothing from Program Execution.
5. AUTONOMY_BRIDGE.md describes stopping and resuming as the code does it, including that a process a worker has already started ends on its own or is ended by the operator. The fields `kill_switch_file` and `operator_action` stay; name in your transcript everything that would have to change to remove them.

Acceptance criteria:
- Tests that fail on the main this branch starts from: halt without a variable; a running task's next write and next grant are refused after the halt.
- Tests that pass before and after: resume and start keep the guard; a second campaign in the same root goes on; a root session's hooks and tools give the same answers with and without a halted campaign; root tests pass in a copy without Program Execution.
- One run from start to end on a made-up campaign in a temporary folder, offline: work, halt, refused, resume, work.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- This repository is public. A finding that one of our own controls does less than it promises goes to me in your transcript only: never into a file, commit, test, pull request or comment, and not as a hint.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.

# Amendment to the brief above: [AD-A37]

`environment/program-execution/scripts/run_campaign.py` joins the write paths, only for `_grant_root_authority`: a grant that is refused because of the halt stops the runner with a message and does not fail the task. Every other refusal keeps its path. `Brief-SHA256` covers the brief without this section.
