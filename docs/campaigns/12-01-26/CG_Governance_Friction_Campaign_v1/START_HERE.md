# CG Governance Friction Campaign v1 (rev2)

**Status:** design, not executed. **Prepared:** 2026-12-01 (rev1 evidence 2026-11-30; rev2 evidence
2026-12-01). **Target:** `Quantum-L9/Cursor-Governance`. **Design base:** `main` @ `9d8be07b`.

## What this is

Every governance friction item reported by recent sessions, verified against `main`, deduplicated and owned,
turned into twenty-seven Cursor-Governance lanes plus one cross-repo lane (XG1, owned by `Quantum-L9/.github`). rev2 folds in the operator's 2026-12-01 rulings: D1 (agents
publish, CTOs prove, only the master merges) with an impartial **audit agent** under each CTO, findings that
become failing tests, `stack_safe_merge.py` as the **only** merge path, D6 (pool membership), and eight
approved additions. D2–D5, D7–D9 stay open; rev2 adds D10–D14 and D16 (open) and D15 (decided: the .github auditor profile, release v3.46.0, is approved and being built).

## Read order

1. `CAMPAIGN.md`: intent, decisions (§C), external, host, fixed, in-flight, backlog.
2. `AUDIT_AGENT.md` and `HIERARCHY.md`: the auditor (a first-class mode), conformance check, findings-as-tests loop, verdict record; every role's may / may not / reports to / launched by and the gate for each boundary.
3. `LANE_MATRIX.md`: lanes in priority order, exclusive paths, noncollision, merge order, pool.
4. `lanes/*.md`: one brief per lane.
5. `ACCEPTANCE.md`, then `SOURCE_EVIDENCE.md`, then `CAMPAIGN.yaml`.
6. `LANE_STATUS.md`: append-only, dated lane record kept current for the master.

## Operator launch

1. Answer D2–D5, D7–D14, D16 in `CAMPAIGN.md` §C (or record them as declined). Lanes without a decision can start.
2. Open the CTO in `/lcto`; pool of five (four builders, one auditor); wave 1 first.
3. Recheck `main` at bootstrap: lanes branch from the fetched tip, not from `9d8be07b`.

**This pack does not activate CTO mode, launch agents, change any gate, or grant merge permission. No coding
lane starts from it.**
