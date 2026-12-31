Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-PUB
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 623cf7a2b702f95407fbffa6e8e718eed02233a566214d995e40c18958f5d543

# P1-PUB: `pec-publish` says in one line that Program Execution is not installed

## CONTEXT
Exit P1-05 asks that an optional Program Execution command without Program Execution (PE) answers honestly. #2506 did that for `make pec-container` in `ops/make/program-execution.mk`. The final proof found that `pec-publish`, reached with `make -f`, still fails with a raw Python error when PE is absent.

## WRITE PATHS
- `ops/make/program-execution.mk`
- `tests/ops/scripts/test_makefile_capability_graph.py`
- `docs/campaigns/12-31-26/autonomy/lanes/P1-PUB.md` (this spec)

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-PUB.md`, with the `Brief-SHA256:` line in its header.

- Without PE, `pec-publish` prints one line that says PE is not installed, exits 2 and starts nothing, before it checks any argument. Use the same form as `pec-container`.
- With PE, the rendered command stays byte-identical. This target publishes, so render it only; never run it.
- Read the whole file for any other target of the same kind and do the same there. If the publish path itself, `run_pr_gate.sh` or `open_pr_after_gate.sh` would have to change, stop and tell me.
- No reference to PE is added; take the path from the variable that #2506 introduced.

Acceptance criteria:
- One test for each target, for PE absent and for the unchanged command with PE present. Each fails when the guard is taken out.
- The boundary guard passes with the allowlist unchanged.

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
