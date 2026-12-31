# Recursive compositional compilation — next architectural increment

## Intent and authority

Extend SCE-FULL-PRODUCT-REALIZATION-01, not its scope of product ownership. Lane 1 E3 supplies trustworthy native semantic expression; lane 2 C7 advances the existing architecture. Fix the shared factory rather than finish any of the witness products. No new campaign, third lane, registry, orchestration framework, grammar or independent dependency engine. No generated-file patches.

Already established at the pinned compiler snapshot (see SOURCES.md): ADR 0023 defines compiled packages as inputs to product/package builds; declared relationships/capabilities/contracts and exact admitted authority bind dependencies. ADR 0025 binds consumed manifests into closure v3 and refuses missing transitive packages, shadowing and unsupported forms. ADR 0031 lowers native composition to generated outbound adapters for supported bindings (HTTP service), not arbitrary transports. Product build, implementation IR and package compilation/verification already form a staged pipeline. Advertising-Bot demonstrated core-to-service consumption and upstream rule change forcing a new dependent build. This supports the hypothesis that earlier outputs made the second compilation more successful by supplying concrete contracts and implementation artifacts. It does not prove arbitrary graph depth, automatic dependency discovery, service package consumption, general external adapters, or end-to-end runtime readiness.

## Measured on 2026-12-31

