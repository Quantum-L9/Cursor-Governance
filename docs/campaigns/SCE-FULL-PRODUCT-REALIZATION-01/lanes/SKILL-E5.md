# SKILL-E5 — a readable report, and test calls that notice a weaker rule

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E5 of the expression skill, the last one.
Brief-SHA256: e215e200f5e4a68008d7eb4927fb2ea4bfc24b305f23da0e1c03bf4304a89869

Base: main with #2530 (SKILL-E4). Governing projection: `l9.projection/coding-agent-execution@1`.
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Disposition (AC-1)

| Finding | Disposition | Before | On this branch |
|---|---|---|---|
| SX-9, readable report | fixed | 17 rows for each test call: 222 rows become 7,022 with 400 calls, 2.55 MB | 52 groups with and without the 400 calls; the printed report keeps its size (48 KB) |
| SX-9, test data taken for decisions | fixed | every literal of a call is listed like a decision | a literal is a decision only when no cited law explains it |
| SX-11, weaker rules | fixed for contracts without ports | a limit changed from "at most" to "less than" qualifies without a word | listed when no call notices it |
| SX-11, operations with ports | blocked, a later package | | counted and named as not checked. Running the product's code through l9-conformance is that package |
| SX-11, nested expected values | fixed by not copying | a sibling checker reads `directive.revision` as one key | the compiler's own evaluation reads the path |
| Points of a blind review | fixed | a difference is one error text for each message | each point is reconciled with its claims or unresolved with the reason |
| Requirements of a service (SCEF-M201; note of the audit of `4fa3b14d6`) | fixed by quoting the compiler | the service requirements stand under `follows_from_them`, "they need no answer" | a missing declaration is a question, a question of the compiler keeps its owner, and only what a build makes follows |

## How it works

- **Groups.** `scripts/evidence_groups.py` groups the rows by claim and file. A value of a test call is explained when its
  case cites only laws the pack declares, and a contract or such a law names the field it stands in. An expected word must
  itself be named there or stand in the request. Anything else stands in a group of its own with the reason.
- **Rows.** `--out report.json` writes the whole report and, beside it, `report.rows.jsonl`: each row in its old shape with
  the name of its group. `--readable` prints the report without what grows with the calls. The old topic keeps its
  name, shape and rows.
- **Weaker rules.** `scripts/weakened_rules.py` changes one place of a contract at a time. The compiler judges the changed
  contract, generates the operation, reads the pack's calls and evaluates their expectations. The skill only changes
  documents and counts.
- **Blind review.** `validate_expression.py` lists every point, and `blind_review` in the report counts them. A review the pack
  only claims to have is unresolved.
- **Service.** `scripts/birth_questions.py` sorts the list the strict closure prints for a service. It holds no requirement
  of its own. `tests/test_native_service_questions.py` shows on the compiler's list that no entry is lost or stands twice.

| Decision | Why |
|---|---|
| A rule nobody notices is a review item and changes no outcome | brief, decision 2 |
| A changed contract that breaks its schema is `not_built` | the compiler would render it all the same, and a call would then fail for another reason |
| Two forms of an answer are tried | the product's entry point decides the form, and its code is never run. If the unchanged contract passes in none, the result is `void` |
| The bound counts characters of changed contracts | a contract costs by its length: with 300 guards, 908 changes took 41 seconds. Each alternative is written only when it is asked for, and each one counts |
| A decorated witness that holds no code blocks again (SCEF-M179) | the closed list allows only a decorator that registers, so nothing is left to follow |
| `compiler.source_digest` is the digest the compiler prints for itself, where it has one | one number for one thing |

The report gains `weakened_rules` and `blind_review`, and `for_review` three topics. No field changed its shape.

## Acceptance

- **AC-2, AC-3.** `tests/test_report_reading.py`: a pack with 402 calls. The groups and the file hold exactly the rows of the old
  topic, and their number does not grow. One literal without a law, hidden in call 200, is the only group with a `why`.
