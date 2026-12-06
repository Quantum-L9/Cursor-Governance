# scu-2026-12 · Lane PEC-7 — PE worker environment applies `pec.exec_env` like the controller

Campaign scu-2026-12-governance (parent scu-2026-12). Builder lane.

## Defect

Memory run `20261206T160344Z-5035d9` failed on the worker's own validation, which raised
`ModuleNotFoundError: pydantic`. The controller ran the identical command and passed, so
`worker_validation_claim` failed the batch. Shared memory record `b7308f6b`
(`cursor-governance`, tag `pec-container`) holds the same finding.

The cause was in `ClaudeCodeProvider.invoke` in
[`provider.py`](../../../environment/program-execution/adapters/claude-code/provider.py). It
built the worker environment from the inherited environment plus the route, lock and authority
variables, and never applied `pec.exec_env`. The controller does apply it:

- `run_campaign.py`, around line 3124;
- `controller.py` line 2747 (`run_validation_command(..., exec_env=resolve_exec_env(worktree))`).

[`exec_env.py`](../../../environment/program-execution/core/program-execution-controller-template/scripts/pec/exec_env.py)
states the contract: one resolution, handed to both sides.

## Fix (the narrowest true cause)

`worker_exec_environment(worktree)` is a module-level function at the end of `provider.py`. It
loads `pec.exec_env` through the adapter's own `load_module` and calls
`resolve_exec_env(worktree)`. From that resolution it takes:

- `PATH` and `VIRTUAL_ENV`;
- `PYTHONPATH`, only when the resolution sets it.

A key is kept only when its value differs from the inherited environment. `invoke` applies it in
one statement after the excludes update:
`environment = {**worker_exec_environment(worktree), **environment}`. Because these keys come
first, the route, lock, authority and excludes variables always win over them.

**PEC context gate (audit remediation).** Outside a PEC context nothing is resolved at all:
`worker_exec_environment` returns `{}` unless `L9_PE_PYTHON` is set. That is the signal the
PEC container exports before the campaign (`container/inner.sh` line 106,
`export L9_PE_PYTHON="$TOOL_PY"`), and the variable `pec.exec_env` itself treats as the
campaign's interpreter (`_ENV_OVERRIDE`).

The independent audit at `2cca668d` showed why the gate is needed. Without it, an ordinary host
with no `L9_PE_PYTHON` still resolved an interpreter (a worktree or governance `.venv`, else the
running one), and the worker gained `PATH`/`VIRTUAL_ENV` overrides that main never set. The
auditor's test,
`tests/test_worker_exec_env_audit.py` (sha256 `3eaf3db0…3dfb`), was applied byte-for-byte with
`git am` and passes.

If `resolve_exec_env` raises `ExecEnvError`, the inherited values stay as they are. The
controller reports that failure on its own side, through the same resolution.

**Placement.** The open PRs #1502 (P1-F) and #1503 (P1-B) both edit `provider.py`: the
import block, the method before `invoke`, and the worker environment dict. The first version of
this change textually conflicted with both, which `make pr`'s overlap gate and
`git merge-tree` confirmed. The helper therefore lives at the end of the module, and the merge
is a single statement in lines neither PR touches. `git merge-tree` against both heads is now
clean.

**Rejected:** a container-wide `PATH` export. It would change which `python3` the governance
gates resolve.

**Limitation, recorded and not worked around.** `run_argv` merges overrides onto `os.environ`
and cannot unset a key. Suppose the resolution drops an inherited `VIRTUAL_ENV` because its
interpreter is outside any venv. The worker then still carries the inherited value, while its
`PATH` puts the resolved interpreter first. Removing a key would need a change to
`peer_execution/subprocess_runner.py`, which is outside this lane.

## Evidence

All cases are in
[`test_worker_exec_env.py`](../../../environment/program-execution/adapters/claude-code/tests/test_worker_exec_env.py).
The `claude` launch is stubbed at `run_argv`; everything that builds the environment is real
code, and the interpreter comparison runs real subprocesses.

| Criterion | Case | Result |
|---|---|---|
| Red before, green after | `test_worker_and_controller_resolve_the_same_venv_interpreter` | Uses a real venv as `L9_PE_PYTHON`. On `origin/main` c8acc46 the worker resolves `/usr/local/bin/python3` and the controller the venv's `bin/python3`. On the branch both resolve the venv's interpreter. |
| `PATH` / `VIRTUAL_ENV` come from the resolution; `PYTHONPATH` only when set | `test_path_and_virtual_env_come_from_resolve_exec_env`, `test_pythonpath_is_never_one_the_resolution_did_not_set` | equal to `resolve_exec_env(worktree).env`; no `PYTHONPATH` when the resolution sets none |
| Route, lock and authority unchanged | `test_route_lock_and_authority_variables_are_unchanged` | every other key is identical with and without the exec-env overrides |
| Unresolvable environment | `test_a_resolution_that_cannot_be_made_leaves_the_inherited_environment` | no `PATH`, `VIRTUAL_ENV` or `PYTHONPATH` override |
| Non-PEC path byte-identical | `test_nothing_resolved_differently_adds_no_variable`, `test_nothing_resolved_differently_matches_the_base_revision` | no added key; the environment dict equals the one `origin/main`'s own `provider.py` builds |

Existing adapter tests stay unmodified: `test_driver.py`, `test_inference_route.py` and
`test_turn_budget.py`. The suite is 40 tests plus 17 subtests, all passing. Full suite: NOT
RUN (gate).
