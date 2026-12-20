# COG Semantic Rebirth v0.7

**Candidate-0.5 | Unknown reclassification of candidate-0.4 | 2026-12-16**

**Status:** PROVISIONAL_CHECKED, natively compiled. Three candidate semantic roots, not admitted law or a compiled implementation. Lives alongside v0.6; v0.6 is not revised.

## What changed

Only the `unknowns` section of each root and the revision coordinates (`current_revision`, the RepositorySpec topology `revision_ref` and digest, one predecessor `source_refs` entry in ProductTopology and WorkflowSpec). Every other byte of the three roots is identical to v0.6 (`evidence/semantic-delta.diff`).

v0.6 declared eight material Unknowns. The compiler treats every material Unknown as a hard semantic gap (`material_unknown_blocks_resolved_product_manifest`, admitted ProductTopology schema), so v0.6 could not resolve a ProductManifest whatever the compiler could do. Seven of the eight were compiler-qualification questions or later-stage obligations, not open product meaning. v0.7:

| v0.6 Unknown | v0.7 status | Enforced by |
|---|---|---|
| U03 (PT, RS, WS) | discharged by native run | this pack's native evidence |
| PT U04 | split: capability ownership and binding selection discharged; realization and core conformance relocated | `implementation-build`, `birth-closure` |
| RS U05 | relocated | `repository_structure_realized`, `birth-closure`, factory activation |
| U07 (PT, WS) | relocated | core conformance profile (W30-W35), `implementation-build` |
| WS U04 | split: predicate typing kept **material** as `U04P`; remainder relocated | Foundation owner `Quantum-L9/.github` |

Each moved entry keeps its v0.6 text verbatim in `subject` and adds `status`, `resolution`, `blocks`, `owner` and `evidence`. All 16 v0.6 Unknown entries are present verbatim (`evidence/local-checks-v0.7.json`).

## Read in this order

1. `evidence/REVISION-v0.7.md` — per-Unknown rationale and the one losslessness condition.
2. `semantic-source/` — the three candidate-0.5 roots.
3. `evidence/COMPILER-QUALIFICATION-v0.7.md` — native runs at the factory engine pin.
4. `evidence/native/`, `evidence/semantic-delta.diff`, `evidence/local-checks-v0.7.json`, `SHA256SUMS.txt`.

Traceability, conversation capture and witness definitions are inherited unchanged from v0.6 (`../cog-semantic-rebirth-campaign-v0.6/`, checksums in `evidence/predecessor-SHA256SUMS.txt`).

## Boundary

No conformance profile, Foundation change, compiler change, repository birth, publication or deployment. `conformance.profile_refs` stays empty: no profile exists and none is fabricated.
