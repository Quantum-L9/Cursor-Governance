# Operator decision register

Each decision is the smallest one that unblocks a named node. The CTO takes none of them. Owner words already recorded for this campaign are binding and are not re-asked. They are in [`docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml`](../../../constellation-intelligence/DECISIONS.yaml) (Cursor-Governance `e8c1bdc`, the V2-pack waves).

## Bound owner decisions (already given; V5 conforms)
| Recorded id | Owner words | Effect in V5 |
|---|---|---|
| VIEW-OWNER | "Topology" | TOP owns the typed blast-radius view. Memory serves records and adds only what a typed query provably needs. T5 and H-GRAPH are TOP work. The former OD-08 is **closed**. |
| P3-TARGET | "2 now, 1 later" | Q1/P3/P4 run on an isolated Neo4j/Graphiti stack from Memory's own fixtures, with C1 untouched. Upgrading C1 is later and separate. The former OD-05 is **closed** for Q1; OD-12 covers C1. |
| RELEASE-BEFORE-CI | "Both need new release and tags after development is done and architecture is frozen before they get promoted to Ci" | Fixes Meta and TOP release after freeze, before any CI promotion. CI promotion is parked by O10 anyway, so R1 stays terminal. |
| ADR-ACCEPT | "Accept" | TOP ADR-0040, Meta ADR-096 and ADR-097 are accepted (merged in waves 1–2). |
| HX3-MEMORY-REPO | "Yes" | Workers may change l9-graphiti-memory on a demonstrated gap against an isolated target. The current locked intent makes Memory an external-owner dependency, so **OD-06 asks which governs**. |
| CCI-LAUNCH | "Launch the second cross repo campaign" | Historical. Waves 1–2 merged (Meta #165–#181, TOP #72–#81). The status `wave_1_running` in that file is stale, and no campaign PR is open. |

## Open decisions
| ID | Needed by | Decision | Options | Recommendation and reason |
|---|---|---|---|---|
| **OD-01** | Wave 1 (M1, M2, T1a, T3, T5) | Dispatch producer execution in Meta and TOP under the governed `make pr` path | start / hold | **Start.** Prerequisites, scope and validation are established. All wave-1 lanes are local to the two named targets and reversible by revert PR. |
| **OD-02** | T3 | Accepted ADR-0041 governs the 1.1.0 plan contract | (a) TOP conforms: remove TOP-side disposition and previous vector from the plan; keep `reconcile_scope` as a test oracle · (b) amend ADR-0041 to move classification into TOP | **(a), default.** The ADR is accepted and its rejection of (b) is reasoned. 1.1.0 is unreleased, so conforming breaks no consumer. |
| **OD-03** | T8 (then T2) | `plan_id` semantics when observations are non-empty | (a) exclude `published_at`-derived observation keys from the plan semantic view · (b) accept that `plan_id` moves with `published_at`; amend the docstring | **(a).** ADR-0041 §1 makes `plan_id` a function of topology truth, as does `contracts.py:393-396`. |
| **OD-04** | T1b | Supported compile path | (a) grant TOP visibility of org secret `L9_GITHUB_READ_TOKEN` (the Meta #181 pattern) · (b) the operator-run local compile is the supported manual path | **(a)** closes the G04 product blocker. (b) is acceptable for Q1. |
| **OD-06** | H-MEM-AGREE, H-MEM | Name the accountable Memory owner. Does HX3 ("workers may change l9-graphiti-memory") still stand under the current intent ("Memory … external-owner dependencies, not additional implementation targets")? | (a) name the owner; Memory work runs as a separate Memory-scoped workstream · (b) HX3 stands: add l9-graphiti-memory as a third implementation target by explicit amendment · (c) decline: bounded blocked close | **(a).** It keeps the locked intent intact. Without (a) or (b), protected-path steps 3–7 cannot complete. |
| **OD-07** | H-DRIFT-D | P5 bounded drift gate | (a) bounded gate: a TOP analytical view comparing the admitted `l9.projection/architecture@1` dependency rules with compiled resolved dependencies (D02, D04 first; others proven or not-applicable); needs a TOP ADR · (b) explicit P5 deferral; D01–D07 parked by decision | **Decide now.** No drift evaluator exists anywhere. (a) is the only new capability in the plan; choose it only if R2 must include drift. |
| **OD-09** | R0/R1 | Release set and order (open item RELEASE-SET) | Memory reader released → TOP exact `meta_ref` (T1a) → Meta release (GitHub release + Action at an exact tag; npm stays blocked) → TOP release. Version numbers per repository. | **Approve the order.** Version numbers and each tag/publish step still need the owner's explicit go (RELEASE-BEFORE-CI). |
| **OD-10** | R0 | Architecture freeze and release permission | — | Only after Q1, H-GRAPH, P5 (or deferral), H-MEM-REL and compatibility/rollback proof. |
| **OD-11** | M1 apply step | Metadata carrier policy for headerless repositories (open item CARRIER-POLICY) | inventory-only (index, no in-file header) · central header where the grammar allows · refuse | Not needed for the M1 census or diagnosis. It is needed before M1 treats any headerless-file outcome as correct. |
| **OD-12** | R1 production readback only | Upgrade C1 to Memory 3.4.x with the graph on (open item C1-UPGRADE) | approve and schedule / defer | **Defer until H-MEM-REL.** A production change under its own approval. Q1 does not need it (P3-TARGET). |

OD-05 and OD-08 are closed by recorded owner words (above).

**Minimum set now:** OD-01, OD-06, OD-07 (and confirming OD-02's default). **Before wave 2:** OD-03, OD-04. **Before R0:** OD-09, OD-10, OD-11, OD-12.
