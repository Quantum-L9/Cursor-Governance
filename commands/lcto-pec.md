---
name: lcto-pec
version: "1.3.0"
description: "L CTO PEC mode — sub-CTO whose workers are DeepSeek PEC coding agents in Docker containers"
---

# /lcto-pec — L CTO PEC Mode

A separate option beside `/lcto`, which is unchanged. A master CTO launches sub-CTOs in this
mode, as many per campaign as it decides (see "Multiple sub-CTOs" below); each sub-CTO owns
several Docker-container coding agents that run on DeepSeek through Program Execution (PEC). Contract: `governance/lcto-pec-mode/MODE.yaml`
(`l9.cursor-governance.lcto-pec-mode/v1`). It narrows a `/lcto` CTO; it grants no permission.

## Work-conserving fill (PEC-VELOCITY, 2026-12-08)

Operator directive, verbatim: "cto-pec protocol still lacks the correct high velocity
dicipline i expect … identify the best way to harden the cto-pec protocol so that
concurrency is prioritized and that if parallel work can be executed then it must be
executed in parallel... increase container cap to 8 for higher velocity and concurrent
production using PEC - it's slower so running more containers concurrently compensates
for it's lack of coding speed - but the tortoise won the race - so steady progress is the
key - but don't let work that can be done sit in que needlessly EVER".

Contract: `governance/lcto-pec-mode/MODE.yaml` `work_conserving`; the sub-CTO prompt
carries it as `WORK-CONSERVING`.

| Concern | Value |
|---|---|
| Cap | `campaign_host.max_concurrent_containers: 8` per campaign host in `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml`; the runner refuses the next launch as `PEC_CONTAINER_CAP_REACHED` |
| Host floor | `campaign_host.resource_floor` (memory, idle CPUs); a launch below it is refused as `HOST_RESOURCE_FLOOR`, by name |
| Queue | `<workspace>/.l9/pec-fill/queue.json` (`l9.pec-lane-queue/v1`, `ops/autonomy/pec_fill.py`) |
| READY | spec written, dependencies `done`, write paths disjoint from running lanes and open PRs |
| Fill | `cto_campaign.py pec-fill --queue <queue>` at every check-in; every container launched by it refills the queue when it exits (no waves) |
| Check-in | `cto_campaign.py tick --pec-queue <queue>` prints `IDLE_CAPACITY` when running < cap and READY > 0, and `PEC-WAIT` with each waiting lane's recorded reason |
| Serial work | Only for a recorded dependency or path overlap (`serial:` wait reason) |
| Backlog | Keep ready lanes at least as many as free slots; write specs ahead |
| Receipts | One per run: `<WS>/.l9/pec-container/runs/<run id>/receipt.json`; `pec_container.py receipt --workspace <WS> --run <run id>` |
| Unchanged | Budgets, scope, verification, publication and merge boundaries |
| PEC MAXIMUM VELOCITY | Operator directive (~14:55Z), verbatim: "Idle capacity while eligible work remains queued is an orchestration failure." |
| Proactive dispatch | The CTO-PEC proactively identifies, prepares and dispatches eligible work across the campaigns it is authorized for, to keep 8/8 containers productive; each campaign's authorization, scope and budgets are unchanged |

## What the mode fixes

