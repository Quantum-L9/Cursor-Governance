# scu-2026-12 · Lane A2 — GAR applicability and composition evaluation

Campaign scu-2026-12 (Semantic Capital Utilization), governance-consumer sub-campaign
scu-2026-12-gov. Builds on A1 (#1524: `pattern_first_consumption`, architect mode 1.1.0) and
V0 (#1526: `l9.projection/strategic-value@1` reaches architect mode).

## Outcome

Architect mode (GAR) evaluates architectural alternatives in a fixed order, declared in
`alternative_evaluation` in
[`governance/architect-mode/MODE.yaml`](../../../governance/architect-mode/MODE.yaml) 1.2.0:

1. **Hard constraints.** Obligations, pattern preconditions, forbidden uses and required
   guarantees eliminate every infeasible alternative. Each elimination is recorded with the
   constraint it violated, in `rejected_pattern_refs` and
   `architecture_validation_requirements`.
2. **Qualitative Strategic Value.** Only the feasible survivors are compared, through the
   already-bound `l9.projection/strategic-value@1` (source class `strategic_value_model`,
   section `comparisons`). Strategic Value never rescues an eliminated alternative and never
   outranks a hard constraint.

There is no numeric score, weight or field. No new engine, projection or binding was added,
and no GAR-only output format was introduced. The evaluation is recorded only in the
`architecture_synthesis` output fields that A1 already binds.

## Contract

| Part | Field | Value |
|---|---|---|
| order | `order` | `[hard_constraints, strategic_value_comparison]` |
| hard constraints | `eliminates_on` | `obligations, preconditions, forbidden_uses, guarantees` |
| | `within_steps` | `resolve_obligations`, `evaluate_preconditions_guarantees_forbidden_uses` (A1 procedure) |
| | `records_in` | `rejected_pattern_refs`, `architecture_validation_requirements` |
| | `elimination_reason_required` | `true` |
| strategic value | `source` | `l9.projection/strategic-value@1` (bound ref, selected by the mode) |
| | `after_step` | `evaluate_preconditions_guarantees_forbidden_uses`, the last hard-constraint step |
| | `applies_to` | `feasible_alternatives_only` |
| | `may_admit_eliminated_alternative` / `may_outrank_hard_constraint` | `false` / `false` |
| | `method` | `qualitative` |
| | `outcomes` | `conditional_rank, tied_frontier, decision_boundary, unresolved` |
| | `records_in` | `selected_pattern_refs`, `rejected_pattern_refs` (marked as a preference, not a violation), `unresolved_pattern_gaps` |

**Grounding in the bound projection.** The rules come from the admitted
`strategic_value_model.comparisons`, composition
`sha256:d7134b03277e9301f88940c4c5bba49c990ebed7b3cd0fd5c29014c13b2b55db`:

- `valuation_does_not_override_mandatory_constraints`
- `output_is_not_authorization`
- `unknown_is_not_zero`
- `may_return` ⊇ the four qualitative outcomes

The numeric return `portfolio_or_allocation_vector` is excluded. The model's
`assessment_applicability.claim_gate` applies numerical requirements only to assessments that
assert objective quantitative Strategic Value. This comparison asserts none.

## Enforcement ([`ops/autonomy/architect_mode.py`](../../../ops/autonomy/architect_mode.py))

`load_contract` calls `check_alternative_evaluation`, and any violation turns `evaluate` into
`REJECTED` with a named reason:

| Violation | Reason |
|---|---|
| section absent | `ALTERNATIVE_EVALUATION_ABSENT` |
| SV listed before hard constraints; `within_steps` not exactly the steps that eliminate on what `eliminates_on` names (`resolve_obligations`, `evaluate_preconditions_guarantees_forbidden_uses`); or `after_step` earlier than either | `ALTERNATIVE_EVALUATION_ORDER` |
| SV applies beyond feasible alternatives, may admit an eliminated one, or may outrank a hard constraint | `ALTERNATIVE_EVALUATION_SV_ADMITS_ELIMINATED` |
| SV source is not `strategic-value@1`, or that ref is not selected | `ALTERNATIVE_EVALUATION_SV_SOURCE` |
| any numeric value; a key naming score, weight, numeric, points, threshold, rank_value or utility; a non-qualitative method; a numeric outcome | `ALTERNATIVE_EVALUATION_NUMERIC` |
| a record field outside the bound synthesis output | `ALTERNATIVE_EVALUATION_RECORDS_OUTSIDE_OUTPUT` |
| claims permission | `ALTERNATIVE_EVALUATION_MUST_GRANT_NO_PERMISSION` |

When the mode is ACTIVE, `evaluate` reads the bound comparisons section from the strategic-value
composed view. It emits `alternative_evaluation_effective_view` (source, composition digest,
order, comparisons). Five guards are drift-checked: the three above plus
`compatible_objective_and_units_required` and
`stale_model_or_evidence_invalidates_affected_assessment`. If a guard is not `true` or an outcome is outside `may_return`, the mode
goes `BLOCKED` (`ALTERNATIVE_EVALUATION_CONTRACT_DRIFT`) and loads nothing.

## Evidence

- `tests/ops/autonomy/test_architect_mode.py` has 20 new cases (A2 block). On `origin/main`
  @ `b637d08` all 20 fail and A1's 30 pass. On this branch all 50 pass.
- Neighbouring suites (cto, coding-agent, planner, projection-mode reuse, g28 rebind, V0
  reach) all pass.
- The real tool, against Quantum-L9/.github `7ed3ac5`, is ACTIVE with no blockers.
  `alternative_evaluation_effective_view` shows source `l9.projection/strategic-value@1`,
  digest `sha256:d7134b03…`, order `[hard_constraints, strategic_value_comparison]`:

```bash
.venv/bin/python ops/autonomy/architect_mode.py on --workspace <scratch> \
  --authority-root ~/.l9/authority/.github --session-id a2-probe
```

## Audit remediation

The independent audit at `0baba23f` found that the order check compared `after_step` only with
the contract's own `within_steps`. A contract that left out
`evaluate_preconditions_guarantees_forbidden_uses` could therefore place Strategic Value before
preconditions, forbidden uses and guarantees and still load. The check now derives the
hard-constraint steps from `eliminates_on` through the A1 procedure, requires `within_steps` to
equal them, and measures `after_step` against them. The auditor's test,
`tests/ops/autonomy/test_architect_mode_a2_audit.py`, was applied byte-for-byte with `git am`
(sha256 `69289752…3564`) and passes.

## Non-goals

There is no numeric Strategic Value engine and no new projection or binding. The mode does
not take over Plan Keeper Strategic Authority. The comparison is not authorization and not a
strategic commitment.
