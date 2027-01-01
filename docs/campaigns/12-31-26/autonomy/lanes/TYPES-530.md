Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TYPES-530
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 19c90501745d82d6ac18905ae759bb7b902c200cd0b69babaa8574113311327e

# TYPES-530: the whole-tree type check is back under its ceiling

## CONTEXT
A release of this repository is planned for 2027-01-01 at 07:00Z, and no check may be red before it. The nightly "Lint and Type Check" fails at the mypy step: `ops/scripts/run_mypy_tree.py` counts 2865 errors on main bc7441e3, and the ceiling in `ops/config/mypy-error-ceiling.json` is 2809, taken at 904b5d5a. After this lane the same builder prepares the release itself.

## WRITE PATHS
- the files whose errors are new since 904b5d5a: type annotations and the smallest code change that makes the type true
- `ops/config/mypy-error-ceiling.json`: only to lower it to the count you reach
- `docs/campaigns/12-31-26/autonomy/lanes/TYPES-530.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/TYPES-530.md`, with the `Brief-SHA256:` line in its header.

1. Compare the errors per file at 904b5d5a and at current main. Repair enough of the new ones to get to 2809 or below, with a margin of at least 20, because other pull requests merge tonight.
2. Repair the type, not the message: no new `type: ignore`, no `Any` to silence an error, no excluded file, no raised ceiling.
3. Files that an open pull request changes stay out: look at the open pull requests first. Test files count like any other.

Acceptance criteria:
- The count before and after, per file, with the command.
- No behaviour changes; the tests of every file you touch pass.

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
