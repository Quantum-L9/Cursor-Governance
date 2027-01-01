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

Run `qualify` with `--out report.json --readable`. The file holds the whole report. Beside it stands `report.rows.jsonl` with every exact row of `values_absent_from_their_evidence`, each with the name of its group. Printed is the part a person reads; it does not grow with the number of test calls. Every group says how to find its rows.

The report is a contract: other products read its fields. Adding a field is safe. Renaming one, or changing what a value means, needs a new version in `schema`.

## Inputs

- `--compiler-root`: an unmodified git checkout of `Quantum-L9/l9-semantic-compiler-engine` (default `L9_SEMANTIC_COMPILER_SRC`). An exported tree, an edited one, or a commit that no branch of its `origin` contains (a fork added as another remote does not count) cannot qualify anything, because its answers are not that compiler's. The finding names the paths that differ. An untracked `src/*.egg-info` folder, which an editable install leaves, is no edit. The report records its commit and a digest of its source.
- `--authority-root`: a `Quantum-L9/.github` checkout that contains the commit the compiler pins (default `L9_AUTHORITY_ROOT`). The compiler refuses every other commit, so bind the capture to that one, or to one where every ledger has the same bytes.
- `--reference-donor`, `--omission-review`: as for the capture validator.
- `--architecture-decision`: GAR's own document, `l9.gar.product-architecture-decision/v3` or `l9.gar.receipt/v2`. It is read and never rewritten. Where GAR's validator is installed beside this skill, it is run on the document alone. It can also compare a decision with its brief, which this stage never sees; whoever holds the brief must run that check, and `owner_validation_scope` says so.
- `--baseline`: the current source root of the product a pack changes, outside the pack.
- `--target-binding`: needed only when the topology declares no single target and the catalog offers several.
- `--conformance-root`, `--conformance-revision`: needed only when the topology declares conformance profiles.
- `--consumed-package`: once for each compiled package the product consumes, as `package-build` wrote it. Give the transitive ones too; the compiler names one that is missing.
- `--conformance-receipt`: a receipt of a run on this pack, with `--conformance-root` as the checkout that judges it.

Python needs PyYAML and jsonschema, which the compiler itself requires. Without a compiler checkout, state 4 stays unverified and the outcome is blocked. Nothing else substitutes for it.

`requirements` is the place to start writing. Besides the schemas it prints `product_gates`, each native gate quoted from the compiler's source with the values and helpers it reads, `compiler_notes`, what the compiler documents about each surface an author writes (fixtures, harness, call surfaces, packaging, workflow), and `worked_examples`, the asked kind first: source roots the compiler's own tests compile, and, in the source distribution of this skill, a command that writes a small complete pack of that kind. Copy shapes from those examples, never decisions.

| Part of the output | What it answers |
|---|---|
| `required_by_the_compiler` (with `--kind`) | which fields this compiler refuses to do without. It leaves one field at a time out of a complete example of the kind and asks the compiler again. This takes about 20 seconds. `limits` says what the list cannot show |
| `contracts` | the grammar of `l9.behavior-contract/v1` and `l9.structural-requirements-ir/v1`, each rule with one sentence per known way to break it, and small examples with typical mistakes |
| `required_by_the_compiler.birth` | what the birth of such a product will ask, as questions |
| `capture_canonical` | the `canonical` block for `capture.yaml`, with the digests this stage compares |

`--target-binding` asks about another target. The skill can write a complete example of a `node`, of a `dependency`, and of a dependency whose operations are generated from behavior contracts, which is the one asked about when the target generates them. `worked_examples` gives the command for each. Write the matching one to a new directory and read it before you start: it is a whole pack with capture record, contracts and acceptance. The last one also shows a port its consumer supplies, and functions of the product's own suite as acceptance, because a declarative case cannot supply a port. For another kind pass `--example <source root>` with one the compiler accepts, for example an existing product; without it the list is not made, and the output says so.

`check-contract <file>` gives the compiler's verdict on one behavior or structural contract, with the rule, the place and the line. It needs no pack. An accepted behavior contract comes back with the entry for `contracts.behavior`. A structural contract comes back with its own digest, once everything else in it is right, and with a `note` when it leaves something under `unresolved`: for the request of a generated action of a node the compiler refuses that.