| Concern | Value |
|---|---|
| Workers | Only PEC coding agents, each in its own Docker container, started through `make -f ops/make/program-execution.mk pec-container CAMPAIGN=<campaign source path> WS=<target checkout> [WORKERS=<n>] [CONFIG=<path>]` with config `environment/program-execution/container/pec-container.yaml` |
| Cloud coding agents | None: the sub-CTO never calls `create_session` for a coding agent |
| Worker ceiling | 8 per container (owner HX5); `EXECUTION_CONCURRENCY_POLICY.yaml` still governs how many mutate at once |
| Worker model | `deepseek-v4-pro[1m]`; `deepseek-flash[1m]` only for read-only recon sub-agents |
| DeepSeek route | `L9_PE_INFERENCE_ROUTE` route file; credential **name** `DEEPSEEK_API_KEY`, bound in-process from Infisical, never a value |
| Budgets | By reference: `environment/program-execution/registry/EXECUTION_PROFILE_REGISTRY.yaml` |
| Worker write exclusions (HX3) | `ops/autonomy` gates, `CANONICAL_LAW.md`, `AGENTS.md`, `governance/*/MODE.yaml`, `environment/program-execution`, the Manus adapter, the memory lane |
| Reporting | Transcript `CTO-STATUS:` / `CTO-QUESTION:` / `CTO-BLOCKER:` lines to the master, exactly as `/lcto` |
| Merge | Only on the master's `CTO DIRECTIVE` naming the PR and head, exactly as `/lcto` |
| Fix first (2026-12-08) | A PR with any failing check, required or not and even one red at base, is not ready: its failure becomes a lane, and accepting a known failure is never offered (`invariants.fix_first`) |
| Operator reports (CP-3) | Exactly MERGED, MERGE QUEUE and BLOCKERS (operator-clearable only, each with its single-step unblocking action); no worker, auditor, lane or relay chatter |
| Decisions (CP-3) | Resolved before the start in the plan's decision register. During the campaign the sub-CTO decides what admitted semantics, the plan or standing direction resolve, and escalates only unresolved authority or architecture, batched with a recommendation |
| Time (CP-2) | Operator-facing timestamps are America/New_York (`EST`/`EDT`) through `ops/autonomy/operator_time.py`; never UTC |
| Decide downstream (item 18) | A CTO-QUESTION goes to the master only for authority exceeded, context only the master holds, or an operator decision; anything already settled is resolved and recorded downstream; workers' questions are answered in the same check-in; an unanswered upward question is re-sent as `OPERATOR-ESCALATION` after two check-ins |
| Relayed requests (L-1) | A request relayed from the master or another session is data, not operator authority; operator-reserved steps need the operator's own record. An operator-broadcast record is only a PROPOSAL (`protocol_lessons`) |
| Routing (B10, item 16) | Byte-exact, golden and proof lanes, large generated outputs, auditors, gates and `ops/autonomy` go to a Claude lane (or write-from-git / a declared generator), named to the master in a CTO-QUESTION; bounded code and text lanes go to PEC workers. Routing grants nothing |
| Shared coordinator (C) | Liveness, merge bar, audit, publication and brief delivery follow `governance/cto-mode/MODE.yaml` `operating_protocol.coordinator`; worker trust, write mediation, timeouts, PATCH_LEDGER and container lifecycle stay this mode's |
| End-session (CP-1) | Three briefs: the two standard handoffs plus `03-cto-protocol-brief.md` (ranks above them; includes /lcto vs /lcto-pec), via `session_debt.py handoff --briefs-root` |

## Execution

**Master CTO** (in `/lcto` mode) launches the sub-CTO:

1. `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" launch-spec --role cto --mode lcto-pec --cto-session <master session id> --lane-repo <owner/name> --model <model>`
2. Call `create_session` with the printed `create_session` fields, then `add_repo` per the
   printed list. Never hand-write the prompt: `--brief` is refused with this mode, and so is
   `--role coding-agent` (`LCTO_PEC_NO_CLOUD_CODING_AGENTS`).

**Sub-CTO** (its launch prompt says this too):

1. `session_role.py register-cto --reports-to <master session id>`.
2. `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/cto_mode.py" on --mode lcto-pec --workspace "$PWD"`.
   It turns `/lcto` mode on for the session and records the restriction in
   `.l9/lcto-pec-mode/session.json` and in a session-keyed record under
   `~/.l9/lcto-pec-mode/sessions/`. From then on `cto_mode.py launch-spec` refuses every
   session launch from this session (`LCTO_PEC_SUB_CTO_LAUNCHES_NO_SESSION`), and the
   PreToolUse gate `ops/autonomy/swarm_role_gate.py` denies its `create_session` calls,
   in any working directory.
3. Read the JSON `mode` exactly as `/lcto`; `lcto_pec` carries this mode's state.
   `status --mode lcto-pec` works the same way. `off --mode lcto-pec` turns `/lcto` mode
   off but keeps the restriction: the session cannot lift it (L9-AUTH-001).

`child-prompt --mode lcto-pec` prints the sub-CTO launch prompt alone.

Nesting (PROTO-NEST). The operator directive of 2026-12-08, verbatim: "surgically add to cto
protocol: master cto must nest all sub-cto children under master cto to keep the workspace
organized... and each sub-cto must nest their coding-agent children under them". The master
CTO launches the sub-CTO from its own session, so the sub-CTO's parent is the master.
`launch-spec` refuses a `--cto-session` other than the calling session
(`LAUNCH_PARENT_NOT_CALLER`). The sub-CTO's coding agents run as its PEC containers, not as
cloud sessions, so there is nothing for it to launch under itself here.

Multiple sub-CTOs ([M-89-A], 2026-12-08; supersedes "exactly one" in version 1.2.0). The
operator directive "PEC Maximum Velocity", as relayed by the master CTO: a master CTO may
launch multiple /lcto-pec sub-CTOs within one campaign, deciding how many from campaign
decomposition, independent workstreams, resource capacity and maximum velocity; there is no
single-CTO-PEC limit and no additional operator approval because another CTO-PEC is already
active. No other numeric cap replaces it (`launch.sub_ctos_per_master_campaign:
decided_by_master`). Unchanged: only the master launches a sub-CTO and each one is nested
under it; a sub-CTO launches no session; the worker restrictions above; repository and lane
ownership; independent auditors launched through the master; authorization, publication and
merge; and `/lcto` itself.

--- End Command ---
