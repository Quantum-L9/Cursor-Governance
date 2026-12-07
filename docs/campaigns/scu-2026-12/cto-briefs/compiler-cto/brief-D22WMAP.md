Brief-Kind: builder

## LANE
D22W-MAP: close the generic realization gap routed by the Foundation CTO under operator decision D22W (2026-12-07): "the compiler cannot realize an adequately specified type". The type is a contract-local typed mapping: an object whose keys are free, contract-local strings and whose values are all strings. The first consumer is contracts[].outcomes in l9.projection/strategic-planner-value@2 (.github #326 @ 0053f3d, candidate).
Today the candidate-v2 dialect (src/l9_semantic_compiler/passes/schema_candidate_v2.py, :254-284 at 40a60d0) allows only type, fields, required and a boolean additional_properties on an object. It has no value descriptor.
Implement the smallest reusable extension: additional_properties may also be a type descriptor (for example `additional_properties: {type: string}`), validated recursively by the same _descriptor rules, so every additional key's value must satisfy it. Constraints:
- No opaque or unchecked type, and no weakening of any existing check. A boolean additional_properties keeps its exact current meaning.
- A typed additional_properties with an empty `fields` is allowed: it is not an unrestricted_open_object, because values are typed. With `true` and empty fields, the object is still refused.
- Keys stay strings. A required key must still have its descriptor in fields.
- The validator (validate_descriptor_payload) enforces the value type on every key not in fields.
- Budget and DoS accounting cover the new branch.
- The dialect is mirrored in .github vocabulary.yaml strict_descriptor_dialect. Record that the Foundation must update its dialect record to match; do NOT edit .github.
Witnesses:
- negative: a non-descriptor additional_properties value, an unsupported type, a value-type mismatch in the payload, and nested depth or budget limits;
- positive: string-to-string maps, a map that coexists with fields, and an empty map;
- existing descriptors give byte-identical results, shown by the existing tests passing unchanged.

## WRITE PATHS
- `src/l9_semantic_compiler/passes/schema_candidate_v2.py`
- tests: at most two new test files (register in Repo.mk repo-test-fast at the sorted position)
- `docs/campaigns/scu-2026-12/D22W-MAP.spec.md`

## SPEC
- `docs/campaigns/scu-2026-12/D22W-MAP.spec.md`
- A typed additional_properties descriptor is accepted and enforced recursively; every value that violates it is refused with a named diagnostic.
- Boolean additional_properties behavior is unchanged, and so is unrestricted_open_object for `true` with empty fields.
- No existing test changes; the new tests cover every negative and positive witness above.
- The spec names the .github dialect record the Foundation must mirror.

## REPOSITORIES
Write: Quantum-L9/l9-semantic-compiler-engine only. Read-only: Quantum-L9/.github (authority checkout).

## NON-GOALS
Opaque or any-type, weakening a check, edits to .github, Cog-specific logic, any change outside candidate-v2.

## PUBLISH
Base origin/main. PR_REMEDIATE=0 l9 pr. Subscribe, fix CI, then CTO-STATUS: ready-to-merge <pr> <head>. Never merge.

## DECISIONS
D1-D7, D18, D22W (the operator's untyped positions get explicit source-owned types; a gap in the realizable type goes to the compiler as a bounded generic lane with negative witnesses).
