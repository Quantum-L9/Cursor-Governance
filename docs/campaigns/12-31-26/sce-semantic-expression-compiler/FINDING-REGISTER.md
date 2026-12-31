# Deduplicated finding disposition

Source IDs are retained; this is a plan, not a closure claim. Every row is initially open for census/reproduction. Map an already-fixed issue to exact evidence instead of reopening it. Separate severity from priority and product blocker from upstream defect.

## Lane 1 — skill

The column #87 holds the findings of the recursive run, 2026-12-31.

| Group | Engagement #86 | Communication #85 | Engagement #87 | Owner-bound result |
|---|---|---|---|---|
| E1 | SX-1, SX-10 | SKL-3 | — | Executable claim completeness, native behavior validation, unconsumed intent |
| E2 | SX-2, SX-3, SX-4 | SKL-1, SKL-2 | — | Native enum/empty semantics, JSON/YAML and digest resolution |
| E3 | SX-5, SX-6 | — | — | Composed package qualification and witness/law recognition |
| E4 | SX-7, SX-8 | SKL-4 | RC-6 (skill part), RC-7 (author part) | Native authoring guidance, structural surfaces, reusable authoring patterns, open birth requirements asked as questions |
| E5 | SX-9, SX-11 | — | — | Scalable evidence, mutation adequacy, independent omission reconciliation |

## Lane 2 — compiler

| Group | Engagement #86 | Communication #85 | Engagement #87 | Owner-bound result |
|---|---|---|---|---|
| C1 | CG-1 | — | — | Store when/otherwise semantic consistency |
| C2 | CG-8 | SCE-1, SCE-4 | — | Capability coverage, request validation, placeholder rejection |
| C3 | CG-3 | SCE-2, SCE-3 | RC-2 | Honest residuals, partial artifacts, stage-specific unknowns |
| C4 | CG-2 | SCE-5 | RC-7, RC-8 | Causal/full diagnostics and deterministic behavior requirements |
| C5 | CG-4, CG-5, CG-6, CG-7 | — | RC-4 | Shared realization or explicit authority-bound residual |
| C6 | EX-3, EX-4 | SCE-6 | — | Release/authority pin compatibility, no bypass |
| C7 | — | — | RC-5, RC-10, RC-6 (strict mode for a service) | Stages that consume verified predecessors, consumed packages at every stage |

## New findings of the recursive run (#87)

