Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: LAW-RECORD
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 9a4043b331768970d03504786892b60bac3c05b07c01eb3711931aaaea14a9c9

# LAW-RECORD: a general release order, and the place of its records

## CONTEXT
CANONICAL_LAW 6.2.25 items 1 to 4 say what approves a release and what that covers. 6.2.27 items 2 and 3 name the place of the approval record for a public repository. The operator decided on both on 2027-01-01 (ledger L-75). This lane writes that decision into the law and the skill.

## WRITE PATHS
- `CANONICAL_LAW.md`: one new dated section at the end, nothing else. This brief names the file for this purpose only
- `skills/l9-release-publication/SKILL.md`, step 4 and the sentences on who orders a release and on rollback, the same statements in `skill_intelligence_report.yaml` and `expertise_model.yaml` beside it, and the files generated from them
- `docs/campaigns/12-31-26/autonomy/lanes/LAW-RECORD.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/LAW-RECORD.md`, with the `Brief-SHA256:` line in its header.

1. General order. When the operator types an order to release that is not limited to one product, it approves every release that is qualified and inside the scope the order states, each to the host that its own `.l9/deployment.yaml` declares, or to none when the product declares none. This amends 6.2.25 items 1, 3 and 4 only where they ask for a named product and host, one release and one pull request.
2. Naming. Under such an order the master CTO names each product, version and host in a CTO ASSIGN that quotes the operator's words and their date. Without a master, the session that received the order names them. Nobody else adds a product, and a product that was not named is not covered.
3. End. The order, rollback included, covers the window or the set of releases it states. It ends when those are verified or reported as stopped, when the operator ends it, or at the latest 24 hours after the start it states, or after it was typed when it states none. It is no standing authority.
4. Rollback. Under a general order that includes rollback, an agent rolls back a regression that it has demonstrated, without asking, when that is safe: it deploys the last release that was verified on that host again, through `Quantum-L9/l9-deploy`. It is not safe when the newer release changed stored data in a way the older one cannot read, or when that cannot be determined; then the agent stops and reports. This amends 6.2.25 item 4 only for such an order.
5. Records. Authorization and execution receipts stand in the private repository `Quantum-L9/l9-state`: the authorization as `release-approvals/<repository>-<version>.md`, before the release starts; the receipt of the finished, stopped or rolled-back release is added to the same file. This supersedes the place that 6.2.27 items 2 and 3 name. What the record holds and "no private record, no release" stay. Under a general order the record also names the assignment that named the release. An agent writes it from the operator's recorded words; no approval of a single release is asked of the operator. Records written before keep their place.
6. Unchanged, and the section says so: freezes, exclusions and paused projects, limits the operator sets, the trial and every other gate of 6.2.25 item 7, secrets and servers, item 5 on the declared host, and item 9 on general merge orders. The section names the operator's decision by its date and ledger item, and nothing private: no session, no event, no quotation.
7. Step 4 of the skill, and its sentences on who orders a release and on rollback, say the same and explain how an agent writes the record and reads it back. Keep the place to one phrase in each of the two files.

Acceptance criteria:
- The validators for the law, the skill and the generated files pass.
- Every other text that names the old place is listed in the transcript, with what should happen to it.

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

Points 3 and 4 of this brief were made exact in the audit; section 6.2.28 items 3 and 4 are the valid text.
