# SKILL-E5-TYPES — the type errors SKILL-E5 added

Campaign `SCE-FULL-PRODUCT-REALIZATION-01`, a repair after #2553 (SCEF-M277).

Base: main `b4e0e6204`. Governing projection: `l9.projection/coding-agent-execution@1`.
Scope: `skills/l9-architecture-expression/**`, its two generated registries, `SKILL-E5.md` and this file. No merge authority.
`ops/config/mypy-error-ceiling.json` belongs to #2558 and is not touched.

| Place | Repair |
|---|---|
| `scripts/weakened_rules.py`, three errors | the words of an enum, a path into a step and the replacements have their type; the changed `reason_code` has a name of its own |
| `scripts/evidence_groups.py`, one error | the three conditions stand in the `if` itself, so the list is known to be one below it |
| `tests/test_native_weaker_rules.py`, two errors | `asks` takes a text as count, which one case sends on purpose; the base class is imported for the type checker and taken from the loaded module when the tests run |
| `tests/test_audit_e5.py`, one error | the auditor's own patch states the type (F2562-1) |
| `never_changed`, the reference, `SKILL-E5.md` | "an answer or a digested value" in the entry on variables and in the one on members (F2562-2), and an operation that reads the context is not asked |

## Acceptance

- `ops/scripts/run_mypy_tree.py` counts seven errors fewer than on the base (2,748 to 2,741), one of them by the auditor's patch. No
  `type: ignore` and no wider `Any`.
- The tests of the skill pass as before. No assertion changed.
- A report differs from one of the base only in those two sentences of `never_changed`.
