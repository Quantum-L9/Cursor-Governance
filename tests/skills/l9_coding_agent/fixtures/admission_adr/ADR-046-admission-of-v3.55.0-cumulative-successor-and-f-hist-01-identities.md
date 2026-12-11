# ADR-046 — Cumulative admission of v3.55.0 (v3.49.0–v3.55.0) and forward admission of the F-HIST-01 identities

**Status:** Accepted for semantic-foundation v3.55.0. The repository owner confirmed admission on 2026-12-09 for the exact subject `ADMIT-SUBJECT v3.55.0 4ab86c409d815ff912b5c2d5ceb8bea290281dd2 sha256:d9de38a8f78cb4237fcdcbc0d8f750dfd39c4f93e971cb26d81c28e3f83b59e0 verify=PASS`, requested in the admission packet Quantum-L9/.github#345 (head `de46d635470352df052ab3d81b0a3053ff0c047f`) and relayed verbatim to the session that wrote this record (`session_0144YsS2u9QRagLBMTLstqma`). As the decision states, it takes effect upon the operator-approved merge of ADR-046 following successful final qualification: this record is in force only from the `main` commit that merges the finalization pull request adding it. It is the explicit decision record that `semantics/authority_model.yaml#admission_rules` requires. The owner wrote:

> ADMIT-SUBJECT v3.55.0 4ab86c409d815ff912b5c2d5ceb8bea290281dd2 sha256:d9de38a8f78cb4237fcdcbc0d8f750dfd39c4f93e971cb26d81c28e3f83b59e0 verify=PASS
>
> I admit Semantic Foundation v3.55.0 as the cumulative additive successor to v3.48.0, covering v3.49.0–v3.55.0 and the ten F-HIST-01 identities, exactly as bound by the approved semantic tree and subject digest above, at decision revision d5e38fdcffb104ede3a98fadc117b5d388190061.
>
> This decision takes effect upon the operator-approved merge of ADR-046 following successful final qualification.
>
> This admission grants no credential, Memory access, namespace, domain binding, execution, merge or deployment authority, and establishes no qualified compiler realization.

## Subject

