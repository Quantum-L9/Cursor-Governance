# CTO ASSIGN MEM-G11 to pool slot P4 (MEM-CG-B) — automatic hook-lane Memory WRITES default-off, §8.18, and a qualification plan

Operator decision MEM16 (2026-12-08, relayed by the master and recorded): "Automatic SessionEnd and PR-publish Memory writes default OFF until independently qualified and explicitly authorized. Preserve manual authorized writes, existing durable records and unsettled delivery obligations (do not drop the relay queue). Accelerate qualification; don't abandon continuous intelligence. One lane: default-off switches for both hook-lane writes, plus the CANONICAL_LAW §8 amendment the change requires (append-only, cites this operator decision), plus a qualification plan: what evidence would authorize turning each back on."

The CG CTO acked these paths ("ACK MEM-G11: clear", 2026-12-08 03:30Z). Hook registration (`settings.template.json`, `hooks.json.template`) is NOT touched; the switches live inside the hook scripts.

## WORK
1. Enumerate first, then report: list every AUTOMATIC hook-lane Memory write on Cursor-Governance main, with file:line, the operation (close / ingest_candidate / distill / write / relay drain) and the trigger. Known so far:
   - Claude SessionEnd `environment/agents/adapters/claude-code/hooks/session_end_close.py` → `close_session`.
   - PR publish `ops/hooks/pr_publish_memory_write.py`.
   - Cursor sessionEnd `ops/hooks/graphiti-session-end.sh`.
   Also check the post-publish Stop hook `memory_writeback.py` and whatever calls `ControlPlaneClient` drain (`ops/memory/control_plane_client.py:469` → `hosted_hook_transport.drain`). If any automatic write lives in a file NOT in the WRITE PATHS below, write a CTO-QUESTION naming the file and line. Do not edit it, and keep working on the rest.
2. Switches, default OFF, read in the hook script before any Memory I/O:
   - `L9_MEMORY_SESSION_END_WRITES=1` enables the SessionEnd writes (Claude `session_end_close.py` and Cursor `graphiti-session-end.sh`).
   - `L9_MEMORY_PR_PUBLISH_WRITES=1` enables the PR-publish write.
   - Unset, empty or any other value means off.
   - When off: no Memory call of any kind, and a one-line stderr note naming the switch.
   - Local non-Memory work that already happens in these hooks (for example `session_end_preserve` git refs) is unchanged.
   - The relay queue is neither drained nor deleted while off: owed entries stay owed (unsettled delivery obligations preserved).
   - Manual paths (`python -m ops.memory.cli`, the agent lane `memory.write_agent`, `/end-session` repair) are untouched.
3. CANONICAL_LAW.md: append ONE dated section `## 8.18 Automatic hook-lane Memory writes default off (2026-12-08)`. It cites operator decision MEM16 and states:
   - the two switches and their defaults;
   - what is preserved (manual writes, durable records, the relay queue);
   - that it amends the parts of §8.6/§8.12/§8.15 that describe these hook writes as running by default (cite each line);
   - that SessionStart stays health-only (§8.9) and automatic reads are already default-off (CG#1621).
   It is append-only: no existing line in CANONICAL_LAW.md changes (root-file protection, AGENTS.md §14).
4. Qualification plan: `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md`. For each switch, list the independent evidence that would justify turning it back on:
   - delivery truthfulness (settle-by-allowlist, CG#1630);
   - namespace bounds (MEM-G5);
   - supersession chain (ADR-109);
   - token-quota behaviour (§8.15);
   - a live canary receipt on the hosted service;
   - the authorizing record required (operator).
   No switch is turned on in this lane.
5. Tests: extend `environment/agents/adapters/claude-code/tests/test_session_end_close.py` and `tests/ops/hooks/test_pr_publish_memory_write.py`, plus a test for the Cursor shell script if an existing harness covers it. They prove:
   - default → no Memory call;
   - switch=1 → behaviour unchanged from main;
   - the relay queue file is untouched while off.
   Update an existing assertion only where it encoded the retired default, and say so in the PR body.
6. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G11.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G11.md`
- `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md`
- `environment/agents/adapters/claude-code/hooks/session_end_close.py`
- `environment/agents/adapters/claude-code/tests/test_session_end_close.py`
- `ops/hooks/pr_publish_memory_write.py`
- `tests/ops/hooks/test_pr_publish_memory_write.py`
- `ops/hooks/graphiti-session-end.sh`
- `CANONICAL_LAW.md` (one appended section only)

## NON-GOALS
- No change to hook registration, envelopes, `ops/memory/*.py`, grants, namespaces or the hosted service. No relay-queue deletion. No switch turned on. No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the owning tests and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G11.md`
- With the switches unset, SessionEnd (Claude and Cursor) and PR-publish make no Memory call, and with each switch set to 1 behaviour equals main, proven by tests.
- The relay queue is neither drained nor deleted while writes are off, proven by a test.
- CANONICAL_LAW.md gains exactly one appended §8.18 that cites MEM16, and no existing line of the file changes.
- The qualification plan lists, for each switch, the evidence and the authorizing record required to turn it on.
- The PR body lists every automatic hook-lane write found in step 1 with file:line, and the PR diff touches only the WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main (fetch fresh). Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge. You still own CG#1629 until it merges.

## OPERATOR DECISIONS (binding)
Your launch brief's decision block still binds, plus MEM11–MEM17 since then. MEM16 is quoted above. MEM8 and MEM3: automatic Memory I/O stays disabled until qualified and authorized.