An example is printed only after the selected compiler confirmed it, and a mistake only when that compiler names the stated rule for it. `examples_not_confirmed` names the rest.

## What a birth still needs

The compiler does not refuse a pack for lacking what only a birth needs, so nobody noticed until the end. `birth` in the report, and in the output of `requirements`, asks for it early:

- `questions`: each open need once, with its place, the compiler's own sentence, and `for`: `architecture` for the user or GAR, `foundation` for a need no product can decide. None carries an answer or a proposal.
- `follows_from_them`: artifacts and entry points that are missing because a question is open. They need no answer of their own.
- `no_strict_birth_for_this_kind`: the compiler has no strict birth for this kind. That is its gap, not a question.

For a service the compiler prints a list of its own, with a verdict for each requirement. The skill only sorts it:

- a missing declaration is one of `questions`; `needed_for` names the requirements that ask for it;
- what a build would show stands under `follows_from_them`, one line for each thing that is not built;
- `no_field_settles_them` holds what no declaration answers, in the compiler's words, with `for` as the owner it names. Some of it is for the product or a reviewer, so read it too;
- `service_requirements` counts all verdicts and repeats which requirements do not apply, and why.

The compiler never says that a service is ready, and neither does this list when nothing in it is missing.

A declared need is not asked again, because the compiler no longer misses it. The questions are no findings and change no `outcome`. `projection_compilation: declared` without an output is asked about here too: name the outputs, or say that none is declared.

## Source root

Put the native roots together in one directory of the pack, under their native names: `product-topology.yaml`, `repository-spec.yaml`, `workflow-spec.yaml`. A product needs all three; the compiler refuses it otherwise, so a product with no elaborate process still states how one request moves through it. One pack holds one source root. Every other file the compiler should read is declared in the RepositorySpec under `source_surfaces.authoritative`, with a `coordinate` when something refers to it. List all of them in `capture.yaml`. Any other YAML or JSON file outside `sources/` that the capture does not list is a finding too, unless the baseline holds the same bytes at the same place. The tool finds compiler inputs on disk as well, so an unlisted one is a finding.

Each input is plain YAML or JSON at a plain relative path. JSON is read, listed and traced exactly like YAML, and an identifier it declares (`$id`, `id`) resolves the same way. A symbolic link, a duplicate key, an absolute or `..` path, or another format is a finding, because the compiler could read a value there that nobody traced. A JSON file nobody lists, or a file of another format, may stay only when it is byte for byte the baseline's; the identifiers of such a JSON file count. No symbolic link may appear anywhere else in the pack either. `pack_digest` covers every file in it.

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
| What one operation does in every case | a behavior contract, `l9.behavior-contract/v1`, named by the operation's `behavior_contract_ref` and by `contracts.behavior`. A target that generates behavior needs it |
| What a contract requires of a value's structure | a structural contract, `l9.structural-requirements-ir/v1`, beside the contract it states |
| States, transitions, guards, pre- and postconditions | WorkflowSpec `state_machine`, `passes`, `transitions`, `preconditions` |
| Failure and recovery | WorkflowSpec `failure_semantics`, `recovery`; each failure signal needs a transition |
| Port and adapter obligations | ProductTopology `ports`, `adapters` |
| Authorization limits | WorkflowSpec `authority`; ProductTopology `boundary` and `requirements` |
| Lifecycle and admission | ProductTopology `lifecycle`, `admission` |
| Acceptance | ProductTopology `conformance` plus fixture cases: at least one per operation, positive and adversarial |
| Open question | `unknowns.material` of the root it affects, as `{id, question, pointer, blocks}`; `requirements` lists the stages it can block. Where a value is required, write `Unknown` there and give its pointer. Use one id for the claim, the captured unknown and this entry |

Prose in a typed field is not behavior. A contract that holds only its identity and descriptions, a guard or transition written as a sentence, or a pass whose outputs are a paragraph is refused. Every rule to be proven by fixtures needs a case that cites it.

