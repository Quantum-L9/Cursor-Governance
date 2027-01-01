Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-WRITERS
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 60727488245b47d696608ccd912b486cfc6b7f07514c224ed9373513cc813ce7

# P2-WRITERS: the Controller's texts agree on how many writers a repository has

## CONTEXT
P2-LIMITS (#2524, main 5a97378e) brought `policy/parallelism.yaml` and `references/AUTONOMY_BRIDGE.md` to what the Controller does: a task has at most one active lease, and tasks of one repository may hold leases at the same time. Other texts of the same Controller use the older wording. This lane brings them in line. Nothing that is enforced changes.

## WRITE PATHS
In `environment/program-execution/core/program-execution-controller-template/` unless another path is given:
- `CONTROLLER.yaml`, `SECURITY.md`, `references/SCHEDULER_AND_LEASES.md`, `policy/autonomy.yaml`, `policy/parallelism.yaml`
- `environment/program-execution/core/validation/validation_checks.jsonl`: only if it is a description and not a record of a past run
- `environment/program-execution/core/tests/test_autonomy_rail.py`: only the lines that state the old wording or value
- other texts of the Controller with the same statement that you find
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P2-WRITERS.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-WRITERS.md`, with the `Brief-SHA256:` line in its header.

1. Search Program Execution and root for every statement on writers per repository. For each: is it about the Controller, about git worktrees and agents (one writer per worktree, which is law and stays), or a dated record (stays)?
2. Correct the statements about the Controller to the wording of `references/AUTONOMY_BRIDGE.md` on main.
3. Values: find for each who reads it. A value that only describes is set to what the text says, or removed if its schema and every reader allow that. A value that code or a validator reads stays, and you report it.
4. A test that only states a value of a policy file follows the value. No test of the Controller's behaviour changes.

Acceptance criteria:
- The list of places with class, old text, new text, and the code line that is right.
- The Controller, pair and manifest validators, the negative fixtures, the core tests and the boundary guard pass, with their numbers.
- The diff changes no check, gate, permission or default.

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
