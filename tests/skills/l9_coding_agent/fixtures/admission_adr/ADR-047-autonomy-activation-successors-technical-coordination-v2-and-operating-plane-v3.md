# ADR-047 — Autonomy activation successors: technical-coordination@2 and cursor-governance-operating-plane@3

**Status:** Accepted for semantic-foundation v3.56.0. On 2026-12-11 the repository owner confirmed admission for the exact subject `ADMIT-SUBJECT v3.56.0 8c8de16a2547f3cb7df86d148dd919ae66d487c7 sha256:a7a15350aa62bc975ba70bd06bd5fe3fac909fbf8ea4c7a55aba3784f848c963 verify=PASS`. The decision was relayed verbatim from the operator by the Master CTO session `session_01X2K62Gh7V5LnmLoJUTdmBV` at 2026-12-11T02:03Z, and by the Foundation CTO session `session_01X2K62JEPCnCdPGWqxz7JPJ` (`[FND-A46]`) to the session that wrote this record. The candidate is Quantum-L9/.github#358, head `5bf26f004e10ac94a59ad84281ad4205775bffa9`. As the decision states, it takes effect upon the operator-approved merge of ADR-047 following successful final qualification. This record is in force only from the `main` commit that merges the finalization pull request adding it. It is the explicit decision record that `semantics/authority_model.yaml#admission_rules` requires. The owner wrote:

> ADMIT-SUBJECT v3.56.0 8c8de16a2547f3cb7df86d148dd919ae66d487c7 sha256:a7a15350aa62bc975ba70bd06bd5fe3fac909fbf8ea4c7a55aba3784f848c963 verify=PASS
>
> I admit Semantic Foundation v3.56.0 as the additive successor to v3.55.0, covering l9.projection/technical-coordination@2 and the operating-plane@3 composition (22 subject records), exactly as bound by the approved semantic tree and subject digest above, at decision revision 5bf26f004e10ac94a59ad84281ad4205775bffa9.
>
> This decision takes effect upon the operator-approved merge of ADR-047 following successful final qualification.
>
> This admission grants no credential, Memory access, namespace, domain binding, execution, merge or deployment authority, and establishes no qualified compiler realization.

The decision binds the approved tree and subject digest above. Those cover exactly the six identities listed under Subject: `l9.projection/technical-coordination@2`, `l9.compose/technical-coordination@2`, `l9.projection/cursor-governance-operating-plane@3` and the three payload schemas.

## Context

ADR-035 (v3.38.0) admitted L9-AUTONOMY-001/002/003 and the vocabulary terms `decision_resolution_class`, `material_decision_escalation` and `bounded_replanning`. Two existing projection families do not yet carry all of them:

- `l9.projection/technical-coordination@1` (ADR-036, v3.39.0) selects AUTONOMY-001/002, `decision_resolution_class`, `material_decision_escalation` and `bounded_autonomy`, but not L9-AUTONOMY-003 or `bounded_replanning`.
- `l9.projection/cursor-governance-operating-plane@2` selects every global invariant (all three autonomy invariants included) and `bounded_autonomy`, but none of the three autonomy terms.

Consumers bound to these projections therefore do not receive the complete admitted autonomy semantics. The scope is set by Quantum-L9/Cursor-Governance `docs/campaigns/12-10-26/autonomy/03-…` and `04-pr-scope-activate-existing-l9-bounded-autonomy.md` at `2b7e557b18f729cf93e906a24d08011f56a5ff9e`. It is activation, not development: no new invariant, term, contract, source class, selector grammar, compiler feature or validator rule.

## Decision

Register three additive successors. Each keeps every predecessor selection in order and appends only the delta shown.

| Successor | Predecessor | Added selectors |
|---|---|---|
| `l9.projection/technical-coordination@2` | `@1` | `$.terms.bounded_replanning`; `$.invariants[?(@.id=="L9-AUTONOMY-003")]` |
| `l9.compose/technical-coordination@2` | `@1` (behavior) | none; composes `@2`, output `l9.composed-projection.technical-coordination/v2` |
| `l9.projection/cursor-governance-operating-plane@3` | `@2` | `$.terms.decision_resolution_class`; `$.terms.material_decision_escalation`; `$.terms.bounded_replanning` |

The successors keep their predecessor's purpose, class, consumer, forbidden categories and payload validation. Compose `@2` keeps `accepts`, `merge_strategy`, `conflict_result` and `payload_validation` of `@1`. Operating-plane `@3` omits `@2`'s `breaking_changes` block, which describes `@1` → `@2`; `@2` → `@3` removes nothing. The predecessors stay registered, byte-unchanged.

Payload schemas:

- `technical_coordination_v2_projection.schema.yaml` and `technical_coordination_v2_composition.schema.yaml` are rendered by the compiler's `payload_validation.registered_schema_documents()`. The renderer is `Quantum-L9/l9-semantic-compiler-engine@c45df60d65e647424a8e17a04a0c981df3264cdf`, run over a `schema-synthesize` pair at this base. They are not hand-written.
- `cursor_governance_operating_plane_v3_projection.schema.yaml` is the `@2` schema in the same legacy `properties.schema.const` form. Its ids, scope, artifact name, profile reference and const are renumbered to v3.

