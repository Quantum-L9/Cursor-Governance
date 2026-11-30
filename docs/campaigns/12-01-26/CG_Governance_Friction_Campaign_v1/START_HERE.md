# CG Governance Friction Campaign v1

**Status:** design, not executed. **Prepared:** 2026-12-01 (evidence verified 2026-11-30).
**Target:** `Quantum-L9/Cursor-Governance` only. **Design base:** `main` @ `35161cfb`.

## What this is

An inventory of every governance friction item reported by recent sessions, each verified against current
`main`, deduplicated, assigned an owner, and turned into fifteen bounded Cursor-Governance lanes plus nine
operator decisions. Items owned by other repositories or the host are recorded with their workaround.

## Read order

1. `CAMPAIGN.md`: frozen intent, operator decisions (§C), external, host, fixed, in-flight and backlog items.
2. `LANE_MATRIX.md`: lanes, exclusive paths, noncollision, merge order, pool size.
3. `lanes/*.md`: one brief per lane.
4. `ACCEPTANCE.md`: what "done" means per lane and for the campaign.
5. `SOURCE_EVIDENCE.md`: every source reference per item.
6. `CAMPAIGN.yaml`: machine index (informational).

## Operator launch

1. Answer D1–D9 in `CAMPAIGN.md` §C (or record them as declined). Lanes without a decision can start at once.
2. Open the CTO in `/lcto` on Cursor-Governance with this pack; pool of five; wave 1 first.
3. Recheck `main` at bootstrap: every lane branches from the fetched tip, not from `35161cfb`.

**This pack does not activate CTO mode, launch agents, change any gate, or grant merge permission.**
