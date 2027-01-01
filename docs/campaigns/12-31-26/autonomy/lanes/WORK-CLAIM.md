Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: WORK-CLAIM
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 9aea2d5a50b4079a6bdf9dacf8c75a87a77e81963e63e6ead81421cea9f4945f

# WORK-CLAIM: an ordinary session claims the lane it was assigned

## CONTEXT
A session whose prompt names a campaign and a lane writes its progress to that lane's work record in State (`work.<lane>`, `ops/autonomy/session_state.py`). State already offers claims with a fencing token, and `CtoStateStore` has `claim`, `renew` and `release`. This lane connects the two, so that one session at a time carries a lane on. It uses the existing records and schemas.

## WRITE PATHS
- `ops/autonomy/session_state.py`, `ops/autonomy/session_continuation.py`
- `tests/ops/autonomy/test_session_work_claim.py` (new) and, where a double needs it, `tests/ops/autonomy/session_state_fakes.py`
- `tests/ops/autonomy/test_session_state_campaign.py`, `tests/ops/autonomy/test_campaign_binding_closure.py`: their doubles learn the claim actions, and a second session takes a lane only after a lapse or a handoff; every other assertion stays
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/WORK-CLAIM.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/WORK-CLAIM.md`.

1. What is claimed: `work.<lane>` in the campaign's scope, and only when both the campaign and the lane are named. A session without a lane, and the record `work`, claim nothing. There is no new record and no new schema.
2. When: once the binding is joined and the record exists. The claim lasts one hour. It is renewed at a turn's end, at a wake-up, and after a Bash call once more than half of the hour is used, never by a timer. Local data decides whether a renewal is due, so every other Bash call makes no State call. A renewal only extends a claim that the session still holds. After a failed renewal the next calls do not each try again.
3. Fence: every later write of the record carries `claim_id` and `fencing_token`. The claim is kept in the session's own State record as well, so that a replaced container goes on with it.
4. A second session on the same lane is told which session holds it and until when. It may read, it writes nothing to that record, and its other work goes on. A live claim is never taken. Hooks exit 0 on a refusal; the command `note` prints the line and exits 1, as before.
5. A lapsed claim: the first session that wakes and is bound to the lane claims again at the current revision. The other one is told so and writes only its own session record.
6. End: the claim is released at SessionEnd, when the session moves to another lane, and at an explicit handoff, whose note names the next session. Without a recorded end the lapse is enough.
7. Blockers: when the agent stated none, a last message with a line `CTO-BLOCKER:` or `BLOCKER:`, or an open question to the operator, is recorded at the turn's end as an `[auto]` blocker. The next turn's end without it removes it.
8. State unreachable: one line, no claim assumed, no work stopped. Every hook stays inside its registered time budget.

Acceptance criteria, each a test:
- Two sessions claim at once and one wins. A write with a stale fence is refused.
- A replaced container of the same session renews its claim and writes.
- A claim lapses, and the next session to wake carries the lane on. The earlier one writes nothing there.
- A handoff releases the claim, and the named session takes the lane without waiting.
- A turn longer than the claim keeps its lane by renewal. A Bash call before half the hour makes no State call, and one under a slow State ends within a short fixed limit and never fails.
- A session without a lane behaves as today.
- Rules 7 and 8 hold.

## Result

`Brief-SHA256` covers the text above this section, without its own line. Compared with main `4d371d0b6b9e`.

- **Where the claim is kept.** In `holds` of the session's own binding record (scope `l9.session/<session>`, object `campaign`): `claim`, `claim_id`, `fencing_token`, `expires_at`. The admitted schema takes any item there, and its bytes are unchanged. State's answer to a refused claim names neither the holder nor the end, so the holder is read from the lane's work record and the end from that session's binding record.
- **One rule.** On `work.<lane>` the claim alone decides who writes. `SUPERSEDED` now means that another session holds the lane, and the last writer only says whom to name. A session that takes the lane claims it first, then takes the open work over, then writes. The record `work`, for a session without a lane, keeps its rule: the last writer has it.
- **Renewal.** Due when less than half of the hour is left, decided from the local marker. After a Bash call it waits at most 6 seconds (the hook is registered for 15) and is tried again after 10 minutes at the earliest. It extends only a claim still held; otherwise one line says so, and the turn's end asks for the lane again. Only the answers that mean a loss (`CLAIM_STALE_FENCE`, `CLAIM_NOT_FOUND`, `CLAIM_EXPIRED`, `CLAIM_HOLDER_MISMATCH`) end it; after any other one the claim stays until its noted end. A prompt renews in the same way.
- **Taking a lane back.** The lane's own record wins: its next step stays, "nothing is left" included, until the session states a new one. `wrote` in the same `holds` lists, as short digests, the entries this session last wrote to the lane. One of them that is no longer there was finished by somebody and is not added again. One that never reached the lane is added. When the list is not known, the entry is added: nothing is lost, and a finished one may come back. An entry that somebody finished and that the same session states again word for word is taken for the finished one and is not added; whoever means it again words it differently.
- **Handoff.** `session_state.py handoff --to <session>` writes `handed to <session>` as the record's `end_reason` and releases the claim. For one hour only the named session takes the lane by waking; after that any session bound to it does.
- **Refused.** The session gets one line with the holder, the end of the claim and "restart this session to claim". The hooks exit 0. The command `note` prints the line and exits 1, and the session's own record has the note. `bind` takes no live claim.
- **Budgets.** A prompt that names a lane, or a session start with one, may use 24 seconds instead of 13 (registered: 30 and 45). A later prompt that has to claim again may use 13; when State did not answer, the next prompts do not ask for 10 minutes. Without a lane a prompt keeps its 13 seconds. Stop and SessionEnd keep 13 of 15. A claim is not asked for with less than 2 seconds left.
- **An open question** is a last message that ends with a question mark. Lines that start with `CTO-...:` after it do not count.

State calls per hook, counted with the in-process double:

| Hook | Before | After |
|---|---|---|
| First prompt, new lane | 11 | 11 |
| First prompt, lane with open work | 12 | 13 |
| First prompt, lane held by another session | - | 12 |
| Session start, resumed | 6 | 5 |
| Prompt or Bash call, no renewal due | 0 | 0 |
| Bash call, renewal due | 0 | 3 |
| Prompt, renewal due | 0 | 3 |
| Prompt, lane held by another session | 0 | 3 |
| Turn's end, unchanged | 2 | 2 |
| Turn's end, changed | 6 | 6 |
| Turn's end, changed, with the list of entries | 6 | 8 |
| Turn's end, renewal due | 2 | 5 |
| Turn's end, claim lapsed | 2 | 9 |
| Turn's end, lane taken back from another session | 2 | 12 |
| Session end | 6 | 9 |

A turn's end needs 9 calls or more only after a lapse: no turn's end, wake-up or Bash call renewed the claim within its hour. Estimated, not timed live: with the 0.7 seconds per call and 2.5 seconds to open the port that `session_state.py` states as measured on 2026-12-25, 9 calls take about 8.8 seconds and the longest turn's end about 10.9 of the 13 it may use. If State hangs at any of the 9 calls, the hook still ends at its budget; a test does this for each call.

Sessions with the code before this change:

- On a lane that somebody claimed, State refuses their write (`CLAIM_REQUIRED`). They see `REFUSED (... work.<lane> changed twice while writing)`, without the holder's name. Their own session record is written.
- On a lane that nobody claimed, they write as before. When a session with this change joins such a lane, it claims it and takes the open work over, and the earlier session sees `SUPERSEDED` with the new session's name, as it did before.

Older tests: three of them let a second session take a live lane. That is the rule this lane replaces, so there the first claim now lapses or is handed over first, and a new test states the new result: the second session is refused and its own record is written. No other assertion changed.

Proof: `tests/ops/autonomy/test_session_work_claim.py` passes with the in-process double, and passed once, unchanged, against the request handlers of `Quantum-L9/l9-state` at `dca3623c0d32` with its in-process store. Live State was not used.
