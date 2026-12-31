Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUD-RELAY
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 0344a808b66f81e9edc4b4a3378499ac6e323cd69406faedd191fa37c5ea6694

# AUD-RELAY: with two auditors, the check-in names the right one

## CONTEXT
#2488 raised the limit to two auditors per CTO. `relay_due` in `ops/autonomy/cto_campaign.py` still names the first idle auditor for every waiting head. The rule is that a pull request keeps the auditor that first audited it.

## WRITE PATHS
- `ops/autonomy/cto_campaign.py` (`relay_due` and what it needs to know the earlier auditor)
- `tests/ops/autonomy/test_cto_relay_due.py`, and `test_cto_observability.py` or `test_cto_campaign_ledger.py` in the same directory only if they read this output
- `docs/campaigns/12-31-26/autonomy/lanes/AUD-RELAY.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/AUD-RELAY.md`.

- A head whose pull request already has a verdict is due to the auditor named in that verdict, as long as that auditor is live. If it is busy, the line says so and names nobody else.
- If that auditor is gone or failed, the line says so, and names an idle one as its replacement.
- A pull request without a verdict goes to an idle auditor. Two new pull requests waiting in one tick are not both given to the same auditor while the other is idle.
- Read the earlier auditor from the verdict that the tick already reads. No new store, and no further request per head if one can be avoided.
- With one auditor, the output is the same as today.

Acceptance criteria:
- Each rule above is a test, and the existing tests pass with their assertions unchanged.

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
