# CG-CAMPAIGN-BINDING-CLOSURE-01: evidence

Public repository: no session content, prompts or credentials. `bindwit-*` ids are witness
ids made for the run.

## Regression tests

`tests/ops/autonomy/test_campaign_binding_closure.py` (20) and
`tests/ops/memory/test_state_session_open_close.py` (5), run together:

| Tree | Result |
|---|---|
| base `3c9fed44` (#2404's head, both files copied in) | 21 failed, 4 passed |
| this branch | 25 passed |

## Live witness

2026-12-27, runs `20261227T041749Z` and `20261227T042044Z`, by
[`live-witness.sh`](live-witness.sh): this branch's hook script and CLI against live State
through Gate, and live Memory in step 8. No mock. Hook events are fed on stdin in the host's
payload shape, and "a replaced container" means the session's local marker was deleted. **This
is not hosted-succession proof**; that is the next section.

| Scenario | Observed (second run) |
|---|---|
| Bare campaign heading | `NOT BOUND` with the exact command; `ready` = `UNSTATED`, exit 1; nothing inferred |
| Stated but unregistered campaign | `REFUSED` with the register command; `UNREGISTERED` |
| Registered afterwards | the `init` tool call itself binds the session: `HYDRATED`, `READY` |
| Second registration by another owner, with `--force` | `CAMPAIGN_ALREADY_REGISTERED`; nothing written |
| Late binding, then the local marker is lost | binding `recovered from State`; same lane, open work and blocker |
| Replacement agent on the lane | receives the open item, the blocker and the next step; work record rev 2, 3 |
| Replaced agent writes again | refused, `SUPERSEDED`; its next prompt says so; the successor's record is unchanged |
| Parallel lane | its own `work.<lane>-B` rev 1; no content crossed |
| State-informed Memory | 16 records for the campaign and lane; hydrate receipts `976f408c-25b4-4771-ab5f-4247ab7b0f0d`, `0b633a4f-d787-4ac6-aa63-233fed86db05`; `ready` reports `memory: retrieved` |
| State unreachable (Gate address with no listener) | `UNAVAILABLE`, `PENDING`, `note` exit 1; the next prompt after State returns binds and hydrates |
| Ordinary conversation | session record only; `NOT_A_CAMPAIGN`, exit 0; no campaign line |
| Session end | work record rev 4 with `ended_at`; nothing written to Memory |

Read-back after the second run:

| Record | Revision | State digest (first 16) |
|---|---|---|
| `l9.cto.campaign/CG-CAMPAIGN-BINDING-CLOSURE-01/work.WITNESS-20261227T042044Z` | 4 | `83ebd312e1056a55` |
| `…/work.WITNESS-20261227T042044Z-B` | 1 | `dda2dee7a58dd618` |
| `l9.session/bindwit-1-20261227T042044Z/campaign` (the durable binding) | 0 | `09dcfdc5cb6de664` |

The first run found one defect, fixed here: a replaced agent whose `note` was refused was not
told again at its next prompt. Its step 9 did not reach the fault it meant to inject, because
the Gate client does not use `HTTPS_PROXY`; the second run points `GATE_URL` at a closed port.

## Hosted succession

2026-12-27, after #2405 merged as `158db0f5`. Three separate hosted Claude Code containers,
launched through `cto_mode.py launch-spec` with governance `main` at or after that commit. No
session ran the hook script or, except where stated, `bind`: the host's own hooks did the
binding. Each result below was read back from State or from the session's own transcript.

| Case | Session | Observed |
|---|---|---|
| Fresh hosted session (`158db0f5`) | `e07a04d1` | first prompt: `HYDRATED`, lane `HOSTED-1`; `READY`; Memory retrieved for the lane; `note` committed work rev 1 |
| Replacement agent, another container (`ff49e82b`) | `ee29d695` | first prompt named the last writer, its unfinished item, blocker and next step, none of which was in its brief; it cleared both and committed rev 3 |
| Replaced agent writes again | `e07a04d1` | `Superseded`, exit 1; `ready` = `SUPERSEDED`; the lane record kept rev 3 and its digest |
| Bare heading, then late binding (`158db0f5`) | `48a3e437` | `NOT BOUND` with the command; `UNSTATED`; after `bind`: `HYDRATED`, `READY`, rev 1 |
| Parallel lanes | `e07a04d1`, `48a3e437` | `HOSTED-1` and `HOSTED-3` open at the same time; neither record holds the other's items |
| State failure, not injected | `e07a04d1` | Gate answered HTTP 502 to one `note`: exit 1, "nothing was noted"; State answered on retry |

| Record | Revision | State digest (first 16) |
|---|---|---|
| `l9.cto.campaign/CG-CAMPAIGN-BINDING-CLOSURE-01/work.HOSTED-1`, predecessor | 1 | `118f09ff3f4ee771` |
| the same record, successor joined | 2 | `30c59cfc5db56e23` |
| the same record, successor's checkpoint | 3 | `453ee750bc93c150` |
| `…/work.HOSTED-3` | 1 | `c83049bc24b6667b` |

## What stays in Memory

`memory_list` by tag `pr-publish` on 2026-12-27 returned 200 records on its first page, with
more pages after it. All 200 begin `PICKUP: PR`. They are not deleted.

## Not proved here

- Hosted recovery of one session whose own container was replaced: shown only with the marker
  deleted (above).
- The full test suite: NOT RUN (gate).
