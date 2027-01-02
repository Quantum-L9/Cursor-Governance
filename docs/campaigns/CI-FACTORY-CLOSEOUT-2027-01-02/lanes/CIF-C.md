# CIF-C — the Semgrep finding that stops the release, and a stale pin entry

Campaign `CI-FACTORY-CLOSEOUT-2027-01-02`.

Base: main `bfd9ab41c`. Governing projection: `l9.projection/coding-agent-execution@1`.
Scope: `skills/l9-architecture-expression/scripts/weakened_rules.py`, its test
`tests/test_generated_operation.py` and this file. No merge authority.

## Items 1 and 2 are one finding

| | Release analysis of #2583 | Nightly findings sink |
|---|---|---|
| Run | 53263132116 | 53274481839 |
| Rule | `L9-PYTHON-EXEC-EVAL-USE` | the same |
| Place | `skills/l9-architecture-expression/scripts/weakened_rules.py:295` | the same |
| Effect | SDK gate verdict `fail`, one blocking finding | the count of category `python` rose from 0 to 1 |

3303 is the number of a code scanning alert, not of an issue. The sink recorded it in #2584, which
names the same file. Issue #1131 is the sink's standing list.

The rule is right: line 295 called `exec()` on text. It came to main with SKILL-E5 (#2553).

## Repair

`Compiler.operation` loads the module that the compiler rendered through Python's import system,
from memory, as a product loads the same module from its package. No text is passed to `exec()`.

What this does not change: the selected compiler's generated code still runs in this process, which
already imports that compiler. That is the purpose of the check. A pack cannot add Python of its
own: the compiler refuses a name that is no identifier (`refusing to render a non-identifier name`,
tried with three such names) and writes values as literals through a syntax tree.

Rejected: a waiver, an ignore comment or a narrower rule. Each would also hide the next `exec()`.

## Item 3 was already repaired

The entry for `deep-plan.yml` of Cognitive.Engine.Graphs left Core's `.l9/release-plane.yaml` with
l9-ci-core #872 on 2027-01-01. The red run 53261825282 still used Core `5376b9b0`, which does not
contain it. The next run, 53263262252, used `5ef497c2`, which does. It was green, and
Cognitive.Engine.Graphs #996 then moved all six pin bindings. Nothing is left to change in Core.

- With the release plane from before #872, `test_another_engine_workflow_is_refused` and
  `test_nothing_else_is_widened` of `tests/bindings/test_core_ref.py` fail. On main all 69 pass.
- A workflow that carries a Core pin and is not listed is still found: the binding census classes it
  `unexplained` (`test_an_unadmitted_core_reference_is_unexplained`), and the report then fails.

## Acceptance

- Core's scan (`l9-ci semgrep run`, SDK `8d866bc0`, Core's policy and identity map) has one blocking
  finding on the base, line 295, and none here. Both runs scanned the same files. The community
  registry rules were left out of this local run; no finding of theirs blocked the release.
- `test_no_script_runs_text_with_exec_or_eval` fails on the base and passes here.
- `tests/test_native_weaker_rules.py`, which needs a real compiler, passes before and after the
  change with the same assertions and in the same time.
- No waiver, ignore comment, allowlist entry or ratchet baseline is changed.
