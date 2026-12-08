# Lane PEC-VELOCITY (P0) — work-conserving /lcto-pec, 8 containers per host

Campaign `ci-core-analyze-01`. CTO session `session_01X2K62HQm161oxvQHXctmSb` (sub-CTO of
master `session_01X2K62LK1ZCrB8z9G62ncGo`). Lane repository `Quantum-L9/Cursor-Governance`.
Operator decisions CL3–CL20 bind; CL16: PEC invocation is unrestricted by agent identity,
and invocation confers no independent authority.

## Operator directive (verbatim, master session, ~14:20Z 2026-12-08)

> "cto-pec protocol still lacks the correct high velocity dicipline i expect … identify the
> best way to harden the cto-pec protocol so that concurrency is prioritized and that if
> parallel work can be executed then it must be executed in parallel... increase container
> cap to 8 for higher velocity and concurrent production using PEC - it's slower so running
> more containers concurrently compensates for it's lack of coding speed - but the tortoise
> won the race - so steady progress is the key - but don't let work that can be done sit in
> que needlessly EVER"

## Task

1. **Cap.** `max_concurrent_containers: 8` per campaign host in
   `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml`, enforced at
   runtime in `environment/program-execution/container/pec_container.py`: count this host's
   running pec-campaign containers and refuse the 9th with a named error. The field is not a
   silent no-op: `validate_autonomy.py` accepts it and fails when it is missing or
   malformed. Per-container limits stay unchanged.
2. **Work-conserving rule** in the lcto-pec protocol (append only): at every check-in AND
   every container exit the CTO computes the READY set and launches until running equals
   the cap. READY = spec written, dependencies met, write paths disjoint from running lanes
   and open PRs. Serial work only for a recorded dependency or path overlap, reason
   recorded. A ready lane waiting while a slot is free is a protocol violation. Keep a
   pre-staged backlog of ready lanes at least as large as the free slots; write specs
   ahead. Refill on each exit, not in waves.
3. **Enforcement.** The check-in tick emits `IDLE_CAPACITY`, naming the lanes, when
   running < cap and ready > 0. A `cto_campaign` subcommand launches the ready set up to
   the cap.
4. **Safety.** Budgets, scope, verification, publication and merge boundaries unchanged.
   A host resource guard refuses a launch below a floor stated in the policy file and
   reports it by name. The PEC container receipt is per run: parallel containers sharing
   one WS no longer overwrite one shared receipt; every reader is updated; the publish path
   resolves the receipt of the run being published.

## Acceptance criteria (failing-first tests)

| Criterion | Test |
|---|---|
| The 9th container is refused by name | `tests/environment/program-execution/test_pec_velocity.py::test_the_ninth_container_is_refused_by_name` |
| IDLE_CAPACITY fires when running < cap and ready > 0, quiet otherwise | `tests/ops/autonomy/test_pec_fill.py::test_idle_capacity_*`, `::test_tick_emits_idle_capacity_naming_the_lanes`, `::test_tick_is_quiet_at_the_cap` |
| A container exit triggers the refill computation | `test_pec_velocity.py::test_a_container_exit_triggers_the_refill_computation`, `test_pec_fill.py::test_an_exit_refills_its_slot_at_once_not_in_a_wave` |
| The resource floor refuses by name | `test_pec_velocity.py::test_the_resource_floor_refuses_by_name` |
| Two concurrent runs on one WS keep distinct receipts; each resolves its own | `test_pec_velocity.py::test_two_concurrent_runs_on_one_ws_keep_distinct_receipts`, `::test_each_run_resolves_its_own_receipt` |
| The validator rejects a missing or malformed cap | `test_pec_velocity.py::test_validator_rejects_a_missing_or_malformed_cap` |
| Required CI green | the PR's checks |

## Fence

The files above, their validators and their tests. No AUDITOR-SECTION is touched.
GATE-FX-R and PE-B also write `governance/cto-mode/MODE.yaml` in other sections; a
conflict is resolved by merging main in with a merge commit, never a rebase.

