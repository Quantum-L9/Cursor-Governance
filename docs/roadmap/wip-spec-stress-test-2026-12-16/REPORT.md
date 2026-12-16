# l9-wip semantic spec stress test against the semantic compiler

**Date:** 2026-12-16. **Engine:** `Quantum-L9/l9-semantic-compiler-engine@2b50c3192256eceb3f5a3a8b67383f38a268e6c2` (factory pin, 0.22.1). **Authority:** `Quantum-L9/.github@88f6f96c2c1d7b61d7be3ede05df603f2174110b` (v3.55.0, the engine's canonical pin). Every judgement below cites that Foundation revision, not another spec.

**Rule applied:** every semantic in a spec comes from `Quantum-L9/.github`. Nothing in the revised specs is taken from the compiler. Where the compiler requires something Foundation does not define, the spec is left without it and the gap is the compiler's.

## Scope

Every ProductTopology / RepositorySpec / WorkflowSpec 3-pack on any `Quantum-L9/l9-wip` branch, except `l9-state` (already compiled; omitted on request). `l9-testkit` carries a ProductTopology only and is not a 3-pack.

| Pack | Source (l9-wip branch @ commit : path) |
|---|---|
| learning-foundry | `node-l9-learning-foundry@c41645b2094711e590d8ccc2611fe282ceff0b06:l9-learning-foundry/` |
| strategic-planner | `node-l9-planner-metaplanner@fdb17bffe2c784fdb1842d0f085acb97ca5b6545:L9_Planner_MetaPlanner_Canonical_Candidates/strategic-planner/` |
| strategic-meta-planner | same commit, `.../strategic-meta-planner/` |
| canonical-node-template | `node-canonical-node-template@c7c684120759b0f790404d6e997a85dc3ca53f26:canonical-node-template/` |
| semantic-compiler | `node-l9-semantic-compiler@42c5ee0df293cdc6c43edf7fdcac88fb4c6b82e7:l9-semantic-compiler/` |
| semantic-compiler-v0.9.3 | `node-l9-semantic-compiler-v0.9.3@1f08dca6023c42e84e33dc9a4fa23dff4d454c3d:l9-semantic-compiler/` |

Original blob SHAs and sha256 of every root are in `SOURCES.txt`.

## Results

`product-lock` then `product-build`, exit codes, and the first refusal or the gate count.

| Pack | Original | Revised (this directory) |
|---|---|---|
| learning-foundry | lock 2: `workflow.calculus_ref` blank | lock 1: compiler crash F-01. With ordinals added in a diagnostic copy only: lock 0, build 2, 16/25 gates |
| strategic-planner | lock 2: `workflow.calculus_ref` blank | lock 0, build 2, **18/25** gates |
| strategic-meta-planner | lock 2: `workflow.calculus_ref` blank | lock 0, build 2, **18/25** gates |
| canonical-node-template | lock 2: `workflow.id` blank | unchanged stop (a template; its identity fields are null by design) |
| semantic-compiler | lock 2: `calculus_ref` `l9.workflow-calculus/v1` unadmitted; inside an engine tree, lock 2 on role-only inputs (F-12) | not revised (F-13) |
| semantic-compiler-v0.9.3 | lock 2 outside the engine tree; inside an engine clone lock 0, build 2 | not revised (F-13) |

Remaining failed gates after revision:
- **Planners:** `capability_closure_resolved` (F-05), `product_topology_exact_binding_current`, `self_host_current_root_revisions_resolved` and `source_product_topology_valid` (all F-04), `required_ports_resolved` and `required_adapters_resolved` (F-03, F-11), and `unresolved_hard_semantic_gaps_empty` (open product decisions).
- **learning-foundry (diagnostic):** the same, plus `product_topology_schema_valid` (F-05) and `repository_structure_realized` (pre-birth).

Five of the planners' seven failing gates are compiler requirements with no Foundation basis.

## Findings

Owner: **S** spec, **C** compiler, **F** Foundation, **F+C** both.

| ID | Owner | Finding | Evidence |
|---|---|---|---|
| F-01 | C | A WorkflowSpec pass without `ordinal` crashes the engine with an uncaught `KeyError` at `passes/validate.py:466` instead of a typed refusal. The requirement itself has no Foundation basis: `workflow_calculus.yaml` admits graph composition (`composition.graph`), and `workflow_spec.schema.yaml` types `passes` only as an array. learning-foundry's dependency-graph passes (`needs`) are valid calculus and still cannot compile. | `learning-foundry/evidence/revised-product-lock.stderr.txt` |
| F-02 | C | `resolved_manifest_gate` reports booleans only. No schema violation, binding sub-check, unresolved port or capability is named, so diagnosis needed the engine's internal `schema_violations` and resolver functions. | this report's diagnosis |
| F-03 | F+C | Port and capability contracts resolve only through target-owned sources (`port_binding_list.resolution`: "the product declared contract authority"). Foundation never defines how a product declares an external contract authority, and the compiler indexes only files inside the target root. The planners' contracts are admitted Foundation schemas (`l9.schema/strategic-planning-episode@1` and others, present at the pin), so their ports can never resolve. Counterfactual: with those ids resolvable, both planners' ports resolve. | resolver re-run in this report's diagnosis |
| F-04 | C | The compiler requires `provenance.current_revision` in all three roots (gates `self_host_current_root_revisions_resolved`, `product_topology_exact_binding_current`, `source_product_topology_valid`). `product_topology.schema.yaml` `provenance` declares only `authority_ref`, `source_revision`, `source_refs` and `predecessor_topology_ref`. The specs are left without the field, `revision_ref` stays null, and these gates fail on a requirement Foundation does not make. | schema line 427 |
| F-05 | C | Foundation defines the capability entry in `capabilities.yaml` `capability_entry_contract`: `id, semantic_owner, semantic_scope, purpose, effect_class, requires, authorization_requirements`. The compiler instead requires `capability_ref` and `contract_refs` (`capability_closure_resolved`), which are not Foundation names. The planners' entries already follow Foundation; learning-foundry's did not (pass 2). Foundation leaves `capability_requirement_list` and `unknown_list` item shapes undefined. (Corrected in pass 2: this row first said the capability entry shape was undefined.) | `capabilities.yaml` |
| F-06 | F (and C) | Every WorkflowSpec examined uses `consumes`/`produces`/`block_conditions` passes instead of the calculus step primitive `id, operation, preconditions, inputs, outputs`. That covers all six packs, the engine's own self-host roots and COG v0.7. The schema never binds `passes` or `transitions` to the calculus primitives, and the compiler checks neither, so the primitive is unenforced everywhere. | step vocabulary table, below |
| F-07 | S | `workflow.calculus_ref` is blank (learning-foundry, both planners, template) or names the unadmitted `l9.workflow-calculus/v1` (semantic-compiler). The only admitted calculus is `l9.workflow-calculus/global@1`. | revised |
| F-08 | S | `admission.subject: exact_product_revision` is not admitted. `authority_model.yaml` `l9.authority/product-admission` lists only `exact_product_topology` and `exact_product_release`. It originates in **canonical-node-template** and propagated to learning-foundry, both planners and both compiler packs. The engine's live roots already use `exact_product_topology`. | revised |
| F-09 | S | `lifecycle.family_ref: null` (template, learning-foundry, both planners). It is required; `lifecycle.yaml` defines family `product_topology`. | revised |
| F-10 | S | Port, adapter and capability entries lacked the identities `product_topology.schema.yaml` `entry_shapes` requires (`port_ref` and `contract_refs`; `adapter_ref` and a port link), and RepositorySpec bindings had a null `revision_ref` and digest. | revised |
| F-11 | S | Real gaps that stay open: learning-foundry's outbound ports `inference`, `evaluation` and `simulation` declare no contract (new material Unknown), and its own contracts (`experiment-request`, `experiment-result`, `experiment-evidence` `@candidate`) are unauthored (its existing Unknown). The planners' `provider_adapter` realizes no declared port (their existing WO3). | revised Unknowns |
| F-12 | S, C | The semantic-compiler RepositorySpec declares authoritative `compiler_domain` entries with a role and no path (S); the compiler's refusal lists them as `None` instead of naming the role (C). | `semantic-compiler/evidence/in-engine-tree-product-lock.stdout.yaml` |
| F-13 | S | Both wip semantic-compiler packs are superseded by the engine's in-repository roots, the same subject maintained by its owner, so they are not revised here. Revising them would fork a live spec. Inside an engine clone, v0.9.3 reaches build 2 on `admission_authority_resolved` (F-08), conformance profile currentness and binding, ledger paths and structure provenance. | `semantic-compiler-v0.9.3/evidence/` |
| F-14 | S | Stale material Unknowns claimed the WorkflowSpec and RepositorySpec schemas and the calculus were unadmitted. All three are admitted at the pin. They are removed from the specs, because Foundation defines no record shape for a resolved Unknown. Each one is kept verbatim with its resolution in that pack's `CHANGES.json`. | `CHANGES.json` |

### Step vocabulary (F-06)

Each spec's passes against the calculus step primitive.

| WorkflowSpec | Steps | Calculus fields missing | `ordinal` |
|---|---|---|---|
| learning-foundry | 9 | inputs, operation, outputs, preconditions | no (graph via `needs`) |
| strategic-planner | 6 | inputs, outputs, preconditions | yes |
| strategic-meta-planner | 5 | inputs, outputs, preconditions | yes |
| semantic-compiler, v0.9.3 | 18 | inputs, outputs, preconditions | yes |
| engine's own roots (`2b50c319`) | 18 | inputs, outputs, preconditions | yes |
| COG v0.7 (Cursor-Governance) | 4 | inputs, outputs, preconditions | yes |

## What was revised, and how

- **Scope:** learning-foundry, strategic-planner, strategic-meta-planner and canonical-node-template only. Each `CHANGES.json` lists every edited block and the Foundation coordinate that decides it.
- **Values changed, all from Foundation:**
  - `workflow.calculus_ref`, to `workflow_calculus.yaml`.
  - `admission.subject`, to `authority_model.yaml`.
  - `lifecycle.family_ref`, to `lifecycle.yaml`.
- **Fields added:** `port_ref`, `contract_refs`, `adapter_ref` and port links on ports and adapters, as defined by `product_topology.schema.yaml` `entry_shapes`. Contract refs come only from each topology's own `contracts`. The planners' are admitted Foundation schemas.
- **Computed fact filled:** `product_binding.topology.digest`, the raw sha256 of the revised topology.
- **Removed:** material Unknowns that the admitted Foundation contradicts (F-14). Each is recorded verbatim in `CHANGES.json`.
- **Not added, because only the compiler asks for them:** `current_revision` (F-04), and `capability_ref` and `contract_refs` on capabilities (F-05).
- **Not applied:** the F-01 ordinal workaround.
- **Left as is:** the planners' null repository identity, which is a real open decision.
- **Loss check:** edits are block-scoped and untouched blocks keep their bytes. A leaf-by-leaf comparison shows the only value removed outside the Unknowns is `exact_product_revision` (F-08).

## Pass 2: Unknowns re-homed into Foundation semantics

All 40 open material Unknowns were checked against `Quantum-L9/.github@a30491ef` (latest admitted, v3.60.0). The files used are identical at the compiler pin `88f6f96c`. Most were not open product meaning. Each went one of three ways:
- Into a field Foundation already defines.
- Into a state Foundation already names.
- Into an obligation Foundation assigns to release, runtime admission or per-run input.

Those were moved verbatim to `unknowns.non_material`. The reason and its Foundation coordinate are in `CHANGES.json` (`pass_2`).

| Pack | Material before | Material after | Re-homed |
|---|---|---|---|
| learning-foundry | 14 | 7 | 11 |
| strategic-planner | 13 | 2 | 13 |
| strategic-meta-planner | 13 | 2 | 13 |

Re-homed by class, each with its Foundation coordinate:
- **Runtime identity:** runtime, constellation, actor and surface identity are resolved at runtime into the identity assertion, and the schema says not to author them (`product_topology.schema.yaml` semantic rule `dynamic_identity_is_resolved_into_identity_assertion_not_authored_as_static_session_fact`; `identity_model.yaml` `dynamic: true`).
- **Release:** release identity, revision and release conformance belong to `l9.contract/product-release@1`, because ProductTopology is release-independent.
- **Admission:** "not admitted" is lifecycle state `candidate`. Node runtime admission is the `runtime_admission` chain in `product_kinds.yaml`.
- **Per-run inputs:** grants and digests follow `workflow_calculus.yaml` `missing_required_input_remains_blocking_or_unknown_per_workflow_contract`.
- **Authorization:** invocation authorization is the capability state `authorized` from the governing authority.
- **Plan revision:** the admission protocol is defined by `strategic_plan_revision_candidate.schema.yaml` and the authority-candidate-admission pattern. Outcome evidence is `outcome_evidence_refs` under `l9.contract/evidence-and-receipt@1`.

Fields set from Foundation:
- `admission.kind_specific_requirements`: the node kind's `requires` names appended.
- `build.compilation_profile_ref: l9.compilation/product-build@1`.
- `distribution.release_contract_refs: [l9.contract/product-release@1]`.
- RepositorySpec `identity.class: l9.repository-class/l9@1`, the only admitted class. The planners' `product-source-repository` is not admitted.
- `provenance.product_topology_digest`: the raw-byte digest.

learning-foundry only:
- `identity.dimensions.product.identity_ref`, reused from `product.id`.
- Capability `id`, `semantic_owner` and `semantic_scope`, reused from the spec.

Defects fixed in the planners:
- `effects.effect_classes` now equals the capability's `effect_class`.
- Identity and authority contracts were removed from `transport_contract_refs`; both stay in `requirements.contract_refs`.
- strategic-planner's negative `consequential_operations` entry was removed.
- strategic-meta-planner gained `l9.contract/evidence-and-receipt@1`.

Still material, with owner:

| Unknown | Packs | Owner |
|---|---|---|
| No admitted health, readiness or Gate transport contract (0 of 32 in `contracts.yaml`). Preconditions `health_contract_exists` and `gate_sdk_contract_is_available` are unmet. | all three | Quantum-L9/.github |
| `capability_identity_is_registered` unmet; the capability catalog admits 0 capabilities | all three | Quantum-L9/.github |
| `l9.schema-definition/v1` interpreter referenced but undefined; no validation binding admitted | learning-foundry | Quantum-L9/.github |
| Request/result schema and evaluator extension contract unauthored | learning-foundry | product |
| Outbound ports inference, evaluation, simulation have no contract | learning-foundry | product |
| Capability `effect_class`, `requires`, `authorization_requirements` not authored | learning-foundry | product |
| Durable job/State binding; no admitted State capability | learning-foundry | product with Quantum-L9/.github |

Compile at the pin is unchanged: both planners at 18/25, learning-foundry diagnostic at 16/25. The planners' `unresolved_hard_semantic_gaps_empty` now fails only on the two Foundation gaps. Their other five failing gates are the compiler requirements in F-03, F-04 and F-05.

Not resolved by Foundation, and needing your decision:
- The planners' repository name. `canonical_repository` is optional and the compiler may not invent it; it now sits in `non_material`.
- Registry admission of all three repositories and products.

## Not run

- The engine `self-host` path.
- Conformance, `implementation-build` and `birth-closure`.
- Foundation main (`56e0bb25`) for anything except `requirement_model.yaml`.
- Native compile of the engine's live roots through their own committed lock. Its shape is not a derived v3 lock, so `product-build` refuses it.
