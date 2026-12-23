# CG-LEGACY-RETIREMENT-01 measurements

Before is `main@4173df82`. After is this change, counted from the git index
with this file and the receipt included.

| Measure | Before | After | Change |
|---|---|---|---|
| Tracked files | 7,614 | 7,586 | -28 |
| Tracked lines | 1,685,275 | 1,681,482 | -3,793 |
| Python files | 2,294 | 2,283 | -11 |
| Test files (`test_*.py`) | 1,144 | 1,141 | -3 |
| `ops/graphiti` files | 32 | 19 | -13 |
| `ops/graphiti` lines | 5,924 | 5,264 | -660 |
| `ops/secrets` files | 60 | 45 | -15 |
| `ops/secrets` lines | 13,696 | 10,575 | -3,121 |
| Registered make targets removed | | 4 | `capability-check`, `capability-broker-preflight`, `broker-serve`, `graphiti-health` |
| Runtime dependencies removed | | 0 | neither subsystem had one of its own |

Removed outright: 30 files, 3,870 lines (15 provider files, 846 lines; 15
broker files, 3,024 lines). The rest of the line change is code and text
excised in place, less the receipt, the boundary tests and the dated law
amendments this change adds.
