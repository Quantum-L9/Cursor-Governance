# Lane V1b — qualitative SV appraisal at the GAR architectural-alternatives boundary
Brief-Kind: builder

## OBJECTIVE
Activate the qualitative SV appraisal (same eight questions as V1a, merged #1532: objective, beneficiary, baseline, future work eliminated, capability unlocked, net consequences, uncertainty, utilization; evidence or literal UNKNOWN) at exactly one boundary: GAR comparison of feasible architectural alternatives in architect mode. It plugs into A2's (merged #1530) evaluation order: only among alternatives that survived hard constraints, never rescuing an eliminated one. Reuse V1a's appraisal semantics and refusal rules by reference (shared helper or the same cited strategic-value@1 records) rather than a second copy; if reuse needs ops/autonomy/planner_mode.py changes, write CTO-QUESTION. Never a global invariant, never a per-task preflight, never a coding-agent duty; no numeric score.

## WRITE PATHS
- `ops/autonomy/architect_mode.py`
- `governance/architect-mode/**`
- `tests/ops/autonomy/test_architect_sv_appraisal.py`
- `docs/campaigns/scu-2026-12/V1b-spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/V1b-spec.md`
- Architect mode's contract defines the alternatives-boundary appraisal with the eight questions cited to strategic-value@1, scoped to feasible alternatives after hard-constraint elimination.
- The mode refuses (named reason) an appraisal applied to an eliminated alternative, a numeric score, a global-invariant or per-task-preflight scope, and coerces a missing or unevidenced answer to UNKNOWN; scalar evidence/quantities are refused as malformed (the V1a audit defect class).
- tests/ops/autonomy/test_architect_sv_appraisal.py fails on main and passes on the branch; A1/A2 architect tests stay green; architect_mode.py on stays ACTIVE.

## PUBLISH
When done and targeted tests pass: scoped commit (explicit pathspecs), `python3 ops/autonomy/l4_local.py begin --contract-id scu-V1b` (if not begun), `python3 ops/autonomy/l4_local.py authorize-release` (separate call), then `PR_REMEDIATE=0 make pr`. Subscribe, fix CI and real review findings, then CTO-STATUS: ready-to-merge <pr> <head>. Never merge. Auditor patch route: git am byte-for-byte, edit nothing else in those files. Once audited, push nothing unless the CTO asks.

Campaign scu-2026-12-governance (parent scu-2026-12); repositories, non-goals and D1–D7 unchanged.
