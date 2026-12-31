Brief-SHA256: 02678d1b49163a20ce6a5c5f3f401fce09d64cab20c213992e58627da0e8c589

Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-PROOF
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-PROOF: evidence that root governance works without Program Execution, and with it

## CONTEXT
Phase 1 ends when seven exit proofs hold. Phase 2 does not start before that. #2481, #2483, #2485, #2490 and #2491 are on main. #2493 (plan hook), #2495 (manifest generators), P1-MODE (`/lcto-pec` refuses honestly) and P1-TESTS (root suites without Program Execution, PE) are still open or not started. This lane runs in two passes: a first pass now to find gaps nobody owns yet, and the final pass after those lanes have merged.

"PE absent" means: in a disposable copy, the folder `environment/program-execution/` and its consumer entry in `environment/contracts/autonomy/MANIFEST.yaml` are both gone. "PE present" is an unchanged copy of the same commit.

## WRITE PATHS
- `docs/campaigns/12-31-26/autonomy/PHASE-1-EXIT.md` (the evidence)
- `docs/campaigns/12-31-26/autonomy/DISPOSITION-LEDGER.tsv`
- `docs/campaigns/12-31-26/autonomy/lanes/P1-PROOF.md` (this spec)
- one small regression test beside the existing ones, only where the proof finds a gap that no existing test covers

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-PROOF.md`. Use existing commands, tests and scripts. Build no harness, framework or new check.

For each proof record the exact command, the commit, the result with PE present and with PE absent, and what kind of evidence it is: static, unit test, run in a copy, or seen on a real host.

- P1-01: the boundary guard passes, and every reference still classed `required` has an owner: a merged lane, an open lane, or a BLOCKED entry with its reason.
- P1-02: SessionStart, role activation, an allowed and a denied coding-agent action, `l4_local.py begin` and `authorize-release`, and preparation that does not publish.
- P1-03: `/lcto` launch-spec for a coding agent, an auditor and a CTO; commissioning; lane graph admission, directed and autonomous; the qualification dependency; State continuity against a test double, never live State.
- P1-04: installed PE: `/lcto-pec` on, launch-spec and refusals; `make campaign` input check; the PE suites that cover Program execution and the worker paths; no package name collision and no second writer. Say plainly what a live container run would add and that it was not done.
- P1-05: `/lcto-pec`, `make campaign` and the campaign renderer with PE absent: one honest line, a nonzero exit, nothing started.
- P1-06: root CI configuration, manifests and validators pass with PE absent, and the frozen publish files are unchanged since bec7bf96.
- P1-07: every seam in the ledger has a disposition, its proof and its revert point. No PE file was removed from the repository.

First pass, now: run everything against current main, and also against main with #2493 and #2495 merged into your copy. Then report to me, without publishing: which proofs hold, which wait for an open lane, and each gap that no lane owns, with file and line. Do not fix gaps in other files; I assign them.

Final pass, when I tell you that the open lanes have merged: run it again at that main, write the evidence, complete the ledger and publish.

Acceptance criteria:
- Each of the seven proofs has a result for both states at one named commit, or a named reason why it could not be run. Nothing is called green that was not run.
- No test is skipped or weakened to make a proof pass.
- Commands in the evidence can be copied and run again.

## NON-GOALS
- Removing PE or planning it, Phase 2 work, and anything about role grants.
- Raising a limit in `tests/ops/autonomy/root_pe_boundary_allowlist.json`. If a regression test would need that, stop and tell me.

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
