# V1cd — qualitative SV appraisal at the two CTO boundaries

Campaign `scu-2026-12-governance` (parent `scu-2026-12`). Lane V1cd, builder spec. This lane
completes the boundary set V1a (#1532) named in its `boundaries_owned_elsewhere`:

- (c) `master_cto_cross_repo_scheduling`
- (d) `reporting_cto_bounded_replanning`

GAR alternatives remain a separate lane.

## Sources (by reference, never copied)

| What | Where |
|---|---|
| The eight questions, their citations into strategic-value@1, normalization | V1a: [`governance/planner-mode/MODE.yaml`](../../../governance/planner-mode/MODE.yaml) `strategic_value_appraisal`, validated by `planner_mode.check_appraisal`; `planner_mode.appraise` |
| Bound SV projection | `l9.projection/strategic-value@1`, a required projection of CTO mode (V0 #1526). Composed view [`generated/governance/domain_strategic_value/composed.json`](../../../generated/governance/domain_strategic_value/composed.json), composition `sha256:d7134b03…55db`, authority revision `acbd296b0714d83000e4262c737e4aa34ace32d3` |
| Affected closure | `L9-AUTONOMY-002`, the bounded-replanning entry P5 (#1531) emits from technical-coordination@1 |

## Contract

`ops/autonomy/cto_mode.py`:

- **Declaration.** `SV_APPRAISALS` declares the two boundaries:
  - kind `qualitative_strategic_value_screen`;
  - `questions_ref: governance/planner-mode/MODE.yaml#/strategic_value_appraisal/questions`;
  - `source_projection: l9.projection/strategic-value@1`;
  - `numeric_score: false` and `result_shape: qualitative_per_question`;
  - `unknown_literal: UNKNOWN`;
  - scope flags `global_invariant`, `per_task_preflight`, `coding_agent_duty` and
    `child_launch_prompt`, all `false`;
  - boundary (c) requires a `cross_repository_choice`;
  - boundary (d) requires a `choice_within_affected_closure`, with
    `closure_invariant: L9-AUTONOMY-002` and `attached_to: bounded_replanning`.

  A `strategic_value_appraisals` section in `governance/cto-mode/MODE.yaml` replaces the
  in-code declaration and is validated identically.
- **`load_contract`** refuses with a named `SV_APPRAISAL_*` reason, so `on` and `status`
  report REJECTED:
  - `SV_APPRAISAL_GLOBAL_INVARIANT`
  - `SV_APPRAISAL_PER_TASK_PREFLIGHT`
  - `SV_APPRAISAL_CODING_AGENT_DUTY` (also for `child_launch_prompt: true`)
  - `SV_APPRAISAL_NUMERIC_SCORE` (a `numeric_score`, any number or score-like key, a
    non-qualitative `result_shape`)
  - `SV_APPRAISAL_UNKNOWN_LITERAL`
  - `SV_APPRAISAL_SOURCE_NOT_BOUND`
  - `SV_APPRAISAL_BOUNDARY` (any boundary set other than exactly the two)
  - `SV_APPRAISAL_CLOSURE_UNBOUND` (boundary (d) without L9-AUTONOMY-002)
- **Effective view (ACTIVE).**
  `projected_operating_protocol.strategic_value_appraisals.{master_cto_cross_repo_scheduling,
  reporting_cto_bounded_replanning}` sits beside P5's `bounded_replanning`. Each entry
  carries its boundary scope, `questions_ref`, `source_projection`, the loaded composed view
  and composition digest, `numeric_score: false` and `grants_permission: false`.
  - If strategic-value@1 did not load, an entry is `UNAVAILABLE`, never silently missing.
  - The reporting entry is also `UNAVAILABLE` when `bounded_replanning` is.
  - The contract's `operating_protocol` stays exactly the contract's.
- **`cto_mode.py appraise --boundary B --request FILE`** produces one normalized boundary
  appraisal. `planner_mode.appraise` applies V1a's rules:
  - an unanswered, `UNKNOWN` or unevidenced answer is the literal `UNKNOWN`;
  - numbers, score keys, scalar `evidence` or `quantities`, and two non-equivalent
    quantities in one answer are refused.

  Boundary (c) refuses fewer than two distinct repositories
  (`APPRAISAL_NOT_CROSS_REPOSITORY`). Boundary (d) takes `closure: {blocker, affected,
  choice}` and refuses any choice outside `affected` (`APPRAISAL_OUTSIDE_AFFECTED_CLOSURE`).
- **Child launch prompt.** `cto_mode.py child-prompt` is unchanged and carries no appraisal
  duty; a test asserts its absence.

## Lane decision (open CTO-QUESTION)

`governance/cto-mode/MODE.yaml` is a write path of this lane, but
`tests/ops/autonomy/test_lcto_pec_mode.py::test_lcto_output_is_byte_identical_to_origin_main`
pins it byte-identical, and `test_cto_mode.py:362` pins `operating_protocol` to the contract.
As in P5, the declaration therefore lives in `cto_mode.py` and is emitted beside
`operating_protocol`. Neither guard is weakened. Moving the declaration into `MODE.yaml`
needs that guard relaxed.

## Acceptance

- [`tests/ops/autonomy/test_cto_sv_appraisal.py`](../../../tests/ops/autonomy/test_cto_sv_appraisal.py):
  27 tests. 25 fail on `origin/main` `cd430e4`. The 2 that pass there are guards whose
  behaviour is unchanged: no appraisal in OFF mode, and none in the child launch prompt.
  All 27 pass on this branch.
- The cto-mode (including P5 `test_cto_mode_bounded_replanning.py`), lcto-pec, launch-spec
  acceptance, projection-mode reuse, planner (including V1a's appraisal and audit tests),
  architect, coding-agent and host-binding suites stay green (433 passed).
- `cto_mode.py on` against authority `7ed3ac5` is ACTIVE with both entries BOUND.

## Non-goals

No numeric SV or score, no global invariant, no per-task preflight, no coding-agent duty,
no change to the child launch prompt, `projection_mode.py`, `MODE.yaml` or any bundle.
