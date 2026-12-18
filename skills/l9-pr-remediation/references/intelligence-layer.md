<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: intelligence_layer
tags: [pr, exemplary, adapters, after-use-capture, self-improvement]
owner: igor_beylin
status: active
version: 1.0.0
updated: 2026-12-18
/L9_META -->

# Intelligence layer (exemplary tier)

**Load condition.** `runtime/MANIFEST.yaml` `optional_load.intelligence_layer`: the user reports a bad run or asks to iterate on this skill, the pack itself is being revised, or an adapter condition below holds. Moved out of `SKILL.md` at pack 6.0.0; this file is the only home of the text below.

Compiled through the `l9-skill-compiler` pipeline `parse_source → extract_expertise → compress_expertise → design_skill → validate`. The compressed judgment lives beside `SKILL.md` and is validated, not asserted:

| Artifact | Role |
|---|---|
| `expertise_model.yaml` | Gate B: experts, doctrine, invariants, authority, activation and reject signals, three conditional adapters, failure modes with prevention rules, scored leverage points |
| `skill_intelligence_report.yaml` | `skill_intelligence_report`: activation model with measured precision, heuristics (condition → judgment → action), adapter map, evidence hierarchy, gate results, tier decision |
| `scripts/activation_cases.json` | 20 labeled prompts (converge / diagnose / reject) scored by the intent-precedence rule of `SKILL.md` in `scripts/self_test.py` |

Adapters load only when they change a decision: `cursor_constrained_surface` (caps from the execution profile), `graphql_restricted_surface` (REST-only: the board is computed over REST, unresolved review threads included via `ccr/review_threads`; it is `wait` on "telemetry unavailable" only when no transport can read them, never `merge`), `sonar_configured_repository` (authenticated fetch every Converge, never a board input).

## After-use capture (self-improvement hook)

Only when the user reports a bad run or asks for iteration — never invented telemetry — capture `missed_trigger`, `false_trigger`, `recurring_user_correction`, `output_that_required_manual_rework`. Record an activation miss as a new labeled prompt in `scripts/activation_cases.json`; a planning or acceptance miss as a case in `tests/ops/autonomy/test_pr_fleet.py`; the lesson as one atomic Graphiti write (`l9-graphiti-memory`, `--kind lesson`).
