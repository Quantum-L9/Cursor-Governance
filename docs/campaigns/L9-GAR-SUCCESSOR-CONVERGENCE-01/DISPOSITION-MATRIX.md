# Migration disposition matrix: gar@1 predecessor selections

Every one of the 143 predecessor selections that no gar@1 domain carried stays readable in GAR. The retained `architecture-intelligence@1` bundle at `.github` `1a98aa83` (v3.63.0) still holds all 143.

| Final state | Rows | Basis |
|---|---:|---|
| Carried by a gar@2 domain | 4 | `L9-AUDIT-001`, selected by exact id in contracts-conformance@2 |
| Proposed removal, not recorded by the owner | 93 | Catalog metadata, realization inputs and glossary terms |
| Unresolved in gar@2, carried by a separately admitted profile | 12 | `L9-AUTONOMY-001..003` in `l9.projection/autonomy@1` |
| **Unresolved in the admitted record** | **34** | FND-D20 (R1 = A): "Leave the 34 unresolved migration selections explicitly unresolved." The owner has since decided them, see below |

Sources: `.github` `docs/candidates/specialist-bindings/gar-derivation/gar_derivation.json` for the derivation, `docs/candidates/founder-decisions/v3.60.0.md` for FND-D20. I re-ran the derivation's selections against v3.63.0. The count is unchanged. One row was renamed upstream (`gate-sdk` is now `gate-sdk-transport`), so the committed `evidence/gar_dispositions.json` in `.github` is out of date on that name.

No disposition is admitted yet. gar@2 keeps `predecessor_migration_dispositions` unresolved, which blocks only `consumer_migration`. GAR therefore keeps `integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml`.

## Owner decision, 2026-12-26

The owner approved carrying 27 of the 34 rows in successor domain profiles and removing the seven `repository_registry` rows. The Foundation change that records this goes through `.github`'s own admission. Until it is admitted, FND-D20 stands, nothing here is admitted, and nothing in this repository depends on it.

| Successor profile | Selections to add | Rows |
|---|---|---:|
| `architecture@2` | `architecture_patterns $.validation_rules`; `product_kinds $.kind_exception_model` | 2 |
| `governance@2` | nine `authority_model` sections; three `lifecycle` sections; `contracts $.outcome_semantics`; `INV-VALIDATION-MONOTONICITY` and `L9-INTEGRATION-001` by exact id, replacing the whole-ledger read | 21 |
| `capabilities-dependencies@2` | `capabilities $.catalog_authority_boundaries`, `$.effect_class_model`, `$.state_dimension_rules` | 3 |
| `evidence-provenance@2` | `artifact_model $.authority_classes` | 1 |
| none: removed | seven `repository_registry` sections. They cover repository identity and classification, which GAR reads from the registry or Topology | 7 |

An earlier version said the seven registry rows wait for a registry lifecycle ruling. That dependency had already lapsed when `.github` #348 closed unmerged (`FND-L9-gar-planner.md`).

Each successor selects from source classes its predecessor already reads, so no new source class is needed. A `gar@3` binding would then name them and drop the unresolved coordinate. Option C in `.github` `docs/candidates/founder-decisions/FND-L9-gar-planner.md` names the first three profiles; `evidence-provenance@2` is my addition, because only that domain reads `artifact_model`.

## All 143 rows

For an unresolved row, the name after the semicolon is the proposed successor profile.

