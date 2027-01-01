# SKILL-E3 — qualify a pack that composes with compiled products

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E3 of the expression skill.
Brief-SHA256: 509722083e94de45129fcd330e835478b8fc6ce88011d73762770c738e9d1abf

Base: `origin/main` @ `a5736c9b`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Defect

The qualifier knew one source root and nothing beside it. A pack built on another product was told that the other
product's contracts do not exist. And it looked for acceptance in fixture cases alone, so an operation that
a witness of the product's own suite runs counted as untested.

## Disposition of the two findings (AC-1)

Both were reproduced on unmodified `main` with synthetic packs.

| Finding | Disposition | On `main` | On this branch |
|---|---|---|---|
| SX-5 | fixed | a sound pack that consumes a compiled package is `REPAIR_REQUIRED`: `UNRESOLVED_REFERENCE` for the contract it consumes | `QUALIFIED_FOR_COMPILATION` with `--consumed-package` |
| SX-6 | fixed | a sound pack whose laws are proven by its own suite is `REPAIR_REQUIRED`: `OPERATION_WITHOUT_ACCEPTANCE_CASE` | `QUALIFIED_FOR_COMPILATION`, and its laws are `not_run` |

One part of SX-5 stays open: a law of the consumed product. No compiled package states the laws of its product, so
citing one is still `UNRESOLVED_REFERENCE`. Owner: the compiler, for what a package attests.

## How it works

- The bridge asks the compiler's `verify_package_build`, `resolve_consumed_packages` and `required_capabilities`
  about each package, and passes the same packages to `compile_product` and `compile_birth_closure`. The skill
  has no rule about packages. One word is the Foundation's: `compose` says that this product uses another one as a
  package. A package is missing only when the compiler also reports a required capability without a provider.
- A package that is missing or refused is `CONSUMED_PACKAGE_MISSING` or `CONSUMED_PACKAGE_REFUSED`, owner `operator`, with
  the product's name and the compiler's reason. The build stops there, so the gap is not blamed on the pack's text.
- `scripts/law_chain.py` follows each law to its witnesses and each witness to its operations. The code of a suite is
  read, never run. Where the code cannot be followed to its end, nothing is held against it.
- A law is `passed` only by a receipt that l9-conformance's own `verify_receipt` accepts, and whose laws, cases and
  suite have the digests of the closure the compiler builds from this pack.
- `requirements --consumed-package P --needs CAPABILITY=CONTRACT` says before writing what a package already offers.

The report gains `composition` and `law_chain`. No field changed.

## Acceptance

- **AC-2.** `TestPackThatComposes`: one package, and a chain of two. The same pack fails on `main` as the table says.
- **AC-3.** `TestPackageThatDoesNotFit`: missing (direct and transitive), incompatible (contract and version), stale and
  changed, and also two builds of one product. Each finding names the package and quotes the compiler.
- **AC-4.** Each of these cases is also given to the compiler's own `birth-closure` on a committed copy. It refuses for
  the same reason. A missing direct package is the one it reports instead of refusing (its ADR-0025, point 3), with
  `provided_by: null`; the skill blocks on the operator there and quotes that answer.
- **AC-5.** `TestWitnessedLaw` and `tests/test_law_chain.py`: an empty witness is reported and a real one is not. The
  receipt test runs the witnesses with l9-conformance. The receipt of that run gives `passed`; a failing one, an edited
  one and that of another pack do not.
- **AC-6.** Eight packs that consume nothing, four sound and four broken, get the same outcome, findings, states and
  review lists from `main`'s scripts and from these.
- **AC-7.** No assertion that is on `main` changed, and the auditors' tests are unchanged. This lane's own
  `test_witness_in_name_only` follows the decision below. The 29 tests of `test_law_chain.py` that run in
  pull-request CI take less than two seconds. All 60 native tests pass on compiler main `c0f6413`; they do not run in CI.

## After the audit of `f1d7ef94`

