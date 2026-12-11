# MEM-LIFECYCLE-QUAL — evidence (resumed swarm child on main after CG#1946 + CG#1948), 2026-12-11

Lane spec: [`../lanes/MEM-LIFECYCLE-QUAL.md`](../lanes/MEM-LIFECYCLE-QUAL.md) (Brief-SHA256 `7d294a9a…f17728`).
Prior runs, standing as recorded: [`MEM-HOOK-CANARY.md`](MEM-HOOK-CANARY.md) (run 1, CG#1903) and
[`MEM-HOOK-CANARY-2.md`](MEM-HOOK-CANARY-2.md) (run 2, CG#1926).
Authority: [`memory-hook-write-qualification-plan.md`](../../memory-12-07-26/memory-hook-write-qualification-plan.md) rows S5, S7,
P5, P6; [`MEM-HOOK-QUAL.md`](../../MEMORY-OPERATIONAL-ACTIVATION/lanes/MEM-HOOK-QUAL.md).

This is run 3. It is a resumed container: session `2f6400f8-c996-5f98-8ade-b6d9b608e9df` was started at 02:22:43Z, resumed at
02:42Z and 02:47Z, and is a registered `/lcto` swarm child of the Memory CTO (`session_role.py register-child`, re-registered
02:42Z after CTO TRANSFER). No code was changed in this lane.

## Bound revisions

| Coordinate | Observed |
|---|---|
| Cursor-Governance | `origin/main` fetched 2026-12-11T02:49Z = `45f3e3565372310d8198d49dc1dbf742b410796f`. It contains `c589e838` (CG#1946) and `45f3e356` (CG#1948) (`git merge-base --is-ancestor`, both true). Lane worktree `/root/.l9/gov-worktrees/claude-mem-probe__mem-lifecycle-qual` branched from it. `$HOME/.cursor-governance` (the hook tree) was at `45f3e35` for the 02:47Z SessionStart ("governance rev: main@45f3e35") and at `c589e83` for the 02:42Z SessionStart |
| Hosted Memory | `https://memory.quantumaipartners.com/readyz` at 2026-12-11T02:49:58Z: `status` `complete`, `package_version` `3.4.7`, `contract_version` `memory-control-plane/v1`, `degraded_reasons` `[]` |

## Rows — run 3 beside runs 1 and 2

| Row | Run 1 (CG#1903) | Run 2 (CG#1926) | Run 3 (this file) |
|---|---|---|---|
| F0 resumed | — | — | **PASS**: both resumed SessionStarts reported `health=OK`; 3.4.7 in both venvs; no UNBOUND. The in-flight race was not exercised (deps had nothing to install) |
| F0 fresh | — | **FAIL**: `health=UNBOUND` at 3.4.5, 6 s before session-deps installed 3.4.7 | **GAP**: needs a fresh container; supplied by the next fresh Memory launch |
| S7 | **FAIL**: token refused, `close_incomplete` | **PASS (write half)**; tags/read-back GAP (CNV-6) | **PASS (write half)**: `closed_canonically`, hosted continuation `398d47e1-…`, close op `f7413376-…`; tags/class/read-back GAP (CNV-6) |
| S5 | **PASS (refusal path)** | **PASS**: 1 discovery + 1 token request | **PASS**: 1 issuer discovery + 1 token request in one process, reused for both writes |
| P5 | queue half PASS; flush NOT OBSERVED | queue half PASS; flush FAIL (`skipped_swarm_child`) | see [P6 / P5](#p6--p5--make-pr-canary-from-a-swarm-child) |
| P6 | **FAIL** (no hosted receipt) | **FAIL** (no hosted receipt) | see [P6 / P5](#p6--p5--make-pr-canary-from-a-swarm-child) |
| Close-conflict (CG#1953) | — | — | **Expected by contract (CG-P1-01)**, not a transport defect. The repair prompt that keeps recurring is a CTO-QUESTION (below) |
| Read-back | GAP (CNV-6) | GAP (CNV-6) | **GAP (CNV-6)**: no agent-lane L9-Memory connector in this session |

## F0 — binding proof

### F0 resumed — PASS

The SessionStart memory lines from this session's 02:42Z resume (the latest SessionStart whose memory lines were shown verbatim in
the transcript; hook tree `c589e83`):

```text
L9 memory: HEALTH-ONLY at SessionStart (no records read, nothing hydrated)
hook_carrier=hosted — hook records go straight to the shared Memory 3.0 store as the hook principal (ADR-0055); the local runtime health above is container scratch, not that store
health=OK
transport=memory-control-plane/v1
namespace=cursor-governance
requested=cursor-governance
```

The latest SessionStart (02:47:04Z, hook tree `45f3e35`, which carries CG#1948). Its memory lines were not rendered into the
transcript, so its receipt stands for them:
`/home/user/Cursor-Governance/.l9/memory/receipts/claude-code__2f6400f8-c996-5f98-8ade-b6d9b608e9df.json` (mtime 02:47:07.46Z):

```json
{"agent_id": "claude-code", "conversation_id": "2f6400f8-c996-5f98-8ade-b6d9b608e9df", "created_at": 1796957227.4585156,
 "degraded": false, "exclusive_bind": false, "group_id": "cursor-governance", "group_ids": ["cursor-governance"],
 "memory_health": {"detail": "", "status": "OK"}, "namespaces": ["cursor-governance"],
 "receipt_id": "claude-code__2f6400f8-c996-5f98-8ade-b6d9b608e9df", "roots": ["/home/user/Cursor-Governance"],
 "session_id": "2f6400f8-c996-5f98-8ade-b6d9b608e9df", "status": "health_only", "transport": "memory-control-plane/v1"}
```

Installed versions (`ls -d <venv>/lib/python*/site-packages/l9_graphite_memory-*.dist-info`, 02:49Z):

- `$HOME/.cursor-governance/.venv`: `l9_graphite_memory-3.4.7.dist-info`
- workspace `/home/user/Cursor-Governance/.venv`: `l9_graphite_memory-3.4.7.dist-info`

Health `OK` requires an exact binding at `expected_package_version` 3.4.7 (`ops/memory/runtime_binding.py` `_probe_interpreter`; a
different version is UNBOUND). Timing of the 02:47Z SessionStart (`/root/.l9/claude/hook-timings.jsonl`): `memory_prefetch.py` ran
02:47:04.805Z–02:47:08.480Z beside `session_deps_cloud.sh` 02:47:04.805Z–02:47:07.571Z. Session-deps printed "1/1 repositories
cached and proven — nothing to install". **No apply was in flight**, so this row proves the resumed binding, not the in-flight race
that CG#1948 fixed. That race belongs to the fresh row.

Interpreter chosen: `L9_MEMORY_INTERPRETER=/root/.cursor-governance/.venv/bin/python` (session env, from `~/.claude/settings.json`
`env` and the workspace `.claude/settings.local.json`). That is order 3 of `ops/config/memory-binding.json`
`interpreter_resolution_order` (`:50-57`). On main, `interpreter_candidates` (`ops/memory/runtime_binding.py:592-600`) returns it
as the single pinned candidate. `_venv_governance_root` (`:516`) gives it root `/root/.cursor-governance`, so it gets the
install-lock wait (`:706`) and the drift heal like discovery order 5 (`$HOME/.cursor-governance/.venv/bin/python`). This is the
order CG#1948 intends. It is not the workspace venv that CG#1926 recorded on resume.

Verdict: **PASS**. SessionStart reported `health=OK` on both resumes, at 3.4.7, with no UNBOUND.

### F0 fresh — GAP

Not a fresh container. **GAP**: needs a fresh container; supplied by the next fresh Memory launch. Not synthesized.

## S7 / S5 — Claude SessionEnd canary (2026-12-11T02:50:11.526Z–02:50:20.119Z)

- Path: lane worktree, `git rev-parse HEAD` = `45f3e3565372310d8198d49dc1dbf742b410796f`. Carrier as SessionStart reports it:
  `hook_carrier=hosted`.
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES' || echo "switches unset before"` → `switches unset before`.
- Command (registered SessionEnd entry point; payload = this session's id and transcript):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 -o st_s7.txt \
    env L9_MEMORY_SESSION_END_WRITES=1 \
    bash environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh --class observer session_end_close.py \
    < s7_payload.json   # {"session_id":"2f6400f8-c996-5f98-8ade-b6d9b608e9df","transcript_path":"…/2f6400f8-….jsonl","cwd":"/home/user/Cursor-Governance","hook_event_name":"SessionEnd","reason":"other"}
  ```

- Exit: `0`. Switch after: the same `env | grep` → `switches unset after`.
- Hook stderr:

  ```text
  session-end-close: preserve 2f6400f8-c996-5f98-8ade-b6d9b608e9df: skipped empty_ledger
  session-end-close: close 2f6400f8-c996-5f98-8ade-b6d9b608e9df: Cursor-Governance=closed_canonically
  ```

- Close receipt `/home/user/Cursor-Governance/.l9/memory/closes/2f6400f8-c996-5f98-8ade-b6d9b608e9df.json` (`close_summary`
  elided; no secret fields):

  ```json
  {"status": "closed_canonically", "session_id": "2f6400f8-c996-5f98-8ade-b6d9b608e9df", "head_hash": "38cc3743785d0a25c0a7fc65",
   "phase_a": true, "write_count": 2, "closed_at": "2026-12-11T02:50:19.963045+00:00", "retry_count": 0, "authority": "none",
   "canonical_namespace_requested": "cursor-governance",
   "canonical_operation_id": "f7413376-3dd0-4885-968b-049b0a291e5b",
   "close_idempotency_key": "cursor-close:cursor-governance:2f6400f8-c996-5f98-8ade-b6d9b608e9df:38cc3743785d0a25c0a7fc65",
   "payload_digest": "7c578341653faf70e6e54fdbd62336079b94caec4002ccbc2bf2224a191aa93f",
   "continuation_status": "admitted", "continuation_reference": "398d47e1-68d2-4844-8b29-4dca3d1e7b03",
   "continuation_carrier": "hosted", "failure_class": null, "last_error_code": null,
   "close_capsule_digest": "7c578341653faf70e6e54fdbd62336079b94caec4002ccbc2bf2224a191aa93f",
   "close_session_id": "2f6400f8-c996-5f98-8ade-b6d9b608e9df"}
  ```

  Mapping, as in run 2 (`ops/graphiti/hydration/pickup_write.py`): `continuation_reference` is the hosted record id of the
  `memory.ingest_governed_candidate` write (status `admitted`), and `canonical_operation_id` is the `memory.close` receipt id.
  No relay outbox was created (`/home/user/Cursor-Governance/.l9/memory/relay/` absent), so nothing was queued.
- Namespace: `cursor-governance` (requested and admitted). Class and tags (`carrier:hosted`, `hook-surface:*`): the close receipt
  does not carry them, and the hosted service stamps them on admission. They can be shown only by read-back, which is GAP (CNV-6).
  **UNKNOWN** from this run.
- Token observation (`st_s7.txt`, 214 lines): 12 TLS ClientHellos (records starting `\26\3\1`), all from one pid (6662). By SNI:
  issuer `quantum-ai-partners.us.auth0.com` 2, `memory.quantumaipartners.com` 6, `app.infisical.com` 4 (credential bind). Issuer 2 =
  1 OIDC discovery + **1 token request**. Both hosted writes succeeded on that one token. The same limit as runs 1–2 applies: this
  counts connections, not grants (the request lines are encrypted).
- Verdicts:
  - **S7 PASS (write half)**: both SessionEnd records reached the hosted service on the hosted carrier with UUID receipts, on main
    `45f3e35`. Class/tags and read-back are GAP (CNV-6).
  - **S5 PASS**: one token request for the whole SessionEnd, reused for both writes. The run-2 result reproduces on main.

## P6 / P5 — make pr canary from a swarm child

PENDING: filled in by this PR's next update with the first publish's observations.

## Close-conflict (CG#1953) — classification (code read only; no close retried)

Report (CG#1953 occurrence from CG#1946): the repair-write for prior session `b79638a9-f1ca-4238-8b48-5045b1a1efa5` admitted
continuation `852848b3` but the close returned `close_conflicted` / `IDEMPOTENCY_CONFLICT` (op `5e1d00bb`).

Code path:

- `/end-session` repair is `repair_close` (`ops/graphiti/hydration/pickup_write.py:167-275`). Without `--supersede` it reuses the
  key from the local receipt, falling back to the deterministic key `cursor-close:<ns>:<sid>:repair`
  (`pickup_write.py:238`). Only `supersede` adds a payload-derived suffix (`:239-240`). The capsule, and so `capsule_digest` and
  `summary`, are rebuilt from the repairing container's head and objective (`:213-224`), so two repairs of one session from two
  containers send different payloads under the same key.
- Memory replays a seen key. When the stored close differs from the request it marks the receipt `payload_drifted`, and the client
  maps that to `IDEMPOTENCY_CONFLICT` ahead of the committed check (`ops/memory/control_plane_client.py:1318-1325`, `:1891-1892`).
  The repair records `close_conflicted` (`pickup_write.py:251`, `:264-268`). Per `ops/graphiti/hydration/session_latches.py:24-28`
  (CG-P1-01) that status is deliberate: "memory holds a *different* committed close under this key, so retrying the same request
  cannot resolve it. It stays a close gap on purpose — a human or a new key has to settle it."
- The gap is container-local. `b79638a9` has no close receipt in this container (`/home/user/Cursor-Governance/.l9/memory/closes/`
  holds only `2f6400f8-…`), so every SessionStart here prints `CLOSE_GAP … REPAIR: /end-session` (seen at 02:22Z, 02:42Z and 02:47Z).
  The same is true of every container that resumes from that state.

Classification (rules/95):

- The `IDEMPOTENCY_CONFLICT` itself is **expected behaviour by contract (CG-P1-01), not a product or transport defect**. A close
  under that key was already committed with a different payload, so memory correctly refuses to promote a different request.
  Which earlier close consumed the key (an earlier repair from another container is the likely candidate) is **UNKNOWN**. Proving it
  needs a read-back by key or id, which is GAP (CNV-6).
- The residual is a **workflow defect**: the SessionStart repair advice (`REPAIR: /end-session`) points at a repair that, once the
  key is consumed, can only conflict again. The only resolution the code offers is `supersede` (`pickup_write.py:239-240`). That is
  raised as a CTO-QUESTION and is not fixed in this lane.

## Read-back by id — GAP (CNV-6)

The sanctioned read route is the agent-lane L9-Memory connector. It is not present in this session: no memory tool is in the
session's tool list, and a deferred-tool search for memory/hydrate/get returned none. The S7 records (`398d47e1-68d2-4844-8b29-
4dca3d1e7b03`, close op `f7413376-3dd0-4885-968b-049b0a291e5b`) were therefore not read back. The operator CLI `write`/`ingest` and
the provider were not used. **GAP (CNV-6).**

## Issue reconciliation

PENDING: filled in by this PR's next update with the comment URLs.
