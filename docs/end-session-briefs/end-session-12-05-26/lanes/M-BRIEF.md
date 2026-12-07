# scu-2026-12 lane M: Memory activation in /lcto-pec mode

Coordinator: master CTO. Lane CTO: memory-lcto-pec. Target:
`Quantum-L9/l9-graphiti-memory` at main `7e6568b`.

## Operator decision D8 (2026-12-05, verbatim)

> I have 4th parallel lane for you to run concurrently. It shouldn't overlap
> with the others. I want this one ran in cto-pec mode so launch one cto that
> is to utilize multiple docker containers. CTO-pec must repair pec itself as
> failures are identified improving pec without changing cto-pec while its
> coding agents make progress on https://github.com/Quantum-L9/l9-graphiti-memory

For this lane only, D8 lifts the HX3 "memory lane" worker exclusion, so PEC
workers may write the memory repository. Every other HX3 exclusion stands.

## Write scope

| Where | Who | Paths |
| --- | --- | --- |
| Cursor-Governance | lane CTO (granted `cto_paths`, master directive 2026-12-05T22:06Z) | `docs/campaigns/12-05-26/scu-2026-12/lanes/M*`, `environment/program-execution/**`, `ops/make/program-execution.mk`, `tests/environment/program-execution/**` |
| Cursor-Governance | excluded | lcto-pec mode files; every file of open PRs #1502 and #1503; any path a live owner claims |
| l9-graphiti-memory | PEC workers, per package below | only the paths each task declares |
| l9-graphiti-memory | never | `Dockerfile`, `deployment/**`, `.github/workflows/**`, `config/projections/facts-v9.yaml`, `src/l9_graphite_memory/authz/**` |

C1 is observe-only. Hooks, `ops/memory/**` and hook envelopes in
Cursor-Governance are consumer surfaces: requirements go to the master.

## Work packages (one PEC container each, disjoint scopes)

| Package | Items | Campaign source | Tasks |
| --- | --- | --- | --- |
| Activation | M0 live baseline and capability classification; M1 learning-loop capture and retrieval-before-work | `M-activation/CAMPAIGN_SOURCE.yaml` | TASK-001, TASK-101, TASK-102 |
| Native-first | M2 lifecycle fidelity; M3 native census and `reference_time`; M4 projection successor | `M-native/CAMPAIGN_SOURCE.yaml` | TASK-201, TASK-301, TASK-302, TASK-401 |
| Intelligence | M5 advisory graph discovery; M6 reuse-status mapping and signal linkage | `M-intel/CAMPAIGN_SOURCE.yaml` | TASK-501, TASK-601 |
| M7 | operational convergence | lane CTO, after the packages qualify | none |

Runner: `make -f ops/make/program-execution.mk pec-container CAMPAIGN=<source>
WS=<memory worktree>` with the default config. Workers per container follow
`EXECUTION_CONCURRENCY_POLICY.yaml` (`max_active_dispatches: 4`). Authorization
ceiling of every task: local commit; no push, PR, release or deploy.

## Live baseline (hosted connector, read-only, 2026-12-05T22:03Z)

Package 3.4.5, schema 2.2.0; postgres store v9 healthy, 101 canonical records;
facts-v9 active (manifest `af477dd5`); graphiti-http-mcp verified, 13 provider
tools; outbox 0; Neo4j 5.26.31 community with GDS 2.13.13, 7 of 9 graph
capabilities backend-supported, link prediction off; generated-data ingress
ready with 7 classes. Image digest and source revision: UNKNOWN until read
from the release receipt.
