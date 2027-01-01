Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: RUNTIME-REST
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 5dbd24352b5ec9f3c79c4c868212ec299d57b0a402f237a40b18464393785dda

# RUNTIME-REST: every open row of the runtime list is closed or names its exact blocker

## CONTEXT
`docs/campaigns/12-31-26/autonomy/RUNTIME-LEDGER.tsv` and `lanes/P2-RUNTIME.md` still have open rows: R03, R11, P20, P33, P34, P35 and P36 are BLOCKED, and R14, R17 and R21 are to be retired with proof. Several changes of this campaign have been merged since the rows were written (#2520 to #2534). P07 stays as it is.

## WRITE PATHS
- `docs/campaigns/12-31-26/autonomy/RUNTIME-LEDGER.tsv`, `lanes/P2-RUNTIME.md` and `lanes/RUNTIME-REST.md` (this spec)
- for R14, R17 and R21: the files those rows name under `autonomy/`, their tests, and the texts that mention them; `environment/agents/tools/validate_executable_peers.py` only for the file check that R17 names, together with its test
- generated files that the existing generators rewrite

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/RUNTIME-REST.md`, with the `Brief-SHA256:` line in its header.

1. Each BLOCKED row again, from evidence at current main: free now, with its new disposition and proof; or still blocked, with one sentence on what is missing and who owns it.
2. R14, R17, R21: retire what the proof covers, in the order the rows give. Proof means: no caller in this repository, in hosts' registrations, in skills and commands, or in another repository that can be searched; root and Program Execution checks that only test for a file are changed first, so that nothing turns red in between. What cannot be proven stays, and the row says why.
3. A file that is removed leaves no text that still tells an agent to run it.
4. Public wording as in the limits below. Rows whose details stand with the CTO keep that wording.

Acceptance criteria:
- No row is left open without an owner.
- Root tests in a temporary copy without Program Execution, and Program Execution's own tests, pass for every file touched.
- The totals in P2-RUNTIME.md match the ledger.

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

The coordinator added `environment/program-execution/adapters/claude-code/provider.py` to the write paths, for the file check that R17 names and nothing else. `Brief-SHA256` covers the brief as it was issued. The result stands in `P2-RUNTIME.md` and the ledger.