| Source class | Selection | Disposition |
|---|---|---|
| `architecture_patterns` | `$.projection_profiles` | proposed removal, not recorded |
| `architecture_patterns` | `$.validation_rules` | **unresolved**; architecture@2 |
| `architecture_rules` | `$.governed_by` | proposed removal, not recorded |
| `artifact_model` | `$.authority_classes` | **unresolved**; evidence-provenance@2 |
| `authority_model` | `$.compiler_authority` | **unresolved**; governance@2 |
| `authority_model` | `$.global_admission_rules` | **unresolved**; governance@2 |
| `authority_model` | `$.global_promotion` | **unresolved**; governance@2 |
| `authority_model` | `$.identity_authority` | **unresolved**; governance@2 |
| `authority_model` | `$.product_admission_authority` | **unresolved**; governance@2 |
| `authority_model` | `$.product_manifest_authority` | **unresolved**; governance@2 |
| `authority_model` | `$.product_topology_authority` | **unresolved**; governance@2 |
| `authority_model` | `$.profile_publication` | **unresolved**; governance@2 |
| `authority_model` | `$.project_contract_admission` | **unresolved**; governance@2 |
| `binding_catalog` | `$.binding_families.provider` | proposed removal, not recorded |
| `binding_catalog` | `$.compatibility` | proposed removal, not recorded |
| `capabilities` | `$.catalog_authority_boundaries` | **unresolved**; capabilities-dependencies@2 |
| `capabilities` | `$.catalog_registration_contract` | proposed removal, not recorded |
| `capabilities` | `$.catalog_status` | proposed removal, not recorded |
| `capabilities` | `$.derivation` | proposed removal, not recorded |
| `capabilities` | `$.effect_class_model` | **unresolved**; capabilities-dependencies@2 |
| `capabilities` | `$.provider_realization_model` | proposed removal, not recorded |
| `capabilities` | `$.requirement_model` | proposed removal, not recorded |
| `capabilities` | `$.state_dimension_rules` | **unresolved**; capabilities-dependencies@2 |
| `capability_resolution` | `$.governed_by` | proposed removal, not recorded |
| `contracts` | `$.derivation` | proposed removal, not recorded |
| `contracts` | `$.outcome_semantics` | **unresolved**; governance@2 |
| `dependency_archetypes` | `$.governed_by` | proposed removal, not recorded |
| `identity_model` | `$.governed_by` | proposed removal, not recorded |
| `identity_model` | `$.purpose` | proposed removal, not recorded |
| `invariants` | `$.invariants` | **unresolved**; governance@2 (exact ids replace the whole-ledger read) |
| `invariants` | `$.invariants[?(@.id=="INV-VALIDATION-MONOTONICITY")].id` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="INV-VALIDATION-MONOTONICITY")].scope` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="INV-VALIDATION-MONOTONICITY")].statement` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-AUDIT-001")].id` | carried by contracts-conformance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-AUDIT-001")].owner` | carried by contracts-conformance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-AUDIT-001")].scope` | carried by contracts-conformance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-AUDIT-001")].statement` | carried by contracts-conformance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-001")].id` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-001")].owner` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-001")].scope` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-001")].statement` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-002")].id` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-002")].owner` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-002")].scope` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-002")].statement` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-003")].id` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-003")].owner` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-003")].scope` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-AUTONOMY-003")].statement` | unresolved in gar@2; carried by the admitted autonomy@1 |
| `invariants` | `$.invariants[?(@.id=="L9-INTEGRATION-001")].id` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-INTEGRATION-001")].owner` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-INTEGRATION-001")].scope` | **unresolved**; governance@2 |
| `invariants` | `$.invariants[?(@.id=="L9-INTEGRATION-001")].statement` | **unresolved**; governance@2 |
| `lifecycle` | `$.global_rules` | **unresolved**; governance@2 |
| `lifecycle` | `$.lifecycle_relations` | **unresolved**; governance@2 |
| `lifecycle` | `$.state_semantics` | **unresolved**; governance@2 |
| `node_archetypes` | `$.governed_by` | proposed removal, not recorded |
| `port_catalog` | `$.catalog_status` | proposed removal, not recorded |
| `port_catalog` | `$.governed_by` | proposed removal, not recorded |
| `product_kinds` | `$.catalog_status` | proposed removal, not recorded |
| `product_kinds` | `$.governed_by` | proposed removal, not recorded |
| `product_kinds` | `$.kind_exception_model` | **unresolved**; architecture@2 |
| `product_kinds` | `$.unresolved_kind_candidates` | proposed removal, not recorded |
| `product_manifest` | `$.governed_by` | proposed removal, not recorded |
| `product_manifest` | `$.properties` | proposed removal, not recorded |
| `product_manifest` | `$.purpose` | proposed removal, not recorded |
| `product_manifest` | `$.required` | proposed removal, not recorded |
| `product_manifest` | `$.resolved_manifest_gate` | proposed removal, not recorded |
| `product_manifest` | `$.semantic_rules` | proposed removal, not recorded |
| `product_manifest` | `$.type` | proposed removal, not recorded |
| `product_topology` | `$.governed_by` | proposed removal, not recorded |
| `product_topology` | `$.purpose` | proposed removal, not recorded |
| `product_topology` | `$.type` | proposed removal, not recorded |
| `repository_registry` | `$.aliases` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.does_not_own` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.downstream_obligations` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.global_rules` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.purpose` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.repositories` | **unresolved**; owner decided: removed |
| `repository_registry` | `$.repository_lifecycle` | **unresolved**; owner decided: removed |
| `requirement_model` | `$.governed_by` | proposed removal, not recorded |
| `resolution_model` | `$.governed_by` | proposed removal, not recorded |
| `technology_capabilities` | `$.binding_rules` | proposed removal, not recorded |
| `technology_capabilities` | `$.capability_classes` | proposed removal, not recorded |
| `technology_capabilities` | `$.global_rules` | proposed removal, not recorded |
| `technology_capabilities` | `$.registration_requirements` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="gate-sdk-transport")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="graphiti-mcp")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="mongodb")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="postgresql")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="pytest")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="python")]` | proposed removal, not recorded |
| `technology_capabilities` | `$.technologies[?(@.id=="zep")]` | proposed removal, not recorded |
| `technology_profiles` | `$.global_rules` | proposed removal, not recorded |
| `technology_profiles` | `$.governed_by` | proposed removal, not recorded |
| `technology_profiles` | `$.profile_shape` | proposed removal, not recorded |
| `technology_profiles` | `$.profiles` | proposed removal, not recorded |
| `technology_profiles` | `$.resolution` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.authority_flow` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.binding_lowering_relationship` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.compilation_relationship` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.harvest_promotion_flow` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.identity_resolution_flow` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.project_contract_flow` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.projection_derivation_distinction` | proposed removal, not recorded |
| `vocabulary` | `$.relationships.surgical_repair_flow` | proposed removal, not recorded |
| `vocabulary` | `$.terms.adapter` | proposed removal, not recorded |
| `vocabulary` | `$.terms.admission` | proposed removal, not recorded |
| `vocabulary` | `$.terms.authority` | proposed removal, not recorded |
| `vocabulary` | `$.terms.binding` | proposed removal, not recorded |
| `vocabulary` | `$.terms.capability` | proposed removal, not recorded |
| `vocabulary` | `$.terms.capability_closure` | proposed removal, not recorded |
| `vocabulary` | `$.terms.constraint` | proposed removal, not recorded |
| `vocabulary` | `$.terms.contract` | proposed removal, not recorded |
| `vocabulary` | `$.terms.dependency` | proposed removal, not recorded |
| `vocabulary` | `$.terms.derivation` | proposed removal, not recorded |
| `vocabulary` | `$.terms.globalization_candidate` | proposed removal, not recorded |
| `vocabulary` | `$.terms.hard_constraint` | proposed removal, not recorded |
| `vocabulary` | `$.terms.harvest` | proposed removal, not recorded |
| `vocabulary` | `$.terms.identity_assertion` | proposed removal, not recorded |
| `vocabulary` | `$.terms.invariant` | proposed removal, not recorded |
| `vocabulary` | `$.terms.lowering` | proposed removal, not recorded |
| `vocabulary` | `$.terms.node` | proposed removal, not recorded |
| `vocabulary` | `$.terms.objective` | proposed removal, not recorded |
| `vocabulary` | `$.terms.port` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_archetype` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_kind` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_kind_exception` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_manifest` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_relationship` | proposed removal, not recorded |
| `vocabulary` | `$.terms.product_topology` | proposed removal, not recorded |
| `vocabulary` | `$.terms.project_contract` | proposed removal, not recorded |
| `vocabulary` | `$.terms.projection` | proposed removal, not recorded |
| `vocabulary` | `$.terms.provenance` | proposed removal, not recorded |
| `vocabulary` | `$.terms.provider` | proposed removal, not recorded |
| `vocabulary` | `$.terms.rendering` | proposed removal, not recorded |
| `vocabulary` | `$.terms.requirement` | proposed removal, not recorded |
| `vocabulary` | `$.terms.requirement_closure` | proposed removal, not recorded |
| `vocabulary` | `$.terms.resolution` | proposed removal, not recorded |
| `vocabulary` | `$.terms.semantic_owner` | proposed removal, not recorded |
| `vocabulary` | `$.terms.synthesis` | proposed removal, not recorded |
| `vocabulary` | `$.terms.technology_profile` | proposed removal, not recorded |
