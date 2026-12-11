# MEM-HOOK-CANARY-2 — evidence (fresh container; S5, S7, P5, P6), 2026-12-11

Lane spec: [`../lanes/MEM-HOOK-CANARY-2.md`](../lanes/MEM-HOOK-CANARY-2.md).
First run (stands as recorded): [`MEM-HOOK-CANARY.md`](MEM-HOOK-CANARY.md) (CG#1903).
Authority: [`memory-hook-write-qualification-plan.md`](../../memory-12-07-26/memory-hook-write-qualification-plan.md)
rows S5, S7, P5, P6; [`MEM-HOOK-QUAL.md`](../../MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md) gap G1.

Context: the operator fixed the Auth0 hook client `l9-memory-hooks` (Essentials plan), relayed by the master
2026-12-11. This is a new dated run, not a retry of run 1.

## Bound revisions

| Coordinate | Observed |
|---|---|
| Cursor-Governance | `origin/main` fetched 2026-12-11T00:30Z = `fe40ee09be15d715a53659ec0d84b78241467efd`; contains `aafaf0d2` (3.4.7 pin) and `5fdbd601` (CG#1919) (`git merge-base --is-ancestor`, both true). Lane worktree `/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2` branched from it. `$HOME/.cursor-governance` HEAD = `fe40ee09` (same tree) |
| Hosted Memory | `https://memory.quantumaipartners.com/readyz` at 2026-12-11T00:31:27Z: `status` `complete`, `package_version` `3.4.7`, `contract_version` `memory-control-plane/v1`, `degraded_reasons` `[]` |
| Hook interpreter at the canaries | `$HOME/.cursor-governance/.venv` `l9_graphite_memory-3.4.7.dist-info` (mtime 2026-12-11 00:29:33Z, see row F0) |

## Rows — run 2 beside run 1

| Row | Run 1 (2026-12-10, CG#1903) | Run 2 (2026-12-11, this file) |
|---|---|---|
| F0 fresh container | — (not a row in run 1) | **FAIL**: SessionStart reported `health=UNBOUND` at 3.4.5 (below) |
| S7 | **FAIL**: token refused `HTTP 400 invalid_request`; close `close_incomplete`, 2 records `RELAYED` | **PASS (write half)**: hosted receipts for both records, close `closed_canonically`. Tag/class check and read-back: GAP (CNV-6) |
| S5 | **PASS (refusal path only)**: 1 discovery + 1 token request, refusal not repeated | **PASS**: 1 discovery + 1 token request in one process, granted and reused for both writes |
| P6 | **FAIL (no hosted receipt)**: publish queued `RELAYED`, never flushed | **FAIL (no hosted receipt)**: record `c9f8d23cc84885a8` still queued after the authorized flush (MCV-D9) |
| P5 | **PASS (queue half)**: publish queued, 0 TLS sessions; flush NOT OBSERVED | **Queue half PASS**: queued, 0 TLS sessions. **Flush FAIL** (MCV-D9 run): Stop hook `skipped_swarm_child` (`memory_writeback.py:599-604`), 0 tokens, outbox unchanged |
| Cursor SessionEnd | GAP (no Cursor surface; master ruling) | GAP (no Cursor surface; master ruling) |

## F0 — fresh-container proof

SessionStart memory lines this session printed, verbatim:

```text
hook_carrier=hosted — hook records go straight to the shared Memory 3.0 store as the hook principal (ADR-0055); the local runtime health above is container scratch, not that store
health=UNBOUND (package version 3.4.5 does not match expected 3.4.7 in /root/.cursor-governance/.venv/bin/python)
transport=memory-control-plane/v1
namespace=cursor-governance
```

The SessionStart receipt `/home/user/Cursor-Governance/.l9/memory/receipts/claude-code__87687e14-ef57-5f51-b462-38d51f82f80b.json`
(written 00:29:27.74Z) agrees: `status` `degraded`, `memory_health` `{"status":"UNBOUND","detail":"package version 3.4.5 does not match expected 3.4.7 in /root/.cursor-governance/.venv/bin/python"}`.

`dist-info` version before any sync: **3.4.5**. The background SessionStart job `session-deps` (log
`/root/.l9/claude/deps-session-1796948968.log`) upgraded it after SessionStart had reported:

```text
 - l9-graphite-memory==3.4.5 (from https://files.pythonhosted.org/packages/…/l9_graphite_memory-3.4.5-py3-none-any.whl#sha256=7fe9b36f…)
 + l9-graphite-memory==3.4.7
UV: synchronized locked environment
```

At 00:30Z `$HOME/.cursor-governance/.venv` holds `l9_graphite_memory-3.4.7.dist-info`, mtime `2026-12-11 00:29:33.06Z`, six seconds after
the SessionStart receipt. Verdict **FAIL**: SessionStart itself did not report health OK at 3.4.7. The fresh container starts on a
3.4.5 interpreter and depends on the background sync, which finishes after SessionStart's health check. Both canaries below ran on 3.4.7.

## Method

Same as run 1 (CTO ANSWER MCV-D3 there), so the two runs compare:

- S7/S5: the registered Claude `SessionEnd` command form (`l9_hook_exec.sh --class observer session_end_close.py`), run from the lane
  worktree, fed this session's SessionEnd payload on stdin. `l9_hook_exec.sh` runs the hook and interpreter from `$HOME/.cursor-governance`
  (at `fe40ee09`, the lane's base).
- P6/P5: this lane PR's first `make pr`, from the lane worktree.
- Switches are set inline for the one canary process only; `env | grep` before and after shows them unset.
- Token count: `strace -f -e trace=write,sendto,sendmsg`; TLS ClientHellos (records starting `\26\3\1`) are counted per SNI host. Issuer
  `quantum-ai-partners.us.auth0.com` connections = 1 OIDC discovery per token-requesting process + token POSTs. Limits as in run 1: it counts
  connections, not grants.
- Read-back: by receipt id through the agent-lane L9-Memory connector only. Never the operator CLI `write`/`ingest`, never the provider.

## S7 / S5 run — Claude SessionEnd canary (2026-12-11T00:31:43Z–00:31:52Z)

- Path: `/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2`, `git rev-parse HEAD` = `fe40ee09be15d715a53659ec0d84b78241467efd`.
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES'` → no match (`switches unset before`).
- Command:

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 -o st_s7.txt \
    env L9_MEMORY_SESSION_END_WRITES=1 \
    bash environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py \
    < s7_payload.json   # {"session_id":"87687e14-ef57-5f51-b462-38d51f82f80b","transcript_path":"…/87687e14-….jsonl","cwd":"/home/user/Cursor-Governance","hook_event_name":"SessionEnd","reason":"other"}
  ```

- Exit: `0`. Switch after: same `env | grep` → no match (`switches unset after`).
- Hook stderr:

  ```text
  session-end-close: preserve 87687e14-ef57-5f51-b462-38d51f82f80b: skipped empty_ledger
  session-end-close: close 87687e14-ef57-5f51-b462-38d51f82f80b: Cursor-Governance=closed_canonically
  ```

- Close receipt `/home/user/Cursor-Governance/.l9/memory/closes/87687e14-ef57-5f51-b462-38d51f82f80b.json` (`close_summary` text elided;
  no secret fields):

  ```json
  {"status": "closed_canonically", "session_id": "87687e14-ef57-5f51-b462-38d51f82f80b", "head_hash": "be2d079f902c11f3f80f8a13",
   "phase_a": true, "write_count": 2, "closed_at": "2026-12-11T00:31:52.722273+00:00", "retry_count": 0, "authority": "none",
   "canonical_namespace_requested": "cursor-governance",
   "canonical_operation_id": "c271705c-f7e8-4a2e-8bb1-c58b8e1484cc",
   "close_idempotency_key": "cursor-close:cursor-governance:87687e14-ef57-5f51-b462-38d51f82f80b:be2d079f902c11f3f80f8a13",
   "payload_digest": "d57d4da14ce43824ca689a9ad3ec423fe491471d96917f17fcfd5c7453764846",
   "continuation_status": "admitted", "continuation_reference": "3170ef91-51d9-4559-b895-46cc323aac6c",
   "continuation_carrier": "hosted", "failure_class": null, "last_error_code": null}
  ```

  Mapping (`ops/graphiti/hydration/pickup_write.py:237`, `:272`): `continuation_reference` is the hosted record id of the
  `memory.ingest_governed_candidate` write (status `admitted`); `canonical_operation_id` is the `memory.close` receipt id. No relay
  outbox was created (`.l9/memory/relay/` absent): nothing was queued.
- Tags and class: the close receipt does not carry them, and `hook-surface:*` / `carrier:hosted` are stamped by the hosted service on
  admission. They can be shown only by reading the records back, which is GAP below. **UNKNOWN** from this run.
- Token observation (`st_s7.txt`, 214 lines): 12 ClientHellos, all from pid 8912 — issuer 2, `memory.quantumaipartners.com` 6,
  `app.infisical.com` 4 (credential bind). Issuer 2 = 1 discovery + **1 token request**, and both hosted writes succeeded on it.
- Read-back: **GAP (CNV-6)**. The sanctioned read route is the agent-lane L9-Memory connector, and it is not present in this session
  (no memory tool in the session's tool list). The operator CLI and the provider were not used.
- Verdicts: **S7 PASS (write half)** — both SessionEnd records reached the hosted service on the hosted carrier with UUID receipts;
  class/tag check and read-back GAP (CNV-6). **S5 PASS** — one token request for the whole SessionEnd, granted and reused for both writes.

## P6 / P5 run — this PR's first publish (2026-12-11T00:33:20Z–00:34:39Z)

- Path: `/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2`, `git rev-parse HEAD` = `a4b6238eb3d643238b990e5be85e17a523e0e610`
  (after `l4_local.py begin --contract-id MEM-HOOK-CANARY-2` and `authorize-release`, two separate calls).
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES'` → no match (`switches unset before`).
- Command (switch on for this one process tree only):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 \
    -o "|grep -a -E 'auth0|quantumaipartners' > st_p6.txt" \
    env L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr
  ```

- Exit: `0`. Switch after: same `env | grep` → no match (`switches unset after`). Every later publish of this PR runs plain
  `PR_REMEDIATE=0 make pr`.
- `make pr` tail: PR #1926 opened; `RESULT: PASS — PR open; lane published, owner remediates`;
  `pr publish memory: RELAYED (queued for the account Memory connector; the Stop hook will ask for it)`.
- Publish receipt `.l9/pr/pr-publish-memory.json`:

  ```json
  {"schema": "l9.pr_publish_memory.v1", "status": "RELAYED", "returncode": 0, "timed_out": false, "kind": "pickup_context",
   "remediates": false,
   "idempotency_key": "pr-publish:Quantum-L9/Cursor-Governance#1926@a4b6238eb3d643238b990e5be85e17a523e0e610",
   "summary_identity": {"compared": ["repo", "number", "head_sha", "head"], "mismatched": [], "usable": true, "verified": true},
   "written_at": "2026-12-11T00:34:39.012015+00:00"}
  ```

- Queued relay entry (lane worktree `.l9/memory/relay/outbox.jsonl`, `content` elided):

  ```json
  {"id": "c9f8d23cc84885a8", "operation": "write", "tool": "memory.write_agent", "surface": "pr-publish", "carrier": "hosted",
   "arguments": {"namespace": "cursor-governance", "memory_class": "episodic",
                 "tags": ["pr-publish", "agent:claude-code", "session_continuation", "carrier:hosted"],
                 "idempotency_key": "pr-publish:Quantum-L9/Cursor-Governance#1926@a4b6238eb3d643238b990e5be85e17a523e0e610",
                 "source_id": "pr-publish:Quantum-L9/Cursor-Governance#1926@a4b6238eb3d643238b990e5be85e17a523e0e610"},
   "reason": "batched until the session close (flushed at 15 min or 20 records)", "created_at": "2026-12-11T00:34:38.913152+00:00"}
  ```

- Token observation: the filtered trace kept 48 lines, none of them a TLS ClientHello (`\26\3\1`): 0 issuer and 0 memory-host
  sessions across the whole `make pr` process tree. The publish requested no token and sent nothing.

### Flush (P5 second half) — why it cannot run under this lane's switch rules

- The only flush path outside a session close is the Stop hook `memory_writeback.py` `_relay_gate`. It drains only when the PR-publish
  switch is on: `draining = writes_enabled()` then `if draining and relay.pending(root) and _flush_claimed(root)`
  (`environment/agents/adapters/claude-code/hooks/memory_writeback.py:542-545`; CANONICAL_LAW §8.18, operator decisions MEM3/MEM16).
- Its relay roots are the session workspace's roots plus the governance clone (`memory_writeback.py:393-409`), not the lane worktree
  that holds this record.
- The brief keeps the switch unset outside the one canary publish, so no Stop hook in this session can flush the record. This is
  by design and explains run 1's "NOT OBSERVED" too. It is not reported as a hook defect.
- An extra canary invocation was asked of the CTO (CTO-QUESTION, 2026-12-11T00:36Z): one Stop-hook run with the switch on and the lane
  worktree as workspace, after the record turns 15 min old (00:49:38Z).

### Verdicts

- **P5 PASS (queue half)**: the publish queued and did not send (§8.15 item 2), with 0 TLS sessions. **Flush half NOT OBSERVED**: no
  authorized process can flush it (above).
- **P6 FAIL (no hosted receipt)**: the queued record has no hosted receipt id. The cause differs from run 1, where the issuer refused the
  token: here the token path works (S7) but nothing authorized can carry the queued record.
- Read-back: not possible for P6 (no receipt id); GAP (CNV-6) in any case.

## P5 flush / P6 — authorized Stop-hook canary (CTO ANSWER MCV-D9), 2026-12-11T00:49:46.463Z–00:49:46.845Z

The CTO accepted the root cause above: P6's FAIL is a canary-design gap, not a transport fault. The queued publish is sent only by the
Stop-hook flush, which runs only while the switch is on (`memory_writeback.py:542-545`) and reads the session/governance outbox
(`:393-409`). MCV-D9 authorized exactly one Stop-hook invocation with the switch on and the lane worktree as the session workspace.

- Path: `/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2`, `git rev-parse HEAD` = `7b49aadaec9bbd0a408e74249aa89837322e4c45`.
  Started at 00:49:46Z, after the record's 15-minute mark (00:49:38Z).
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES'` → no match (`switches unset before`). `CLAUDE_PROJECT_DIR`
  was unset beforehand; it is set only for this one process so that `memory_state.workspace_root()` resolves to the lane worktree.
- Command (this session's real Stop payload; `session_id` = this session):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 -o st_p5flush.txt \
    env L9_MEMORY_PR_PUBLISH_WRITES=1 CLAUDE_PROJECT_DIR=/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2 \
    bash environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer memory_writeback.py \
    < stop_payload.json   # {"session_id":"87687e14-ef57-5f51-b462-38d51f82f80b","transcript_path":"…/87687e14-….jsonl","cwd":"/root/.l9/gov-worktrees/claude-code__mem-hook-canary-2","hook_event_name":"Stop","stop_hook_active":false}
  ```

- Exit: `0`. Switch after: same `env | grep` → no match (`switches unset after`). (The wrapper script exited 1 only because its last
  diagnostic, `cat .l9/memory/hosted-flush.json`, found no such file.)
- Outbox before and after: identical, one entry
  `{"id":"c9f8d23cc84885a8","operation":"write","carrier":"hosted","created_at":"2026-12-11T00:34:38.913152+00:00"}`, file mtime
  unchanged (00:34:38.91Z). No `hosted-flush.json` attempt marker was written.
- Hook record `.l9/memory/receipts/87687e14-ef57-5f51-b462-38d51f82f80b.writeback.json`:
  `{"receipt_id": "87687e14-ef57-5f51-b462-38d51f82f80b.writeback", "session_id": "", "status": "skipped_swarm_child", "created_at": 1796950186.83}`.
- Token observation: `st_p5flush.txt` (42 lines) holds 0 TLS ClientHellos. No issuer or memory-host connection was made, so 0 tokens.
- Hosted receipt id: none. Read-back: not possible; GAP (CNV-6) in any case.
- Cause: `memory_writeback.py` `main()` returns `skipped_swarm_child` when `pp.is_swarm_child(event)` is true
  (`environment/agents/adapters/claude-code/hooks/memory_writeback.py:599-604`), before it reaches `_relay_gate` (`:608`), the only flush
  path. `is_swarm_child` reads the payload `session_id` against the `session_role.py` registry
  (`environment/agents/adapters/claude-code/memory/post_publish.py:150-160`), and this session is a registered /lcto swarm child. So
  no swarm-child session's Stop hook can flush its relay queue, with or without the switch. This was predicted before the run and the
  run was made once with unchanged inputs; it was not rerun under another session id.
- Verdicts: **P5 flush FAIL**: the authorized flush did not run (`skipped_swarm_child`), 0 tokens and no attempt. **P6 FAIL** (no hosted
  receipt): record `c9f8d23cc84885a8` remains queued. Observing the flush needs a Stop hook from a non-child session with the switch on.
  That is a CTO decision (CTO-QUESTION, 2026-12-11T00:42Z) and was not attempted here.
- CTO ANSWER MCV-D10 (2026-12-11T01:04Z): P5 flush and P6 stay **FAIL** for this run. The cause above is by design (a swarm child
  never flushes its outbox) and is not a transport fault. This lane runs no further canary. A flush from a non-child session cannot run
  here because this outbox exists only in this container, so that qualification is **routed outside the swarm**.
- Side observation (repeat of run 1, not fixed here): the `make pr` line says the Stop hook "will ask for it", while SessionStart says the
  Stop hook "drains them itself and never asks you for them". Neither happens while the switch is off.
