# PROTO-NEST: CTO children nest under the CTO that owns them (P2)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Coordinator: CTO session `session_01X2K62HQm161oxvQHXctmSb`.

## Operator directive (master session, ~13:55Z 2026-12-08, verbatim)

> surgically add to cto protocol: master cto must nest all sub-cto children under master cto
> to keep the workspace organized... and each sub-cto must nest their coding-agent children
> under them

## Spec (CTO ASSIGN PROTO-NEST)

1. `governance/cto-mode/MODE.yaml` `operating_protocol`, `commands/lcto.md` and
   `commands/lcto-pec.md` state the rule, append only. The master CTO launches every sub-CTO
   as its own child, so the host's `parent_session_id` is the master. Each sub-CTO launches
   its coding agents and its auditor as its own children. No launch from the wrong parent,
   and no launch across pools.
2. The launch path enforces it where it can: a launch must name the caller as parent. A
   session the operator started directly has no parent; it is recorded as operator-launched
   and is not failed.
3. The check-in reports any pool member whose `parent_session_id` is not the owning CTO,
   beside RELAY-DUE.

## Lane decisions

- **D1: the protocol text.** One new `child_launch_rules` item in MODE.yaml quotes the
  directive. The same rule is appended to the launch step of `commands/lcto.md` and to the
  end of `commands/lcto-pec.md`. Nothing existing changes.
- **D2: enforcement at launch-spec.** `create_session` makes the calling session the
  child's parent, and `--cto-session` is the CTO the child reports to. So
  `cto_mode.py launch-spec` refuses `LAUNCH_PARENT_NOT_CALLER` (exit 4) when
  `--cto-session` is not the calling session. The calling session is
  `session_role.remote_session_id()` (`CLAUDE_CODE_REMOTE_SESSION_ID`, `cse_<id>` read as
  `session_<id>`). The check comes after the usage errors and before every other ruling,
  for `/lcto` and `--mode lcto-pec` alike. A host that names no calling session (a local or
  operator-driven session) is not judged. `child-prompt` launches nothing, so it is
  unchanged. The `create_session` call itself is the host's: it always makes the caller the
  parent, so a refused spec is the whole enforcement.
- **D3: test isolation.** The launch-spec content suites (`test_cto_mode_launch_spec_*`)
  use fixed `--cto-session` ids. Run in a cloud session, they would read that session's own
  id and be refused for a reason that is not theirs. `tests/ops/autonomy/conftest.py`
  therefore runs those suites as a host that names no caller. The parentage behaviour is
  proven separately, in `test_cto_proto_nest.py`, which sets the caller itself.
- **D4: the check-in finding.** `cto_campaign.py tick --children <dump>` adds
  `parentage_lines` to liveness, beside the pool and RELAY-DUE lines:
  - `MISPARENTED <session> (lane …): parent <x>, not this campaign's CTO <cto>` when a pool
    session's `parent_session_id` names another session;
  - `OPERATOR-LAUNCHED <session> … recorded, not a finding` when it has no parent.

  A pool session missing from the dump is already `UNKNOWN` in `pool_summary_lines`.

## Acceptance tests (`tests/ops/autonomy/test_cto_proto_nest.py`)

8 of the 11 tests fail on `main`. The other 3 are controls that hold on `main` too: a host
that names no caller, the master launching for itself, and correctly nested sessions.

| Criterion | Test |
|---|---|
| (1) MODE.yaml quotes the directive and the rule | `test_mode_yaml_child_launch_rules_quote_the_directive` |
| (1) lcto.md and lcto-pec.md quote it | `test_the_command_docs_quote_the_directive[*]` |
| (2) a wrong-parent launch is refused | `test_a_launch_for_another_parent_is_refused[*]`, `test_a_sub_cto_launch_spec_is_refused_for_parentage_too` |
| (2) the caller launching for itself is not refused; no caller is not judged | `test_a_launch_from_the_master_itself_is_not_refused_for_parentage`, `test_a_host_that_names_no_caller_is_not_judged` |
| (3) a mismatched pool member yields MISPARENTED | `test_a_misparented_pool_session_is_a_finding` |
| (3) an operator-launched session is recorded, not failed | `test_an_operator_launched_pool_session_is_recorded_not_failed` |
| (3) correct nesting yields nothing | `test_correctly_nested_pool_sessions_yield_nothing` |
