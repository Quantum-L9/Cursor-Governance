# Lane V1a — qualitative Strategic Value appraisal at the Planner campaign-allocation boundary
Brief-Kind: builder

## OBJECTIVE
Activate qualitative SV appraisal at exactly one decision boundary: Planner campaign allocation (planner mode, governance/planner-mode, ops/autonomy/planner_mode.py). The other three boundaries (GAR alternatives, master CTO cross-repo scheduling, reporting CTO bounded replanning) are separate later lanes; do not touch architect-mode or cto-mode. The appraisal lives in planner mode's workflow/projection binding, never as a global invariant and never as a per-task preflight; coding agents do not appraise. At the allocation boundary the planner answers, qualitatively and with evidence or an explicit UNKNOWN: objective, beneficiary, baseline, future work eliminated, capability unlocked, net consequences, uncertainty, utilization. Source the questions and their semantics from the already-bound l9.projection/strategic-value@1 (and domain_signals / strategic_planning_context, which V0 #1526 proved reach planner mode); cite path@sha; if the eight questions are not in an admitted record, write CTO-QUESTION naming what is missing. No numeric SV, no score, no new projection, no quantified claim without its required inputs; recovered agent time, founder attention and elapsed acceleration are never treated as equivalent.

## WRITE PATHS
- `governance/planner-mode/**`
- `ops/autonomy/planner_mode.py`
- `tests/ops/autonomy/test_planner_sv_appraisal.py`
- `docs/campaigns/scu-2026-12/V1a-spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/V1a-spec.md`
- Planner mode's contract defines the campaign-allocation appraisal with the eight questions, each sourced by citation to the bound strategic-value@1 record, and scopes it to that one boundary.
- The mode refuses (REJECTED, named reason) a contract that makes the appraisal a global invariant, a per-task preflight, or a coding-agent duty, or that introduces a numeric score.
- An appraisal answer with no evidence must be the literal UNKNOWN; tests assert it is never defaulted to a value.
- tests/ops/autonomy/test_planner_sv_appraisal.py fails on main and passes on the branch; existing planner-mode tests stay green; planner_mode.py on stays ACTIVE.

## PUBLISH
When done and targeted tests pass: scoped commit (explicit pathspecs), `python3 ops/autonomy/l4_local.py begin --contract-id scu-V1a` (if not begun), `python3 ops/autonomy/l4_local.py authorize-release` (separate call), then `PR_REMEDIATE=0 make pr`. Subscribe, fix CI and real review findings, then CTO-STATUS: ready-to-merge <pr> <head>. Never merge. If the host refuses an auditor's push, apply the patch from its AUDIT FAIL comment with git am byte-for-byte and edit nothing else in those files.

Campaign: scu-2026-12-governance (parent scu-2026-12). Write Quantum-L9/Cursor-Governance only; Quantum-L9/.github and Quantum-L9/l9-semantic-compiler-engine read-only. Non-goals: LawIR, new Nodes, numerical SV engine, telemetry platform, central capability registry, mandatory SV on every task, automatic authority migration, new global invariants. Operator decisions D1–D7 unchanged from the G1 brief.
