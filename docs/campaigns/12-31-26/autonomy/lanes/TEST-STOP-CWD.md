Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: TEST-STOP-CWD
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 8d2707f92b81a08a54bb721a1957f728640f4677674f75ca972667eca95d5220

# TEST-STOP-CWD: two small repairs: a test that depends on the folder it runs from, and a list with two removed paths

## CONTEXT
`test_stop_block_shape` gives the Stop hook no working folder, so the hook reads the folder the tests run from. With a publication receipt younger than 15 minutes there, the hook correctly stays silent and the test fails. The host always sends the folder, so the test must too. Second, `filetree.md` lists two paths that RUNTIME-REST removed.

## WRITE PATHS
- `environment/agents/adapters/claude-code/tests/test_capability_utilization_hooks.py`
- `docs/campaigns/12-31-26/autonomy/lanes/TEST-STOP-CWD.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/TEST-STOP-CWD.md`, with the `Brief-SHA256:` line in its header.

1. In `test_stop_block_shape`, the payload gets `"cwd": str(self.home)`, with a short comment why. No assertion changes, and the hook does not change.
2. Look at the other tests of that file for the same gap and repair them the same way, if there are any.

Acceptance criteria:
- From an empty folder with a fresh `.l9/pr/pr-summary.json`, the test file fails before the change and passes after it.
- No other file changes.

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

# Amendment to the brief above

The coordinator struck item 3 and the write path `filetree.md`: a generator owns that list, and it is regenerated separately. `Brief-SHA256` covers the brief as it was issued.
