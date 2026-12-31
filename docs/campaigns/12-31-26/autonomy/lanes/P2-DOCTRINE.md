Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P2-DOCTRINE
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 1cdfc012350d819403cc17302ed8dde5abf11f8cc162c1fa3d54a6fe08d37a59

# P2-DOCTRINE: texts about autonomy that no longer match the law or the code

## CONTEXT
Phase 2 of the campaign, exit P2-06 and the doctrine half of P2-08. Phase 1 is closed (#2516, main 0a7d18fb). Known:
- Several texts still name `cursor-governance-operating-plane@2`, while the bound bundle is `@3`: `commands/README.md:16`, `commands/auditor.md:12`, `commands/coding-agent.md:12`, `commands/start-session.md:19`, the README files of the Claude Code and Cursor adapters, and comments in the two copies of `session_start_claude_governance.sh`.
- `tests/ops/autonomy/root_pe_boundary_allowlist.json`: the definition of `required` still says "branches on its worker or mode by name", which contradicts the classes since #2506. Three of its entries (75 references) should also name `test_without_the_runner_off_and_status_still_work`.
- The proof that `ops/autonomy/session_debt.py` works without Program Execution is a one-time run, not a committed test.

## WRITE PATHS
- the texts named above, and others of the same kind that you find
- the description and `reason` texts in `tests/ops/autonomy/root_pe_boundary_allowlist.json`; entries or counts that the guard itself reports as no longer needed (it names `test_lcto_pec_mode.py`) may be removed or lowered; nothing is added, raised or reclassified
- not `commands/lcto.md` and `ops/autonomy/cto_campaign.py`: another CTO is changing them (#2511). List what you find there and leave it
- one small test for `session_debt.py` under `tests/ops/autonomy/`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P2-DOCTRINE.md` (this spec, and the list)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P2-DOCTRINE.md`, with the `Brief-SHA256:` line in its header.

- Search the active texts (`rules/`, `commands/`, `skills/`, `governance/`, README files, comments in hooks) for statements about autonomy, escalation, continuation, replanning, publication and merging that contradict a later dated section of `CANONICAL_LAW.md` or `AGENTS.md`, `ops/config/merge-authority.json` as shipped, or what the gate does. List each with file, line, the law or code that is right, and what you did.
- Correct only texts that are plainly out of date. Where two sources of law contradict each other, or a correction would change what an agent may do, change nothing and report it as a CTO-QUESTION with your recommendation.
- Dated records stay as they are: old campaign documents, receipts, and superseded law that the later section already names.
- If auto mode refuses an edit to the allowlist file, stop there and tell me; do not look for another way.
- Reserved actions: name the existing tests that show that a merge, a force push, a deploy and a secret still need what the law asks for today, and that the operator's emergency override is unchanged. Run them. Change none of them.

Acceptance criteria:
- No behaviour changes: the diff holds texts, comments and one test. Show how you checked that for the two hook copies, which must stay identical to each other.
- The new test fails when `session_debt.py` is made to need Program Execution.
- The list names every contradiction found, also the ones you did not change.

## BACKGROUND
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal. The Phase 1 results are in `docs/campaigns/12-31-26/autonomy/lanes/`. Do not open L9-ROLE-GRANTS-Design-Pack.zip and do not repeat the audit. Re-check what you use against current origin/main.

## LIMITS FOR EVERY PHASE 2 LANE
- Grants are out of this campaign: no analysis, matrix, change or proposal about them.
- Not yours to change, unless this brief names the exact file and what for: role and permission checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`, `ops/autonomy/topology_ceg.py`, `ops/autonomy/planner_ceg.py`, and the boundary guard and its allowlist. A new reference to PE fails the guard; take PE paths from the existing constants.
- No new framework, registry, startup check, decision engine, scheduler or State store.
- PE-absent proofs run only in a temporary copy, never in a live checkout. If a gate refuses a step, stop at it and tell me.
- Failing tests are evidence. Never skip, weaken or delete one to get green. Keep new tests cheap: the pull-request phase has 120 seconds for all of them.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head, then idle. Never merge. The pull request names its revert point and what a running session will notice.

## REPORT
Report the mode JSON if you re-bind it, then blockers, questions, publication and completion only.
