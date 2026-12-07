# Lane L2-P1C — PEC timeouts, budgets and lease heartbeat
Brief-Kind: builder

## EVIDENCE
Worker dispatch cap `environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml` worker-default `dispatch_seconds: 1800` killed a worker in final validation, and the controller reported it as MALFORMED_HOST_OUTPUT / provider_status_fail instead of a timeout. Also `environment/program-execution/scripts/run_campaign.py` TASK_BUDGET_MINUTES 15 and VALIDATION_TIMEOUT_S 300, `.../scripts/pec/exec_env.py` DEFAULT_VALIDATION_TIMEOUT_S, and `autonomy/runtime/engine.py` default_lease_ttl_seconds 900 that a heartbeat never extends (ROOT_HEARTBEAT_REFUSED: LEASE_NOT_ACTIVE). Operators sed-patched these in throwaway clones.

## WRITE PATHS
- `environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml` (and its schema/validator if one exists)
- `environment/program-execution/scripts/run_campaign.py`
- `environment/program-execution/core/program-execution-controller-template/scripts/pec/exec_env.py`
- `autonomy/runtime/engine.py`
- `environment/program-execution/adapters/claude-code/provider.py`, `environment/program-execution/peer_execution/runner.py`, `environment/program-execution/peer_execution/provider.py` (timeout classification only)
- the campaign-source schema file that declares per-campaign/per-task fields (name it in a CTO-STATUS before editing)
- new tests `environment/program-execution/scripts/tests/test_pec_budgets_and_timeouts.py` and a lease-heartbeat test beside the existing tests for `autonomy/runtime/engine.py`
- `docs/campaigns/pec-hardening-2026-12/lanes/L2-P1C.md` (spec)

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L2-P1C.md`
- A worker killed by its dispatch cap is reported with a distinct timeout status (for example `DISPATCH_TIMEOUT`, naming the cap in seconds and the elapsed time), never as MALFORMED_HOST_OUTPUT or provider_status_fail; a genuinely malformed output is still reported as malformed.
- dispatch_seconds, the task budget minutes and the validation timeout are each declarable per campaign and per task in the campaign source, within a governed ceiling recorded in the registry; a value above the ceiling is refused at `--check-input` with a message naming the ceiling; an absent value keeps today's default.
- `exec_env.py` DEFAULT_VALIDATION_TIMEOUT_S and `run_campaign.py` VALIDATION_TIMEOUT_S resolve from one source, not two constants.
- A successful heartbeat on an active root lease extends that lease (`autonomy/runtime/engine.py`); a heartbeat on an expired or released lease is still refused; the extension is bounded by a declared maximum.
- Regression tests for each item, both directions. No `sed` of governance files is needed to run a 60-minute task.

## CAMPAIGN
Campaign `pec-hardening-2026-12`, CTO session `session_01FYrDGZjJbJujMWivKHEk5R`. Goal: make Program Execution (PEC) usable for ordinary repository changes (a pin move, a test, a doc) from intake to a published PR, without an operator patching a throwaway governance clone and without an agent choosing between a refusal and a workaround.
Campaign repository set: `Quantum-L9/Cursor-Governance` (lane repository and session source; attach nothing). Read-only: `Quantum-L9/.github`.
Design to stay consistent with (read first): `docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/DESIGN.md` and `DECISIONS.yaml`. If your fix conflicts with it, write a CTO-QUESTION naming the conflict.

## CONSTRAINTS
- Keep every protection. Never relax a gate, test, schema or invariant so PEC passes. Each fix removes the false refusal or adds the missing capability, and its regression tests prove both directions: the false refusal is gone, and the real protection still refuses.
- A change to a declared invariant (for example `EXECUTION_CONCURRENCY_POLICY.yaml`), to `CANONICAL_LAW.md` or to `AGENTS.md` is a CTO-QUESTION with a written proposal, never an edit.
- Docker files (`Dockerfile*`, `docker-compose*.yml`) are protected: creating or editing one is a CTO-QUESTION.
- Explicit-pathspec `git add` only. Never print a secret value; credentials are bound by name in-process (skill `l9-secrets`).
- Work in a dedicated worktree on a branch off fresh `origin/main` (`bash ops/scripts/agent_worktree_start.sh --agent-id <id> --task-id <lane>`).
- Tests: run the targeted tests that own your change; the full suite is CI's (report it as `full suite NOT RUN (gate)`).
- Writing outside WRITE PATHS is a CTO-QUESTION first. Another CTO (session_01FYrDGWToMSJedoXF1PvsGW) owns `ops/autonomy/session_role.py` and `ops/autonomy/coding_agent_binding_gate.py` (PR #1435): never touch them.
- Audit flow: the CTO's auditor commits failing tests to your PR; you never change those test files; you fix the code until they pass.

## PUBLISH
Commit the SPEC section of this brief verbatim to the spec file it names, in the same PR as the code. When done: `python3 ops/autonomy/l4_local.py begin --contract-id <lane>` (if not begun), then as a SEPARATE call `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr`. Write `.l9/pr/pr-intent.json` first (title, problem, reviewer_focus) and link the friction issue the CTO names for your lane in the PR body. Subscribe to the PR, own it to ready-to-merge, then `CTO-STATUS: ready-to-merge <pr> <head>` and `CTO-STATUS: idle`.

## DECISIONS
OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; a superseded decision is omitted):
(none recorded)
