# SKILL-E2 — correct native interpretation and reference resolution

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E2 of the expression skill.
Brief-SHA256: 9b8c5771462f9d92fb24a1a66997dbaff77f7cc343edd82aa4d5fbbb76cac265

Base: `origin/main` @ `bec7bf96`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Defect

The qualifier judged a value by its look, not by what declares its place. A sound pack was
therefore told to repair declared symbols, test data, correct digests and existing contracts.

## Disposition of the five findings (AC-1)

Each was reproduced on unmodified `main` with the frozen witness that reported it.

| Finding | Disposition | Cause on `main` | Correction |
|---|---|---|---|
| SX-2 | fixed | `check_unknowns` compared every value with the word `unknown` | `scripts/declared_symbols.py`: the word is a symbol where something declares it, see below |
| SX-3 | fixed | `validate_expression.py` refused every empty target | empty text and `null` are values under `const` and `enum`, and in `request`, `precondition` and `operand` of a fixture case |
| SX-4 | fixed for digests | a digest under `/contracts/` was looked up as an id | the `{ref, digest}` places the authority lists in `product_file_resolution.applies_to` are resolved and compared with the file's bytes |
| SKL-1 | fixed | only YAML was parsed, so a JSON Schema declared no `$id` | JSON is parsed strictly, listed and traced like YAML, and declares its ids |
| SKL-2 | fixed | same as SX-4 | same as SX-4 |

SX-4 also names ids that belong to another product (its laws and contracts). They are SX-5, work
package E3, and stay reported: 30 in the Engagement-Bot service, 37 in the Advertising-Bot service.

## When `unknown` is a symbol

The spelling must be the declared one, and one of these must declare it:

1. the pinned authority's schema for the document has an `enum` with it at that place;
2. it is a member of an enumeration with at least two members: the `enums` of a behavior contract, a list under a typed field of a product's own contract, or `enum` in a JSON Schema. A key called `values` or `enum` declares nothing by its name;
3. it is the `sym` of a behavior contract's own enum;
4. it names a state the same document declares, directly in an entry of the transitions or passes, or as the initial or a terminal state;
5. a product contract restates an outcome and class that a behavior contract of the pack declares;
6. a fixture sends or expects it, and the operation's contract enumerates it at that path.

Everything else is still `UNKNOWN_ERASED`. The schemas are read from the pinned ledgers. The capture
validator runs without an authority, so its three fixture field names are checked against both
admitted fixture schemas in `test_native_qualification.py`.

## Acceptance

- **AC-2, AC-3.** `tests/test_interpretation.py`, `tests/test_validation.py` and
  `tests/test_native_qualification.py`. Each correction has a test that fails with `main`'s scripts
  and passes here. Its controls are still refused: a genuine unknown (11 shapes), an empty value
  elsewhere, a tampered digest, an absent, undeclared or ambiguous file, a digest in place of an
  id, a wrong `$id`, and JSON with a repeated key.
- **AC-4.** No existing assertion was changed.
- **AC-5.** Counts below. Compiler `4828e6a3`, authority `d0078430`. The pack bytes are the same
  before and after. The digests of the first three packs equal those in the witnesses' own reports.

| Frozen pack | Traced values | Findings | SX-2 `UNKNOWN_ERASED` | SX-3 `EXPRESSION_EMPTY` | `UNRESOLVED_REFERENCE` |
|---|---|---|---|---|---|
| Engagement-Bot core | 169,270 | 1,183 → 5 | 84 → 0 | 1,085 → 0 | 9 → 0 |
| Engagement-Bot service, attempt 5 | 32,207 | 334 → 58 | 93 → 0 | 164 → 0 | 49 → 30 |
| Communication | 2,341 | 88 → 13 | 0 | 0 | 75 → 0 |
| Advertising-Bot core (control) | 137,694 | 210 → 3 | 0 | 200 → 0 | 7 → 0 |
| Advertising-Bot service (control) | 12,710 | 223 → 66 | 72 → 0 | 68 → 0 | 54 → 37 |

No other finding code changed its count, and the native checks gave the same results. Communication
moves from `REPAIR_REQUIRED` to `BLOCKED_ON_OWNER`: its 13 open questions remain. Advertising-Bot has
no value-by-value capture of its frozen version, so both of its rows use a mechanical one that links
every value to one claim. They compare the checks and prove nothing about its meaning.

Three defects put into copies of the Engagement-Bot service are refused at their place: a changed
behavior file, a removed one, and an owner set to `unknown`.

## Audit

F2482-1 (head `8a394802`): any two-member list called `values` or `enum` counted as an enumeration, and a
fixture document with named cases or assertions ended the whole run. Both are corrected as rules 2 and 4
now say, and rule 5 is limited to a product's own contract. The auditor's test is
`TestUndeclaredUnknownIsStillRefused`; `tests/test_declared_symbols.py` asks each rule beside its look-alikes.
The five packs were counted again: every finding is the same as before the correction, so the table stands.

## Left for later packages

- E1: a behavior contract is still not judged by the compiler's own validator here (SKL-3).
- E3: consumed packages (SX-5) and witnesses as acceptance (SX-6), which are 19 and 17 of the findings left.
