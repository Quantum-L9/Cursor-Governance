# Lane MEM-CTO-SNAPSHOT — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Authority: master M-DIR-ALL-19 / M-ASN-CG-20 item a.
This file carries the lane spec the CTO issued (CTO ANSWER + CTO ASSIGN, 2026-12-12) next to
the code. It grants no permission.

## Spec (as issued)

**Problem:** `campaign.json` and `sends.json` under `.l9/cto-mode/` are container-local and
die with the container. Only `decisions.json` is mirrored, and only to a GitHub comment.

**Change:** `cto_campaign.py tick`, `decide answer`, `pool set` and `send record` also write
changed lane, PR, decision and blocker state as atomic agent-lane records. Use the existing
builder (`python -m ops.memory.agent_write build`, contract `l9.agent_memory_write.v2`) and
the existing hosted client; add no new store.

**Acceptance:**

- One record per changed fact: lane/PR/head/status; a decision id equals its answer, with
  the quote; a blocker carries its owner.
- Namespace = the campaign's primary lane repo. Tags: `agent:<id>`, `campaign:<id>`,
  `cto-state`.
- Never pass `supersedes` (M-ANS-ALL-23(a)). Idempotency key `<campaign>:<topic>:<UTC ts>`,
  with `references: [<prior record id for the topic>]`. Resume takes the newest record per
  topic. Unchanged state writes nothing.
- Writes are best-effort and never block the ledger operation. A failure is reported in the
  command output, never silently dropped, and nothing falls back to a local store.
- Tests with a fake writer: a tick with changes writes the right records; a tick with no
  change writes none; decide answer writes a decision record; a failure surfaces; existing
  cto_campaign tests stay green.
- No change to CANONICAL_LAW §8.9 / §8.18, hook envelopes or identity.

## Implementation decisions (lane-local)

1. **Module.** `ops/autonomy/cto_memory_snapshot.py` derives the campaign's facts, keeps a
   per-topic write cache and writes changed facts. `cto_campaign.py` calls it after each of
   the four commands (`memory_snapshot`), and the writer is injectable
   (`cto_campaign.MEMORY_WRITER`).
2. **Topics.** `lane:<lane>`, `pool:<session>` (a member without a lane), `pr:<repo>#<n>`
   (tick observations: state, head, board), `decision:<id>` (answered: `<id> = <answer>`,
   the operator's note as the quote, and the question), `blocker:<lane|session|decision>`
   (pool state `blocked` is owned by the builder, `question` by the CTO, and a pending
   decision by the operator), and `send:<id>`. Each command snapshots its own topics.
   `tick` re-derives all of them, so state converges.
3. **Keys and links.** `<campaign>:<topic>:<YYYYMMDDTHHMMSSffffffZ>`, a compact UTC
   timestamp to the microsecond, so two changes of a topic in one second never share a key
   (the contract's key grammar). A changed topic `references` the record id last written
   for that topic, and `supersedes` is never sent. `newest_per_topic` is the resume rule:
   latest key timestamp per topic, with records of other campaigns ignored.
4. **Unchanged writes nothing.** `.l9/cto-mode/memory-snapshot.json` keeps, per topic, the
   digest of class + content and the record id last written. This is a write cache, not a
   store of the facts; losing it only causes a full re-snapshot. A topic is cached only
   after the service commits it (`admitted` / `duplicate` with a record id), so a failed
   topic is retried on the next run.
5. **Transport (the "existing hosted client").** The default writer is the memory package's
   public remote client, `l9_graphite_memory.remote_client.RemoteMemoryClient.write_agent`,
   which calls `memory.write_agent` on the hosted `MemoryService` as the signed agent and
   has no local fallback. It was chosen over the alternatives because:
   - The hook-lane hosted transport (`ops/memory/hosted_hook_transport.py`) writes as the
     hook principal through `memory.ingest` and is bounded by envelopes this lane must not
     change.
   - `l9-memory --remote-url write` is `memory.ingest`, the operator form.

   With no `L9_MEMORY_REMOTE_URL`, no signed identity or no package, every record is
   reported `unavailable` with its reason and its built arguments, so the CTO can pass
   them to `memory_write_agent` unchanged. A service refusal is `refused` and is not
   retried through another door.
6. **Never blocks.** Snapshot errors, including an unreadable ledger, no namespace, no
   derivable agent identity, a builder refusal or a writer exception, are caught and
   reported. Text mode prints `MEMORY_SNAPSHOT …` and `MEMORY_SNAPSHOT_FAILED …` lines to
   stderr, leaving stdout unchanged. JSON mode adds a `memory_snapshot` key.
7. **Namespace.** The campaign's first repo, resolved through the memory namespace registry
   (`Quantum-L9/Cursor-Governance` → `cursor-governance`), falling back to the derived
   `owner-name` slug.
8. **Test isolation.** `tests/ops/autonomy/conftest.py` unsets `L9_MEMORY_REMOTE_URL` for
   every autonomy test, so no test can write to a real store.

> **2026-12-21 amendment (additive; MEM-COMPLEMENTS-STATE).** The founder ruled on
> 2026-12-21: "Memory should complement state not be a backup of state". This lane was built
> while the ledger was container-local. With `L9_CTO_STATE_BACKEND` on,
> `ops/autonomy/cto_state_backend.py` persists the same records in l9-state, so `tick`,
> `pool set`, `decide answer` and `send record` now write no `cto-state` memory record when the
> switch is on. Each reports one line instead:
> `MEMORY_SNAPSHOT skipped: State is the record (memory complements State, founder 2026-12-21)`
> (JSON mode: `memory_snapshot.backend == "state"`, `skipped == "state-is-the-record"`).
> Memory keeps the knowledge around State's records (lessons, rationale, findings), citing
> State refs. With the switch off, items 1–8 above are unchanged.
