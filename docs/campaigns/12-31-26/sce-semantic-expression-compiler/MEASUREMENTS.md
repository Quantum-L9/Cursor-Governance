# Measurements of 2026-12-31

Taken on the frozen Engagement-Bot artifacts with uncorrected tools: compiler `4828e6a3`, Foundation v3.67.1 (`d0078430`), `l9-conformance` 0.5.1 and main, factory `ab896455`. Source: [l9-wip #87](https://github.com/Quantum-L9/l9-wip/pull/87). They are the "before" of this campaign.

## Every stage

| Stage | Core | Service, attempt 5 | Service, revised | Finding |
|---|---|---|---|---|
| 1 `port-realize` | not applicable | ok | ok | |
| 2 `product-lock` | ok | stored lock read | ok | |
| 3 `product-build` | ok | ok | refused | RC-2, CG-2 |
| 4 `implementation-build` | ok | unresolved | refused | RC-5 |
| 5 `package-build` | ok, 9 of 9 functions | ok, 19 of 19 operations | refused, 2 of 21 operations | CG-2 |
| 6 `repo-contracts` | ok, 7 documents | ok, 7 documents | refused | RC-7 |
| 7 `birth-closure` | ok | ok | refused | |
| 8 `birth-closure --birth-ready` | refused, 6 reasons | refused, not defined for a service | refused | RC-6 |
| 9 factory handoff | admitted | admitted | refused | RC-1 |
| Conformance, 0.5.1 and main | refused, not in the catalog | 38 laws pass, 34 wait for evidence, not passable | not reached | EX-1, EX-2 |
| Local repository, nothing published | assembled, 3 tests fail | assembled, 4 tests, hygiene, lint and types fail | not reached | RC-1, RC-3, RC-4 |
| Image lock | not tried | refused, the core is in no registry | not reached | EX-5 |

## What a stage opened

| Stage of the service, attempt 5 | Its source | Any earlier output of the same product | Package of the core |
|---|---|---|---|
| `implementation-build` | 677 | 0 | 0 |
| `package-build` | 987 | 0 | 40 |
| `birth-closure` | 1,414 | 0 | 84 |

File openings, counted with Python's audit hook. They show what is read, not how long it takes.

## Seconds, one run, three products at once on one machine

| Stage | Core | Service, attempt 5 |
|---|---|---|
| 3 `product-build` | 9 | 7 |
| 4 `implementation-build` | 12 | 5 |
| 5 `package-build` | 12 | 12 |
| 7 `birth-closure` | 29 | 15 |

Good enough to see that later stages repeat earlier work; not a benchmark.

## Behavior of what was built

| Check | Result |
|---|---|
| Core, 1,698 calls | 3,731 checks, none wrong |
| Service, 30 witnesses | all pass; 25 port requirements broken on purpose, all noticed |
| The same witnesses on PostgreSQL 16 | 4,716 calls answered alike |
| Installed from wheels and started | signs callers in, keeps a directive, refuses the others, stops |
| Weakened conditions of the core | 127 of 1,249 not noticed; the number is void for `accept_directive` and `derive_signal` (SX-11) |

## What has to stay equal

| Artifact | Kept at |
|---|---|
| Core package | `Engagement-Bot/baseline/core-attempt-3/output` in #86 |
| Service package | `Engagement-Bot/baseline/service-attempt-5/output` in #86 |

A second full run gave the same product models, packages, documents and closures. Of the 21 behavior contracts of the revised service, 17 are those of attempt 5, 2 changed and 2 are new.

## Not measured

- Advertising-Bot and Communication were not run again.
- No refusal of a tampered or stale predecessor, no change propagated from a core to its service, no chain of three products.
- The revised service was not seen past its lock.
