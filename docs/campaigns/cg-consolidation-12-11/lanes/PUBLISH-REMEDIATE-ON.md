# Lane PUBLISH-REMEDIATE-ON — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; operator rulings M-DIR-CG-61 and M-ANS-CG-63; slotted by master M-DIR-CG-77.
Operator decision: "I meant 1 for both".

## Problem

`cto_mode.py judge_brief` refused every builder brief whose `## PUBLISH` lacked
`PR_REMEDIATE=0 make pr` (`BRIEF_PUBLISH_STEP_MISSING`), and the rendered child system prompt
told children to publish with `PR_REMEDIATE=0`. Every CTO had to contradict the operator to
launch a builder.

## Acceptance criteria

- `judge_brief` admits a builder brief only when `## PUBLISH` names `PR_REMEDIATE=1 make pr`
  or `PR_REMEDIATE=1 l9 pr`.
- A `## PUBLISH` that names `PR_REMEDIATE=0`, any other `PR_REMEDIATE` value, or no
  `PR_REMEDIATE` at all (bare `make pr`) is refused `BRIEF_PUBLISH_STEP_MISSING`; the refusal's
  `expected` names the `=1` form.
- The contract child system prompt (`governance/cto-mode/MODE.yaml`
  `operating_protocol.child_system_prompt`) carries `PR_REMEDIATE=1 make pr` and
  `PR_REMEDIATE=1 l9 pr` and no other `PR_REMEDIATE` value; `check_child_system_prompt`
  requires `PR_REMEDIATE=1 make pr` and refuses any other value
  `CHILD_SYSTEM_PROMPT_REMEDIATE_NOT_ON`.
- Rules 48, 88 and 99 carry append-only dated amendments stating the swarm-child finish.
- Tests: `tests/ops/autonomy/test_cto_mode_publish_remediate_on.py` plus the builder brief
  fixtures moved to the `=1` form.

## Non-goals

- `/lcto-pec` sub-CTO and worker publication text (`governance/lcto-pec-mode/MODE.yaml`) is
  not changed.
- Sessions that are not swarm children keep their existing finish path.

## Decisions (builder, lane-local)

- The refusal code stays `BRIEF_PUBLISH_STEP_MISSING` (no new code); its `expected` text names
  the `=1` form.
- A child prompt carrying `PR_REMEDIATE=0` gets a dedicated reason,
  `CHILD_SYSTEM_PROMPT_REMEDIATE_NOT_ON`, rather than reusing
  `CHILD_SYSTEM_PROMPT_NAMES_SEND_TOOL`.
- `test_lcto_output_is_byte_identical_to_origin_main` runs a base that predates this lane on
  the same brief in the PUBLISH form that base enforced, and normalizes only the brief digest,
  so it still proves nothing else in /lcto output moved.

## Open: auditor-owned fixtures (staged patch, CTO ANSWER PUBLISH-REMEDIATE-ON Q1)

Four auditor-authored test files still name `PR_REMEDIATE=0 make pr`; the builder does not edit
them. No auditor session runs (operator hold), so the change is staged as a plain patch,
`PUBLISH-REMEDIATE-ON/auditor-files.patch`, for the operator to apply:

```bash
git apply docs/campaigns/cg-consolidation-12-11/lanes/PUBLISH-REMEDIATE-ON/auditor-files.patch
```

It changes only:

- `tests/ops/autonomy/test_cto_mode_launch_spec_acceptance.py`: the BUILDER fixture, the
  docstring contract line and the a8 parametrization move from `=0` to `=1`.
- `tests/ops/autonomy/test_lcto_pec_mode_audit.py`: the BUILDER fixture moves to `=1`.
- `tests/ops/autonomy/test_cto_mode_read_only_preauth.py`: the brief fixture moves to `=1`.
- `tests/ops/autonomy/test_lcto_pec_mode.py`: the BUILDER fixture moves to `=1`, and
  `test_lcto_output_is_byte_identical_to_origin_main` runs a base that predates this lane on
  the same brief in the PUBLISH form that base enforced (`=0`), normalizing only the brief
  digest, so it still proves nothing else in /lcto output moved.

Tests that stay red until it is applied:

- `test_cto_mode_launch_spec_acceptance.py::test_a8_complete_builder_brief_is_admitted_and_bound[make-pr]`
- `test_cto_mode_launch_spec_acceptance.py::test_a8_complete_builder_brief_is_admitted_and_bound[l9-pr]`
- `test_cto_mode_launch_spec_acceptance.py::test_a8_admitted_launch_is_otherwise_unchanged`
- `test_cto_mode_launch_spec_acceptance.py::test_valid_kinds_stay_accepted`
- `test_cto_mode_launch_spec_placeholder_audit.py::test_a_real_criterion_beside_a_placeholder_is_admitted`
- `test_lcto_pec_mode_audit.py::test_lcto_session_without_receipt_still_launches`
- `test_cto_mode_read_only_preauth.py::test_launch_spec_prompts_carry_the_pre_authorization[coding-agent]`
- `test_lcto_pec_mode.py::test_receipt_of_another_session_does_not_refuse`
- `test_lcto_pec_mode.py::test_off_does_not_lift_the_restriction`
- `test_lcto_pec_mode.py::test_lcto_output_is_byte_identical_to_origin_main`

With the patch applied, the four files plus `test_cto_mode_launch_spec_placeholder_audit.py`
pass against this lane's code (130 passed, 1 skipped where git history was absent).
