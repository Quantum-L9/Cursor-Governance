# Parallel execution plan

Waves are derived from the dependency edges in [`planning/task-graph.json`](planning/task-graph.json). A lane is one mutating agent, one worktree and one PR ([`06-execution-contracts/00-common-lane-protocol.md`](06-execution-contracts/00-common-lane-protocol.md)).

## Wave 1 — dispatch on OD-01 (independent; run concurrently)
| Lane | Repo | Write surface (summary) | Conflicts with |
|---|---|---|---|
| L-M2 | Meta | `src/repository_model.ts`, `scripts/repository-model-cli.js`, tests, `dist/`, ADR-101 | L-M1 only if M1's red test needs `repository_model.ts` (then M1 serializes after M2) |
| L-M1 | Meta | evidence doc, tests; conditional `src/authority_scan.ts`, `src/apply.ts`, `src/carrier_operation.ts`, `scripts/tracked-metadata-cli.js`, `dist/` | L-M2 on `dist/` regeneration: both rebuild `dist/`, so the second to merge rebuilds from the merged head |
| L-T3 | TOP | `publication/contracts.py`, `scope_observation.py`, `reconciliation/scope.py`, `publication/plan.py`, plan schema, goldens | none in wave 1 |
| L-T5 | TOP | `topology/blast_radius_view.py`, `cli.py` (one subcommand), fixture, tests | none in wave 1 (T2 waits for it) |
| L-T1a | TOP | `.github/workflows/compile.yml`, `l9-pr-validate.yml`, workflow-input tests | none |

Coordination (non-code, issued in wave 1): H-MEM-AGREE questions ([`07-external-owner-handoffs.md`](07-external-owner-handoffs.md) §1), H-GH-BIND, H-GOV-HOOK, and the operator decisions OD-01/06/07 (plus OD-02 confirmation).

## Wave 2
- L-T7 (after T3 merges): `publication/lowering.py` locators.
- L-T8 (after T3 and OD-03): `publication/identity.py` observation key, `publication/plan.py`.
- L-M3a (after M2 and M1): evidence only.
- External: H-MEM (owner), H-ENV (operator + owner).

## Wave 3
- L-T2 (after M2, T3, T7, T8, T5): packet coverage domain, `cli.py plan-publication`.
- L-T1b (after T1a, M3a, OD-04).

## Wave 4+
M3b → H-MEM-REVIEW → H-MEM-REL / Q1 → H-GRAPH → H-DRIFT → R0 → R1 → R2.

## Write-surface conflict matrix (TOP)
| | T3 | T7 | T8 | T2 | T5 | T1a |
|---|---|---|---|---|---|---|
| plan contract / schema / goldens | W | W | W | W | – | – |
| `cli.py` | – | – | – | W | W | – |
| workflows | – | – | – | – | – | W |

Rule: T3 → T7 → T8 → T2 are serialized (each starts from the previous merged head, or stacks with `PR_STACK=auto`). T2 starts after T5 merges. Meta M1 and M2 rebuild `dist/` from the merged head. No two concurrent lanes hold a write claim on one path (`cto_claims.py check`).

## Critical path (the protected 7-step path)
M2 ∥ T3 → T7 → T8 → T2 → M3b → H-MEM-REVIEW → H-MEM-REL → Q1 → H-GRAPH → (H-DRIFT) → R0 → R1 → R2. Producer steps can complete without Memory. Steps 3–7 (Memory reader, apply, graph view, drift, release) need the Memory owner (OD-06).

**Bounded blocked close:** if wave 3 is green and the Memory owner has delivered nothing, close the campaign as `PRODUCER_OWNER_HANDOFF_READY_BLOCKED` with the H-MEM handoff and envelope bytes attached. Do not wait indefinitely.
