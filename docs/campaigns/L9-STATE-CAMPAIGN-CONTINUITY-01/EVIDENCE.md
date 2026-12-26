# L9-STATE-CAMPAIGN-CONTINUITY-01: evidence

Public repository: no session content, prompts or credentials. Session ids below are witness
ids made for the run, except the parent's, which is this lane's own Claude Code session.

## Regression witnesses

`tests/ops/autonomy/test_session_state_campaign.py`, 26 tests, in-process State with revision
fencing and the admitted schema validated on every write.

| Tree | Result |
|---|---|
| `origin/main` `c6e46444` (deficient baseline; test file copied in) | 23 failed, 3 passed |
| this lane | 26 passed |

The 3 that pass on the baseline are guards that must hold on both trees: the session schema's
digest is the admitted one, a prompt with no binding statement binds nothing, and no
publication or gate file names this code. `tests/ops/autonomy/test_session_state.py` (60
tests, #2357 and #2370 behaviour) passes unchanged, with no edit to that file.

## Live witness W1: the real hook against real State

2026-12-26, run `20261226T015737Z`, by [`live-witness.sh`](live-witness.sh). The real hook
script (`session_state_hook.py`) and CLI of this lane's tree, real State through Gate and
`StateClient`. No mock, no direct database access, no configuration change. Hook events were
fed to the hook on stdin in the host's payload shape; W2 covers sessions the host launches.

Campaigns, registered with the existing `cto_campaign.py init`:

- A: `l9.cto.campaign/L9-STATE-CAMPAIGN-CONTINUITY-01/campaign` rev 0
- B: `l9.cto.campaign/L9-STATE-CAMPAIGN-CONTINUITY-01-WITNESS-B/campaign` rev 0

| Step | Observed |
|---|---|
| Parent binds to A (`bind`, this lane's own session, no agent mode) | `HYDRATED`; `work.L9-STATE-CAMPAIGN-CONTINUITY-01` rev 0 committed, rev 1 after its first `note` |
| Child 1 launch prompt names A, lane `WITNESS-1` | hook output: session record rev 0 created, then `HYDRATED campaign A lane WITNESS-1`, refs `campaign rev 0`, `work.WITNESS-1 not held`; participation `work.WITNESS-1` rev 0 |
| Child 1 checkpoints (`note`: one unfinished item, a next step) | `work.WITNESS-1` rev 1 committed, while the session is open |
| Child 1 Stop, then interrupted: no SessionEnd | session record rev 2; nothing new to checkpoint |
| Session in B, same lane name, notes a next step | `HYDRATED campaign B`; B `work.WITNESS-1` rev 0, then rev 1 |
| Replacement child 2 launch prompt names A, lane `WITNESS-1` | hook output cites `work.WITNESS-1 rev 1`, "last written by session witness-child-1", child 1's unfinished item and next step; nothing of B; participation rev 2 |
| Child 2 continues (`note --done` child 1's item, adds step 3) | `work.WITNESS-1` rev 3 |
| Child 2 SessionEnd | `work.WITNESS-1` rev 4, `ended_at` set |
| A session names a campaign State does not hold | `REFUSED (State holds no campaign ...)`; nothing hydrated or written |

Read-back from State after the run:

| Record | Revision | State digest (first 16) | Schema digest (first 16) | Last participant | Content |
|---|---|---|---|---|---|
| A `work.WITNESS-1` | 4 | `54d96c0c47a3e6f6` | `540c9133b38f79be` | child 2 | step 3 unfinished, next "close out", closed |
| B `work.WITNESS-1` | 1 | `fbb4237329e7fdfc` | `540c9133b38f79be` | the B session | next "B only", no unfinished work, open |

The schema digest is the one State's catalog already admits for the session aggregate, so the
work record needed no admission. One bind with hydration and checkpoint took 7.8 s end to end
(port, four reads, one write), inside the 13 s budget and the 15 s the registrations allow.

## Live witness W2: sessions the host launches

See the section added below once the lane's branch is published; a spawned session runs the
hooks of the governance checkout it was started from, so it cannot run before then.
