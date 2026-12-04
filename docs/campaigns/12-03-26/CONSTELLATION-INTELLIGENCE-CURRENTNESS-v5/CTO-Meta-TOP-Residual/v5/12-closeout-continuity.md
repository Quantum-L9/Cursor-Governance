# Closeout and continuity

## Campaign states (one is current at any time)
| State | Reached when |
|---|---|
| `PLANNING_COMPLETE` | this package is committed (current) |
| `PRODUCER_IMPLEMENTATION_READY` | OD-01 given; wave-1 lanes dispatched |
| `PRODUCER_COMPLETE` | M2, M1, T3, T5, T1a, T7, T8, T2 merged with receipts |
| `PRODUCER_OWNER_HANDOFF_READY_BLOCKED` | producer complete, no Memory owner delivery (bounded blocked close) |
| `CANDIDATE_QUALIFIED` | M3b, T1b, Q1, H-GRAPH, P5 receipts |
| `RELEASED_MANUAL` | R0 authorized, R1 complete with installed replay |
| `MANUAL_CAMPAIGN_COMPLETE` | R2 closure register and X25 non-expansion proof |

## Closure register (filled at R2; template [`../planning/closeout-template.yaml`](../planning/closeout-template.yaml))
| Item | Disposition rule |
|---|---|
| O01–O10 | each `MET`, `PARTIAL` or `BLOCKED` with evidence. **O03 is `PARTIAL` by O10**: automatic ingestion is out of scope, so only the manual path is proven. |
| F01–F20, U01–U10 | from [`03-original-plan-audit-and-disposition.md`](03-original-plan-audit-and-disposition.md); each closed with a receipt, or carried with an owner |
| G01–G12 | per [`00-READINESS-VERDICT.md`](00-READINESS-VERDICT.md); closed by the routed task's receipt |
| Cases | all 105 dispositioned; parked cases listed as parked, never as passed |

## Continuity mechanics (run from Cursor-Governance at each stop point)
1. **Per lane:** the receipt is in the PR body (base, head, red/green, gates, CI run ids, auditor verdict).
2. **Session end:** `python3 ops/autonomy/session_debt.py handoff --pr <n> --objective "CONSTELLATION-INTELLIGENCE-CURRENTNESS <wave>" --status "<state>" --next "<next lane>"`. Open defects go to `session_debt.py record`, and environment friction (for example H-GOV-HOOK) to `session_debt.py friction`.
3. **CTO integration:** `cto_integrate.py` collects lane results, and `cto_campaign.py close` runs at R2 or at the bounded blocked close.
4. **Durable memory:** one `memory_write_agent` per atomic outcome (task id, branch, merge SHA, decision), built with `python -m ops.memory.agent_write build`. These are the campaign repositories' own namespaces. A refused namespace is reported as a gap, not rerouted.
5. **Strategic Plan:** outcomes that change strategy go to the Plan Keeper as a revision candidate ([`14-strategic-plan-revision-candidate.yaml`](14-strategic-plan-revision-candidate.yaml)). They are never self-admitted.

## Resume instructions for the next agent
Start at [`00-READINESS-VERDICT.md`](00-READINESS-VERDICT.md). Then read [`11-operator-decision-register.md`](11-operator-decision-register.md) for the recorded decisions and [`09-parallel-execution-plan.md`](09-parallel-execution-plan.md) for the current wave. Re-pin every revision before acting. Plan bases are Meta `540e13f`, TOP `1adca2d`, Memory `2b98bfa`, `.github` `95015fc`, Cursor-Governance `e8c1bdc`. Re-run the affected discovery probe (`evidence/probes/`) whenever a base has moved. Re-capture the O10 baseline before R2.
