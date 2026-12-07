# Lane P-LEASE — the PEC worker never outlives its task lease

Campaign `pec-hardening-2026-12`. Assigned by the CTO (master-approved, lower-only fix);
blocks Memory lane M. The spec section of the lane brief is committed verbatim.

## EVIDENCE
- The task lease defaults to 15 minutes: TASK_BUDGET_MINUTES=15 at environment/program-execution/scripts/run_campaign.py:L119, used at L2249, L4727 and L5640.
- The worker timeout is 30 minutes: DEFAULT_WORKER_TIMEOUT_S=1800 at pe_worker.py:L28, and pec-container.yaml has worker_timeout_s 1800.
- Both Memory runs at 03:4xZ lost their lease at 15 minutes while the worker was still editing. After that, every Edit, Write and Bash call returned PROGRAM_PARENT_EXPIRED.
- peer_execution/execution.py:L502: a PASS whose payload says "blocked" raises ValueError. It is reported as "capability probe blocked … SAFE_BEFORE_DISPATCH", which hides the cause.

## SPEC
Spec file: `docs/campaigns/pec-hardening-2026-12/lanes/P-LEASE.md`
1. The effective worker timeout is min(dispatch timeout, remaining lease − safety margin).
   - Name the margin as a constant and record it in the spec.
   - It is lower-only: never raise TASK_BUDGET_MINUTES or the lease.
2. If the remaining lease is below the margin at dispatch, the task fails closed before dispatch, with a reason naming the lease.
3. An expired or near-expired lease is reported as such. A PASS payload that says "blocked" surfaces as a FAIL naming the lease cause; it is never a ValueError reported as SAFE_BEFORE_DISPATCH.
4. Regression tests cover both directions:
   - the worker cap never exceeds the lease, including when the config asks for 1800 s against a 15-minute lease;
   - a short config timeout below the lease is kept as is;
   - an expired lease is reported with the lease reason;
   - an ordinary PASS is unaffected.
5. No gate, test or schema is weakened. The PROGRAM_PARENT_EXPIRED refusal itself stays.

## Lane decisions
- The safety margin is `LEASE_SAFETY_MARGIN_S = 120` seconds, in `scripts/pe_worker.py`, the owner of the worker-timeout derivation. `lease_capped_timeout_s(timeout, lease_expires_at)` returns `min(timeout, remaining lease - 120)`; it never returns more than `timeout`, and nothing changes the lease or `TASK_BUDGET_MINUTES`.
- The lease is the Controller's task lease the worker runs under: `program_parent.expires_at` in the task's autonomy authority / grant receipt, the same expiry `PROGRAM_PARENT_EXPIRED` is judged against.
- Live path (`make campaign`, Peer Execution): `run_campaign.cap_dispatch_to_lease` runs in `_run_peer_execution` before the front door dispatches. It lowers this task's `dispatch_seconds` in `runtime/budgets.json`, which the peer adapter already applies (`timeout_budget_for`), under a file lock so concurrent tasks cannot overwrite each other's caps. A declared cap is lowered only if the lease is shorter. An undeclared task is written only when the highest execution-profile `dispatch_seconds` (1800) could outrun the lease, and then at or below the lowest profile value (1200), because the runner does not know which profile the front door binds: the write can only lower a window. With a 15-minute lease that is 780 s.
- Legacy shim (`pe_worker.invoke_worker`): `worker_timeout_s` applies the same cap, reading the lease from the task's grant receipt; `L9_PE_WORKER_TIMEOUT_S=1800` (pec-container.yaml) can no longer carry a worker past the lease. pec-container.yaml is unchanged: the cap is derived, not configured.
- Fail closed: a lease with 120 s or less left raises `LEASE_EXHAUSTED` (CampaignError `error_code="LEASE_EXHAUSTED"`, naming the expiry and the seconds left) before any dispatch; an unreadable expiry is treated the same way.
- Classification: `_attempt_receipt` no longer raises for a PASS whose worker claims `blocked` / `failed` / `stopped`; the worker's own claim is kept. `_apply_invocation` then returns `FAIL` for that dispatch, recording adapter code `LEASE_EXPIRED` (canonical `LEASE_EXPIRED`, existing mapping) when the payload reports `PROGRAM_PARENT_EXPIRED` or `LEASE_EXPIRED`, with a `provider_claim_not_completed` evidence entry naming the cause. The front door therefore sees a post-dispatch KNOWN_TERMINAL failure carrying `LEASE_EXPIRED`, never SAFE_BEFORE_DISPATCH. The FAIL reason text itself is the front door's (`provider_status_fail`); the lease is named by the canonical code and the evidence, since front_door.py is outside this lane.
- The PROGRAM_PARENT_EXPIRED refusal in program_authority.py is unchanged.

## Remediation (auditor FAIL on 052b544a)
- F-LEASE-1: `front_door.execute` can dispatch 1 + maximum_automatic_retries times in one call, and the cap was computed once, before that call. `PeerExecutionAdapter.timeout_budget_for` now holds `dispatch_seconds` under what is left of the lease of the authority bound to the adapter, recomputed at every dispatch, retries included. With 120 s or less left, the dispatch is refused before the provider receives work: `AdapterFailure` canonical `LEASE_EXPIRED`, adapter code `LEASE_EXHAUSTED`, naming the lease. `run_campaign.cap_dispatch_to_lease` stays; it fails a task closed before the front door starts and holds the first window.
- The lease cap applied to a request is recorded in the dispatch record (`lease_dispatch_seconds`). The reload drift check compares the request against the declared budget with that recorded cap, and refuses a recorded cap that is missing, non-integer, zero or above the declared window. The check stays exact; it does not recompute a cap that moves as time passes.
- F-LEASE-2: a non-PASS dispatch whose worker reports `PROGRAM_PARENT_EXPIRED` or `LEASE_EXPIRED` records adapter code `LEASE_EXPIRED`, unless the provider already reported its own code, which is kept. It also records `provider_lease_expired` evidence naming the cause.
