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

2026-12-26. Two child sessions launched from this lane's session through the existing surface
(`cto_mode.py launch-spec`, then `create_session`), each in its own cloud container, each with
a brief whose head names lane `WITNESS-2` and `Campaign: L9-STATE-CAMPAIGN-CONTINUITY-01`.
Hook session ids: child 1 `01eb6654-6ea4-5c88-86a8-2638f905f546`, child 2
`cf7b181a-648d-56eb-b71f-2ea0a09b4fe7`. Child 1 was not continued after its checkpoint.

What the host ran by itself, and what it did not:

| Fact | Observed |
|---|---|
| Hooks a spawned session runs | those of `$HOME/.cursor-governance`, which was `main` `c6e46444` in both children although both were started on this lane's branch. The host cannot run this lane's hooks before merge. |
| Child 1 SessionStart and first prompt (main's hooks) | `skipped (StateUnavailable: l9-state client not installed)`, twice. Its install log: `release Quantum-L9/l9-state@v0.1.3 has no readable asset`. `note` and `show` failed the same way. No session record existed. |
| Child 2 SessionStart and first prompt (main's hooks) | client present; session record rev 0 created, rev 1 updated. No campaign line, as expected on `main`. |

So the lane's own hook script, from each child's checkout of the lane's branch at `12bf5ba8`,
was run in that child's container with the child's real session id and the launch prompt's
head as the payload. Child 1 first took read access to `Quantum-L9/l9-state` (`add_repo`,
read) and re-ran `install_state_client.py`, which then installed the client.

| Step | Observed |
|---|---|
| Child 1 hook, launch prompt | session record rev 0 created; `HYDRATED campaign ... lane WITNESS-2`; refs `campaign rev 0`, `work.WITNESS-2 not held`; participation `work.WITNESS-2` rev 0 |
| Child 1 `note` (one unfinished item, a next step) | session rev 1; `work.WITNESS-2` rev 1 committed |
| Child 1 `show` | binding `campaign`, lane `WITNESS-2`, source "the launch prompt"; hydration receipt `delivered: UserPromptSubmit`, campaign rev 0, state digest `899c1023f790225f` |
| Child 1 interrupted | no further turn before child 2 ran; it wrote again later (see the defect below) |
| Child 2 hook, launch prompt (another container, another session) | `HYDRATED`; refs `work.WITNESS-2 rev 1`; "last written 2026-12-26T02:13:58Z by session 01eb6654-..."; child 1's unfinished item and next step; participation rev 2 |
| Child 2, told to act on that output only | named child 1 as last writer, the unfinished item and the next step, then `note --done` that item: session rev 3, `work.WITNESS-2` rev 3 committed |
| Child 2 `show` | hydration receipt cites `work.WITNESS-2` revision 1, state digest `302c457a57f4b351` |

Neither child edited, committed or pushed a file.

## Live witness W3: after merge, hooks run by the host alone

2026-12-26, after #2374 merged as `205a232a`. Two more children launched through
`launch-spec` on `main`, lane `WITNESS-3`, campaign A named in the brief's head. Nobody ran a
hook by hand: each child's `$HOME/.cursor-governance` was at `205a232a` and the host ran its
hooks. Hook session ids: child 1 `ea5a4c5d-2055-505c-bc07-c729c2e2665e`, child 2
`b3b695af-897e-5278-b5e4-76127ddd0abe`.

| Step | Observed |
|---|---|
| Child 1 SessionStart and first prompt | no State client in its container (seam S5): the hook said `UNAVAILABLE` and named the campaign as pending. Nothing was hydrated before its first commands. |
| Child 1 takes read access to l9-state and runs the installer | the next Bash tool call delivered the hydration as additional context; receipt `delivered: PostToolUse`, campaign rev 0, `work.WITNESS-3` not held |
| Child 1 `note` (one unfinished item, a next step) | session rev 1; `work.WITNESS-3` rev 1 committed. Not continued after this. |
| Child 2 first prompt (another container; client present) | the host put the hydration in its context with the prompt: receipt `delivered: UserPromptSubmit`, `work.WITNESS-3` revision 1, state digest `a5fc035043eb0885` |
| Child 2, from the hook text in its context only | named child 1 as last writer (02:46:49Z), the unfinished item and the next step |
| Child 2 `note --done` that item, adds step 3 | session rev 2; `work.WITNESS-3` rev 3 committed |

Across W2 and W3, two of four spawned children started without a State client.

## Defect found after these runs: a replaced agent overwrote its successor

Both interrupted children wrote again after their replacements had checkpointed. The write was
current by revision, because the client re-reads before it writes, so State accepted it.

| Record | Replacement's revision | Then written by the replaced child |
|---|---|---|
| `work.WITNESS-2` | rev 3, 02:18:33Z, `24ebd0d4538133426c759b14cd6d0175de999e5c3def37c6910059a8a51cde18` | rev 4, 04:41:58Z, `48f260d49b231214ecf8eec3c9960399906e86d73e545d0dd2fdcf8425dab996` |
| `work.WITNESS-3` | rev 3, 02:51:49Z, `ed40a2304561be6509e1c6360fd59ff8ff1e64e982a8f4a161e005372859819b` | rev 4, 03:26:52Z, `c98314b58e202a8cb00f33c5295a5a68b4ac31645695a93253a5e734f46cada4` |

**Fixed by #2405:** a session that already joined a lane is refused (`SUPERSEDED`) once another
session has written the record. That check is this client's, not State's. Its live proof is in
[`CG-CAMPAIGN-BINDING-CLOSURE-01`](../CG-CAMPAIGN-BINDING-CLOSURE-01/EVIDENCE.md), "Hosted
succession". Both revisions remain readable in State.

## What is and is not proven

| Claim | Status |
|---|---|
| A session with no agent mode is bound, hydrated and checkpointed (parent, by `bind`) | proven live |
| A launch prompt naming the campaign binds, and the hook's output carries the campaign's State | proven live with the real hook and real State, in this container (W1) and in two spawned containers (W2) |
| A replacement in another container resumes from the committed checkpoint | proven live (W2: rev 1 read, rev 3 written) |
| Concurrent campaigns stay isolated; an unregistered campaign is refused | proven live (W1) |
| The host itself delivers the hydration at a spawned session's first prompt | proven live (W3 child 2), when the container has the State client |
| A spawned session whose container has no State client hydrates before it works | **not proven, and false today** (W3 child 1): it hydrates only after the client is installed. Seam S5. Since the follow-up change the `UNAVAILABLE` line tells the agent the two steps that install it. |
| Delivery on the next tool call after a cold start | proven live (W3 child 1, `delivered: PostToolUse`) |
| A CTO's `launch-spec` or `assign-spec` puts the `Campaign:` line in the child's prompt | built (S1, #2378); proven live for `launch-spec` on 2026-12-30 |
| A replaced agent cannot overwrite its successor | **false when these runs were made**; fixed by #2405 |

The point-by-point proof for the deployed State is [`L27-EVIDENCE-MATRIX.md`](L27-EVIDENCE-MATRIX.md).
