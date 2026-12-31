Brief-SHA256: 07caf50f14cd8a2fb1e89d4670bf351467a5348d34614ac82f03a719ea33bdce

Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-SKILL
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-SKILL: planning skills say so when Program Execution is absent

## CONTEXT
`skills/l9-plan` is, by law (`PROGRAM_EXECUTION_PLANNER_V1`), Program Execution's campaign planner. Naming PE is therefore correct there. What is wrong is how it fails when PE is not installed: `render_campaign_source.py` loads PE modules by path and dies on the load, and the general plan output tells the reader to execute through a tool that is not there. `skills/l9-pipeline-audit`, `skills/l9-plan-simple` and `skills/l9-code-maintenance` match PE paths as text.

## WRITE PATHS
- `skills/l9-plan/scripts/`, `skills/l9-plan/SKILL.md`, `skills/l9-plan/references/` only for the absent case
- `skills/l9-pipeline-audit/scripts/`, `skills/l9-plan-simple/scripts/`, `skills/l9-code-maintenance/scripts/refactor_sweep.py` only where absence breaks them
- the existing tests of these files under `tests/skills/`
- generated skill files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/P1-SKILL.md` (this spec)

`skills/l9-architecture-expression` and any other skill are out of scope: another CTO's agent is changing skills in this repository (#2482). If a generated file conflicts with it, regenerate with the owning generator.

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-SKILL.md`.

- First measure. In a temporary copy without `environment/program-execution/`, run each of these skills' own self-tests and scripts and record what breaks. Put the table in the pull request. Fix only what breaks.
- `render_campaign_source.py` with PE absent refuses with one plain line that names the missing consumer, changes no plan file and writes no stamp. It never reports a plan as admitted.
- A plan produced while PE is absent is still a valid plan. It says that Program Execution is not installed instead of naming a command that cannot run. With PE present the output is byte-identical to today.
- A script that only matches PE paths as text is not a dependency. Leave it, and record it as PRESERVE with that reason.

Acceptance criteria:
- With PE present, the rendered output for the existing fixtures is byte-identical before and after, and existing tests pass with their assertions unchanged.
- With PE absent in a temporary copy, plan rendering works, `render_campaign_source.py` refuses without touching the plan file, and each skill's self-test passes or its failure is explained. Tests cover the first two.
- The pull request carries the disposition of every PE reference in these four skills.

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
