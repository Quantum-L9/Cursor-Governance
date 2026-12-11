# Lane MEM-CHILD-DRAIN: swarm-child Stop still drains owed hook records

Brief-Kind: builder · Repository: Quantum-L9/Cursor-Governance · Part of MEMORY
OPERATIONAL ACTIVATION P0 (CTO-MEMORY question, 2026-12-11)

## Verdict: defect

The swarm-child skip in the Claude Stop hook was meant to cover the post-publish
handoff only. It also returned before the owed-hook-record drain. A swarm child's
Stop therefore never drained its relay outbox, and never announced it either.

## Evidence (at base `ff91fa7d`)

| Fact | Where |
|---|---|
| The child skip returned before the drain. Its own comment scopes it to "no handoff request, no PR handoff comment". | `environment/agents/adapters/claude-code/hooks/memory_writeback.py:599-604` (skip) before `:605-608` (drain) |
| What the role removes: "no merge, no cross-session messaging, no handoff duty". Draining owed records is not a handoff duty. | `ops/autonomy/session_role.py:17`, `:69` |
| `is_swarm_child` is documented as "no post-publish handoff duty" and nothing more. | `environment/agents/adapters/claude-code/memory/post_publish.py:150-158` |
| Hook records from non-closing surfaces (`pr-publish` from the child's own `make pr`, `claude-governance-handoff`, `pe-sgd-ingest`) are queued in the relay outbox, batched until the close. | `docs/decisions/ADR-0055-hosted-hook-carrier.md:177-186`; `CANONICAL_LAW.md:2204-2211` |
| The batch's age and size triggers are "checked by the next hook process that writes or stops". A child's Stop is such a process. | `CANONICAL_LAW.md:2249`; `docs/decisions/ADR-0055-hosted-hook-carrier.md:209` |
| The Stop hook drains owed entries on `hosted` and announces them on `relay`. It never blocks and never asks. | `CANONICAL_LAW.md:2109-2117` (§8.12 item 4); ADR-0055 decision item 8 |
| "every Stop of every non-child session" in the amendment's *Why* describes the token cost that was observed, not a rule that children must not drain. Nothing in the law or the ADR excludes children from the drain. | `docs/decisions/ADR-0055-hosted-hook-carrier.md:171` |

### Other drain paths for a child, and why they are not enough

| Path | Child reaches it? | Limit |
|---|---|---|
| Stop `_relay_gate` (age/size triggers) | **no**, before this fix | the gap |
| Stop post-publication close `_flush_at_close` | no | it sits past the child skip (`memory_writeback.py:847`), so it is correctly excluded |
| A later hosted record write's own flush (`_flush_hosted(at_close=False)`) | only if the child writes another record and wins the window | `ops/memory/control_plane_client.py:456-475` |
| SessionEnd close: `close_session` drains at close on `hosted` | yes (only subagents are excluded) | `environment/agents/adapters/claude-code/hooks/session_end_close.py:109-147`, `:156`; `control_plane_client.py:414`. It runs only when SessionEnd fires. A reclaimed cloud container never fires it. |

So before this fix, only operator-started sessions drained by the 15-minute and
20-record triggers. A child's batch waited for a SessionEnd that a reclaimed
container may never reach, which is the loss window in ADR-0055 amendment item 5.

## Fix

`memory_writeback.main()` now runs the relay drain, `_relay_notice_marker` then
`_relay_gate`, after the subagent return and before the swarm-child return.

- The subagent return is unchanged and still comes first, so a subagent drains
  and writes nothing.
- The swarm-child return is unchanged. It still records `skipped_swarm_child`
  and exits before the prefetch receipt check, the close, the handoff request
  and the PR handoff comment.
- There is no new hook, record family or mechanism. The drain still never
  blocks and never asks.

## Tests

The tests are in `environment/agents/adapters/claude-code/tests/test_memory_relay_gate.py`,
class `SwarmChildStopDrainTests`. Each one runs the real `main()` with a
child registered through `ops/autonomy/session_role.py`.

| Test | Proves | On base |
|---|---|---|
| `test_a_swarm_childs_due_records_are_drained` | a child's due records are acknowledged through the hosted transport | **fails** |
| `test_a_swarm_child_still_asks_for_no_handoff_and_posts_no_comment` | no stdout (no block, no request, no announcement), status `skipped_swarm_child`, nothing past the skip runs | passes |
| `test_a_subagent_still_drains_nothing` | the subagent drains, sends and records nothing beyond `skipped_subagent` | passes |

Unchanged and still green: `test_post_publish_stop_state_machine.py`
(`test_a_registered_swarm_child_neither_asks_closes_nor_writes`,
`test_a_subagent_or_background_stop_neither_closes_nor_writes`),
`test_memory_writeback_multi_repo.py`, `test_memory_writeback_announcement.py`,
`test_publish_handoffs.py`, `test_governance_handoff_writeback.py`,
`tests/ops/memory/test_hook_token_issuance.py`. The full suite was not run here
because the gate leaves it to CI.
