# Candidate-0.5 decision delta

Predecessor: `Quantum-L9/Cursor-Governance@ab3e05977c99cad5ee059a3e4b28c6c1db798799:docs/roadmap/cog-rebirth/cog-semantic-rebirth-campaign-v0.6/` (PR #2137), candidate-0.4.

## Principle

A material Unknown means the product's meaning is unresolved, and the compiler correctly refuses a resolved ProductManifest while one remains. v0.7 keeps an Unknown material only when that is true. A question about the compiler is discharged with native evidence. An obligation that a later stage already enforces is relocated to `non_material`, with the stage named in `blocks`. Nothing is deleted: each v0.6 entry is carried verbatim as `subject`.

## Per Unknown

**U03 (PT, RS, WS) — discharged.** It asked whether the roots validate natively at the selected compiler/factory pin. Engine `2b50c319` (the factory pin, 0.22.1) with authority `.github@88f6f96c` runs `product-lock` exit 0. `product-build` passes 23 of 25 `resolved_manifest_gate` checks, including schema validity, exact topology binding, capability closure and source surfaces, and resolves `calculus_ref`. Output is byte-identical on replay and against engine `bc26118`.

**PT U04 — split.**
- Discharged: capability/effect-class ownership (`capability_closure_resolved`) and target-binding selection (`implementation-build` accepts `l9.binding/python-dependency-package@1`).
- Relocated: implementation/realization closure (`blocks: implementation-build`) and the independent core conformance profile (`blocks: birth-closure`, through the existing `required_classes: [core]` and `final_conformance_required`).

**RS U05 — relocated.** Packaging, source roots, payload and activation are birth and factory obligations. The compiler enforces them through `repository_structure_realized` and birth-closure.

**U07 (PT, WS) — relocated, with one condition.**
- Representation is qualified: the WorkflowSpec validates and its IR payload equals the source.
- Compilation is not: the engine reads `calculus_ref` only and does not lower `passes`, `state_machine` or `transitions`. That is a compiler capability gap, not missing product meaning.
- **Losslessness condition:** this is lossless only while W30-W35 and the inherited core witnesses become cases of the core conformance profile that `conformance.profile_refs` names. Nothing else enforces U07 today.

**WS U04 — split; predicate typing stays material as U04P.**
- `.github` `semantics/requirement_model.yaml` still lists `satisfaction_semantics` untyped, both at the engine pin `88f6f96c` and on main `56e0bb25`. Staged satisfaction therefore has no executable representation.
- This is genuine open meaning, owned by Foundation. Cog must not author the typing.
- Target-binding realization and the conformance profile and fixtures are relocated as in PT U04.

## Result

The native `product-build` now refuses only on `U04P` and on `missing_root: src/, tests/`, which is expected before birth. Separately, the v0.6 diagnostic recorded that `implementation-build` refuses the consumer-owned composition root: it is admitted only from Semantic Foundation v3.58.0, and the engine pins v3.55.0. That is an engine-pin obligation, not a spec defect.

## Preserved

Every non-`unknowns` byte of candidate-0.4 (product identity, Dependency kind, archetype, capability and contract coordinates, four passes, W01-W38 witness definitions, authority boundaries, all non-material Unknowns).