## From accepted intent to what executes it

A value can be traced, valid and read by nobody. Three questions are therefore asked of every product.

**Which operation carries out each accepted capability?** Every `/boundary/owns/N` that a converged claim expresses needs a `realized_by` in that claim, and every entry of `capabilities.provides` needs an interface entry that offers it. What counts is an interface entry, an operation of a port's own contract, or a declared contract that one of those, a port or an adapter uses. The name of an owner, a file path, or a contract that is only listed under `contracts` does not count. A `$ref` to a part of a contract, `<id>#/$defs/<name>`, uses that contract. In `what`, quote whole words of the claim. List every verb of the claim, not only the noun the boundary uses: nobody can see a verb that is not listed. A claim that reaches only the purpose statement or a hard constraint reaches only text. What a product does not own needs no operation.

**Does the compiler accept each behavior contract?** The compiler's own validator judges every declared one, bound or not, and its structural validator judges every structural contract. The finding quotes the rule, place and detail it returned. This skill holds no copy of those rules.

**Does a pass read each declared source for its meaning?** The compiler has no report of this, so the run records which compiler function opens which file. A second run, over a copy that also declares sources which mean nothing, shows who opens every file alike, and those openings are removed. When that second run does not end at the same check with the same result, nothing is compared and the state is `unknown`.

`executable_closure` in the report gives a state to each operation, capability, declared source and unread topology block:

| State | Meaning |
|---|---|
| `realized` | a compiler pass takes the meaning in and refused none of it. It proves no running code |
| `unproven` | declared and used, but the behavior behind it is not judged here, or was refused |
| `unbound` | declared, and no operation or implementation is tied to it |
| `unsupported` | the authority admits it, and this compiler has no pass for it |
| `unconsumed` | nothing reads it for its meaning, and nothing that runs names it |
| `unknown` | the compiler gives no fact. `unknown` names the missing report |

| Finding | Repair |
|---|---|
| `OWNED_CAPABILITY_UNTRACED`, `CAPABILITY_WITHOUT_OPERATION`, `CLAIM_REACHES_ONLY_PROSE` | name the operations, or classify it |
| `CAPABILITY_TRACE_INVALID` | the operation does not exist here, or the claim does not say what it is said to carry out |
| `BEHAVIOR_CONTRACT_REFUSED`, `STRUCTURAL_CONTRACT_REFUSED` | correct the contract by the quoted rule. A contract that is only a candidate goes back to its owner |
| `INTENT_WITHOUT_CONSUMER` | express it where an operation or a pass uses it, or classify it. An empty block decided nothing and is never reported |
| `GAP_MALFORMED`, `GAP_CONTRADICTED` | give the gap a real subject, state, owner and reason, or remove it |

Classify, under `realization`, only what is true: `gaps` for something executable that is still missing, `non_executable_architecture` for something nothing should execute. An unbound port, a workflow section the lowering does not cover and an `unproven` operation are reported and are no findings, because the pack or the compiler already says so.

`coverage.full` is true only when the donor is complete, matched and reviewed, an independent omission check is reconciled, no question or gap is open, and every state is `realized` and known. No compiler reports which values of the three roots it uses, so it is false today, and `missing` says why. Never claim full coverage in other words. It changes no `outcome`.

## Products this one is built on

A product that consumes compiled packages is qualified together with exactly those packages. The compiler verifies each one, resolves it against what the topology and RepositorySpec declare, and builds with it. This skill hands the packages over and holds no rule about them.

1. **Before writing, look at what exists.** `requirements --consumed-package P` lists every surface P offers, with its capability, contract and version pin. `--needs CAPABILITY_REF=CONTRACT_REF` answers whether one of the packages already offers that capability under that very contract. Express only what is new or changed.
2. **Declare the use:** `relationships.products`, `capabilities.requires` with the contracts, and the exact version under `packaging.runtime_dependencies`.
3. **Qualify with the same packages.** `composition` in the report lists each required capability with the package that provides it.

