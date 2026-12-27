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
is not hosted-succession proof**: hosted sessions run the hooks of `main`, so that needs the merge.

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

## What stays in Memory

`memory_list` by tag `pr-publish` on 2026-12-27 returned 200 records on its first page, with
more pages after it. All 200 begin `PICKUP: PR`. They are not deleted.

## Not proved here

- Hosted succession: a fresh hosted session, and a replacement hosted agent, on these hooks.
- The full test suite: NOT RUN (gate).
