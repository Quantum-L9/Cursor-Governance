# MEM-DEMO-RETRIEVAL — evidence

Lane spec: [`../lanes/MEM-DEMO-RETRIEVAL.md`](../lanes/MEM-DEMO-RETRIEVAL.md). Assigned by CTO ASSIGN MCV-A4.

**Verdict: GAP / acceptance FAIL.** The existing `plan-prefetch` path never reached the hosted store. In two runs it opened
0 TLS sessions to `memory.quantumaipartners.com` and 0 to the Auth0 issuer, and it returned 0 records. No plan depends on
retrieved memory, so none is claimed. No record was seeded, and no operator CLI `write`/`ingest` was used.

## 1. The question, and the answer without memory

**Question (real, open in this campaign):** MEM-HOOK-CANARY-2's S7 Claude SessionEnd canary wrote a hosted
session-continuation ingest (`3170ef91-51d9-4559-b895-46cc323aac6c`) and a close receipt
(`c271705c-f7e8-4a2e-8bb1-c58b8e1484cc`) in namespace `cursor-governance`. Can a planning agent read those records back
by id, so that S7's read-back criterion can be judged from memory rather than from a relayed id?

**Without memory:** the plan would be:
1. Record the read-back as GAP naming operator item CNV-6 (no agent-lane L9-Memory connector in this session).
2. Ask the CTO for the receipt ids out of band.

