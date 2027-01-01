# Autonomy Bridge — Program Execution System ↔ Cursor/Claude autonomy

PES Program Lock is authoritative for program state. Cursor/Claude campaign runtimes under `.l9/autonomy/` are orchestration state. Do not collapse the stores; **align fields**.

## Vocabulary

| Prefer | Avoid |
|---|---|
| campaign authorization **packet** | envelope |
| Program Lock + Blueprint ceiling | silent widen |
| Task Card `autonomy_action_id` | unnamed parallel graphs |
| `program_deploy_max_autonomy` | autonomous_merge |

## Field alignment (Phase 0)

`PHASE0_USER_CONFIG.yaml` → `campaign_authorization_packet` must agree with:

- Blueprint `EXECUTION_TARGETS.yaml` repos / targets
- Controller Program Lock digest binding
- Cursor skill packet: `skills/l9-bounded-autonomy/references/campaign-authorization-packet.md`
- ADR-0001 / `environment/agents/adapters/claude-code/autonomy/profiles/pr-convergence.json` (lanes, merge OFF)

Machine `autonomy/schemas/campaign-authorization.schema.json` remains an optional later adapter shape; PES does not reimplement that scheduler.

## Task Card ↔ action / lease

Each mutating Task Card SHOULD set `autonomy_action_id` to a stable ID (e.g. `pes.wave1.task002`) used by:

- Cursor `/autonomy` Task prompts (declared locks, isolation)
- Claude `cli.py` action graph (when on Claude surface)
- Controller lease claims (at most one active lease per task; tasks of one repository may hold leases at the same time)

## Dual-surface rule

- **Cursor:** `l9-bounded-autonomy` + `/autonomy` — Task/background poll SOP only; no second Python scheduler.
- **Claude Code:** `environment/agents/adapters/claude-code/autonomy/cli.py` + profile.
- **PES Controller:** admits/schedules/verifies Blueprint tasks; binds exact SHA; evaluates gates.

## Kill switch posture

Phase 0 names `.l9/autonomy/revoke` and operator action `touch_revoke_and_runtime_suspend`. File-watch auto-enforce is **not** assumed in `autonomy/runtime` today; operator must suspend explicitly.

## Stop and resume a campaign

`pec halt` stops a campaign. It runs from any shell and needs no setting. Run it from the governance clone; `<workspace>` is the campaign's runtime folder:

```bash
.venv/bin/python environment/program-execution/core/program-execution-controller-template/scripts/pec.py halt --workspace <workspace> --reason "<why>" --actor <you>
```

While the campaign is halted:

- no task is claimed or started, and no grant is issued or resumed;
- every action a running task asks for is refused with `PROGRAM_HALTED`;
- the campaign runner stops with a message and does not fail the task;
- a halt record that is missing or cannot be read refuses actions and grants too.

The halt does not end a process that a worker has already started. It ends on its own, or the operator ends it. Other campaigns and root sessions go on.

`pec resume` lifts the halt. It keeps the guard of the campaign entrance. A running task goes on with the same lease, grant and attempt count. A task whose lease expired, or whose worker ended, goes the normal way.

## Rail invariants (unchanged)

Exact SHA, one active lease per task, narrow-never-widen, independent verification, human merge, local `make pr` before push/PR.
