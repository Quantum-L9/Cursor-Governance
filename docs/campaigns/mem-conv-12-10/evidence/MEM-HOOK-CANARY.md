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
| P6 | see P6/P5 run | 0 | none: publish receipt `status` `RELAYED`; record `4a680bebedaa8916` queued, not sent | 0 during the publish | not possible: no receipt id | **FAIL (no hosted receipt)**: the queued record has no hosted receipt. Only a flush can carry it, and the hook client's token was refused at 22:28Z (S7). Flush observation below |
| P5 | same run | 0 | queued entry `carrier:hosted`, reason `batched until the session close (flushed at 15 min or 20 records)` | 0 issuer and 0 memory-host TLS sessions across the whole `make pr` process tree | n/a | **PASS (queue half)**: the publish queued and did not send (§8.15 item 2). One-token-per-window flush: see flush observation |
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

## P6 / P5 run — this PR's first publish (2026-12-10T22:29:52Z–22:31:24Z)

- Path: `/root/.l9/gov-worktrees/claude-code__mem-hook-canary`, `git rev-parse HEAD` = `583d5c8cce89fb98e32bb1532dbfa33ed79650d1`
  (after `l4_local.py begin --contract-id MEM-HOOK-CANARY` and `authorize-release`, two separate calls).
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES'` → no match (`switches unset before`).
- Command (switch on for this one process tree only):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 \
    -o "|grep -a -E 'auth0|quantumaipartners' > st_p6.txt" \
    env L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr
  ```

- Exit: `0`. Switch after: same `env | grep` → no match. Every later publish of this PR runs plain `PR_REMEDIATE=0 make pr`.
- `make pr` tail: `Opened: https://github.com/Quantum-L9/Cursor-Governance/pull/1903`,
  `RESULT: PASS — PR open; lane published, owner remediates`,
  `pr publish memory: RELAYED (queued for the account Memory connector; the Stop hook will ask for it)`.
- Publish receipt `.l9/pr/pr-publish-memory.json`: `status` `RELAYED`, `returncode` 0, `timed_out` false, `kind` `pickup_context`,
  `idempotency_key` `pr-publish:Quantum-L9/Cursor-Governance#1903@583d5c8cce89fb98e32bb1532dbfa33ed79650d1`,
  `summary_identity` verified (repo, number, head_sha, head compared; none mismatched), `written_at` `2026-12-10T22:31:24.456305+00:00`.
- Queued relay entry (lane worktree `.l9/memory/relay/outbox.jsonl`): id `4a680bebedaa8916`, `operation` `write`,
  `surface` `pr-publish`, `carrier` `hosted`, `namespace` `cursor-governance`, `memory_class` `episodic`,
  `tags` `["pr-publish","agent:claude-code","session_continuation","carrier:hosted"]`,
  `reason` `batched until the session close (flushed at 15 min or 20 records)`, `created_at` `2026-12-10T22:31:24.363800+00:00`.
  The entry names `memory.write_agent` (the relay's connector tool); the hosted drain maps `write` to `memory.ingest`
  (`ops/memory/hosted_hook_transport.py` `HOSTED_TOOLS`).
- Token observation: the filtered trace kept 47 lines. None is a TLS ClientHello; they are file and log writes that mention the host names.
  Issuer sessions 0, memory-host sessions 0 → the publish requested no token and sent nothing.
- Read-back: not possible; the record has no hosted receipt id.
- Side observation (not a fix in this lane): the `make pr` line says the Stop hook "will ask for it", while SessionStart states the Stop
  hook "drains them itself and never asks you for them".

## Interpreter versions at each canary (CTO ANSWER MCV-D6)

These were checked after the runs, from the install time of each package's `dist-info` directory (`stat`, 2026-12-10T22:46Z). Neither canary
ran on a 3.4.5 interpreter.

| Interpreter | Installed | `dist-info` mtime | Canary that used it | Canary time |
|---|---|---|---|---|
| `$HOME/.cursor-governance/.venv` | `l9_graphite_memory-3.4.7.dist-info` | 2026-12-10 22:26:42Z (binding self-heal after the pin move) | S7/S5 (`l9_hook_exec.sh:777`) | 22:28:04Z |
| `/root/.l9/gov-worktrees/claude-code__mem-hook-canary/.venv` | `l9_graphite_memory-3.4.7.dist-info` | 2026-12-10 22:29:56Z (synced by `make pr` preparation, 4 s after it started) | P6/P5 publish write (`ops/hooks/pr_publish_memory_write.py` `_interpreter`: own root's `.venv` first) | write 22:31:24Z |

Earlier in the session, before GATE (19:24Z), the worktree interpreter was 3.4.5 (`pip show`). That state did not reach either canary.

## Flush observation (P5 second half), as of 2026-12-10T22:47Z

No flush has been attempted. Both outboxes are unchanged: the session workspace has 2 owed entries (S7) and the lane worktree has 1 (P6).
Neither workspace has a `.l9/memory/hosted-flush.json` attempt marker (`ops/memory/hosted_hook_transport.py` `claim_flush` writes it).
S7's oldest record passed 15 min at 22:43Z and P6's at 22:46Z. No Stop hook has run since those times. So P5's "one token per window" flush
is **NOT OBSERVED**. Even if a flush ran, it would request a token from the same issuer that refused at 22:28Z.