## Lane-local decisions (recorded)

- **Where the lcto-pec rule lives.** The /lcto-pec contract is
  `governance/lcto-pec-mode/MODE.yaml`; `governance/cto-mode/MODE.yaml` holds only the
  coordinator section both modes share, where container lifecycle is listed as
  mode-specific. The rule is appended as `work_conserving` in the lcto-pec contract and as
  the `WORK-CONSERVING` line of its rendered sub-CTO prompt; the cto-mode coordinator
  gains one appended `mode_specific` entry and the `pec_fill` tool entry.
  `ops/autonomy/cto_mode.py` (the contract's validator) now requires both, so the rule
  cannot be dropped silently.
- **Policy shape.** A new top-level `campaign_host` block (`max_concurrent_containers`,
  `resource_floor.{min_available_memory_mb, min_available_cpus}`), not a `limits` key:
  `limits` feeds the in-campaign ConcurrencyBudget lanes, and the container cap is a host
  property. One function, `peer_execution/autonomy/campaign_host.py`, judges it for both
  the validator and the runner. Floor values: 2048 MB available memory, 1.0 idle CPU
  (CPU count minus 1-minute load).
- **Counting.** Every container carries `--label l9.pec-campaign=<run id>`; the count also
  takes containers named `pec-…` (the runner's existing naming) so a pre-label container
  is not missed. An uncountable or unmeasurable host refuses by name
  (`PEC_CONTAINER_COUNT_UNKNOWN`, `HOST_RESOURCE_UNKNOWN`) rather than admitting blind.
  The authoritative count runs under a host launch lock immediately before `docker run`.
- **Receipts.** `<WS>/.l9/pec-container/runs/<run id>/receipt.json`, written atomically
  (temp file then rename). No "latest" pointer: no code reader of the single file existed
  (only tests, the container README and a Makefile comment, all updated). Inside the
  container `PEC_RUN_ID` and `PEC_RECEIPT` name the run being executed and published;
  `pec_container.py receipt --run <id>` resolves it on the host.
- **Queue.** `l9.pec-lane-queue/v1` at `<workspace>/.l9/pec-fill/queue.json` by default
  (local state, not committed). `pec-fill` hands `L9_PEC_QUEUE`/`L9_PEC_LANE` to each
  runner; on exit the runner marks the lane `done`/`failed` and refills. A launch the cap
  or floor refused returns the lane to `queued` and refills nothing, so it cannot loop.
  Unreadable open-PR file lists prove no disjointness: lanes wait with that reason named.

## Scope addition to item 2 (CTO, 2026-12-08, operator directive "PEC MAXIMUM VELOCITY", ~14:55Z)

Added verbatim to the lcto-pec protocol text: "Idle capacity while eligible work remains
queued is an orchestration failure." Also encoded: the CTO-PEC proactively identifies,
prepares and dispatches eligible work across the campaigns it is authorized for, to keep
8/8 containers productive. Each campaign's authorization, scope and budgets are
unchanged. Append only: `work_conserving.rules` and `work_conserving.pec_maximum_velocity`
in `governance/lcto-pec-mode/MODE.yaml`, a `PEC MAXIMUM VELOCITY` line in the rendered
sub-CTO prompt (required by `ops/autonomy/cto_mode.py`), and two rows in
`commands/lcto-pec.md`.

| Criterion | Test |
|---|---|
| The directive is in the rendered CTO-PEC prompt, verbatim | `tests/ops/autonomy/test_pec_fill.py::test_rendered_prompt_carries_the_maximum_velocity_directive_verbatim` |
| Proactive dispatch to keep 8/8 productive is in the rendered prompt | `test_pec_fill.py::test_rendered_prompt_carries_proactive_dispatch_to_keep_eight_of_eight` |
| Dropping either fails the contract | `test_pec_fill.py::test_dropping_the_maximum_velocity_line_fails_the_contract` |
