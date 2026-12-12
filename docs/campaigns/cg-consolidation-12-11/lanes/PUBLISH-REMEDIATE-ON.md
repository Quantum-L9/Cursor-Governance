# Lane PUBLISH-REMEDIATE-ON — campaign cg-consolidation-12-11

CTO session_017xwbxvJ7QdzetnFhzKPGCJ; operator rulings M-DIR-CG-61 and M-ANS-CG-63; slotted by
master M-DIR-CG-77; split by CTO M-ANS-CG-122 (master M-DIR-ALL-121).
Operator decision: "I meant 1 for both".

## Problem

`cto_mode.py judge_brief` refused every builder brief whose `## PUBLISH` lacked
`PR_REMEDIATE=0 make pr` (`BRIEF_PUBLISH_STEP_MISSING`), and the rendered child system prompt
told children to publish with `PR_REMEDIATE=0`. Every CTO had to contradict the operator to
launch a builder.

## Split (CTO M-ANS-CG-122)

This PR is slice A: everything that no auditor-owned test pins. Slice B, refusing
`PR_REMEDIATE=0` in a child brief, is held on the local branch
`agent/claude-code/publish-remediate-on-held` until the auditor re-authors the `=0` brief
fixtures in its own tests (AUD-PATCH-ROUTE, delivered as `git format-patch`).

## Acceptance criteria (slice A, this PR)

- `judge_brief` admits a builder brief whose `## PUBLISH` names `PR_REMEDIATE=1 make pr` or
  `PR_REMEDIATE=1 l9 pr`.
- A `## PUBLISH` that leaves `PR_REMEDIATE` unset (bare `make pr` / `l9 pr`), or names a value
  other than an explicit `1` or `0`, is refused `BRIEF_PUBLISH_STEP_MISSING`; the refusal's
  `expected` names the `=1` form.
- `PR_REMEDIATE=0` is still admitted in this slice (auditor-owned fixtures use it); a test pins
  that and is flipped by slice B.
- The contract child system prompt (`governance/cto-mode/MODE.yaml`
  `operating_protocol.child_system_prompt`) carries `PR_REMEDIATE=1 make pr` and
  `PR_REMEDIATE=1 l9 pr`, subscribe_pr_activity and same-turn red fixes, and no other
  `PR_REMEDIATE` value; `check_child_system_prompt` requires `PR_REMEDIATE=1 make pr` and
  refuses any other value `CHILD_SYSTEM_PROMPT_REMEDIATE_NOT_ON`.
- `MODE.yaml` publication, `commands/lcto.md` and rules 48, 88 and 99 carry append-only dated
  amendments; CTO and master publishes are unchanged.
- No auditor-owned test file is changed by this PR.

## Slice B (held)

- `judge_brief` also refuses `PR_REMEDIATE=0`.
- Needs the auditor-owned brief fixtures in `test_cto_mode_launch_spec_acceptance.py`,
  `test_lcto_pec_mode_audit.py`, `test_cto_mode_read_only_preauth.py` and
  `test_lcto_pec_mode.py` moved to `=1` by the auditor, then flips
  `test_remediation_off_is_still_admitted_until_the_held_slice`.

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
- `tests/ops/autonomy/test_projection_mode_reuse.py` keeps `projection_mode.py` pinned to the
  merge base except a named set for this lane (`CHILD_PROMPT_REQUIRED`,
  `check_child_system_prompt`, `CHILD_PROMPT_REMEDIATE_NOT_ON`, `import re`), the same B9
  narrowing it already applies for lane A1.
