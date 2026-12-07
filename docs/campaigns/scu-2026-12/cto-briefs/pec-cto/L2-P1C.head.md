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