| Finding | Meaning |
|---|---|
| `CONSUMED_PACKAGE_MISSING` | the compiler finds no provider for a required capability, and the topology composes a product whose package was not given |
| `CONSUMED_PACKAGE_REFUSED` | the package was changed, is stale, or offers another contract, version or authority. The detail is the compiler's own reason |

Both name the package and belong to the `operator`: they say nothing against the pack's text. The build stops there, because a product built without a package it needs would be blamed for the gap. Supply the package, then qualify again; later defects appear only then. Only the relation `compose` says that this product uses the other one as a package. `invoke` is a remote call, and `provide_to` names a consumer. What `integrate` means here the Foundation has not decided: it is listed for review and blocks nothing. `requirements` answers nothing while a given package is refused; it prints the refusal and exits with an error.

An identifier of another product resolves only when its package attests it. A law of that product is in no package today, so citing one stays `UNRESOLVED_REFERENCE`.

## From a law to a run

`law_chain` follows each law to the witnesses that name it, and each witness to the operation it runs:

| State of a law | Meaning |
|---|---|
| `no_witness` | nothing names it |
| `in_name_only` | every witness that names it is code that never uses the product's package, whether it ran or not |
| `not_run` | a witness is there, and nobody has shown that it ran and was decided |
| `passed`, `failed` | the receipt of a run on this pack says so, for a witness that uses the product |
| `passed_unseen` | they passed, and of none can be seen whether it uses the product |

A fixture case states its operation. A function of the product's own suite (`repository_structure.conformance_witnesses`) is read, never run: an operation counts when its name appears in code that also uses the product. `uses_product` is `false` only when everything the witness reaches is of a short, closed list of forms that `closed_code.py` states and follows to their end: plain functions and classes, names bound once, fixed values, and functions that only compute. Everything else is `null`, with the first thing it stopped at under `not_certain`. Reading source cannot prove this for every suite, so a witness in which no use of the product was found is listed under `witnesses_without_the_product` with the reason, and blocks nothing. The one exception is a witness that holds no code at all. Code that picks its operation at run time is reported under `operations_no_witness_shows`. A witness under a decorator that only registers counts as one without code when it holds none. A receipt lists under `ran_without_the_product` the witnesses it proves nothing with.

| Finding | Repair |
|---|---|
| `WITNESS_OPERATION_UNKNOWN` | the case runs something no interface entry declares. Where the compiler refuses it too, only its refusal is reported |
| `WITNESS_RUNS_NO_OPERATION` | the witness holds only values that are written out, such as `pass` or `assert True`; let it run the operation |
| `WITNESS_NOT_BOUND` | the compiler finds no case that carries the witness; its reasons are quoted |
| `RECEIPT_NOT_USABLE` | the receipt is invalid, edited, or about other laws, cases or witnesses |

Never say that a law is proven, or that a witness ran, unless its state is `passed`. The validator of l9-conformance decides whether a receipt is one, and the compiler's closure of this pack decides whether it is about these laws and witnesses. `ran_on` names the source revision it ran on, which this stage does not check.

## Values that are not decisions

Every value the compiler reads is traced to a `converged` claim, or excluded with a reason that is checked:

| Class | Holds when |
|---|---|
| `canonical: semantics/<ledger>.yaml#/<pointer>` | the ledger, at the compiler's pinned commit, has exactly this value there |
| `derived:` | the value is the SHA-256 of a file in this pack |
| `unknown:` | the value sits under `/unknowns/` or `/unresolved/`, or is `Unknown` and an `unknowns.material` entry gives its pointer |
| `baseline:` | the existing product has the same value at the same pointer |
| `coordinate:` | the value is one word that names something: an id, name, role, path, version, input or output, a reference to a name this pack declares, or the status `candidate` |

The word `unknown` is a decided name where its place declares it: an enum of the authority's schema for that document, a member of an enumeration with a choice in it (the enums of a behavior contract, a typed field of a product's own contract, or `enum` in a JSON Schema), a symbol of a behavior contract, a state of the document's own state machine, an outcome a behavior contract declares, or a test value whose operation enumerates it. The spelling must be the declared one. Everywhere else it is an open question, and `UNKNOWN_ERASED` until `unknowns` names its pointer.

