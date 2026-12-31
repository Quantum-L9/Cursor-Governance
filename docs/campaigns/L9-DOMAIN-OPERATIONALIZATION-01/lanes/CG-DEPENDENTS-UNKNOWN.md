# CG-DEPENDENTS-UNKNOWN: a repository the graph holds is not unknown

Brief-SHA256: d77473c6f196a4440610171549f03b0d978517c606ff2263177a1e4a23a02f43

Campaign L9-DOMAIN-OPERATIONALIZATION-01, finding D3. The CTO supplied this digest with the brief.

## Objective

`ops/autonomy/topology_ceg.py dependents <repository>` said `UNKNOWN_REPOSITORY` for repositories whose facts are in the
graph. An agent then believes that nothing is known of them.

## Acceptance criteria

1. A repository whose facts are in the graph is answered from them. A test with a recorded real answer shape fails on
   main before this change.
2. `UNKNOWN_REPOSITORY` is said only when the graph was asked and knows nothing of the name. The text says what was asked.
3. A graph that could not be asked is never reported as an unknown repository.
4. All tests of #2502 stay green and unchanged.

## Cause

When the graph returned no reference, the graph did not decide. The command compared the name with the units of
Topology's publications (`topology_query.resolve`). That list differs from the graph in two ways:

- **A packet can describe several repositories but is filed under one unit.** Read from the live publications on
  2026-12-31: 29 units, 30 repositories. `Quantum-L9/l9-meta-injector` is described in the packet of
  `Quantum-L9/l9-constellation-topology`, so the command called it unknown. The recorded slices in
  Cognitive.Engine.Graphs show the same: 13 units, 14 repositories.
- **The graph keeps what earlier publications stated.** The list holds only the newest publishing runs whose artifacts
  have not expired.

A third case came with fact status contract v1: a reference that CEG could not read is only named in
`fact_status_gaps`. The answer then looked empty.

An answer with at least one reference was never called unknown.

## What changes

| Case, with no reference in the answer | Before | Now |
|---|---|---|
| A published packet describes the repository under another unit | `UNKNOWN_REPOSITORY` | `NOT_OBSERVED`, and `covers` lists it |
| No packet describes it, and CEG names it as a provider, now or retired | `UNKNOWN_REPOSITORY` | `NOT_OBSERVED`, and says so |
| `fact_status_gaps` names a reference or the retired list | by the unit list | `NOT_OBSERVED`: CEG could not read everything, ask again |
| CEG's list of providers is cut | `UNKNOWN_REPOSITORY` | `NOT_OBSERVED`, and says so |
| CEG stops answering at the second question | not asked | `CEG_UNAVAILABLE` or what the failure is, and no lists |
| CEG names it nowhere | `UNKNOWN_REPOSITORY` | the same; the text says what was asked |

The statuses and their exit codes are unchanged, and so is every answer that holds a reference.

## Decisions taken in this lane

- **The second question is `capability_providers`,** once for each of `command`, `http-route` and `library-export`. The
  session key may only `match`, and no match direction asks whether a repository exists. The three extra calls are made
  only when the answer would otherwise be `UNKNOWN_REPOSITORY`.
- **What stays open:** a repository that the graph holds with neither a reference to it nor a capability of these kinds,
  and that no published packet describes, still reads as unknown. The text names what was asked, so it claims no more.
- **A name in other case stays `UNKNOWN_REPOSITORY`** with the spelling to try. A test that must not change fixes this.

## Evidence

- `tests/ops/autonomy/test_topology_ceg.py`: 118 tests pass. 12 of them are new, and all 12 fail with main's
  `topology_ceg.py`. No earlier test changed.
- The graph was not asked: this session holds no key for it. The publication record has the shape of the live one, with
  synthetic names. The empty answer has the keys that CEG's match handler writes; it was not captured live.
