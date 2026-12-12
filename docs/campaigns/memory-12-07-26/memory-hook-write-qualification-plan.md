# Qualification plan: automatic hook-lane Memory writes

Campaign memory-12-07-26, lane MEM-G11. Authority: operator decision MEM16
(2026-12-08) and CANONICAL_LAW §8.18. Status on 2026-12-08: both switches are
**off**, and this plan turns neither on.

> **Status update, 2026-12-12.** CANONICAL_LAW §8.22 `<!-- MEMORY_ON_V1 -->`
> (operator directive M-DIR-CG-26, 2026-12-11) turned both switches on through
> the governed Claude settings env. It also replaced continuation supersession
> with append (§8.22 item 3), so rows S4 and P4 now record append as PASS and
> MAINTAIN consolidation as GAP. The rest of this plan stays as the
> qualification record of 2026-12-08.

MEM16 keeps these writes off "until independently qualified and explicitly
authorized" and asks to "accelerate qualification; don't abandon continuous
intelligence". This plan lists, for each switch, the evidence that would
justify turning it on, and the record that authorizes it. Evidence is
necessary, not sufficient: only the operator record in the last row of each
table authorizes a switch.

Every evidence row must be current, independently produced (not by the lane
that built the change), and bound to the exact Cursor-Governance and
l9-graphiti-memory revisions that would run (L9-ASSURANCE-001). Missing or
stale evidence leaves the row UNKNOWN, and an UNKNOWN row keeps the switch off
(L9-UNKNOWN-001).

## Switch 1: `L9_MEMORY_SESSION_END_WRITES`

Scope: Claude `session_end_close.py` and Cursor `graphiti-session-end.sh`
(SessionEnd and subagentStop). The operations are `close` and, inside
`close_session`, `ingest_candidate` and `distill`, plus the canonical close
retry (`fallback-write`).

| # | Evidence | What it must show | Source today |
|---|---|---|---|
| S1 | Delivery truthfulness | A hosted receipt settles an owed entry only through the per-operation allowlist. A refusal or unknown status stays owed or rejected, never acknowledged. | CG#1630 (MEM-G3), merged; needs an independent audit verdict at the bound revision |
| S2 | Retrieval truth | A close's read side never reports absence without proof. | CG#1622 (MEM-G1) and CG#1629 (MEM-G2), merged |
| S3 | Namespace bounds | The `cursor-session-end` / `claude-session-end` envelopes bound every candidate and distilled record to the session's own namespace. | MEM-G5, CG#1633, merged 2026-12-08 |
| S4 | Continuation append | Each continuation is appended. No hook-lane record sends `supersedes`, and hydrate selects the newest continuation (CANONICAL_LAW §8.22 `<!-- MEMORY_ON_V1 -->` item 3, superseding §8.12 item 6; ADR-109 Option A). | Append: PASS (§8.22 item 3). Consolidation of older continuations by MAINTAIN: GAP |
| S5 | Token-quota behaviour | A SessionEnd uses at most one hook token, a refused token is not retried in-process, and the 15-minute window holds (§8.15 items 1 and 4). | §8.15 tests; needs a live measurement |
| S6 | Zero-SHA and close-identity correctness | A close never records an all-zero repository SHA as the state it closed. | MEM-G4 lane (`close_session.py:671`) |
| S7 | Live canary receipt | One real SessionEnd per surface (Claude and Cursor) against the hosted service at the bound revisions. It produces a hosted receipt whose record is read back by id and carries the expected namespace, class, `carrier:hosted` and `hook-surface:*`. | None yet |
| S8 | Authorizing record | An operator decision naming `L9_MEMORY_SESSION_END_WRITES`, the surfaces, and the revisions S1-S7 were proven at. | None. Required |

## Switch 2: `L9_MEMORY_PR_PUBLISH_WRITES`

Scope: `ops/hooks/pr_publish_memory_write.py`, the `pr-publish` envelope, one
`pickup_context` write per publication.

| # | Evidence | What it must show | Source today |
|---|---|---|---|
| P1 | Delivery truthfulness | As S1, for a batched `pr-publish` record (§8.15 item 2): `RELAYED` is never reported as `OK`, and a flush settles only by the allowlist. | CG#1630 (MEM-G3), merged; independent audit needed |
| P2 | Identity binding | The idempotency key and fact are bound to this publication (repo, number, head SHA). A stale `.l9/pr/pr-summary.json` is discarded. | Existing tests in `tests/ops/hooks/test_pr_publish_memory_write.py`; independent audit needed |
| P3 | Namespace bounds | The `pr-publish` envelope admits only the repository's own namespace. | MEM-G5, CG#1633, merged 2026-12-08 |
| P4 | Pickup append | A later publication of the same PR appends its pickup and sends no `supersedes`; hydrate selects the newest (CANONICAL_LAW §8.22 `<!-- MEMORY_ON_V1 -->` item 3). | Append: PASS (see S4). Consolidation by MAINTAIN: GAP |
| P5 | Token-quota behaviour | A publish queues and does not send (§8.15 item 2). The flush uses one token per window. | §8.15 tests; needs a live measurement |
| P6 | Live canary receipt | One real `make pr` on a canary repository produces a hosted receipt, read back by id, with the expected tags and class. | None yet |
| P7 | Authorizing record | An operator decision naming `L9_MEMORY_PR_PUBLISH_WRITES` and the revisions P1-P6 were proven at. | None. Required |

## Out of scope of both switches (open question)

These automatic writes are not behind either switch:
- The Claude Stop hook's post-publish close and relay drain
  (`memory_writeback.py:727`, `:393`).
- The governance handoff write (`governance_handoff_writeback.py:244`).
- The PE/SGD candidate ingest (`ingest_memory_candidate.py:142`).

Whether MEM16 covers them was raised to the CTO as a MEM-G11 question
(CANONICAL_LAW §8.18 item 4). If it does, each needs its own switch and its own
rows in this plan.

## Turning a switch on

1. Every evidence row for that switch is PASS at the revisions that will run.
2. The operator records the authorizing decision.
3. The switch is set in the environment of the surfaces named in that
   decision. No code change is needed. Defaults in code stay off.
4. Rollback is unsetting the variable. Nothing written while on is deleted.
- **MEM-G12 (2026-12-08): the four writes above are now switched, default off.** `L9_MEMORY_PR_PUBLISH_WRITES` also gates the post-publish close (`memory_writeback.py`), the Stop-hook hosted relay drain (same file) and the governance handoff write (`governance_handoff_writeback.py`), all publish-path; turning it on therefore needs P1-P7 for the `claude-session-end` post-publish close and the `claude-governance-handoff` envelope as well. `L9_MEMORY_PE_INGEST_WRITES` gates the PE/SGD candidate ingest (`ingest_memory_candidate.py`); while off it reports `deferred` so the delivery worker keeps the candidate owed, and turning it on needs the same evidence as P1-P7 for the `pe-sgd-ingest` envelope plus a named operator record.
