# Lane MEM-HYDRATE-AT-START — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Copy of the CTO lane spec
(`.l9/cto-mode/lanes/MEM-HYDRATE-AT-START.md`, CTO workspace), carried in the PR as the
brief's SPEC section states it.

## Spec

- Add a mandatory first step to `governance/cto-mode/MODE.yaml` in
  `operating_protocol.reporting_cto_system_prompt`, the coding-agent child prompt and the
  auditor prompt: call `memory_hydrate` for the lane namespaces (the lane repositories plus
  cursor-governance) with the campaign resume task, and consume the result before acting.
  Do the same in `governance/lcto-pec-mode/MODE.yaml`'s sub-CTO prompt. Follow the files'
  append-only supersede convention: append a dated rule naming what it supersedes, and
  never edit earlier prompt text in place.
- The prompts rendered through `ops/autonomy/cto_mode.py` (launch-spec / child-prompt for
  cto, coding-agent and auditor) contain the step, pinned per role in a NEW test file. No
  auditor-authored test is edited.
- Existing cto_mode / lcto_pec / projection_mode / launch_spec tests stay green. If a
  required-token list such as `LCTO_PEC_PROMPT_REQUIRED` exists, add the token there, never
  to projection_mode's `REPORTING_CTO_PROMPT_REQUIRED` (test_projection_mode_reuse pins it
  unchanged).
- CANONICAL_LAW §8.9 (SessionStart health-only) and §8.18 are not touched.

Context: operator 2026-12-11, "campaign packs must become obsolete"; resume must come from
memory, not packs. Precedent: #2010 (UPWARD SEND IS MANDATORY,
`tests/ops/autonomy/test_cto_upward_send.py`).

## Builder decisions (lane-local)

- Rule title `MEMORY HYDRATE AT START`, appended as the last line of each of the four
  prompts. It supersedes "FIRST ACTION" in FIRST ACTION, ROLE REGISTRATION by name; role
  registration becomes the second action. Hydrate is a read and narrows nothing, so placing
  it before registration weakens no hook.
- Namespaces are named as repository slugs from `ops/graphiti/group_registry.yaml` plus
  `cursor-governance`; memory still authorizes each request (INV-07).
- Memory is evidence, never authority. A failed hydrate is reported as memory UNKNOWN in
  the first CTO-STATUS and blocks nothing else: CANONICAL_LAW §8.9 keeps repository writes
  free of any memory precondition. It is never rerouted through the operator CLI.
- CTO, coding agent and sub-CTO re-hydrate on every CTO ASSIGN; the auditor hydrates once
  per sitting and memory never decides a verdict.
- `operating_protocol.invariants.memory_hydrate_at_start` records the directive, as #2010
  did for its rule.