That is what MEM-HOOK-CANARY did for its own S7/P6 rows (CG#1903).

## 2. Plan-prefetch runs (production entry, documented CLI invoke)

Both runs used `$HOME/.cursor-governance/ops/hooks/plan_memory_prefetch.py`. That checkout is at
`e9c878bb536a24cc0e6441af5c7203f78445c2b8`, and its `.venv` holds `l9_graphite_memory-3.4.7.dist-info`. The workspace was
this lane's worktree `/root/.l9/gov-worktrees/claude-code__mem-demo-retrieval` at
`8b1927a013f0209d14097bb1520ec65a3191a162`. The task string was
`MEM-HOOK-CANARY-2 S7 Claude SessionEnd canary: hosted session-continuation ingest and close receipt ids for read-back in cursor-governance`.
SessionStart reported `hook_carrier=hosted`.

The switch was unset before each run (`env | grep L9_PLAN_MEMORY_PREFETCH` → no match) and set inline for that one process
only. Connections were counted with the strace ClientHello method accepted in MCV-D3.

### Run 1 — 2026-12-11T00:41:55Z, session interpreter as configured

```bash
env L9_PLAN_MEMORY_PREFETCH=1 $HOME/.cursor-governance/.venv/bin/python \
  $HOME/.cursor-governance/ops/hooks/plan_memory_prefetch.py --workspace "$W" --task "<task>"
```

- Exit `0`. Output: `plan memory prefetch: WARN state=ENVIRONMENT_FAULT`.
- Hydrate: `status` `BINDING_FAILED`, `returncode` 1, `record_count` 0, `fault_class` `environment`.
- Conflicts: `returncode` 3, `DEGRADED`. Context: `[]`.
- Hosted connections: 0 memory host, 0 issuer.
- Cause, from the same hydrate argv run directly (a read):
  `"error": "package version 3.4.5 does not match expected 3.4.7 in /home/user/Cursor-Governance/.venv/bin/python"`.
  This session's environment sets `L9_MEMORY_INTERPRETER=/home/user/Cursor-Governance/.venv/bin/python`, the session's
  original checkout. That checkout is still at `96c2dc4a` and its `.venv` holds `l9_graphite_memory-3.4.5.dist-info`. So
  this run was not at the bound revision (MCV-D6).

### Run 2 — 2026-12-11T00:42:49Z, bound 3.4.7 interpreter

Run 1's receipt was copied out and then moved aside, because a receipt for the same task under 15 minutes old is reused
(`ops/hooks/plan_memory_prefetch.py` `prefetch` → `_fresh`). The interpreter override names the 3.4.7 checkout above.

```bash
env L9_PLAN_MEMORY_PREFETCH=1 L9_MEMORY_INTERPRETER=$HOME/.cursor-governance/.venv/bin/python \
  $HOME/.cursor-governance/.venv/bin/python $HOME/.cursor-governance/ops/hooks/plan_memory_prefetch.py \
  --workspace "$W" --task "<task>"
```

- Exit `0`. Output:
  `plan memory prefetch: WARN state=DEGRADED`,
  `MEMORY_PREFETCH: namespace=cursor-governance snapshot_digest=4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945 checked_record_count=0 conflicts=0 policy_version=memory-phase-lock/v2`.
- Hosted connections: 0 memory host, 0 issuer.
- Receipt `.l9/memory/plan-prefetch.json`, verbatim (no secrets in it):

```json
{
  "budget": {"deadline_seconds": 16.0, "remaining_seconds": 5.31, "reserve_seconds": 4.0},
  "conflicts": {"checked_record_count": 0, "conflicts": 0, "namespace": "cursor-governance",
                "policy_version": "memory-phase-lock/v2",
                "snapshot_digest": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"},
  "conflicts_returncode": 0,
  "conflicts_state": "CLEAN",
  "context": [],
  "context_chars": 0,
  "context_truncated": false,
  "environment_heal": null,
  "fault_class": "canonical",
  "hydrate": {"namespace_context": null, "ok": null, "record_count": null, "repository_state_digest": null,
              "returncode": 124, "state": "DEGRADED", "status": null, "task_signature": null, "timed_out": true},
  "issued_at": "2026-12-11T00:42:59.876575+00:00",
  "schema": "l9.plan_memory_prefetch.v1",
  "search_returncode": null,
  "skills": ["l9-plan", "l9-plan-simple"],
  "state": "DEGRADED",
  "status": "WARN",
  "task": "MEM-HOOK-CANARY-2 S7 Claude SessionEnd canary: hosted session-continuation ingest and close receipt ids for read-back in cursor-governance",
  "workspace": "/root/.l9/gov-worktrees/claude-code__mem-demo-retrieval"
}
```

Hydrate hit the per-call cap (`PER_CALL_CAP_SECONDS` 6.0, exit 124). `conflicts` answered from the local store with 0
records checked. Record ids returned: none.

## 3. Why the path cannot reach the hosted store (read from the code at the lane head)

- The hook runs the operator CLI as a subprocess, `python -m ops.memory.cli --surface plan-prefetch hydrate|search|conflicts`
  (`ops/hooks/plan_memory_prefetch.py` `memcli_argv`).
- `MemoryControlPlaneClient.hydrate` (`ops/memory/control_plane_client.py` `hydrate`) always goes through `_invoke`. That
  spawns the locally bound runtime against its SQLite ledger (`prepare_v2_sqlite_store`). No carrier is consulted on
  this read path. The hosted carrier is used only for `write`, `ingest_candidate` and `close`
  (`ops/memory/hosted_hook_transport.py` `HOSTED_TOOLS`).
- SessionStart states the same boundary: "the local runtime health above is container scratch, not that store", and
  `hydrate_shared=call memory_hydrate … on the account connector (not the operator CLI)`. That account connector is the
  agent-lane L9-Memory connector. It is not present in this session (operator item CNV-6).
- The `plan-prefetch` envelope admits `hydrate` and `search` (`ops/config/memory-hook-envelopes.json`). Admission is not a
  hosted route.

So item 2's condition, a hydrate from the hosted store on the hosted carrier, cannot be met on this path without new
code. That is excluded by the mandate (ARCHITECTURE FROZEN, NO NEW FEATURES).

## 4. Plan and difference

No plan was emitted citing retrieved records, because none were retrieved. The no-memory answer in section 1 stands
unchanged, so the difference memory made here is **none**. Claiming otherwise would be fabricated benefit.

## Result per item

| Item | Result |
|---|---|
| 1 Question + no-memory answer | Done (section 1) |
| 2 Hosted hydrate via plan-prefetch | **GAP**: the path reads only the local store (0 hosted connections in 2 runs). Run 1 `ENVIRONMENT_FAULT` (session interpreter 3.4.5); run 2 `DEGRADED` (hydrate timeout), conflicts `CLEAN` on 0 local records |
| 3 Plan citing `MEMORY_PREFETCH` with record ids | **FAIL**: no record ids; no memory-dependent plan |
| 4 No seeding, no operator `write`/`ingest` | Held |

Observations (no change made, scope frozen):
- The session-wide `L9_MEMORY_INTERPRETER` points at a 3.4.5 environment after the 3.4.7 pin.
- Plan-prefetch has no hosted read route. Only the account connector reads the hosted store.
