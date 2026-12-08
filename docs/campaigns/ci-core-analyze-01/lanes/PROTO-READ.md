# PROTO-READ — read-only repository access is pre-authorized

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Priority lane on an operator standing decision.

## Operator decision (verbatim, 2026-12-08)

> "update CTO Protocol - don't ask me for read only access - IT'S APPROVED BY DEFAULT"

## Task (restated from the lane brief)

Encode the decision in the CTO protocol so children rely on it as recorded
authority, not as a relay.

- READ-ONLY repository access to any Quantum-L9 repository a lane or audit needs
  is pre-authorized by the operator: add_repo without push, clone, fetch and
  REST GET. It is never escalated as a CTO-QUESTION or CTO-BLOCKER.
- Unchanged: write or push access still needs the brief or the CTO. Agents never
  merge into Quantum-L9/.github, and the builder rule never to clone, branch or
  push `.github` stays as written. Secrets, admin settings, C1 and deploys stay
  operator-reserved.

## Acceptance criteria

| # | Criterion | Test in `tests/ops/autonomy/test_cto_mode_read_only_preauth.py` |
|---|---|---|
| A1 | The rendered child, auditor and CTO prompts each contain the rule | `test_each_rendered_prompt_carries_the_pre_authorization`, `test_launch_spec_prompts_carry_the_pre_authorization` |
| A2 | A read-only attach request is not routed as a CTO-QUESTION | `test_no_prompt_routes_a_read_only_attach_as_a_question`, `test_escalation_condition_excludes_read_only_access`, `test_every_launch_template_states_the_rule_and_no_old_routing` |
| A3 | A push attach is NOT covered | `test_push_access_stays_outside_the_pre_authorization` |
| A4 | The `.github` never-push and never-merge rules still render unchanged | `test_github_never_push_and_never_merge_rules_still_render` |
| A5 | MODE.yaml cites the decision and its date | `test_mode_yaml_cites_the_operator_decision_and_its_date` |
| A6 | CTO condition: the auditor prompt's first-action `/auditor` binding (#1611) still renders | `test_auditor_first_action_binding_from_1611_still_renders` |

16 of these tests fail against `origin/main`'s `MODE.yaml`. The 3 that pass there
(A4, A6 and the protocol-version check) are guards that must hold both before and
after.

## Changes

`governance/cto-mode/MODE.yaml` only:

- `operating_protocol.invariants.read_only_repository_access` (new) states the
  rule and what is unchanged. The comment above it quotes the decision verbatim
  with its date.
- `decisions.escalate_only_when[authority_exceeded].test` says read-only access
  never meets the condition. The three condition ids and their order are
  unchanged, so `check_decisions` still validates.
- `child_brief_must_include` REPOSITORIES item gains one sentence.
- `child_system_prompt` REPOSITORIES: "treat a repository outside that set as a
  CTO-QUESTION" is replaced by the pre-authorization. Write or push access
  outside the set stays a CTO-QUESTION. The `.github` sentence is byte-identical.
- `auditor_system_prompt` REPOSITORIES: "A repository outside your brief's
  campaign set is a CTO-QUESTION." is replaced by the pre-authorization. The
  `THEN /auditor MODE` line is untouched.
- `reporting_cto_system_prompt` gains one line, after MASTER MESSAGES.

## Decisions (lane-local)

- **`ops/autonomy/cto_mode.py` is not edited.** It does not hold the prompt text:
  `render_child_prompt`, `render_auditor_prompt` and `render_reporting_cto_prompt`
  live in `ops/autonomy/projection_mode.py` and render `MODE.yaml` verbatim.
- **`ops/autonomy/projection_mode.py` is not edited.** `test_projection_mode_reuse.py`
  freezes every definition there outside its named A1 set. Adding required
  tokens to its prompt checks would widen another campaign's freeze. The lane's
  test suite enforces the rule instead, against both the templates and the
  `launch-spec` output.
- **`governance/lcto-pec-mode/MODE.yaml` is not edited.** It carries no
  repository-access rule of its own: it extends `/lcto` and adopts
  `operating_protocol`, this invariant included, through `cto_mode.py on`.
- **The protocol `version` stays 8.** Existing tests pin it. The change only adds
  an invariant and amends prompt text, and adds no section.
- CANONICAL_LAW.md and AGENTS.md are not amended. The protocol is the
  authority the children read.

## After merge

Every CTO rebinds (`cto_mode.py on`). Already-running children keep their
launch prompt until relaunched or sent a CTO ANSWER.

## Not run

The full suite is CI's (`full suite NOT RUN (gate)`).
