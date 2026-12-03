# Lane L2-P1C — PEC timeouts, budgets and lease heartbeat

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/L2-P1C.md`
- A worker killed by its dispatch cap is reported with a distinct timeout status (for example `DISPATCH_TIMEOUT`, naming the cap in seconds and the elapsed time), never as MALFORMED_HOST_OUTPUT or provider_status_fail; a genuinely malformed output is still reported as malformed.
- dispatch_seconds, the task budget minutes and the validation timeout are each declarable per campaign and per task in the campaign source, within a governed ceiling recorded in the registry; a value above the ceiling is refused at `--check-input` with a message naming the ceiling; an absent value keeps today's default.
- `exec_env.py` DEFAULT_VALIDATION_TIMEOUT_S and `run_campaign.py` VALIDATION_TIMEOUT_S resolve from one source, not two constants.
- A successful heartbeat on an active root lease extends that lease (`autonomy/runtime/engine.py`); a heartbeat on an expired or released lease is still refused; the extension is bounded by a declared maximum.
- Regression tests for each item, both directions. No `sed` of governance files is needed to run a 60-minute task.