- **AC-4.** `tests/test_native_weaker_rules.py`, whole packs: a limit, a removed guard, a changed refusal and a changed nested value
  are each not noticed without the call that shows it, and noticed with it.
- **AC-5.** A repeated guard, and a choice between the two values it compares, stand apart with the proof. What looks alike and is
  not proven is not called equivalent.
- **AC-6.** Ports, void results, contracts that could not be built and changes beyond the bound are each counted and named, and
  `every_change_was_noticed` is then false.
- **AC-7.** Eight packs get the same outcome, findings, states and old review lists as with SKILL-E4. A qualification takes at most half
  a second longer. At the bound the check takes up to 10 seconds (40 to 300 guards with a refusal each, up to 3,000 calls); `not_asked` counts what was cut.
- **AC-8.** All tests of the skill pass, and the auditors' tests are unchanged. Two tests of this skill's own builder follow SCEF-M179:
  `test_witness_in_name_only`, and the exact answers in `test_law_chain.py`. The new tests in pull-request CI take about nine seconds,
  seven of them for the pack with 402 calls. The native tests do not run in CI.

**Postponed by the operator, NOT RUN:** the frozen packs, and any build of a real product.

## After the audit of `fec0beee1`

| Finding | Correction |
|---|---|
| F2553-1 | The changes follow the grammar of a contract: every operator, written value, enum word and handed-out value in a step or an answer has one. A place without a known other form counts as `not_built`, so the report cannot say that every change was noticed. The end of a run (`finish`) is changed too. `never_changed` names what is left out (see F2553-5) |
| F2553-2 | A changed contract is written when it is asked for, and each one is charged. 300 guards with a refusal each: 8 seconds, 478 before |
| F2553-3 | `resolved_manifest_gate:<name>` follows from a build, like the form with a dot |
| F2553-4 | A key in digits is told apart from a place in a list. It loses no report, and a value under it is no longer hidden as test data |

## After the audit of `84c9892c9`

| Finding | Correction |
|---|---|
| F2553-5 | `never_changed` is a list and names everything a run does not change. It is part of the same answer as `every_change_was_noticed`, and the reference repeats it. The flag and the kinds of change stay as they are |

Every field of `l9.behavior-contract/v1`, for an operation that is asked. One with `ports`, a `read` step or `effects`, and one
that reads the context, is not asked at all and stands under `not_checked`.

| Field | Sorted as |
|---|---|
| `schema`, `contract`, `operation`, `idempotency`, `unresolved` | no rule a call could notice |
| `enums` (`id`, `values`) | never_changed |
| `inputs` (`name`, `from`, `path`, `sort`, `optional`, `nullable`) | never_changed |
| `invalid_input`, `finish.outcome`, `guard.otherwise.outcome`, `derive.undigestible.outcome` | changed: another outcome |
| `steps`: their order, a step that is missing | never_changed |
| `guard` as a whole | changed: removed |
| `guard.require`, `derive.value`, `outcomes.result`: operators, parts of `and` and `or`, constants, enum words, encoding and canonicalization of a digest | changed, one way for each place |
| the same: a variable below an operator | never_changed |
| the same: a variable that is a whole condition or derived value, or that an answer or a digested value hands out | changed: a plainly other value, never another variable |
| `derive.name`, `derive.sort` | no rule of their own: the name is internal, and the sort follows from the value |
| `outcomes.id`, `outcomes.class`, `outcomes.contract` | never_changed |
| `outcomes.reason_code` | changed |
| an answer or a digested value (`outcomes.result`, `of` of a digest): the members of a record, the length and order of a list | never_changed |

`not_built` is no property of a field. It holds each place whose changed contract the compiler refuses, for example a guard
that proves a value present which a later step reads, and each operator this skill does not know.

## Limits

- Names are compared, not meanings. A law that names a field need not be about the value.
- Only changes of the listed kinds are tried, one at a time. "Every change was noticed" says nothing about what `never_changed` names.
- A change that makes no difference for a reason the text does not show counts as not noticed.

## Left for later packages

- Operations with ports: weaken the contract and run the product's suite through l9-conformance.
