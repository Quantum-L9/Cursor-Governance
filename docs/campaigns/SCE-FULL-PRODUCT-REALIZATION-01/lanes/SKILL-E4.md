# SKILL-E4 — show what the compiler will require before anything is written

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E4 of the expression skill.
Brief-SHA256: 777d9151c5fda3a39a4d4d5e6328f67ce2cc60c3eac4df312269833be7f203e1

Base: `f1d7ef94` (#2512, SKILL-E3). Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Defect

An author learned the compiler's rules from its refusals, one round after another. `requirements` printed schemas and
gates, but not the grammar of the contracts that carry behavior, no example of one, and nothing about what a birth
asks for at the very end.

## Disposition (AC-1)

Each was reproduced with the skill of `f1d7ef94` and compiler main `6d60871`.

| Finding | Disposition | Before | On this branch |
|---|---|---|---|
| SX-7 | fixed | `requirements` holds no rule of a behavior contract and no example; the capture format shows `sources: []` | rules, checked examples, `check-contract`, and the `canonical` block ready to copy |
| SX-8 | fixed | no reusable expression of any common shape | six shapes that two products needed, each a contract the compiler accepts, and one whole product |
| SKL-4 | fixed | `requirements` does not mention `l9.structural-requirements-ir/v1`; its open questions are those of an "acceptance document" | both grammars in the table and in `requirements`; a contract is called by its name |
| RC-6, the skill's part | fixed | nobody is asked for validation command, artifact forms or mission summary | questions, in `requirements` and in every report |
| RC-6, repository role | blocked, owner Foundation | | asked `for: foundation`, never of the author |
| RC-6, strict birth of a service | blocked, owner compiler (C7) | | said as `no_strict_birth_for_this_kind` |
| RC-7, the skill's part | fixed | `projection_compilation: declared` without an output passes unnoticed | asked about; the compiler's own refusal is quoted |

## How it works

- **Required fields.** `requirements --kind K [--target-binding B]` takes a complete example of the kind, leaves out one
  field at a time and asks the compiler again. A field is listed when it refuses. The skill holds no such list. It takes
  about 20 seconds; equal ledger text is parsed once.
- **Contract rules.** The grammar is read from the authority at the compiler's pin. Beside each rule stands what the
  compiler's own test cases say breaks it. The skill's examples are judged in the same run, and one the selected compiler
  does not confirm is named and not shown.
- **One draft.** `check-contract FILE` judges a behavior or structural contract without a pack.
- **Birth.** The bridge runs the closure a second time, strictly, and `scripts/birth_questions.py` turns the refusals and
  the open parts of `birth-requirements.json` into questions.
- **Shapes.** `references/native-patterns.md` is guidance. It adds no language and generates nothing.

Decision: birth questions are no findings and change no outcome, `declared` without an output included. Otherwise a pack
that qualifies today would stop qualifying (AC-6).

The report gains `birth`, and the output of `requirements` gains `contracts`, `examples_not_confirmed`,
`capture_canonical` and `required_by_the_compiler`. No field changed.

## Acceptance

- **AC-2.** `TestRequiredByTheCompiler`: node, dependency, and dependency with generated behavior. A sample of the fields
  shown as required, as free and as leaving work is left out of a new pack, and a whole qualification must agree on
  every one.
- **AC-3.** `test_every_example_is_what_the_compiler_says_it_is`: 7 contracts are accepted, and each of 15 mistakes is
  refused for exactly the stated rule. l9-conformance runs the three witnesses of the whole example, and they pass.
- **AC-4.** `TestBirthNeedsAreAsked` and `tests/test_birth_questions.py`: open needs are questions without an answer, a
  declared one is not asked again, and the pack is not written.
- **AC-5.** See below.
- **AC-6.** Eight packs, four sound and four broken, get the same outcome, findings, states and review lists from the
  scripts of `f1d7ef94` and from these. A qualification takes one to two seconds longer.
- **AC-7.** No assertion changed, and the auditors' tests are unchanged. The 18 new tests that run in pull-request CI take
  less than half a second. The native tests do not run in CI.

**Postponed by the operator, NOT RUN:** the frozen packs, and any build of a real product.

## The same authoring task, before and after (AC-5)

A fresh agent wrote a whole pack from one synthetic donor: a dependency with three operations, a store and acceptance.
Each used one version of the skill and the qualifier through a logging wrapper.

| | Before | First version | This version |
|---|---|---|---|
| Qualification runs until qualified | 2 | 6 | 2 |
| Findings in the first run | 11 | 64 | 3 |
| Runs with a refusal by the compiler | 1 | 4 | 0 |
| Behavior contracts refused | 0 | 0 of 3 | 0 of 3 |
| Written by hand: specification, lines | 1090 | 1810 | 880 |
| Written by hand: specification, characters | 38,757 | 43,674 | 32,937 |

The first version of this lane did worse than the old skill. Its author had every rule and no whole example of a product
with behavior contracts, a port and acceptance. The old skill's author had found those pieces in the skill's tests. The
lane therefore added that example, and stopped calling `final_conformance_required` a field one can leave out. The last
author found that the outbox example refused a repeat at a full limit; that is corrected and a witness holds it.

One author per version is an indication, not a statistic. The old author read the ledgers by hand for what `requirements`
now prints.

## After the audit of `3b6d76e99`

| Finding | Correction |
|---|---|
| F2530-1 | The field of a question decides its file, and the compiler's sentence does not. A native test holds the list of sections against the schema at the compiler's pin |
| F2530-2 (audit of `4fa3b14d6`) | Both files can have a section `deployment`, and this record said before that they have no name in common. The compiler reads `l9.node-deployment/v1` from the RepositorySpec only, so its questions name that file. It is the one exception in the native test |
| note: a node with generated actions | `required_by_the_compiler.limits` says that the plain example asks nothing about the contracts of generated requests |
| note: `unresolved` in a structural contract | said at the example and as `note` in the answer of `check-contract` |
| note: `packaging.dependency_lock` | the question says that a tool writes that file |

## Limits

- A list of required fields holds for the choices of its example. Of a list only the first entry is asked about.
- The skill has examples of a node and of a dependency. For another kind the author passes `--example`.
- A node whose actions are generated has no whole example of its own.
- What a structural contract lists as outside its grammar is still reported as an open question to the author, though no
  author can close it.

## Left for later packages

- E5: SX-9 and SX-11.
- Compiler: a strict birth for a service. Foundation: a repository role for a dependency and a service.