Empty text or `null` can be traced only where it is a literal: under `const`, as a member of `enum`, or in the `request`, `precondition` or `operand` of a fixture case. Anywhere else it is a missing value (`EXPRESSION_EMPTY`).

A bare number, version or version bound must also appear in the words of its claim when those words state any number. If it follows from them, say so in the claim.

A `converged` claim whose basis is `canonical_binding` needs the same citation, in its `authority_refs`. Kind, archetype and target binding can never be excluded. A value resting only on a `proposed` or `inference` claim is an unauthorized decision.

Coin internal names freely. A name consumers will type or cite is different: use the donor's, ask for it, or expect it under `public_names_the_author_coined`. The import path of a public callable always needs a decision. When the structure forces a choice the donor never made, such as the order of an authority list, cite the ledger that fixes it or ask.

## What only a reader can judge

`for_review` never blocks. Read every topic in it before handoff.

| Topic | Question to answer |
|---|---|
| `public_names_the_author_coined` | would the owner accept this name? |
| `files_the_capture_does_not_list` | is this attachment or code really no part of the specification? |
| `order_differs_from_the_evidence` | does the order matter, and is it the decided one? |
| `blocks_the_compiler_never_reads` | is this block needed, or is its meaning lost here? |
| `claims_kept_from_the_compiler` | is this requirement really meant only for people? |
| `intent_nothing_executes` | is it really true that nothing should execute this? |
| `capabilities_and_their_operations` | do these operations do all that the claim says, verb by verb? |
| `empty_declarations` | was "none" decided, or is it missing? |
| `values_to_compare_with_their_claims` | do the claim's words mean these values? One group for each claim and file. Read a `decision` group first, and one with a `why` before all others: it holds values of test calls that no cited law explains. `test_data` is explained, by name only, by the laws it lists |
| `values_absent_from_their_evidence` | the same values one by one, for a program |
| `blind_review_points_unresolved` | what did the blind reviewer see that no claim carries, and what does a claim say that they did not see? |
| `weaker_rules_no_call_notices` | should a test call exist that fails when this rule is weaker? See below |
| `open_questions` | is it right that this does not block? |
| `exclusions`, `other_names` | is a legal value here one that somebody chose? |
| `references_no_ledger_registers` | does its owner know this reference? |
| `operations_with_one_case` | which adversarial case is missing? |
| `operations_no_witness_shows` | does one of the named witnesses really run this operation? |
| `witnesses_without_the_product` | does this witness really run the product? No use of it was found. If you find none either, its law has a witness in name only |
| `meaning_a_consumed_package_already_offers` | is this new, or is it stated a second time? |
| `relations_the_foundation_leaves_open` | does the integrated product have to be given as a package? Its owner is the Foundation |

## Would the test calls notice a weaker rule?

`weakened_rules` answers this for each operation that a behavior contract without a port states. The contract is changed in one place: a comparison, a sum or a choice is turned, also inside an answer; a guard or a part of a condition goes; a path ends in another outcome; a written value, an enum word or a value that an answer or a digested value hands out differs, however deep it stands. `never_changed` names what is not tried. The compiler generates the operation from the changed contract, and the pack's own calls are asked again. What they expect comes from the pack alone. How an operation behaves and when an expectation is met, the compiler's code decides.

| Part | Meaning |
|---|---|
| `not_noticed` | every call still passes. This is no defect: a reader decides whether a call is missing |
| `no_difference` | the same, and the text of the contract proves that no call could notice. `proof` says how |
| `not_built` | the changed contract breaks a rule of its schema, or no changed form is known for the place, so nobody was asked |
| `not_asked` | the bound of one run was reached: 8 million characters of changed contracts, or 400,000 calls. Every contract that is written counts. In our measurements that took up to 10 seconds |
| `state: void` | the unchanged contract already fails the pack's calls, or no call asks it. Nothing is said about its rules |
| `not_checked` | the operation has a port, reads more than its request, or has no behavior contract. Only the product's own code could answer, and this skill never runs it |

