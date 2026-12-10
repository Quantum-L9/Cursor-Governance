# Lane LCTO-PEC-AUDITOR-LAUNCH-R — a cloud /lcto-pec sub-CTO launches its one auditor

Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
PR: #1695 (branch `agent/claude-code/LCTO-PEC-AUDITOR-LAUNCH`, remediating head b7edd709)
Operator approval (PR Problem): "approved: let /lcto-pec sub-CTOs launch their one auditor"

## Problem (audit FAIL at b7edd709)

On Claude Code cloud a session has two ids:

- the host id `CLAUDE_CODE_SESSION_ID` (a UUID): what `projection_mode.resolve_session_id()`
  records in the /lcto-pec receipt and what PreToolUse sends as `session_id`;
- the cross-session id `session_<x>` derived from `CLAUDE_CODE_REMOTE_SESSION_ID=cse_<x>`
  (`session_role.remote_session_id()`): what create_session makes a child's parent and what
  PROTO-NEST (`LAUNCH_PARENT_NOT_CALLER`) requires as `--cto-session`.

`cto_mode.lcto_pec_launch_refusal` compared `--cto-session` with the receipt's host id, and
`swarm_role_gate._is_lcto_pec_auditor_launch` rendered the expected prompt from that host id, so
no `--cto-session` value admitted a cloud sub-CTO's auditor launch.

## Criteria

1. A cloud /lcto-pec sub-CTO (both ids set, distinct values) running
   `cto_mode.py launch-spec --role auditor --cto-session session_<x>` with a valid
   `Brief-Kind: auditor` brief is admitted (exit 0) and its prompt registers the auditor against
   `session_<x>`.
2. `swarm_role_gate` admits that sub-CTO's create_session for the correctly addressed auditor
   prompt, and still denies every coding-agent and cto launch from a /lcto-pec receipt holder, and
   a second auditor (G13).
3. The receipt binds both identities, or the comparison resolves through one canonical identity;
   an id belonging to neither is still refused. No fail-open path.
4. The auditor's three tests (`test_audit_cloud_sub_cto_launch_spec_admits_its_own_auditor`,
   `test_audit_cloud_sub_cto_has_some_admitted_auditor_launch`,
   `test_audit_cloud_gate_admits_the_correctly_addressed_auditor`, auditor commit 7b3c0e34) land on
   the branch as the auditor's own commit via AUD-PATCH-ROUTE (`git am`, never edited) and pass,
   with the PR's existing 41 tests still passing.

## Decisions (builder)

- The receipt records `remote_session_id` (the cross-session id, `null` off cloud) beside
  `session_id` (the host id), in both the workspace receipt and the session-keyed record.
- One canonical CTO address, `cto_mode.lcto_pec_cto_address(held, current_session)`: the bound
  `remote_session_id` when present, else the host id. A receipt written before this change (no
  `remote_session_id`) resolves the live host's cross-session id only when `current_session` is
  the receipt's own session; for any other caller it stays the host id. An unreadable receipt, or
  one without an owning session, has no address and refuses.
- launch-spec compares `--cto-session` with that address (`LCTO_PEC_AUDITOR_NOT_OWN_CHILD`
  otherwise). The gate still requires the PreToolUse `session_id` to equal the receipt's host id,
  then compares the prompt byte for byte with `auditor_launch_prompt(contract, address)`. A
  host-id-addressed auditor is denied on cloud: it would register a CTO id that cross-session
  messages never carry.
- Not changed: the G13 pool stays keyed by the PreToolUse `session_id`, as for every CTO.

## Validation

`.venv/bin/python -m pytest -q tests/ops/autonomy/test_lcto_pec_mode.py
tests/ops/autonomy/test_cto_proto_persist.py tests/ops/autonomy/test_swarm_role_gate*.py
tests/ops/autonomy/test_cto_proto_nest.py tests/ops/autonomy/test_lcto_pec_multi_sub_cto.py`.
The builder's cloud tests use two distinct ids and fail against b7edd709. Full suite: NOT RUN
(gate).
