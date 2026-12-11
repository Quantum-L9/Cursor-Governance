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
| F0 resumed | — | — | **PASS** (this container): both resumed SessionStarts reported `health=OK`; 3.4.7 in both venvs; no UNBOUND. The in-flight race was not exercised (deps had nothing to install). A second container (relayed by the CTO, `main@b181066`) reported a correct UNBOUND for a stale workspace pin, with a non-converging heal; see below |
| F0 fresh | — | **FAIL**: `health=UNBOUND` at 3.4.5, 6 s before session-deps installed 3.4.7 | **GAP**: needs a fresh container; supplied by the next fresh Memory launch |
| S7 | **FAIL**: token refused, `close_incomplete` | **PASS (write half)**; tags/read-back GAP (CNV-6) | **PASS (write half)**: `closed_canonically`, hosted continuation `398d47e1-…`, close op `f7413376-…`; tags/class/read-back GAP (CNV-6) |
| S5 | **PASS (refusal path)** | **PASS**: 1 discovery + 1 token request | **PASS**: 1 issuer discovery + 1 token request in one process, reused for both writes |
| P5 | queue half PASS; flush NOT OBSERVED | queue half PASS; flush FAIL (`skipped_swarm_child`) | **Queue half PASS** (0 TLS sessions). **Flush FAIL**: the Stop hook now reaches `_relay_gate` (CG#1946), but the switch is off in its env (`memory_writeback.py:542-545`) and the lane-worktree outbox is outside `_relay_roots` (`:393-410`), so nothing drained |
| P6 | **FAIL** (no hosted receipt) | **FAIL** (no hosted receipt) | **FAIL** (no hosted receipt): record `1b82cf9dad0ac9d2` still queued |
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

### F0 resumed — second container, relayed by the CTO (not observed in this session)

CTO NOTE, 2026-12-11T03:04:21Z, from session_01X2K62JGXC5EbPGMKJzDqH8. That CTO session resumed at 03:04Z on SSOT
`main@b181066` (which contains CG#1948) and SessionStart printed:

```text
health=UNBOUND (package version 3.4.5 does not match expected 3.4.7 in /home/user/Cursor-Governance/.venv/bin/python; environment heal on /home/user/Cursor-Governance: healed; after heal: package version 3.4.5 does not match expected 3.4.7 ...)
```

The CTO observed that the cause is in its own workspace checkout: it is detached at `e40d943c`, whose `pyproject.toml` pins
`l9-graphite-memory==3.4.5`, while `origin/main` pins 3.4.7. This session did not observe the case; it is recorded as relayed
evidence and classified from the code.

Classification (rules/95):

- **The UNBOUND is correct, fail-closed.** The expected version comes from the manifest beside the imported `runtime_binding`
  (`ops/memory/runtime_binding.py:53-54`, `DEFAULT_MANIFEST_PATH = _REPO_ROOT / "ops/config/memory-binding.json"`). The hook
  imports `ops.memory` from the SSOT first (`environment/agents/adapters/claude-code/memory/memory_bridge.py:49`), so the contract is
  the SSOT's 3.4.7. A 3.4.5 runtime does not satisfy it. Reading the pin from the stale workspace instead would bind memory to a
  release the governance tree no longer supports.
- **Product defect, introduced by CG#1948: the heal cannot converge.** The heal's premise is a sync "against the lock that produced
  the manifest" (`ops/memory/environment_heal.py:4-9`). CG#1948's `_venv_governance_root` (`ops/memory/runtime_binding.py:516-533`)
  gives a root to *any* governance checkout's `.venv`, including a checkout whose `uv.lock` pins a different version. That makes the
  candidate healable (`:651`), and the heal (`:749`) runs `ensure_uv_environment.sh <workspace> apply`. That syncs the workspace
  venv back to its own 3.4.5 lock: reported `healed`, then still 3.4.5, inside the SessionStart budget. Before CG#1948 a pinned
  candidate was never healed, so this extra non-converging sync is new. Its effect is wasted SessionStart time and a resync of
  the consumer venv to its own lock; the verdict itself stays correct. Raised as a CTO-QUESTION, not fixed here.
- **Upstream cause: the stale pin.** `L9_MEMORY_INTERPRETER` names the workspace venv, not `$HOME/.cursor-governance/.venv`. As
  traced in the MEM-PROBE-ORDER lane spec, the value comes from the per-workspace `settings.local.json`
  (`environment/agents/adapters/claude-code/overlay_hosted_settings_env.py:93`). `bind_memory_interpreter.sh:24-35` re-proves a
  prior pin first and keeps it while it proves, and `memory_prefetch.py` reads the session env in parallel with that rebind. Why
  that container held the workspace pin is **UNKNOWN** from here (its files are not in this container).

Effect on the rows and issues: this case reproduces the #1938 / #1922 failure mode (a stale workspace pin gives UNBOUND) on main
`b181066`. F0 resumed stays PASS for *this* container's observation, but it does not generalize to a container whose workspace
checkout is behind the pin. None of #1938, #1932, #1922 or #1909 is closed.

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

### Publish (P5 queue half) — 2026-12-11T02:53:09.423Z–02:54:20.012Z

- Path: lane worktree, `git rev-parse HEAD` = `952457c1c7c3e939766cd0f484301ba10492449f`, after
  `l4_local.py begin --contract-id MEM-LIFECYCLE-QUAL` and `authorize-release` (separate calls).
- Switch before: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES' || echo "switches unset before"` → `switches unset before`.
- Command (switch on for this one process tree only):

  ```bash
  strace -f -qq -e trace=write,sendto,sendmsg -s 4096 \
    -o "|grep -a -E 'auth0|quantumaipartners' > st_p6.txt" \
    env L9_MEMORY_PR_PUBLISH_WRITES=1 PR_REMEDIATE=0 make pr
  ```

- Exit: `0`. Switch after: the same `env | grep` → `switches unset after`. Every later publish of this PR runs plain
  `PR_REMEDIATE=0 make pr`.
- `make pr` tail: `Opened: https://github.com/Quantum-L9/Cursor-Governance/pull/1957`;
  `RESULT: PASS — PR open; lane published, owner remediates`;
  `pr publish memory: RELAYED (queued for the account Memory connector; the Stop hook will ask for it)`.
- Publish receipt `.l9/pr/pr-publish-memory.json`:

  ```json
  {"idempotency_key": "pr-publish:Quantum-L9/Cursor-Governance#1957@952457c1c7c3e939766cd0f484301ba10492449f",
   "kind": "pickup_context", "remediates": false, "returncode": 0, "schema": "l9.pr_publish_memory.v1", "status": "RELAYED",
   "summary_identity": {"compared": ["repo", "number", "head_sha", "head"], "mismatched": [], "usable": true, "verified": true},
   "timed_out": false, "written_at": "2026-12-11T02:54:19.857832+00:00"}
  ```

- Queued relay entry (lane worktree `.l9/memory/relay/outbox.jsonl`, mtime 02:54:19.80Z; `content` elided):

  ```json
  {"id": "1b82cf9dad0ac9d2", "operation": "write", "tool": "memory.write_agent", "surface": "pr-publish", "carrier": "hosted",
   "arguments": {"namespace": "cursor-governance", "memory_class": "episodic",
                 "tags": ["pr-publish", "agent:claude-code", "session_continuation", "carrier:hosted"],
                 "idempotency_key": "pr-publish:Quantum-L9/Cursor-Governance#1957@952457c1c7c3e939766cd0f484301ba10492449f",
                 "source_id": "pr-publish:Quantum-L9/Cursor-Governance#1957@952457c1c7c3e939766cd0f484301ba10492449f"},
   "reason": "batched until the session close (flushed at 15 min or 20 records)", "created_at": "2026-12-11T02:54:19.803552+00:00"}
  ```

  No relay outbox exists in the session workspace (`/home/user/Cursor-Governance/.l9/memory/relay/`) or in the governance clone
  (`/root/.cursor-governance/.l9/memory/relay/`). The record is held only in the lane worktree.
- Token observation: the filtered trace kept 42 lines, none a TLS ClientHello. That is 0 issuer and 0 memory-host sessions across
  the whole `make pr` process tree: the publish requested no token and sent nothing.
- **P5 queue half PASS** (§8.15 item 2), the same as runs 1–2.

### Flush (P5 second half) — prediction from main's code, before observing

CG#1946 moved `_relay_gate` ahead of the swarm-child skip
(`environment/agents/adapters/claude-code/hooks/memory_writeback.py:607` before `:608-612`), so a child's Stop hook now reaches
the flush path. Two existing conditions in `_relay_gate` still apply, unchanged by CG#1946:

1. It drains only when the PR-publish switch is on in the Stop hook's own process: `draining = writes_enabled()` and
   `if draining and relay.pending(root) and _flush_claimed(root)` (`memory_writeback.py:542-545`). The brief keeps the switch unset
   outside the one canary publish, and Claude Code starts the Stop hook with the session env, where it is unset.
2. Its roots are `_relay_roots(st.workspace_root())`: the session workspace roots plus the governance clone. The lane worktree
   that holds `1b82cf9dad0ac9d2` is not among them.

So the expected Stop-hook outcome is no drain and no token, with `skipped_swarm_child` recorded after `_relay_gate` returns. The
observation follows.

### Flush (P5 second half) — observed, 2026-12-11T02:55:33.615Z–02:55:33.722Z

- Process: the real Claude `Stop` hook at the end of the turn that published, run by Claude Code itself (not a canary invocation;
  nothing was set or rerun). `/root/.l9/claude/hook-timings.jsonl`: `memory_writeback.py` `Stop`, session `2f6400f8-…`, pid 13755,
  `elapsed_ms` 107, `exit` 0.
- Switch in the session env afterwards: `env | grep -E 'L9_MEMORY_(SESSION_END|PR_PUBLISH)_WRITES' || echo …` →
  `switches unset in session env`.
- Hook record `/home/user/Cursor-Governance/.l9/memory/receipts/2f6400f8-c996-5f98-8ade-b6d9b608e9df.writeback.json` (mtime
  02:55:33.72Z):
  `{"created_at": 1796957733.714969, "receipt_id": "2f6400f8-c996-5f98-8ade-b6d9b608e9df.writeback", "session_id": "", "status": "skipped_swarm_child"}`.
  Since CG#1946 this status is recorded *after* `_relay_gate` ran (`memory_writeback.py:607-612`), so the gate was reached. That is
  the change from run 2.
- Outbox after: unchanged. One entry, `1b82cf9dad0ac9d2`; file mtime still 02:54:19.80Z; no `hosted-flush.json` attempt marker in
  the lane worktree.
- Tokens: this natural hook was not traced. A 107 ms run with no flush marker and an unchanged outbox shows no drain was attempted.
  The 0-token claim rests on that, not on a trace.
- Hosted receipt id: none. Read-back: not possible; GAP (CNV-6) in any case.
- The record's 15-minute batch mark is 03:09:19Z, after this Stop. It does not change the outcome: condition 1 above
  (`draining = writes_enabled()`, `:542`) is false whatever the record's age. No later Stop was rerun or relied on.

### Verdicts

- **P5 queue half PASS** (above).
- **P5 flush FAIL**: the child Stop hook now reaches `_relay_gate` (CG#1946 works as written), but it does not drain. The switch is
  off in the Stop hook's environment (`memory_writeback.py:542-545`), and the record sits in the lane worktree outside
  `_relay_roots` (`:393-410`). The FAIL is reported as observed, not rerun under other inputs.
- **P6 FAIL (no hosted receipt)**: record `1b82cf9dad0ac9d2` stays queued in the lane worktree.
- The brief expected a drain "via CG#1946 instead of `skipped_swarm_child`". The code on main does not support that expectation for
  a lane publish under these switch rules. This is raised as a CTO-QUESTION naming `memory_writeback.py:542-545` and `:393-410`, not
  fixed in this lane.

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

Each issue got one comment carrying its rows and SHAs. None was closed: no row of this run directly proves that the issue's own
failure no longer reproduces on main.

| Issue | Claimed failure → row | Comment | State |
|---|---|---|---|
| #1938 `memory-interpreter-stale-after-pin` | Pinned stale workspace venv → operator-CLI `BINDING_FAILED` → F0 (interpreter choice) | [#issuecomment-7608134520](https://github.com/Quantum-L9/Cursor-Governance/issues/1938#issuecomment-7608134520) | **open**: the CG#1948 heal of a stale pinned venv is proven only by unit tests; no live stale-pin session was observed on main |
| #1932 `fresh-container-memory-pin-race` | Fresh-container UNBOUND before session-deps → F0 fresh | [#issuecomment-7608134798](https://github.com/Quantum-L9/Cursor-Governance/issues/1932#issuecomment-7608134798) | **open**: F0 fresh is GAP |
| #1922 `memory-binding-workspace-pin-skew` | Workspace clone behind the pin → repair `BINDING_FAILED` → F0 / S7 | [#issuecomment-7608134995](https://github.com/Quantum-L9/Cursor-Governance/issues/1922#issuecomment-7608134995) | **open**: a heal syncs to the clone's own `uv.lock`, so a clone behind the pin stays behind; repair from such a clone not exercised |
| #1909 `memory-pin-drift-l17` | Governance venv 3.4.5 at SessionStart → F0 fresh (resume already OK) | [#issuecomment-7608135160](https://github.com/Quantum-L9/Cursor-Governance/issues/1909#issuecomment-7608135160) | **open**: F0 resumed PASS matches the issue's resume note; the first-start case is F0 fresh, GAP |