Registration: three `artifact_schemas` entries, plus `DOMAIN_010_LATER_PROFILES` / `DOMAIN_010_LATER_COMPOSITIONS` bookkeeping in `scripts/validate-semantics.py`.

## Subject

Measured from the admitted base, v3.55.0 (ADR-046, admission commit `88f6f96c2c1d7b61d7be3ede05df603f2174110b`, `semantics/` tree `4ab86c409d815ff912b5c2d5ceb8bea290281dd2`). See `docs/semantic-foundation/v3.56.0/RELEASE_VALIDATION.md` for the approved tree, digests and gate verdicts.

- `projection_profiles`: `l9.projection/technical-coordination@2`, `l9.projection/cursor-governance-operating-plane@3`
- `composition_profiles`: `l9.compose/technical-coordination@2`
- `schemas`: the three files above

No invariant, vocabulary term, contract, source class, canonical source or compiler artifact changes. The six autonomy records are byte-unchanged.

| Item | Value |
|---|---|
| Approved semantic tree | `semantics/` tree `8c8de16a2547f3cb7df86d148dd919ae66d487c7`. It is carried by the candidate head `5bf26f004e10ac94a59ad84281ad4205775bffa9` (Quantum-L9/.github#358, the decision revision) and first reaches `main` at `e2e0bab9fbc3da919c63e84d938eea3553b3f7e3` (merge of #358). The admission commit changes no `semantics/` file. |
| Subject digest | `sha256:a7a15350aa62bc975ba70bd06bd5fe3fac909fbf8ea4c7a55aba3784f848c963` (22 records; ADR-046's method) |
| Target class and authority | Canonical global semantics. `Quantum-L9/.github` owns them, and its repository owner holds `target_class_authority`. |
| Release | Semantic Foundation **v3.56.0**, additive successor to v3.55.0. |
| Candidate pull request | Quantum-L9/.github#358, head `5bf26f004e10ac94a59ad84281ad4205775bffa9` (the approved tree, unchanged by every later commit). |
| Admitted base | v3.55.0 (ADR-046): admission commit `88f6f96c2c1d7b61d7be3ede05df603f2174110b`, `semantics/` tree `4ab86c409d815ff912b5c2d5ceb8bea290281dd2`. |

## Admitted definitions

New since the admitted base, v3.55.0 (`discover_admission_subject.py` with the automatic base: status `pass`, no gaps, no unclassified changes):

- `l9.projection/technical-coordination@2` and `l9.projection/cursor-governance-operating-plane@3` (projection profiles).
- `l9.compose/technical-coordination@2` (composition profile).
- Payload schemas: `technical_coordination_v2_projection.schema.yaml`, `technical_coordination_v2_composition.schema.yaml`, `cursor_governance_operating_plane_v3_projection.schema.yaml`.

There are no declared revisions. No invariant, vocabulary term, contract, source class, canonical source or compiler artifact is new or changed. The `generic_compiler_manifest.yaml` diff since the base consists of three registration-list entries, each naming a schema admitted above, so it is not a manifest revision.

## Evidence relied on

- Discovery at #358's head: status `pass`, no gaps. The subject is exactly the six identities above, and every required dependency is admitted or in the subject. `--declared` exits 0.
- `check_admission_closure.py --require released` at `5bf26f00`, with the pull request's own Core run as `--ci-evidence`: verdict **RELEASED_CANDIDATE**, `unresolved_obligations` empty.
  - The run is `Analyze (central Core)` 48677760307, attempt 1, `pull_request`. Core `c0e7cd53bad52bd074d79207f213eee8bea83a55` is identical to Core `main`. The tested merge is `ccbe97227559295a94772cca14591f8f1314af27`.
  - The run's Core analyze receipt (`l9-core-analyze-receipt-48677760307-1-org-semgrep`) satisfies the suite completeness obligation.
- Registration, release (inventory and sequence) and local validation all `pass`: `validate-semantics.py`, `make validate` (525 tests OK) and `make check`.
- Structural delta (`docs/candidates/autonomy-activation-successors/verify_delta.py` against `main`): 50/50 `pass`.
- Every check-run at #358's head is `success` or `skipped`.

## What admission does not establish

No credential, Memory access, namespace, domain binding, execution, merge or deployment authority. No qualified compiler realization: no producer run over admitted inputs has been made for these profiles. No consumer rebinding and no universal runtime activation.

## Consequences

- v3.56.0 becomes `ADMITTED ADDITIVE SUCCESSOR`. Its status lines change, and its ADR count and HASHES include this record.
- Technical-coordination roles and the shared operating plane can consume the complete admitted autonomy semantics through existing projections and the existing compiler, once they bind TC@2 / operating-plane@3.
- `@1`/`@2` stay valid. Rebinding consumers is downstream work (Cursor-Governance).

## Links

- Candidate: Quantum-L9/.github#353 (`docs/candidates/autonomy-activation-successors/`).
- ADR-035 (autonomy semantics), ADR-036 (technical coordination projection), ADR-046 (admitted base).