`every_change_was_noticed` is true only when none of these holds anything but `no_difference`. It speaks of the changes that were tried and of no others, so read `never_changed` beside it: how an input is declared; the words of an enum; which variable an operator reads or a choice hands out, and in an answer or a digested value any other variable; the order of the guards and other steps, and a guard that is missing; the class and the name of an outcome; the members of an answer or a digested value and the length and order of a list in it; a second change of the same place, and two changes at once. What a call reads depends on the product's own entry point. Two forms are tried, the value beside the outcome and spread into it, and `answers_read_as` names the one in which the unchanged contract passes.

## Finding owners

| Owner | Meaning | Action |
|---|---|---|
| `expression` | this skill wrote it wrong | repair here, at the earliest artifact |
| `architecture` | a decision is missing or not accepted | return it to GAR or the user. If they postpone it, capture that as a claim and link it under `realization.deferred_unknowns` |
| `foundation` | no admitted authority covers it | report to `Quantum-L9/.github` |
| `compiler` | the selected revision lacks the capability | report, or select a revision that has it |
| `operator` | an input was not supplied | supply it |

When the compiler cannot realize the target binding, its other refusals come from a path it cannot finish. They are all assigned to the compiler, so that nobody adds false declarations to a sound pack.

Declared code that is not written yet would also stop the compiler early and hide later defects. The disposable copy therefore gets a stand-in for exactly that code, every later check runs, and the code is listed under `awaiting_realization`. Whatever is still refused is about the specification. A stand-in proves nothing about the real code.

## Repair loop

1. Take the first finding; they are ordered by `return_to_step`, earliest first. For a native gate read its `rule`: the pointer names the usual place, the rule names every field that counts.
2. Correct the artifact it names. Do not edit a later file to hide an earlier fault.
3. Run `rebind`. It recomputes only digests derived from the pack's own files, and lists in `review_claims` every claim that points into a file edited since the last digest.
4. Re-read those claims against the donor. A recomputed digest says the bytes match, not that they still mean what was decided.
5. Validate the capture and qualify again. A gate can hide the next one, so repeat until no `expression` finding is left.

Stop as soon as a repair would need a decision the donor does not contain.

## Limits

- The compiler does not resolve many references: `contracts.*`, `boundary` and `requirements` refs, pattern and law refs beyond the required set. This stage looks them up in the pinned ledgers and in the pack. Those findings carry `basis: authority`, not `native`.
- A `{ref, digest}` that the authority resolves to one product file (`product_file_resolution`) is compared with that file's bytes: `REFERENCE_DIGEST_MISMATCH` when they differ, `UNRESOLVED_REFERENCE` when not exactly one authoritative source declares the ref or its file is absent. A digest anywhere an identifier belongs is an unresolved reference, even when a pack file has it.
- What another product declares is looked up only in the compiled packages that were given. Anything else of it is reported as unresolved.
- A test value counts as explained when its case cites only laws the pack declares, and a contract or such a law names its field. Names are compared, not meanings.
- An operation name in a witness's code shows that the witness mentions it, not that it is really called or checked.
- A namespace that no ledger registers, global capabilities today, cannot be looked up by anyone. Such refs are listed for review and do not fail the pack. A misspelled namespace looks the same, so read them.
- Tracing proves that a claim points at a value, not that its words mean it. One broad claim could be linked to every value; `values_absent_from_their_evidence` shows where that may have happened.
- An unknown that both the capture and the roots omit is invisible here. Only the blind omission review can find it.
- A dependency cannot expose a callable at the root of its package: the compiler generates that module, and no admitted contract says what it exports. Bind the callable in a named module below it, if the owner accepts that import path.
- `realized_by` proves that an operation exists, not that it does what the claim says. A reader decides that.
- A `website` offers its capability through its site contract and has no interface entry, so it always gets `CAPABILITY_WITHOUT_OPERATION`. Classify it as a gap.
- A relative `$ref`, such as `Shared.yaml#/$defs/Whole`, is not followed. Use the contract's id.
- A source counts as read when a compiler function that is not indifferent opens it. Which of its values that function uses is not visible.
- Compiler revisions without workflow lowering cannot check workflow behavior. That is reported as the compiler's gap, and the pack is blocked rather than passed.
