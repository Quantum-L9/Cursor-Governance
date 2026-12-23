# Compiler-input qualification

The capture validator proves that a pack is faithful to its donor. It does not read meaning: a ProductTopology holding only `schema` and `product` is `MECHANICALLY_CHECKED`. This stage answers the next question, whether the selected Semantic Compiler can accept the pack as input. It asks the compiler. It holds no copy of a native schema, gate or calculus rule.

## Six separate states

| State | Set by | What it does not prove |
|---|---|---|
| `donor_fidelity` | the capture validator, with an outside donor | that the donor is complete or authentic |
| `canonical_authority` | ledger bytes at the captured commit, compared with the commit the compiler implements | admission of anything |
| `semantic_expression` | the capture record against every file the compiler reads | that the architecture is good |
| `compiler_input_compatibility` | the compiler's own checks on a disposable copy | that compilation or conformance will pass |
| `independent_architectural_review` | recorded when a review names this `pack_digest`; never verified here | who the reviewer was |
| `downstream_compilation_and_conformance` | never set here | everything after handoff |

`outcome` is `QUALIFIED_FOR_COMPILATION` only when the first four hold. `EXPRESSION_ONLY` is the good result for a pack with no product to compile: a concept, or a governed workflow that belongs to no product. `REPAIR_REQUIRED` exits 2. `BLOCKED_ON_OWNER` and `NOT_RUN` exit 3.

## Inputs

- `--compiler-root`: a `Quantum-L9/l9-semantic-compiler-engine` checkout (default `L9_SEMANTIC_COMPILER_SRC`). The report records its commit and a digest of its source.
- `--authority-root`: a `Quantum-L9/.github` checkout that contains the commit the compiler pins (default `L9_AUTHORITY_ROOT`). The compiler refuses every other commit, so bind the capture to that one, or to one where each cited ledger has the same bytes.
- `--reference-donor`, `--omission-review`: as for the capture validator.
- `--architecture-decision`: GAR's own document, `l9.gar.product-architecture-decision/v3` or `l9.gar.receipt/v2`. It is read and never rewritten. Where GAR's validator is installed beside this skill, it is run.
- `--baseline`: the current source root of the product a pack changes.
- `--conformance-root`, `--conformance-revision`: needed only when the topology declares conformance profiles.

Python needs PyYAML and jsonschema, which the compiler itself requires. Without a compiler checkout, state 4 stays unverified and the outcome is blocked. Nothing else substitutes for it.

## Source root

Put the native roots together in one directory of the pack, under their native names: `product-topology.yaml`, `repository-spec.yaml`, `workflow-spec.yaml`. One pack holds one source root. Every other file the compiler should read is declared in the RepositorySpec under `source_surfaces.authoritative`, with a `coordinate` when something refers to it. List all of them in `capture.yaml`; an unlisted compiler input is a finding.

Not every concern is a product. A concept, a policy, a decision record or a standalone workflow needs no topology, and none may be added to satisfy a tool.

## Executable meaning

Express what was decided where the compiler can act on it. `requirements` prints the exact current shape of each surface.

| Decided meaning | Native surface |
|---|---|
| Product kind, archetype, target | ProductTopology `product`, `build`. Always a traced decision, even when only one option is legal |
| Capability and its consumers | ProductTopology `capabilities`, `consumption` |
| Public operation and its effect | ProductTopology `interfaces`, `effects` |
| Typed inputs, outputs and problems | one product-owned contract file per coordinate |
| Behavioral rule | the product's invariant catalog, cited as a law by the fixtures |
| States, transitions, guards, pre- and postconditions | WorkflowSpec `state_machine`, `passes`, `transitions`, `preconditions` |
| Failure and recovery | WorkflowSpec `failure_semantics`, `recovery`; each failure signal needs a transition |
| Port and adapter obligations | ProductTopology `ports`, `adapters` |
| Authorization limits | WorkflowSpec `authority`; ProductTopology `boundary` and `requirements` |
| Lifecycle and admission | ProductTopology `lifecycle`, `admission` |
| Acceptance | ProductTopology `conformance` plus fixture cases: at least one per operation, positive and adversarial |
| Open question | `unknowns.material` of the root it affects |

Prose in a typed field is not behavior. A contract that holds only its identity and a description, a transition written as a sentence, or a pass whose outputs are a paragraph is refused.

## Values that are not decisions

Every value the compiler reads is traced to a `converged` claim, or excluded with a reason that is checked:

| Class | Holds when |
|---|---|
| `canonical: semantics/<ledger>.yaml#/<pointer>` | the ledger, at the compiler's pinned commit, has exactly this value there |
| `derived:` | the value is the SHA-256 of a file in this pack |
| `unknown:` | the value is `Unknown`, or sits under `/unknowns/` |
| `baseline:` | the existing product has the same value at the same pointer |
| `coordinate:` | the value is a single name, path or version with no spaces |

`canonical`, `baseline` and `coordinate` exclusions are listed in `exclusions_for_review`, because a legal value can still be one nobody chose. Kind, archetype and target binding can never be excluded. A value resting only on a `proposed` or `inference` claim is an unauthorized decision.

## Finding owners

| Owner | Meaning | Action |
|---|---|---|
| `expression` | this skill wrote it wrong | repair here, at the earliest artifact |
| `architecture` | a decision is missing or not accepted | return it to GAR or the user |
| `foundation` | no admitted authority covers it | report to `Quantum-L9/.github` |
| `compiler` | the selected revision lacks the capability | report, or select a revision that has it |
| `operator` | an input was not supplied | supply it |

When the compiler cannot realize the target binding, its other refusals come from a path it cannot finish. They are all assigned to the compiler, so that nobody adds false declarations to a sound pack.

## Repair loop

1. Take the first finding; they are ordered by `return_to_step`, earliest first.
2. Correct the artifact it names. Do not edit a later file to hide an earlier fault.
3. Run `rebind`. It recomputes only digests derived from the pack's own files, and lists in `review_claims` every claim that points into a changed file.
4. Re-read those claims against the donor. A recomputed digest says the bytes match, not that they still mean what was decided.
5. Validate the capture and qualify again. A gate can hide the next one, so repeat until no `expression` finding is left.

Stop as soon as a repair would need a decision the donor does not contain.

## Limits

- The compiler does not resolve many references: `contracts.*`, `boundary` and `requirements` refs, pattern and law refs beyond the required set. This stage looks them up in the pinned ledgers and in the pack. Those findings carry `basis: authority`, not `native`.
- A namespace that no ledger registers, global capabilities today, cannot be looked up by anyone. Such refs are listed in `references_no_ledger_registers` for their owner and do not fail the pack.
- An unknown that both the capture and the roots omit is invisible here. Only the blind omission review can find it.
- Compiler revisions without workflow lowering cannot check workflow behavior. That is reported as the compiler's gap, and the pack is blocked rather than passed.
