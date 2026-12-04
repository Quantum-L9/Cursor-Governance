# Original-plan audit and disposition ledger

Full evidence: [`evidence/discovery/ARCHIVE-AUDIT.md`](evidence/discovery/ARCHIVE-AUDIT.md) (all 98 V4 cases and 45 V2 work units, tabulated in [`evidence/discovery/tables.md`](evidence/discovery/tables.md)).

## 1. Archive integrity (EXECUTED)
- Uploaded V4 ZIP sha256 `94081c83313bfe792dcb51e0ed933b96312ec67de19c0adc49ad404e1a225e94`; embedded byte-identical as `provenance/predecessor-v4.zip`.
- `SHA256SUMS.json`: 22 paths, 0 mismatches, no unlisted files. V2 zip `923fba66…`, V3 zip `0450d3e4…`, handoff `319d7d76…` match; predecessor members (24) and V2/V3 internal manifests verify; provenance byte-identical V3→V4.
- Counts recomputed: 22 tasks (20 active, 2 parked), 45 V2 work units, 98 cases (73 V2 + 24 V3 + X25; 80 active-manual, 7 manual-subclaim, 11 parked), all NOT_RUN; graph 22 nodes / 42 edges, acyclic, no active→parked dependency (transitive). No obligation lost by ID across V2→V3→V4.
- `validate_working_plan.py` on V4 (predecessor V3, task graph, V4 policy): `PASS_POLICY_ASSERTIONS_AND_STRUCTURE`, 49 assertions — structural only.

## 2. Audit against the twelve criteria
| # | Criterion | Finding | Severity | V5 resolution |
|---|---|---|---|---|
| 1 | Operator-intent completeness | O01–O10 traced. O03 "no developer-invoked tooling" is unsatisfiable under manual-only scope; closeout template lacks O/F/U fields | Medium | O03 recorded PARTIAL-by-O10 in closeout register; Z03 subclaims require the register ([`12-closeout-continuity.md`](12-closeout-continuity.md)) |
| 2 | Architectural alignment | **T4 and merged TOP code (`reconcile_scope(PreviousAcceptedVector)`, `ScopeObservedFact.disposition`) implement the alternative accepted ADR-0041 §1 and §Alternatives (L259) explicitly reject** | High | T4 SUPERSEDED; T3 conforms the unreleased 1.1.0 contract to ADR-0041 (OD-02 default); `reconcile_scope` kept only as a test oracle; classification and gates owned by Memory (H-MEM) |
| 3 | Semantic ownership | Coverage → Meta; facts/scope evidence → TOP; currentness classification, retirement gates, occurrence → Memory (ADR-0041 §2); drift authority → `.github`/assurance | — | Encoded per task; G03 split TOP-evidence vs Memory-gate |
| 4 | Current repository reality | Pins unchanged for Meta/TOP; stale for Memory/.github/CG; TOP v3.0.0 = V2 baseline; both repos already under org ruleset 21895545 | Medium | Re-pinned ([`02-authority-revision-census.md`](02-authority-revision-census.md)); O10 reframed as "no new participation" |
| 5 | Missing implementation obligations | Meta binding verification, commit-tree observation, parse-failure partiality; Memory plan-hash recompute, typed selector, fence, restore; Memory release task; replay environment | High | M2 widened; H-MEM enumerated; H-MEM-REL, H-ENV added; X26–X32 |
| 6 | Incorrect dependencies | T1b over-serialized on M3a for the auth fix; H-MEM-AGREE↔T4 circular in substance; H-DRIFT traps P5 deferral behind H-GRAPH; Q1→T5 weak; Q1 covers S0–S6 only (S7 orphaned) | Medium | T1a carries auth/toolchain; AGREE split into AGREE (semantics, now) + REVIEW (actual envelope); H-DRIFT-D decision node after A1; Q1 = S0–S7 |
| 7 | Unnecessary or duplicated work | None duplicating merged PRs. T4 wiring would have duplicated Memory's classification | — | T4 superseded |
| 8 | Hidden cross-repo compatibility | **Meta release moves floating `refs/tags/v4`; TOP compile defaults to `meta_ref: v4`** (Meta `release.yml:162`, TOP `compile.yml:28-29`); TOP smoke pins v4.3.0 with a wrong comment | High | T1a pins exact ref; X26; release order Memory → Meta → TOP with exact pins; rollback forward-only |
| 9 | Unrealistic execution assumptions | "C1 or staging" undecided; Meta "installed artifact" undefined while npm is blocked; TOP secret visibility assumed; deployed Memory build assumed knowable | High | P3-TARGET (owner, isolated stack), OD-09, OD-04, OD-12; H-MEM-REL owns deployed-identity readback |
| 10 | Acceptance discrimination | 7 manual-subclaim cases had no enumerated subclaims; no oracle field; X25 had no baseline | Medium | Subclaims enumerated (A03, A04, A05, L17, Z02, Z03, X22); every case carries `oracle`; X25 baseline captured ([`evidence/o10-baseline.json`](evidence/o10-baseline.json)) |
| 11 | Release and recovery feasibility | No Memory release node; "disable new path" had no switch; floating-tag rollback impossible | High | H-MEM-REL; rollback lever = consumer keeps 1.0.0 + scope-driven retirement off by default + producers do not emit 1.1.0 to production until reader released; forward patch releases |
| 12 | Scope creep / premature automation | A03/A04 routed to active tasks reopened Model B owner discovery and fleet census | Medium | A03 → T6 + parked H-CTRL; A04 → M1 (isolated sample) + parked H-CI; X22 manual subclaims only |