| Finding | Correction |
|---|---|
| F2512-1 | A witness is said not to use the product only when every name on its way was followed to code that merely computes. Everything else is `null` and is never held against it |
| F2512-2 | What a witness shows is looked at first. `passed` needs a receipt and a witness that uses the product; a case nobody decided is `not_run` |
| F2512-3 | Only `compose` asks for a package, and only when the compiler reports a capability without a provider. `integrate` is an open question of the Foundation and blocks nothing |
| F2512-4 | `requirements` prints the refusal of a given package and exits with an error |
| (c) | A case that runs an unknown operation is reported once, by the compiler's refusal |

## After the audit of `5f109bbfc` (F2512-5)

The check accused sound witnesses whose suite keeps state in a class or on a function. Naming more ways to hide a call
was the wrong direction, because there is always one more. The rule is turned round: `closed_code.py` holds a closed
list, and `uses_product: false` is said only when everything the witness reaches is on it.

| On the list | Not on it, for example |
|---|---|
| a function without decorator, with fixed defaults, made of assignments, expressions, `if`, `for`, `while`, `assert`, `raise`, `return`, `pass` and functions of the same kind | `with`, `try`, `yield`, `await`, `match`, `del`, an import or a class inside a function |
| a class without decorator or keyword, whose bases are on the list and whose body holds such functions and fixed values | a class whose body holds a table, a metaclass, a class that registers what it decorates |
| a name bound once in its module, to one of these, to a fixed value, or by an import of one from the same suite | a second binding, a table at module level, `import *`, a module used as a whole |
| a few built-in functions, the exceptions, and public functions of a few computing modules of the standard library | `getattr`, `type`, `open`, `eval`, `__names__`, `subprocess`, every other module |
| a witness registered under a written name, or by a decorator that only stores its function under its first argument | a registration in a loop, under a condition, by a call, or under two names |
| attributes with a name on a written list (the methods of plain data and a few of dates), or that a class of the suite defines | `gi_frame`, `__dict__`, and every other name |
| the name a package binds, or its file of that name | both together |

Some things make every witness of a suite uncertain, wherever they stand in it: an attribute set on anything but `self`
in `__init__`, a call made at import, annotations included, a decorator that does more than register, a method Python
calls by itself (`__init_subclass__`), and a table other than the witnesses filled at import. This settles the audit's three open
points: a class whose body can change, a decorated function, and an attribute set elsewhere are all *not certain*.

## After the audit of `911ef6941` (F2512-6)

Six more suites that run the product were called empty. They are repaired in the list above. But reading Python source
cannot prove for every suite that a witness does not reach the product, so the consequence changes too (CTO decision,
SCEF-M162):

| The check finds | It says | The pack |
|---|---|---|
| no code at all: no call, import, attribute, subscript, decorator, or name that is not bound to a written value inside | `WITNESS_RUNS_NO_OPERATION` | needs repair |
| everything it reaches is on the list, and nothing uses the product | `uses_product: false`, law `in_name_only`, listed under `witnesses_without_the_product` | keeps its outcome |
| something that is not on the list | `uses_product: null` with the reason, law `not_run`, in the same list | keeps its outcome |

An operation that only such witnesses could run is listed under `operations_no_witness_shows` and does not block either.

**What is no longer claimed.** An empty witness no longer stops a pack, unless it holds no code at all. Also a `pass`
under a registering decorator does not: the decorator is a call, so the witness is listed and does not block. A reader
has to decide on everything in the list. The law is never called witnessed. The auditors' empty witnesses are still
reported as `uses_product: false`.

**What is assumed.** The suite's modules are what their files say: nobody outside the suite replaces them, and Python's
own modules are Python's. Each witness is judged as if it ran first. One that patches a class and does not undo it, as
`patch.object(Ports, "ask", tally).start()` does, changes what a later one calls, and that is not seen.

**Postponed by the operator, NOT RUN:** the frozen packs, and any build of a real product.

## Limits

- An operation counts as run by a witness when its name appears in code that uses the product. That it is really
  called, or that the result is checked, only a reader or a receipt shows.
- A witness of a consumed product is not followed. Its package names no witness.
- The code a receipt was made on is named (`ran_on`) and not compared with anything.

## Left for later packages

- Compiler: the laws of a product in its package; refusing three compositions it accepts today (#287).
- E4: guided authoring (SX-7, SX-8, SKL-4, RC-6, RC-7).