[l9-wip #87](https://github.com/Quantum-L9/l9-wip/pull/87) ran the first pass of this document with uncorrected tools. It answers these points; the rest stays open.

| Question of this document | Answer | Open |
|---|---|---|
| Native stage census | Done for core and service: nine stages, inputs, results (MEASUREMENTS.md) | Nodes and websites |
| Does a stage consume its predecessor? | **No**, for one product (RC-10). **Yes**, for another product's package | The correction |
| Two-layer control | Core to service holds, same bytes as before, digests bound in the closure | Advertising-Bot was not run again |
| Is reuse equal to a cold build? | The core was built cold and equals the stored package; the service built on the stored one equals attempt 5 | Reuse of a stage of the same product: not possible today |
| Maximum depth | Three generated layers: core package, service closure, conformance receipt | Chain A→B→C, diamond |
| Invalid predecessor, change propagation | Not run | All refusal and mutation cases |
| Honest partial realization | Not given: one refused contract leaves nothing (RC-2) | The correction |
| Beyond the package | Factory admits both, then assembles them without the generated code (RC-1) | The correction |

A core reaches its package and closure, but is refused by the conformance runner, whose catalog does not list it (EX-1). The receipt of a service names the missing receipt of its core among its reasons, so EX-1 limits the depth of every chain.

## The principle

A compiled product can become an input to another compilation **only through its native declared and attested package/contract surface**, if supported by current authority. At each new composition, express the new behavior and bindings; consume the existing capabilities rather than author them again. The original semantic specification and admitted authority remain authoritative. Generated source and model-written summaries are not substitute semantic authority. All dependency manifests, versions, authority pins, and receipts must be bound and reverified.

Conceptual shapes (not invented products or commands):

```
chain:   A -> B -> C
diamond: A -> B -> D
         A -> C -> D
```

Arrows denote a provider package consumed by the next product. The graph must be acyclic for the tested closure model. Use existing synthetic fixtures or compatible reusable artifacts; a node/service kind that cannot emit an importable package is a measured boundary, not license to bypass the contract. A native composition that requires passing every transitive package explicitly should be exercised that way first. A service call binding is not automatically an importable package. No implicit dependency discovery nor automatic rebuild guarantee may be claimed without proof.

## Non-negotiable C7 mandate — consume verified stage outputs

The compiler must advance in native stages, not rely on a single attempt to realize an entire repository. Distinguish **vertical composition** (successive typed IRs, lowering and target realization) from **horizontal composition** (verified compiled packages consumed by other products). Both must reuse actual outputs rather than regenerate their meaning from prose.

### Census and advance the existing pipeline

- Enumerate real producer/consumer boundaries from source and existing ADRs, tests and CLI: normalized semantic inputs, topology/repository/workflow IRs, product build, implementation IR and target artifacts, package/closure and any already supported later realization. This list is illustrative, not a prescribed pipeline. Record dependencies, schema, authority, stage version, verification, supported inputs/outputs and existing consumption entry point.
- For each applicable boundary, make the successor accept the verified predecessor artifact through its existing typed contract. Prefer current native mechanisms; add only the smallest missing transport, validation or reuse path proven necessary. Do not invent new intermediate representations, orchestrators, permanent persistence or serialization merely for evidence. Internal typed in-memory consumption is valid; persist existing artifacts where needed for resumability and reproducibility.
- Verify predecessor identity, digest, compatible schema/version, exact authority and dependency pins, and stage-specific required invariants before consuming it. The producer receipt is evidence of that stage, not automatic semantic correctness or admission. Validate semantic preservation across lowering using independent checks appropriate to its abstraction; qualify executable behavior independently when available.
- A valid predecessor is reusable. Resume at the next eligible stage with the same bound artifact; do not silently reconstruct it from source or repeat upstream work. Rebuild only affected artifacts when required input semantics, dependencies, authority, lowering or compatibility changes invalidate their guarantees. Pin and verify all direct and transitive dependencies. Where a change does not affect a stage's semantic input, prove safe reuse rather than assuming all changes invalidate everything.
- Maintain explicit dependency order. A failed stage cannot become an accepted downstream canonical input; safely independent branches may progress with typed partial results and explicit residuals. No promotion of diagnostic outputs. No weakening of valid refusal to reach a later stage.
- Prove actual consumption: verify that a successor depends on the bound predecessor evidence and uses its contents; replacing, omitting, or tampering with its material data must cause the expected refusal or changed result under a valid regenerated dependency. A path printed in a log, a digest alone, or a green all-in-one build is insufficient.

### Required acceptance proof

| Boundary test | Acceptance |
|---|---|
| Native stage census | Exact producer and consumer code/entry points, input/output contracts, authority pins and verification limits; classify already consumed, disconnected, unsupported or blocked. |
| Cold versus staged compilation | Equivalent relevant outputs and behaviors with exact same semantic inputs and versions; per-stage manifests/receipts identify actual consumed artifacts, excluding documented nondeterministic fields. |
| Resume | Start from an eligible previously produced predecessor; prove successor consumes it and upstream work is not silently repeated. |
| Lowering preservation | Independent witnesses distinguish intended behavior from a changed semantic meaning; validate structural and semantic invariants at their appropriate stages. |
| Invalid predecessor | Invalid schema, tampered, stale, incompatible or incomplete prerequisite fails closed as applicable, with exact reason. Do not confuse invalid integrity with wrong business behavior. |
| Change propagation | Meaningful source/IR/dependency change invalidates affected descendant results and proofs; rebuild in dependency order; unrelated eligible results remain reusable. |
| Honest partial realization | Independently generable outputs may be retained when another branch fails; no false readiness, admission or canonical consumption of refused output. |

Deliver a stage-consumption matrix with exact evidence, reusable versus recomputed stages, elapsed time and applicable resource costs, maximum demonstrated depth, independent behavioral results, remaining blockers and owner. Reuse existing compiler contracts and tests. Qualify with Engagement-Bot's existing improved spec as the primary witness, Advertising-Bot as the prior control, and Communication as independent corroboration. Use existing native fixtures for anything the real product does not require. Do not create additional product layers to manufacture depth.

## Execution sequence

1. Census existing campaign, active lanes, ADRs, current admitted Foundation, actual CLI and tests. Determine exact supported kinds, manifest contract, package emission, closure version, native bindings and verification path. Preserve frozen WIP evidence.
2. Reproduce prior Advertising-Bot two-layer control. Reuse existing compiler-native product/package build and verification paths; inspect actual supported arguments and fixtures before execution.
3. Construct minimal chain and diamond using existing native fixtures and valid consumable kinds. Require independent behavior distinguishing all layers. Verify explicit closure, unique dependencies, exact manifest digests and binding provenance. Report which stages actually resolve and consume each artifact.
4. E3 verifies the authored delta and complete source intent, using compiler-native validation. Qualify exact package references, dependency capability coverage and missing/unexpressible gaps. Do not duplicate resolver implementation in the skill.
5. Run mutation and refusal matrix. Where an experiment fails, isolate earliest authoritative owner (spec/skill, compiler, admitted authority, external dependency), retain the failing witness, and repair only general reusable defects in the assigned owner scope. Route external gaps via existing owners.
6. Re-run primary Engagement and Communication frozen witnesses and Advertising regression control with corrected machinery in isolated locations. Compare exact versions, native coverage and proof. Record what is genuinely supported and where composition stops. No new product admission.

## Primary product witness — recursively recompile Engagement-Bot

Source: [frozen l9-wip PR #86](https://github.com/Quantum-L9/l9-wip/pull/86), commit `815bc75ec119c06de7112189e48bb51580505017`, `Engagement-Bot/`. Begin with original intent, `spec/core`, `spec/service`, `authoring/`, `baseline/`, `evidence/` and `FINDINGS.md`. Do not overwrite the original branch or its 11 attempts. Steps 1 and 3 were done in #87 for the frozen artifacts: hashes verified, the stored core package consumed. Its `recurse.sh` runs the nine stages for any of the stored sources; use it for the before/after comparison.

1. Recover the product's real dependency graph, declared capabilities, ports and contracts. Use core attempt 3 and service attempt 5 as historical passing controls; the revised service attempt 8 is the candidate with restored draft/repurpose intent, not attempt 5's incomplete functional scope. Preserve any unresolved owner decisions. Verify exact artifact hashes, receipts and authority.
2. Apply the corrected expression skill to the complete product intent and native specifications. Record spec defects independently of skill/compiler defects. Correct witness source only through the skill-driven semantic process and preserve fidelity. Qualify each layer and its actual consumed dependencies. Never suppress draft/repurpose to earn a green build.
3. Attempt to consume eligible previous compiled packages through native package/contract inputs. Historical artifacts are not presumed compatible or admitted; if stale, unsupported, or mismatched, retain the refusal and recompile upstream from corrected authoritative source with the newest compatible compiler and admitted Foundation. Do not import arbitrary generated source as semantic truth.
4. Compile the corrected core; verify resulting package and manifests; supply that exact artifact as an input to the service compilation. Then consume eligible service/other compiled exports in any further **already declared, supported** Engagement-Bot composition. Use all required transitive packages explicitly if native closure requires them. Do not invent a third product layer, provider, adapter or deployment contract to force depth. If core-to-service is the maximum currently expressible product depth, prove that and separately use existing native synthetic fixtures for deeper qualification.
5. Compare a cold build from the same corrected specifications with an eligible artifact-reuse build under identical pins. Show whether artifacts were actually consumed, closure and behavior agree, and authoring/build effort changes; do not assume raw generated code feedback causes correctness or that reuse always saves time. Mutate a meaningful upstream rule in isolated qualification, check affected consumers refuse stale closure, rebuild and independently prove propagation. Keep originals unchanged.
6. Independently check prior core/service witnesses, draft and repurpose behavior and refusal paths, real PostgreSQL rollback/window behavior where applicable, and honest residuals for Meta/Instagram/X, email, studio, mesh, jobs and other unbound capabilities. A missing provider is not a successful live integration. Route root causes to E1–E5 or C1–C7, or existing authority owners; no third lane, no manual generated code patches.
7. Push the complete new attempt to a separate branch and open PR in `Quantum-L9/l9-wip` (base `nodes`, subject to current repo policy). Include corrected candidate specification, source and artifact manifests, per-stage exact inputs/outputs, failures/receipts, independent test evidence, comparative results and remaining gaps. Verify the remote commit and reproduce applicable builds from a fresh copy. No merge, admission or deployment. Report link, commit, compiler/skill/Foundation revisions, depth, dependency digests, coverage and every unresolved blocker to CTO.

Engagement-Bot is the primary composition witness. Advertising-Bot remains the prior regression control; Communication remains a separate independent witness. Synthetic fixtures prove compiler capabilities that the actual Engagement-Bot architecture does not require; do not confuse their depth with Engagement-Bot's proven depth.

## Required proof matrix

| Experiment | Acceptance |
|---|---|
| Two-layer control | Existing proven binding and behavior retained; exact dependency digest in receipt. |
| Three-layer chain A→B→C | Native builds/verification pass where supported; C's behavior depends on B's behavior and B's on A; independent tests distinguish the chain from stand-ins. |
| Diamond shared dependency | Shared provider resolved consistently; no duplicate/shadow imports or conflicting same-product manifests; both paths tested independently. |
| Change a material upstream behavior/manifest | Prior affected descendant closure is stale and refused when verified against changed inputs; rebuild B/C and D as applicable in dependency order and prove change propagated. If rebuild orchestration is manual/native, report it honestly. |
| Unrelated identical-input build | Reproducibly unchanged artifact/digest under same compiler, authority and inputs, or explain legitimate nondeterministic fields using existing rules. |
| Missing direct or transitive package, tampered artifact, stale manifest, incompatible contract/version/authority | Refuse or accurately report exact stage and cause; no shippable output. |
| Duplicate/conflicting provider, import shadowing, unsupported binding | Detect where native rules apply; classify unsupported or ambiguous semantics rather than silently choose. |
| Cycle | Cannot produce a valid finite closure through cyclic dependency; verify actual refusal path or record native boundary. |
| Partial output / unavailable provider | Diagnostic evidence only, no admission or inherited readiness. |
| Skill delta omits original capability or redefines consumed law | Detect omission/conflict; trace each accepted obligation to its authoritative realization or explicit unresolved reason. |

All new experiments are qualification objectives, not pre-reported defects. If a shape is not currently expressible, report the exact blocking rule and owner rather than manufacturing a passing demonstration. Do not generalize a new artifact kind from a working one without authority.

## Metrics and completion

Report direct/transitive packages and unique reused capabilities, maximum proven depth, per-stage valid/refused outputs, missing/unsupported bindings, exact affected rebuild set, unchanged unrelated controls, independent behavior/mutation results, authoring effort for equivalent intent, and remaining handwritten realization. Compile-time success does not grant runtime proof or admission. Compare before and after with equivalent denominators; no assumed exponential savings. Record reuse, not just generated lines.

The desired outcome is one independently verified deeper compositional chain plus a shared-dependency witness, with sound invalidation and failure accounting. If authority or existing package kinds block either, return the strongest proven depth plus exact owner-bound blocker and evidence. Preserve every original finding and disposition. No patching outputs, no new framework, no speculative expansion.
