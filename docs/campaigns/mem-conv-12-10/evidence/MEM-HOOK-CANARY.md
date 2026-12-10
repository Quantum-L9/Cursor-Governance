# MEM-HOOK-CANARY — evidence (S5, S7, P5, P6)

Lane spec: [`../lanes/MEM-HOOK-CANARY.md`](../lanes/MEM-HOOK-CANARY.md).
Authority: [`memory-hook-write-qualification-plan.md`](../../memory-12-07-26/memory-hook-write-qualification-plan.md)
rows S5, S7, P5, P6; [`MEM-HOOK-QUAL.md`](../../MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md) gap G1.

Status: **GATE MCV-G2 received 2026-12-10T22:26Z. S7 FAIL, S5 PASS (refusal path only); P6/P5 below.**

## Bound revisions (GATE MCV-G2)

| Coordinate | Observed |
|---|---|
| Cursor-Governance | `origin/main` fetched 22:27Z = `b5644737` (contains the MEM-REBIND-347 merge `aafaf0d2f3c27ac836be3a3541cad03b706b4b28`; one later merge, #1901). Merged into the lane branch: HEAD `644dc3bb10049a1e87f49b630fcb4e177e62eec9`; `ops/config/memory-binding.json` `expected_package_version` = `3.4.7` |
| Hosted Memory | l9-graphiti-memory v3.4.7 (`f7e3df4`) on C1, `/readyz` `package_version` 3.4.7 (per GATE; l9-deploy run 48622463207) |
| Hook interpreter | `$HOME/.cursor-governance/.venv`, `l9-graphite-memory` 3.4.7 (`pip show`) |

## Pre-gate observations (2026-12-10T19:24Z)

| Coordinate | Observed |
|---|---|
| Cursor-Governance `origin/main` | `96c2dc4a77cff7c147f9d56d1723c67b25658c65`; `ops/config/memory-binding.json` `expected_package_version` = `3.4.5` (MEM-REBIND-347 not merged) |
| Hosted Memory (`https://memory.quantumaipartners.com/readyz`) | `package_version` `3.4.7`, `contract_version` `memory-control-plane/v1`, `status` `complete`, `degraded_reasons` `[]` |
| SessionStart carrier | `hook_carrier=hosted`, `health=OK`, `namespace=cursor-governance` |

## Method

- **Entry points (CTO ANSWER MCV-D3).** After `GATE`, `origin/main` at the
  MEM-REBIND-347 merge is merged into the lane branch. S7/S5: the registered Claude
  `SessionEnd` command form (`l9_hook_exec.sh --class observer session_end_close.py`),
  run from the lane worktree `/root/.l9/gov-worktrees/claude-code__mem-hook-canary`
  at that bound revision, fed this session's SessionEnd payload on stdin. P6/P5:
  this lane PR's first `make pr`, from the same worktree. The shared governance
  clone `$HOME/.cursor-governance` is not fast-forwarded. Each run records its path
  and `git rev-parse HEAD`.
- **Switch hygiene.** Each canary command sets its switch inline for that one
  process only. Every other command is shown with the switch unset (`env | grep`).
- **Token count (§8.15).** The hook transport issues no log line per token, and
  this lane adds no code. Token requests are counted from outside the process:
  `strace -f -e trace=write,sendto,sendmsg` records every TLS ClientHello, and the
  ClientHellos whose SNI is the issuer host `quantum-ai-partners.us.auth0.com`
  (`ops/config/memory-auth0-onboarding.yaml:8`) are counted. `ops/lib/safe_https.py`
  `exchange` opens one connection per request, so each such handshake is one issuer
  request: the OIDC discovery GET (at most once per process,
  `ops/memory/hosted_hook_transport.py` `_token_endpoint`) plus token POSTs.
  Method validated against `curl https://memory.quantumaipartners.com/readyz`
  (one SNI ClientHello observed). Accepted by the CTO (MCV-D3) with these limits:
  it counts issuer **connections**, not tokens; each process that requests a token
  also makes one discovery request, so tokens = issuer connections minus one
  discovery per token-requesting process; it cannot see whether the issuer granted
  or refused a request.
- **Read-back.** By receipt id through a sanctioned read route only; never the
  operator CLI `write`/`ingest`, never the provider.

## Rows

| Row | Command | Exit | Receipt | Tokens observed | Read-back | Verdict |
|---|---|---|---|---|---|---|
| S7 | see S7/S5 run | 0 (hook is fail-open) | none: no hosted receipt; close `close_incomplete`, both records `RELAYED` | 1 token request (refused) | not possible: no receipt id | **FAIL**: the issuer refused the hook token (`HTTP 400 invalid_request`), so nothing reached the hosted service |
| S5 | same run | 0 | — | issuer TLS sessions 2 = 1 discovery + 1 token request, one process (pid 6701); 0 sessions to the memory host | n/a | **PASS (refusal path only)**: ≤1 token request per SessionEnd; the refused request was not repeated in-process (second record: `not re-requested in this process`). Grant path and the 15-min window are not exercised (no token was granted) |
| P6 | — | — | — | — | — | NOT RUN (gate) |
| P5 | — | — | — | — | — | NOT RUN (gate) |
| Cursor SessionEnd | — | — | — | — | — | GAP: no Cursor surface in this campaign (master ruling) |

## S7 / S5 run — Claude SessionEnd canary (2026-12-10T22:28:04Z–22:28:13Z)

- Path: `/root/.l9/gov-worktrees/claude-code__mem-hook-canary`, `git rev-parse HEAD` = `644dc3bb10049a1e87f49b630fcb4e177e62eec9`.
  `l9_hook_exec.sh` pins `GOV_DIR="$HOME/.cursor-governance"` (`environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh:308`) and runs
  the hook and interpreter from there (`:764`, `:777`). That clone was at `b56447378dd0f6862da6d5dc14c0a5e70a268f4c`, the same tree as the
  lane branch apart from this lane's two docs files (`git diff --stat b5644737 HEAD`: the two WRITE PATHS only).
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES'` → no match (`switches unset`).
- Command (switch on for this one process only):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 -o st_s7.txt \
    env L9_MEMORY_SESSION_END_WRITES=1 \
    bash environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py \
    < s7_payload.json   # {"session_id":"8dede846-97b6-5b4e-afb8-a722a5e15f24","transcript_path":"…/8dede846-….jsonl","cwd":"/home/user/Cursor-Governance","hook_event_name":"SessionEnd","reason":"other"}
  ```

- Exit: `0`. Switch after: same `env | grep` → no match.
- Hook stderr:

  ```text
  session-end-close: preserve 8dede846-97b6-5b4e-afb8-a722a5e15f24: skipped empty_ledger
  session-end-close: close 8dede846-97b6-5b4e-afb8-a722a5e15f24: Cursor-Governance=close_incomplete
  ```

- Close receipt `/home/user/Cursor-Governance/.l9/memory/closes/8dede846-97b6-5b4e-afb8-a722a5e15f24.json` (summary text elided):
  `status` `close_incomplete`, `phase_a` false, `write_count` 0, `authority` `none`, `canonical_namespace_requested` `cursor-governance`,
  `canonical_operation_id` null, `continuation_status` `relayed`, `failure_class` `RELAYED`, `last_error_code` `RELAYED`,
  `close_idempotency_key` `cursor-close:cursor-governance:8dede846-97b6-5b4e-afb8-a722a5e15f24:4a6fc50f3cd24488737aabb0`.
- Relay outbox `/home/user/Cursor-Governance/.l9/memory/relay/outbox.jsonl` (2 entries, both `carrier: hosted`, `surface: claude-session-end`):

  | id | operation / tool | reason |
  |---|---|---|
  | `59c19a2e67748cd1` | `ingest_candidate` / `memory.ingest_governed_candidate` | `token request refused: HTTP 400 (invalid_request)` |
  | `8171645441c59b87` | `close` / `memory.close` | `token request refused: HTTP 400 (invalid_request) (not re-requested in this process)` |

  No `hook-surface:*` tag or record class can be checked: tags are stamped by the hosted service on admission, and nothing was admitted.
- Token observation: issuer (`quantum-ai-partners.us.auth0.com`) TLS ClientHellos = 2, both from pid 6701; memory host = 0. Per the method:
  1 discovery + 1 token request. The second record reused the in-process refusal (`ops/memory/hosted_hook_transport.py` `_token`, `_TOKEN_REFUSALS`).
- Read-back: not possible; no receipt id exists.
- Cause classification: environment / credential plane, not shown to be a hook defect. The request is a standard client-credentials grant
  (`grant_type`, `client_id`, `client_secret`, `audience` = the onboarding resource) and the transport behaved as §8.15 states. The issuer's
  `error_description` is not kept by the transport (it records only `error`), so the exact cause is **UNKNOWN**. It matches the 2026-12-01
  refusal of the same client (HTTP 400, `M2M quota has been fully utilized for this calendar month`, `docs/DEGRADED_MODE_CONTRACT.md:728`),
  which this run cannot confirm. The canary was not retried.
- Side observation: the close capsule's `repository_state_digest` is `96c2dc4a…`, the HEAD of the session workspace named in the payload `cwd`
  (`/home/user/Cursor-Governance`), not the lane worktree.
