Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: PEC-HALT-BATCH
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 72b0b3c01301fb8d77721166e3ad302a256c043b35a31612b3702571730dce25

# PEC-HALT-BATCH: a halt during the preparation of a batch leaves the prepared tasks as they are

## CONTEXT
#2539 lets `pec halt` stop a campaign from any shell. This lane carries the same rule into the loop that prepares several tasks at once.

## WRITE PATHS
- `environment/program-execution/scripts/run_campaign.py`: the batch loop around the preparation of tasks, only for the halt
- its test beside the halt tests, the changelog, and the manifests written by their generators
- `docs/campaigns/12-31-26/autonomy/lanes/PEC-HALT-BATCH.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/PEC-HALT-BATCH.md`, with the `Brief-SHA256:` line in its header.

1. When the halt arrives while a batch is being prepared, the runner stops with the same message as for a single task. Tasks that are already prepared keep lease, grant and attempt count, and go on after `pec resume`.
2. Every other refusal in the loop keeps its present path.

Acceptance criteria:
- A test that fails on the main this branch starts from, and one that shows another refusal in a batch unchanged.
- The complete halt, runner and Controller test folders pass.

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
