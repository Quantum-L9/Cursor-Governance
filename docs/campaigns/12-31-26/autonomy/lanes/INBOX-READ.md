Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: INBOX-READ
Brief-Kind: builder
Brief-SHA256: 5e8bd743e2e4429348e492cca489f702aa889c50fd7ebf5588d697a66d441017
Repository: Quantum-L9/Cursor-Governance

# INBOX-READ: a session reads its State inbox in at most three calls

## CONTEXT
`read_inbox` in `ops/autonomy/cto_state_backend.py` returns the messages that came after the reader's checkpoint. Messages are only ever appended. The inbox as it was before the first unread event and the inbox at the newest event on the page are therefore enough to name every new message. The wake-up hook shows the result inside its time budget.

## WRITE PATHS
- `ops/autonomy/cto_state_backend.py`: only `read_inbox` and what it needs
- `ops/autonomy/cto_campaign.py`: only the output of `inbox read`
- `environment/agents/adapters/claude-code/hooks/cto_wakeup_state.py`: only how it shows the inbox
- `tests/ops/autonomy/test_cto_inbox_read.py` (new)
- `tests/adapters/claude_code/test_cto_wakeup_state.py`
- generated files that the existing generators rewrite
- `docs/campaigns/12-31-26/autonomy/lanes/INBOX-READ.md` (this spec)

## SPEC
Spec file: `docs/campaigns/12-31-26/autonomy/lanes/INBOX-READ.md`.

1. Reading an inbox page costs at most three State calls, however many messages are unread.
2. The result is the same as before: the same messages in the same order, the same `next_cursor`, and `coverage` passed on as State gives it. A page that is not complete says so.
3. Reading never acknowledges. Only `inbox ack` moves the checkpoint.
4. When messages are shown, the exact `inbox ack` command for them is shown with them, in the command's output and in the wake-up text.
5. When State is slow or unreachable, the hook ends in its time budget with one line for the inbox.
6. `inbox read --json` keeps its fields.

Acceptance criteria:
- A test counts the calls for 1, 11 and 50 unread messages: at most three each time.
- A test compares the new result with the result of reading every event, for a first read, a read after an acknowledgement, several messages in one revision, and a page that State cuts off.
- The existing inbox tests pass unchanged.

## Result

- `read_inbox` reads the page of events, the inbox before the page's first event and the inbox at its newest event: three State calls at most, one when nothing is new.
- If the newest inbox does not hold every message of the earlier one, the read stops with an error that says so.
- `inbox read` prints, after the messages, the complete `inbox ack` command for that page, and a line when more messages follow. After a resync the whole inbox is shown and there is no cursor to acknowledge.
- When the inbox is too long for the wake-up text, whole message lines are kept, then a line with the number of messages not shown, then the `inbox ack` command.
- After a resync, a text that is cut names the number of messages not shown and does not call them unread. An error is shown from its start, within the limit.
- `inbox read --json` is unchanged.
