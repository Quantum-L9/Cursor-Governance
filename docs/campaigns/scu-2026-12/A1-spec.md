# A1 — GAR pattern-first consumption

Campaign `scu-2026-12` (Semantic Capital Utilization), sub-campaign `scu-2026-12-gov`.
Lane A1. Builder spec; the code in this pull request implements it.

## Objective

Architect mode consumes established meaning before it adds any. For a subject it resolves
obligations, finds applicable patterns in the architecture projection it already binds,
evaluates each pattern's preconditions, guarantees and forbidden uses, composes the
survivors, names the residual demand, and expresses the architecture as a delta:

> existing obligations + selected patterns + new domain meaning

The delta is written only in the output fields of the canonical `architecture_synthesis`
contract. Architect mode defines no format of its own.

## Authority (read-only, cited)

| What | Where |
|---|---|
| `architecture_synthesis` (inputs, process, output) | `Quantum-L9/.github` `semantics/architecture_patterns.yaml` @ `a960d98ac2719fc912f959c1495d33dce068b140` (lines 742–777) |
| `architecture_synthesis_may_not_invent_domain_law`, `product_kind_obligations_precede_architecture_synthesis` | same repository, `semantics/architecture_rules.yaml` @ `7ed3ac561c24443b4d687511beab8be940ef527f` (global rules) |
| Bound bundle | [`generated/governance/domain_architecture/`](../../../generated/governance/domain_architecture/bundle.lock.json): `l9.projection/architecture@1`, authority revision `acbd296b0714d83000e4262c737e4aa34ace32d3`, compiler `l9-semantic-compiler` 0.10.0, composition digest `sha256:4075cd80…af6`, source class `architecture_patterns` |
| Binding | [`governance/projection-bindings/architecture.yaml`](../../../governance/projection-bindings/architecture.yaml) (unchanged) |
| Coding-agent projection | `l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`, ADMITTED_AND_CURRENT; contracts `l9.contract/authority-boundary@1`, `l9.contract/monotonic-subordination@1`; invariants L9-OWNER-001, L9-DERIVED-001 |

`a960d98` is an ancestor of the bundle revision `acbd296`, and the file is unchanged from
`acbd296` to the current authority `origin/main` `7ed3ac5`.

The canonical output fields are:
`architecture_ir`, `selected_pattern_refs`, `rejected_pattern_refs`,
`unresolved_pattern_gaps`, `architecture_validation_requirements`.

## Contract change

[`governance/architect-mode/MODE.yaml`](../../../governance/architect-mode/MODE.yaml) gains
`pattern_first_consumption` (version 1.1.0):

- `projection: l9.projection/architecture@1`, `source_class: architecture_patterns`,
  `synthesis_contract: architecture_synthesis` — the existing binding, no new binding,
  bundle or schema.
- `authority` cites the path and revision above.
- `procedure`: six ordered steps. Each names the canonical synthesis process steps it
  performs; together they cover the canonical process exactly once.

| Step | Canonical process |
|---|---|
| `resolve_obligations` | `resolve_required_patterns_from_product_kind`, `resolve_required_patterns_from_product_archetype` |
| `find_applicable_patterns` | `project_applicable_patterns`, `resolve_patterns_from_capability_requirements` |
| `evaluate_preconditions_guarantees_forbidden_uses` | `reject_patterns_with_unsatisfied_preconditions`, `reject_forbidden_pattern_combinations`, `validate_required_guarantees`, `validate_authority_boundaries` (pattern fields `preconditions`, `guarantees`, `forbidden`) |
| `compose` | `compose_candidate_pattern_graph` (`composition_rules`, `compatible_with`) |
| `find_residual_demand` | `validate_capability_coverage` |
| `express_delta` | `compile_architecture_ir` |

- `delta.output` is exactly the canonical output list. `delta.parts` partitions it by
  meaning, using only canonical field names:
  - `existing_obligations` → `architecture_validation_requirements`
  - `selected_patterns` → `selected_pattern_refs`, `rejected_pattern_refs`
  - `new_domain_meaning` → `unresolved_pattern_gaps` (status `candidate_requires_admission`:
    residual demand is named, never invented as domain law)
  - `composed_architecture` → `architecture_ir`

## Implementation

[`ops/autonomy/architect_mode.py`](../../../ops/autonomy/architect_mode.py) subclasses the
shared `ProjectionMode` (the shared module is untouched):

- `load_contract` rejects (`REJECTED`) a contract whose section is absent, grants
  permission, is uncited, has steps out of order, or maps a delta part to a field outside
  `delta.output` or leaves an output field unmapped.
- `evaluate` emits `pattern_first_consumption` in every non-rejected report. When `ACTIVE`
  it reads `architecture_synthesis` from the loaded composed view of
  `l9.projection/architecture@1` and emits `pattern_first_effective_view` (composition
  digest, projection ref and digest, the canonical synthesis block). If the declared
  output or process coverage differs from the bound contract, the mode is `BLOCKED` with
  `PATTERN_SYNTHESIS_CONTRACT_DRIFT` and loads nothing.

## Acceptance

- [`tests/ops/autonomy/test_architect_mode.py`](../../../tests/ops/autonomy/test_architect_mode.py):
  13 new tests fail on `origin/main` `2ff6c4a` and pass on this branch.
- `architect_mode.py on` against the authority checkout (`origin/main` `7ed3ac5`) reports
  `ACTIVE` with the effective view.

## Non-goals

No strategic-value comparison among feasible alternatives (lane A2), no LawIR, no new
nodes, no numerical strategic-value engine, no new global invariant, no change to the
shared projection-mode module or any binding or bundle.