Each was observed on the frozen artifacts with uncorrected tools. Full evidence, cause and correction: [l9-wip #87](https://github.com/Quantum-L9/l9-wip/blob/bf2ea50119992dc3e096facd34c539b005f35b9e/Engagement-Bot/recursion/README.md).

| ID | Finding | Evidence in one line | Owner | Priority |
|---|---|---|---|---|
| RC-1 | The factory leaves the compiled package out | The assembled core holds `api.py` and seven template modules, and no `behavior_*.py`; calling a decision fails; admission said PASS | `l9-repo-template`, compiler for the joined tree | P0 before any birth |
| RC-2 | One refused contract stops everything | 2 refused operations, 19 sound ones, 7 stages without output, the product model included | compiler, C3 | P0 |
| RC-3 | A newborn is tested as if it were the factory | Two identity tests want the template's README and `.l9/architecture.yaml` | `l9-repo-template` | P1 |
| RC-4 | Generated stores break the hygiene rule | `print()` in `identity_store.py:127` and `ledger_store.py:2260` | compiler, C5 | P2 |
| RC-5 | `implementation-build` cannot be given a consumed package | 15 blockers and 20 open guards where `package-build` with the core has none | compiler, C7 | P1 |
| RC-6 | The strict closure asks for things nobody asked the author for | No validation command, artifact forms, mission summary, role or `Repo.mk`; the mode does not exist for a service | skill E4 for three, Foundation for the role, compiler C7 for the service | P1 |
| RC-7 | "Declared" with nothing declared is accepted | `projection_compilation: declared` without an output answers `not_declared` and goes on | author, and compiler C4 for not refusing it | P2 |
| RC-8 | A wrong command gets a misleading reason | `node-build` on a dependency speaks of a pending admission | compiler, C4 | P2 |
| RC-9 | Pattern conditions cannot be judged | `no_canonical_binding_to_a_product_topology_slot` | Foundation | P2 |
| RC-10 | The stages of one product do not build on each other | File openings traced: 0 in any earlier output, 677 to 1,414 in the source | compiler, C7 | P1 |

None of the 29 Engagement findings of #86 was corrected, so all stay open. Its refusals of the revised service (R3), of the core's receipt (R4), of the service's birth (R5) and of the newer Foundation (R8) were met again, R4 and R5 also with `l9-conformance` main.

## Forward qualification objective

C7 extends the existing architecture; E3 is its skill prerequisite. Record each recursive experiment separately as already supported, reproduced defect, authority-bound gap, or unproven, with exact evidence. The first run of it is #87, and its ten IDs are observations, not objectives. Keep the two denominators apart: 62 source IDs of #85 and #86, 72 with #87.

## Outside two-lane implementation scope (route, do not patch)

| Source | IDs | Disposition |
|---|---|---|
| Engagement #87 | RC-1, RC-3 | `l9-repo-template`: carry the verified output of `package-build` for a dependency and a service, refuse a product whose own package would be filled by the template, and keep tests of the factory's identity out of a product. Name the owner at launch; no birth before RC-1 is closed. |
| Engagement #87 | RC-9, RC-6 (role) | Foundation: bind each pattern condition to a field or mark it as one for people; a repository role for kinds `dependency` and `service`. |
| Engagement | EX-1, EX-2, EX-6 | Conformance/Foundation: product fixture catalog/self-binding, service profiles/birth class, composed witness schema. Adopt existing owner lane; require exact current evidence. |
| Engagement | EX-5 | Product admission, lock, deployment settings, token issuer, database; defer operator/product dependency, no new lane. |
| Engagement | EX-7 | Shared marketing protocol/control plane; identify canonical owner, no speculative duplicate. |
| Engagement | EX-8, EX-9, EX-10 | Provider/studio/mesh implementations, open policy decisions, conflicting historical donor claims; preserve explicit unknowns, report operator decisions, no manual product patch. |
| Communication | OWN-1 through OWN-7 | Product/operator decisions: authorization/revocation owner, AgentOS observation action, timestamp leap seconds, clock port, identities of state commits, descriptor/limit ports, open inspect readings. Do not decide implicitly. |
| Communication | FND-1 through FND-8 | Foundation requests: commit/effect/settlement composition, bounded list filtering, branch on typed read outcomes, event behavior/callback routing, Gate outbound binding, pure node decisions, required ports, architecture pattern obligations. Verify admitted laws and current proposals; route to existing authority owner. |
| Communication | CNF-1, CNF-2 | Conformance/Foundation: semantic-capability archetype profiles; run executable subset of unresolved law while preserving unresolved law verdict. Route; no false receipt. |
| Communication | DEP-1 through DEP-4 | Evidence and AgentOS contract/action publication, Gate SDK/Gate streaming/callbacks, State filter; route to existing owners. |
| Communication | RUN-1, RUN-2 | Provider adapters/harness and actual provider runtime/account qualification; defer. |

Communication counts: 7 OWN + 8 FND + 6 SCE + 4 SKL + 2 CNF + 4 DEP + 2 RUN = 33. Engagement counts: 11 SX + 8 CG + 10 EX = 29 IDs (EX-3/4 included in C6). The two reports contain 62 source IDs, grouped without losing provenance. The recursive run adds 10 RC = 72. RC-6 and RC-7 have more than one owner and are listed in each group. This count is not a count of independent root causes or proven defects.

## Advertising-Bot corroboration

At pinned #83: 43 port operations, 35 need no handwritten operation code (includes 9 unbound/unavailable operations), 5 require one product policy function each, 3 use handwritten SEO-Bot adapter. Previously outstanding B14 and B17 are reported closed by newer witness evidence; B08 and B22 remain provider/admission gaps. Verify live state before any action. Reuse composition/core-service testing, legitimate product policy boundaries, store realization, and regression evidence. Unfinished generic scheduling, migration, alert delivery, and service birth requirements corroborate shared gaps; do not imply all are authorized or presently expressible. No product repair lane.

## Closure register fields

For every source ID: original evidence coordinate; deduplicated group; current reproduction; root cause; authoritative owner; disposition (fixed / already satisfied / invalid with proof / blocked); exact PR and commit; before/after result; independent proof; outstanding dependency and next owner. A green test alone does not close a report-wide finding.
