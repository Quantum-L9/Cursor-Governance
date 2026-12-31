# SKILL-E1 — accepted intent reaches something that executes it

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, work package E1 of the expression skill.
Brief-SHA256: 8648e904517b31479107640175d25c9a2e6bb4e1eea63e13ae360417efcd5a85

Base: `origin/main` @ `425d81b3`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`.
Scope: `skills/l9-architecture-expression/**` and this file. No merge authority.

## Defect

The skill proved that a value is traced and valid. It did not ask whether anything executes it. A
capability passed when a boundary named its owner, a schedule passed when no compiler pass reads it, and
a behavior contract passed without the compiler's validator being called.

## Disposition of the three findings (AC-1)

Each was reproduced on unmodified `main`.

| Finding | Disposition | On `main` | Correction |
|---|---|---|---|
| SX-1 | fixed | one claim points only at the names in `/boundary/owns`, and nothing is reported | each owned or provided capability needs an operation that exists, a classified gap, or a mark that nothing executes it |
| SX-10 | fixed | a schedule and a configuration no pass reads give no finding | the run observes which compiler function reads each declared source; one that nothing reads or uses is `INTENT_WITHOUT_CONSUMER` |
| SKL-3 | fixed | a contract that ends in an outcome it never declares gives the same report as the valid one | the compiler's own validators judge every declared behavior and structural contract; the finding quotes their rule |

## How it works

- `scripts/executable_closure.py` joins the capture record, the native roots and the compiler's facts. Six
  words are kept apart: `realized`, `unproven`, `unbound`, `unsupported`, `unconsumed`, and `unknown` where the
  compiler gives no fact.
- `scripts/native_compiler_bridge.py` calls `resolve_behavior_contracts`, `behavior_contract_violations`,
  `require_document` and `compile_port_realizations`, with the schemas at the revision the compiler pins. The
  skill holds no copy of a rule.
- The compiler has no report of consumed input (`COMPOSITION-CENSUS.md`, #281 of the compiler). So the bridge
  records which compiler function opens which file. A twin run in parallel, over a copy that also declares
  sources which mean nothing, shows the functions that open every source alike. Those openings are removed.
- Two capture fields are new and optional to parse: `realized_by` on a claim, and `gaps` and
  `non_executable_architecture` under `realization`. The report gains `executable_closure`; no field changed.
- `coverage.full` stays false while the donor boundary, an omission check, a gap or an unknown is open. It is
  false for every pack today, because which root values a pass uses is unknown until lane C3 reports it.

## Acceptance

- **AC-2.** `TestThreeWaysToLoseIntent` in `tests/test_native_closure.py`. All three cases fail with `main`'s
  scripts and pass here.
- **AC-3.** `TestSoundPacksHaveNoFinding`: real operations, consumed declarations, a marked statement and a valid
  behavior contract give no finding, for a node and a dependency.
- **AC-4.** `TestVerdictIsTheCompilersOwn`: the same rules at the same places as the compiler, asked directly, for
  all 173 cases the compiler is itself tested with (169 broken, 4 valid), and the same verdict for contracts
  an operation names.
- **AC-5.** No assertion changed. The E2 suites pass, and the auditor's test file is unchanged. `tests/specimens.py`
  now writes `realized_by`, which a sound pack needs.
- **AC-6, as changed by SCEF-M52.** The operator wants no build of a real product today. The findings about capabilities
  and the verdicts on contracts build nothing. The last column needs the compiler's product build on a throwaway
  copy, so it holds only the counts taken before that directive was read (2026-12-31, 20:16 to 20:40 UTC). **Postponed by
  the operator, NOT RUN:** the same counts on this head, and any count with a newer compiler. A later witness lane
  owns them.

Counts with compiler `4828e6a3`, authority `d0078430`, same pack bytes before and after:

| Frozen pack | Traced values | Findings | Capability without operation | Nothing consumes it |
|---|---|---|---|---|
| Engagement-Bot core | 169,270 | 5 → 13 | 0 → 6 | 0 → 2 |
| Engagement-Bot service, attempt 5 | 32,207 | 58 → 70 | 0 → 7 | 0 → 5 |
| Communication | 2,341 | 13 → 15 | 0 → 0 | 0 → 2 |
| Advertising-Bot core (control) | 137,694 | 3 → 12 | 0 → 5 | 0 → 4 |
| Advertising-Bot service (control) | 12,710 | 66 → 76 | 0 → 5 | 0 → 5 |

No other finding code changed its count. All 53 behavior contracts and 24 structural contracts are accepted by
the compiler. Communication moves from `BLOCKED_ON_OWNER` to `REPAIR_REQUIRED`.

Every new finding was checked against the pack, and all are real:

- **Capability without operation, 23.** The packs were written before `realized_by` existed. In the first two, one
  claim lists the owned names and nothing else, which is SX-1. In both controls the capture is mechanical and
  names no operation. Communication's capabilities are its existing product's, so they are not asked again.
- **Nothing consumes it, 18.** In each service: a schedule, the service settings, a list of duties, and the topology
  blocks `configuration` and `observability`. In each core: a lifecycle table and the value rules, which the behavior
  contracts restate; and two settings files in the advertising core. In Communication: a description of the
  operations and a list of outside contracts.

While the check was being built it wrongly reported eight more files of Communication. They declare ids that a
used document cites, or are described by a structural contract. The check now follows both.

A changed copy of Communication, whose behavior contract ends in an undeclared outcome, is `REPAIR_REQUIRED` with
`BEHAVIOR_CONTRACT_REFUSED`. With `main`'s scripts its report equals that of the sound pack.

## Two directives inside this lane

- **SCEF-M57.** The fixture `tests/fixtures/node` said a projection is declared and named no output, which the compiler
  refuses since its #278. It names none, so it now says `not_declared`. All 41 native tests pass on `f5bd4e84`.
- **SCEF-M60.** The 30 new tests that run in pull-request CI take about 2 seconds. The specimens now load their fixture once,
  so all tests of this skill without a compiler take 80 seconds here, against 82 on `main`.

## Audit

Head `7f64c840` failed on two rules that accused sound packs. Both are corrected, and the auditor's tests are
`TestSoundDeclarationsAreNotAccused`.

- **F2504-1.** A `$ref` to a part of a contract, `<id>#/$defs/<name>`, now counts as a use of that contract.
- **F2504-2.** A block, or a declared source, that states nothing is no lost intent.

Two notes of the audit are corrected as well: `what` must quote whole words of the claim, and the twin run counts
only when it ended at the same check with the same result as the run it explains.

## Limits

- A website has no interface entry, so its capability always gets `CAPABILITY_WITHOUT_OPERATION`; it needs a
  classified gap. A relative `$ref` is not followed.
- `realized_by` proves that an operation exists, not that it does what the claim says. A verb nobody lists stays
  invisible, so `for_review` shows each capability beside its operations.
- A source counts as read when a function that is not indifferent opens it. Which values it uses is not visible.
- The native tests pass on compiler main `f5bd4e84`. A revision without the behavior pass is covered by unit tests only.

## Left for later packages

- C3: the compiler's own report of consumed and residual input.
- E3: consumed packages (SX-5) and witnesses as acceptance (SX-6).