| Item | Value |
|---|---|
| Release | Semantic Foundation **v3.55.0**, cumulative additive successor to v3.48.0, covering the candidates v3.49.0, v3.50.0, v3.51.0, v3.52.0, v3.53.0, v3.54.0 and v3.55.0. None of v3.49.0–v3.54.0 is admitted separately. |
| Approved semantic tree | Coordinate 1, the semantic subject: `semantics/` tree `4ab86c409d815ff912b5c2d5ceb8bea290281dd2`. `main` first carries it at `067fb47bf59d70fe17042a6a84574adc3eb94ce1` (Quantum-L9/.github#327), and it is unchanged through `main` `d5e38fdcffb104ede3a98fadc117b5d388190061`. The admission commit changes no `semantics/` file. |
| Decision revision | Coordinate 2: the owner's confirmation binds the subject at revision `d5e38fdcffb104ede3a98fadc117b5d388190061`, where the subject, the digest and the gate were computed. |
| Admitted base | v3.48.0 (ADR-045), measured from its verified approved subject: `semantics/` of `62055483679ba84c9dc94a375a351f70e01a5939` (tree `13fc1cf1ac2d386bf567c9322fe45efa6f9c9db3`), not its admission commit `575ed15`. |
| Subject digest | `sha256:d9de38a8f78cb4237fcdcbc0d8f750dfd39c4f93e971cb26d81c28e3f83b59e0`: the canonical-JSON digest of the 67 subject records (`check_admission_closure.py` `digest(registration(...).records)`, registration `pass`, no gaps), identical at `067fb47` and `d5e38fd`. |
| Target class and authority | Canonical global semantics. `Quantum-L9/.github` owns them, and its repository owner holds `target_class_authority`. |

## Admitted definitions

New or changed since the admitted base (`discover_admission_subject.py`, automatic base, status `pass`, no unclassified changes):

- `l9.source/repository-spec-schema@1`, `l9.source/workflow-calculus@1`, `l9.source/workflow-spec-schema@1` (new canonical sources).
- `l9.source/binding-catalog@1`, `l9.source/ir-catalog@1` (changed ledgers: the v3.50.0 dependency target binding `l9.binding/python-dependency-package@1` and the implementation-ir/v2 transitions, Quantum-L9/.github#305).
- `l9.projection/auditor-execution@2`, `l9.projection/strategic-planner-value@2` (projection profiles), `l9.compose/strategic-planner-value@2` (composition profile).
- Payload schemas: `auditor_execution_projection_v2.schema.yaml`, `strategic_planner_value_projection_v2.schema.yaml`, `strategic_planner_value_composition_v2.schema.yaml`, `implementation_ir_v2.schema.yaml` (`l9.schema/implementation-ir@2`, #305), `harness_surface_v2.schema.yaml` (`l9.schema/harness-surface@2`, Quantum-L9/.github#306), `port_obligation_ir.schema.yaml`.
- Compiler artifacts: `l9.selector-model/global@2` (`semantics/selector_model_v2.yaml`, successor of the admitted `l9.selector-model/global@1`), `l9.compiler/generic@1` (`semantics/compiler_contract.yaml`, declared revision).
- Vocabulary term `strict_descriptor_dialect` (declared revision).

Forward admission of the ten F-HIST-01 identities (`docs/verifier-ledger/F-HIST-01.md`), unchanged in bytes and admitted here by name:

- `strategic_cognition_model`, `strategic_plan_model`, `strategic_plan_graph_schema`, `affected_strategic_closure_schema`, `strategic_planning_episode_schema`, `strategic_plan_revision_candidate_schema`, `strategic_plan_metacognitive_analysis_schema` (source classes, introduced unnamed with v3.28.0).
- `l9.source/architecture-patterns@1`, `l9.source/semantic-dependency-model@1` (canonical sources, with their source classes `architecture_patterns` and `semantic_dependency_model`), and `implementation_ir.schema.yaml` (introduced unnamed with v3.32.0).

Declared revisions: `vocabulary_terms:strict_descriptor_dialect`, `compiler_artifacts:l9.compiler/generic@1`.

The `generic_compiler_manifest.yaml` (`l9.generic-compiler/global@1`) diff since the base is ten registration-list entries only. Each names an identity admitted above, so it is not a manifest revision. Its full bytes (sha256 `a8c496ff9f977f9500992e0691431636651413816b6c8f81b27d4260f877c799`) are bound by `docs/semantic-foundation/v3.55.0/HASHES.sha256` and by the approved tree.

## Evidence relied on

- Discovery and scope at `d5e38fd`: discovery `pass`. With the declared subject, scope `pass`: nothing omitted, no undeclared revision, and the declared-but-unchanged set is exactly the ten F-HIST-01 identities.
- Criterion (iii): the predecessor-unadmitted keys in this subject are exactly the 19 keys of F-HIST-01, all named above.
- Release: inventory 180 hashed files and 131 semantic files, `pass`. Sequence `pass`, with v3.55.0 the open candidate.
- Local qualification: native validator `pass`; `make validate` 522 tests OK (1 skipped); `make check` `pass`.
- CI: the full-suite obligation (Core `Analyze (central Core)`, receipt `l9.core-analyze-receipt/v3`) is evaluated against the admission pull request's own Core run before merge.
- Candidate rehearsal (packet README section 11): candidate authority at the admission pull request head `144860e28cc04156cce79f9aa6961fe5209d5ce4` (`semantics/` tree `4ab86c4`), compiler `Quantum-L9/l9-semantic-compiler-engine` `main` `2a8fc06` (0.20.0), route `--pending-admission-gate l9.semantic-compiler.gate/membership-closure-pending-foundation-admission@1`. All labelled pending admission. Results:
  - `l9.projection/auditor-execution@2` (3 artifacts) and `l9.projection/strategic-planner-value@2` (5 artifacts) `pass`, no unresolved criteria. The `reference_closure` members are 23 and 13 respectively.
  - `l9.compose/strategic-planner-value@2` `pass`, including all four `required_provenance` criteria.
  - The compiler's gated `verify-projection` passes all 8 projection artifacts. Two producer runs are byte-identical (18 files).
  - Negative controls are all rejected. Without the gate: `UNKNOWN_SEMANTIC_OPERATOR`. With a wrong gate: `INVALID_REQUEST`. With an unsealed tamper: `REVISION_MISMATCH`. Dropping, adding or reordering closure members: `SEMANTIC_DIVERGENCE`.
  - The admission gate's own independent verifier reports `fail` on the two `l9.source/invariants@1` closure artifacts. It only parses `l9.selector/v1` and expects one receipt input, so it cannot evaluate `reference_closure` or its root source `l9.source/contracts@1`. A compiler-independent recomputation from the ledger (the rehearsal's `supplement.py`) gives the same 23 and 13 members, byte-equal payloads, and no schema gaps. This is a gate-tool gap, not a subject defect (see below).
  - This is candidate evidence, not a qualified run over admitted inputs. Downstream usability remains Unknown until the compiler's lock binds v3.55.0 and the downstream rung passes.

## Unresolved, not admitted as resolved

Compiler state, read from compiler source at `main` `2a8fc06` (0.20.0). Three things are kept distinct here. **Implementation exists**: the code is on the compiler's `main`. **Admitted activation**: the compiler's lock and authority pin bind admitted v3.55.0, so the code runs on admitted inputs without a pending-admission gate. **Independently qualified realization**: a producer run passes over admitted inputs with independent verification.

| Item | Implementation exists | Admitted activation | Qualified realization |
|---|---|---|---|
| Implementation IR v2 emission (compiler #138) | yes, behind the implementation-ir v2 pending-admission gate | no: pin `_CANONICAL_AUTHORITY_REVISION` = `575ed15e` (v3.48.0), lock `assumed_admitted_bundle` | no: the gated `implementation-build` refuses the compiler's own `dependency` product (`UNRESOLVED_REFERENCE`, `--target-binding`) |
| Dependency selection (compiler #142) | yes, behind the same gate | no | no |
| `python_ecosystem_unresolved` (v3.50.0) | emitted unconditionally on every path | n/a | no: owned by l9-cognitive-runtime-next's admitted Python ecosystem |
| `reference_closure` projection and composition (selector-model@2) | yes, behind the membership-closure gate | no | candidate evidence only (rehearsal above) |
| `required_provenance` composition criteria | yes: all four are evaluated and pass in the rehearsal | no | candidate evidence only |
| `port_obligation_ir` (v3.49.0) | standalone gated command; not wired into the build pipeline | no | no: no qualified solver, and the standalone command reads the compiler's own lock, not this subject |
| `harness_surface_v2` `data_files` (v3.51.0, #306) | no: the compiler does not consume `data_files` | no | no |
| Seed check (v3.52.0) | WorkflowSpec seed check bound to its schema; RepositorySpec seed check not implemented | no | no |
| Workflow bindings (v3.55.0) | the compiler lock records them as assumed through a local patch; blocked on Quantum-L9/.github#323 | no | no |
| Fixture-context idempotency (#304) | no | no | no |
| Authoritative-state fixture profiles (G8) | detection only | no | no |

Earlier drafts recorded `required_provenance` as an unresolvable declaration for "compiler 0.10.0". That wording came from the admission gate script's stale vocabulary. Compiler 0.20.0 evaluates all four criteria, so it is no longer a compiler limitation. The stale wording in the gate script is a gate-tool defect. It is corrected separately and does not change this subject.

Prerequisites for activation, before the compiler's lock switches from `assumed_admitted_bundle` to v3.55.0:

- Divergence: compiler change f590ab3 (compiler #157) removed `calculus_ref` from `required` in the compiler's copy of `workflow_spec`. The admitted v3.55.0 bytes (`semantics/workflow_spec.schema.yaml`, sha256 `547e6e3b…`) keep `calculus_ref` required. The compiler copy must be reconciled to the admitted bytes, not the other way round.
- The two workflow bindings (#323).
- The admission gate's downstream verifier must learn `reference_closure` and the closure root-source input. Until then, its downstream rung reports `fail` for this subject even after admission.

Release-recorded unknowns carried unchanged: v3.50.0 `artifact_form_vocabulary_unadmitted`.

Known semantic gap admitted unresolved (found after the decision, at the same tree, by the compiler's dry-run repin with a minimal ordinary Dependency): the approved tree cannot express a dependency with no composition root by design. `product_kinds.yaml` `kinds.dependency.requires` includes `consumer_owned_process_lifecycle`. The rules of `l9.binding/python-dependency-package@1` (`binding_catalog.yaml`) include `emits_no_composition_root_process_entrypoint_or_lifecycle_control_because_the_consumer_owns_the_process_lifecycle`, and the binding declares no `maps.composition_root`. Yet `implementation_ir.schema.yaml` and `implementation_ir_v2.schema.yaml` both require `composition.root`, with `binding_map: composition_root` and `disposition` limited to `generable`, `bound` or `unresolved`. Every dependency Implementation IR therefore carries an unresolved composition root, and Quantum-L9/.github#305 cannot close on v3.55.0 alone. This admission does not change the approved tree to fix it. The resolution is a Foundation successor decision in the Implementation IR schema, for example a `composition.root` that is absent or `not_applicable` when the selected binding's product kind requires `consumer_owned_process_lifecycle`. Until then, the compiler reports the root as a typed, owned Unknown naming these three coordinates, with owner Quantum-L9/.github.

Outstanding obligations after admission:

| Workstream | Foundation | Downstream |
|---|---|---|
| #305 Dependency realization | Admit (this subject); then decide the successor Implementation IR composition-root disposition for consumer-owned lifecycles (known gap above) | Activate and prove Dependency realization |
| #306 / G1-D harness-surface v2 | Admit (this subject) | Consume harness data files and execute State conformance |
| #304 / G3 fixture-context idempotency | Prepare and admit (not in this subject; candidate Quantum-L9/.github#346) | Propagate and verify transport idempotency |
| G8 authoritative-state fixture profiles | Admit the four profiles `l9.fixture-profile/authoritative-state-{core,capability,runtime,adapter}@1` (not in this subject; Foundation owns the admission decision; candidate Quantum-L9/.github#347) | Rebind and qualify State (Quantum-L9/l9-state#6) |

## What admission does not establish

No credential, Memory access, namespace, domain binding, execution, merge or deployment authority. No qualified compiler realization. Admitted semantics and qualified compiler realization stay distinct.

## Consequences

- v3.55.0 becomes `ADMITTED ADDITIVE SUCCESSOR`. Its status lines change, and its ADR count and HASHES include this record.
- v3.49.0–v3.54.0 stay as candidate records whose meaning is admitted through v3.55.0's tree.
- F-HIST-01's ten identities become admitted. Consumers relying on them now rely on admitted semantics; the consumers themselves are not admitted or qualified by this record. The ledger records the closure.
- The compiler lock can then move from `assumed_admitted_bundle` to v3.55.0 (phase 2, downstream activation).