No active V5 task touches Core, SDK, org rulesets, ingress enablement, Model B, or fleet repositories.

## 3. V4 task disposition
| V4 task | Disposition | Evidence | V5 successor |
|---|---|---|---|
| A0 | SATISFIED (this session) | This package; census; receipts | A0 COMPLETE; A1 (operator decisions) |
| M1 | ACTIVE | Census stale; self-sample fails tracked-check | M1 |
| M2 | ACTIVE (widened) | G01 four defects reproduced | M2 |
| M3a | ACTIVE | Version label indistinguishable from v4.4.0 | M3a (identity = commit + pack digest) |
| M3b | ACTIVE | — | M3b |
| T1a | ACTIVE (narrowed to non-secret fixes) | Compile failures since 12-03 | T1a; secret visibility → OD-04 |
| T1b | ACTIVE | — | T1b |
| T2 | ACTIVE (split) | Coverage stops at adapter | T2 (coverage domain/CLI) + T7 (lineage) |
| T3 | ACTIVE (re-owned) | Unsafe cases reproduced in pure function without production caller | T3 (TOP evidence) + H-MEM (gates) |
| T4 | **SUPERSEDED** | Contradicts accepted ADR-0041 §1 | T2 (observations), T8 (identity), H-MEM (classification, fence) |
| T5 | ACTIVE | No public entrypoint | T5 |
| T6 | SATISFIED (baseline) | o10-baseline.json; ingress gated at `l9-ingress.yml:19` | T6 COMPLETE; final compare at R2 |
| H-MEM-AGREE | ACTIVE (split) | 11 owner questions | H-MEM-AGREE + H-MEM-REVIEW |
| H-MEM | BLOCKED_EXTERNAL_OWNER | Memory capabilities absent | H-MEM (+ H-MEM-REL, H-ENV) |
| Q1 | ACTIVE (S0–S7) | — | Q1 |
| H-GRAPH | ACTIVE (TOP-owned per VIEW-OWNER) | RELATES_TO-only graph | H-GRAPH |
| H-DRIFT | ACTIVE (split) | No evaluator anywhere | H-DRIFT-D + H-DRIFT |
| R0, R1, R2 | ACTIVE | — | R0, R1 (ordered), R2 |
| H-CTRL, H-CI | PARKED_OPERATOR_DEFERRED | O10 | unchanged |

## 4. V2 work-unit and case disposition
All 45 V2 work units and all 98 V4 cases are carried into [`verification/acceptance-matrix.yaml`](verification/acceptance-matrix.yaml) with their V4 route, V5 route, execution scope, subclaims and oracle; seven V5 cases added (X26–X32). WS-C02 is MIXED, not PARKED: its manual parts route to M1/T6. Trace-register drift (X14/G01, X07/G03, X13/G06, M09/G12) is corrected by routing those cases to tasks that carry the finding.
