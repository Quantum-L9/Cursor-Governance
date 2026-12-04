# V5 campaign plan and dependency DAG

Canonical data: [`planning/task-graph.json`](planning/task-graph.json) (31 nodes, 58 `depends_on` edges; `source` depends on `target`), generated and self-checked by [`tools/gen_v5.py`](tools/gen_v5.py); receipt [`planning/generation-receipt.json`](planning/generation-receipt.json). Negative controls: [`tools/neg_controls.py`](tools/neg_controls.py). This file is the readable view; the JSON wins on any difference.

Mission unchanged: finish Meta and TOP, qualify their manual integration with Memory, prove currentness and blast radius, satisfy the bounded drift gate (or a recorded deferral), and release a compatible qualified pair. R2 is terminal. O10 locked.

## Protected critical path (V5)
```
M2 (Meta: verified binding) ─┐
T3 (TOP: ADR-0041 contract) ─┼─> T7 ─> T8* ─> T2 (TOP: coverage domain + CLI observations) ─> M3b ─┐
T5 (TOP: blast-radius entry) ┘                                                                    │
M1 ─> M3a ─> T1b (supported compile) ─────────────────────────────────────────────────────────────┤
H-MEM-AGREE* ─> H-MEM* (Memory: reader, gates, selector, fence, restore) ─> H-MEM-REVIEW ─────────┤
H-ENV* (replay environment) ──────────────────────────────────────────────────────────────────────┴─> Q1 (S0–S7)
Q1 ─> H-GRAPH* ─> H-DRIFT (or recorded deferral via H-DRIFT-D*) ─> R0 ─> R1 ─> R2
H-MEM ─> H-MEM-REL* (Memory reader released, deployed identity read back) ─> R0
(* = operator decision or external owner)
```

The seven protected outcomes map to: (1) M2; (2) T2 + T3 + T7 + T8; (3) H-MEM + H-MEM-REVIEW, then Q1 S1; (4) Q1 S3, using the H-MEM gates; (5) Q1 S4 through the H-MEM restore occurrence; (6) Q1 S5 (M2 partiality + T3 evidence validation + H-MEM gates); (7) T5 oracle, then H-GRAPH. Drift (H-DRIFT) is a separate bounded gate after H-GRAPH.

## Nodes
| ID | Wave | Status | Owner / repo | Depends on | Gate |
|---|---|---|---|---|---|
| A0 | 0 | COMPLETE | CTO | — | — |
| T6 | 0 | COMPLETE (baseline) | CTO | A0 | final compare at R2 |
| A1 | 1 | BLOCKED_OPERATOR_DECISION | Operator | A0 | OD-01, OD-06, OD-07 |
| M2 | 1 | READY_FOR_EXECUTION | Meta | A0 | OD-01 dispatch |
| M1 | 1 | READY_FOR_EXECUTION | Meta | A0 | OD-01 |
| T3 | 1 | READY_FOR_EXECUTION | TOP | A0 | OD-01, OD-02 default |
| T5 | 1 | READY_FOR_EXECUTION | TOP | A0 | OD-01 |
| T1a | 1 | READY_FOR_EXECUTION | TOP | A0 | OD-01 |
| H-MEM-AGREE | 1 | BLOCKED_EXTERNAL_OWNER (issue now) | Memory owner | A0, A1 | OD-06 |
| H-DRIFT-D | 1 | BLOCKED_OPERATOR_DECISION | Operator | A1 | OD-07 |
| H-GH-BIND | 1 | BLOCKED_EXTERNAL_OWNER (non-blocking) | .github | A0 | — |
| H-GOV-HOOK | 1 | BLOCKED_EXTERNAL_OWNER (non-blocking) | Cursor-Governance | A0 | — |
| T7 | 2 | WAITING_PREDECESSOR | TOP | T3 | — |
| T8 | 2 | BLOCKED_OPERATOR_DECISION | TOP | T3, A1 | OD-03 |
| M3a | 2 | WAITING_PREDECESSOR | Meta (evidence only) | M2, M1 | — |
| H-MEM | 2 | BLOCKED_EXTERNAL_OWNER | Memory owner | H-MEM-AGREE | OD-06 |
| H-ENV | 2 | WAITING_PREDECESSOR | CTO + Memory owner | A1 | decided: P3-TARGET |
| T2 | 3 | WAITING_PREDECESSOR | TOP | M2, T3, T7, T5, T8 | — |
| T1b | 3 | WAITING_PREDECESSOR | TOP | T1a, M3a, A1 | OD-04 |
| M3b | 4 | WAITING_PREDECESSOR | Meta + TOP | M3a, T2, T1b | — |
| H-MEM-REVIEW | 4 | WAITING_PREDECESSOR | Memory owner | H-MEM-AGREE, T2, T8 | — |
| H-MEM-REL | 5 | WAITING_PREDECESSOR | Memory owner | H-MEM, H-MEM-REVIEW | — |
| Q1 | 5 | WAITING_PREDECESSOR | CTO + Memory owner | M3b, T2, T5, H-MEM, H-MEM-REVIEW, H-ENV | — |
| H-GRAPH | 6 | WAITING_PREDECESSOR | TOP + Memory owner (serves records) | Q1, T5 | decided: VIEW-OWNER |
| H-DRIFT | 7 | WAITING_PREDECESSOR | per OD-07 | H-DRIFT-D, H-GRAPH | OD-07 |
| R0 | 8 | WAITING_PREDECESSOR | Operator + owners | M3b, T1b, Q1, H-GRAPH, H-DRIFT, T6, H-MEM-REL | OD-09, OD-10 |
| R1 | 9 | WAITING_PREDECESSOR | Release owners | R0 | OD-09 |
| R2 | 10 | WAITING_PREDECESSOR | CTO | R1 | — |
| T4 | — | SUPERSEDED | — | — | — |
| H-CTRL | — | PARKED_OPERATOR_DEFERRED | — | A0 | new operator decision |
| H-CI | — | PARKED_OPERATOR_DEFERRED | — | R2, T6, H-CTRL | new operator decision |

## Bounded blocked close
If H-MEM-AGREE has no named owner response, or H-MEM has no committed owner delivery, by the time wave 3 (T2, T1b) is green, the CTO closes the session as **PRODUCER_OWNER_HANDOFF_READY_BLOCKED**: producer PRs green and merge-ready, candidate identities recorded, Memory handoff reissued with the actual T2 envelope, and no freeze or release. Do not spin; do not build Memory-side substitutes in TOP.
