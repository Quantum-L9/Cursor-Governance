# ADR-0063: The lane graph is the one readiness authority for CTO lanes

## Status

Accepted

CTO answer CC-21 (Q2), 2026-12-21, campaign CAMPAIGN-STATE-CONVERGENCE contract C4
("directed and autonomous work get identical admission"). Recorded on the C4 pull
request as the CTO asked: "Record it as a decision in your C4 PR with an ADR or
contract note for the /lcto-pec change."

## Date

2026-12-21

## Context

Three engines answered "is this lane ready?" and none of them consulted the others:

- `ops/autonomy/lane_graph.py` builds the campaign lane graph from the lane matrix, the
  pool and observed PRs. Since C5 a dependency is satisfied only when it is qualified or
  operational, not merely merged (`lane_graph.SATISFIED`).
- `ops/autonomy/pec_fill.py` (the `/lcto-pec` fill) treated a dependency as met when the
  queue file itself said `done`. A merged-but-unqualified lane could be `done` in a
  hand-edited queue and release its dependents.
- A directed ledger dispatch (`cto_campaign.py ledger dispatch`, gated by C2) was
  admitted whatever the lane graph said.

So the same lane could be blocked for the CTO's report, ready for the PEC fill and
dispatchable by hand, all at once.

## Options Considered

1. **The lane graph decides; the others consume its answer** (chosen). It already joins
   the matrix, the pool, observed PRs and, since C5, qualification. The fill keeps its own
   path and capacity rules, so nothing it owns is duplicated.
2. **The PEC queue decides; the lane graph and the gate read the queue.** Rejected. The
   queue's `done` is a hand-maintained flag with no PR observation or qualification behind
   it, so it would let merged-but-unqualified work release dependents, which C5 forbids.
3. **Each engine keeps its own rule, and the tick reports disagreements.** Rejected. A
   report does not stop a dispatch, so the race C4 exists to close would stay open.

## Decision

1. **One answer.** `lane_graph.admission(graph, lane)` is the readiness predicate for
   CTO lanes. It admits only a lane in the graph's `ready` set. An unknown lane, a
   blocked lane, a lane in a hard-edge cycle and a lane already done are refused by name.
2. **Autonomous work.** When a campaign lane matrix is given (`cto_campaign.py tick
   --lane-matrix`, `cto_campaign.py pec-fill --lane-matrix`), `pec_fill.compute` takes
   dependency status only from `lane_graph.dependency_states(graph)`. The queue's own
   `state` no longer decides a dependency. The fill keeps its path-disjointness, cap and
   halt rules. The result names its source as `dependency_authority`. Without a matrix,
   for example a container-exit refill outside a campaign, the queue still decides and
   the result says `queue`.
3. **Directed work.** `cto_campaign.py ledger bind-lane --id L-n --lane X --lane-matrix
   PATH` binds a ledger item to a lane. The lane must exist in that matrix, and an item
   binds to one lane only. `ledger_gate_denial` then refuses every ASSIGN or launch of
   the item unless `lane_graph.admission` admits its lane.
4. **Gate inputs.** The gate judges from the bound matrix, the campaign pool, the last
   tick's recorded observations and the ledger's own qualifications. It makes no GitHub
   call, so it stays inside the PreToolUse budget.
5. **Fail closed.** An unreadable matrix or campaign refuses the dispatch. An observation
   the last tick did not record leaves a dependency unproven, and that blocks.
6. **Unbound items.** An item bound to no lane is admitted exactly as before.
7. **Unchanged.** Program Execution keeps its runtime scheduler and its lease
   (`autonomy/runtime`). The PEC lease is untouched. `make pr` is untouched (FO-2).

## Consequences

- Merged is not done for the PEC fill either: a dependent waits with
  `serial: dependency A1 (integrated) (lane graph)` until A1 is qualified
  (`cto_campaign.py ledger qualify`).
- The gate's view is as fresh as the last tick. A dispatch made right after a dependency
  is qualified is admitted at once, because qualifications are read from the ledger. A
  dispatch made right after a merge waits for the next tick to record that merge.
- `/lcto-pec` contract note: `commands/lcto-pec.md`, READY row.

## Proof

`tests/ops/autonomy/test_cto_lane_admission.py` proves the following through the tick:

- directed and autonomous admission refuse together while A1 is open or only merged;
- both admit together once A1 is qualified;
- the gate fails closed on an unreadable matrix;
- binding is checked;
- the queue still decides outside a campaign tick.
