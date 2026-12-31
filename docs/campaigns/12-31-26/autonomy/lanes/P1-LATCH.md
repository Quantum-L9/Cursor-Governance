Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-LATCH
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-LATCH: a campaign plan cannot block all plan builds when Program Execution is absent

## CONTEXT
`ops/hooks/plan_kernel_gate.py` sets a latch when a campaign plan is written without its stamp, and the latch refuses plan builds until `skills/l9-plan/scripts/render_campaign_source.py` stamps the plan. Since #2490 that renderer refuses when Program Execution (PE) is not installed. So with PE absent the latch can be set and nothing can clear it, and it can also hold up builds of plans that have nothing to do with PE. The auditor of #2490 and its builder both reported this.

This hook is live in every session. Keep the change small.

## WRITE PATHS
- `ops/hooks/plan_kernel_gate.py`
- its existing tests: `tests/skills/test_l9_plan_campaign_source.py`, `tests/skills/l9_plan_simple/test_plan_pipeline.py`, and the hook's own `_self_test`
- one new test file under `tests/ops/hooks/` only if the existing files do not fit
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P1-LATCH.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-LATCH.md`. First reproduce the problem in a temporary copy without PE and record what is blocked.

- With PE absent, a campaign plan that lacks its stamp sets no latch, and a latch that such a plan set earlier no longer refuses builds of other plans.
- With PE absent, running a campaign is still refused, with a reason that says PE is not installed and names no repair command that cannot work.
- A latch set for a simple plan keeps its full effect, with PE present or absent. An unreadable or invalid latch stays set.
- Absence means what `ops/autonomy/consumer_registry.py` (merged in #2485) and the check in #2490 already mean by it. Reuse one of them; do not write a third. A PE that is partly present or broken counts as present, so the latch still applies.
- With PE present, every verdict and message is the same as today.

Acceptance criteria:
- Each rule above is a test. The tests for PE absent run in a temporary copy and fail on the code before this change.
- The existing tests of the hook pass with their assertions unchanged.
- The hook still answers when the registry cannot be loaded, and then it behaves as with PE present.
- The pull request says what a running session will notice.

## NON-GOALS
- How plans are stamped or admitted, the plan kernels, and any other hook. This lane may change this one hook; the limit on hooks below covers all others.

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
