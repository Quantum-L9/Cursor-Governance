# CTO ASSIGN MEM-G12 to pool slot P4 (MEM-CG-B) — the four remaining automatic Memory writes default-off

Ruling MEM-Q8 applies operator decisions MEM3 ("All automatic Memory I/O remains disabled until separately qualified and authorized") and MEM16 ("Automatic SessionEnd and PR-publish Memory writes default OFF … Preserve manual authorized writes, existing durable records and unsettled delivery obligations (do not drop the relay queue)"). The CG CTO acked these paths ("ACK MEM-G12: clear", 2026-12-08 03:54Z).

You found these writes yourself. Re-verify each one at main:
- `environment/agents/adapters/claude-code/hooks/memory_writeback.py` around :727 — post-publish `close_session` from the Stop hook.
- the same file around :393 — the Stop-hook hosted relay `drain`.
- `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py` around :244 — the governance handoff write.
- `environment/agents/generated-data/adapters/ingest_memory_candidate.py` around :142 — the PE/SGD candidate ingest. This one is automatic when Program Execution runs it.

## WORK
1. Reuse the MEM-G11 switch names wherever the trigger matches, so no new switch is added without need:
   - post-publish close and the relay drain → `L9_MEMORY_PR_PUBLISH_WRITES=1`, because both are the publish-path write. Unset or any other value means off.
   - governance handoff write → `L9_MEMORY_SESSION_END_WRITES=1` if it runs on the session-end/Stop close path. Otherwise state which trigger it has, and use the closer of the two existing switches.
   - PE/SGD ingest → a third switch, `L9_MEMORY_PE_INGEST_WRITES=1`, only if neither existing switch fits its trigger. Justify the choice in the PR.
   Read the switches the same way CG#1634 does. If #1634 has merged, import its helper; if it has not, mirror its exact semantics and name the follow-up dedupe in the PR.
2. When a switch is off:
   - make no Memory call;
   - write a one-line stderr note naming the switch;
   - leave the relay queue untouched: no drain, no deletion, owed entries stay owed;
   - leave local non-Memory work unchanged.
   Manual paths (operator CLI, agent lane, `/end-session` repair) are untouched.
3. Tests in the existing modules: `environment/agents/adapters/claude-code/tests/test_memory_writeback_announcement.py` and/or `test_memory_writeback_multi_repo.py`, `test_governance_handoff_writeback.py`, and `environment/agents/generated-data/tests/test_ingest_memory_candidate.py`. Each proves default → no Memory call, switch=1 → unchanged from main, and the relay queue untouched while off. Update an existing assertion only where it encoded the retired default, and say so in the PR.
4. Append one bullet to the MEM-G11 qualification plan (`docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md`) covering these four writes and their switches. Do this only if CG#1634 has merged. Otherwise put the text in the PR body and say so.
5. Commit this lane text verbatim as the spec at `docs/campaigns/memory-12-07-26/lanes/MEM-G12.md`.

## WRITE PATHS
- `docs/campaigns/memory-12-07-26/lanes/MEM-G12.md`
- `environment/agents/adapters/claude-code/hooks/memory_writeback.py`
- `environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py`
- `environment/agents/generated-data/adapters/ingest_memory_candidate.py`
- `environment/agents/adapters/claude-code/tests/test_memory_writeback_announcement.py`
- `environment/agents/adapters/claude-code/tests/test_memory_writeback_multi_repo.py`
- `environment/agents/adapters/claude-code/tests/test_governance_handoff_writeback.py`
- `environment/agents/generated-data/tests/test_ingest_memory_candidate.py`
- `docs/campaigns/memory-12-07-26/memory-hook-write-qualification-plan.md` (one appended bullet, only after #1634 merges)

## NON-GOALS
- No hook registration, envelope, `ops/memory/*.py`, CANONICAL_LAW or grant change; §8.18 from #1634 already covers the policy. No relay-queue deletion. No switch turned on. No C1 action. Never a secret value.
- Do not run the full test suite (the gate refuses it). Run the owning tests and report the full suite as NOT RUN (gate).

## SPEC
- `docs/campaigns/memory-12-07-26/lanes/MEM-G12.md`
- With its switch unset, each of the four automatic writes makes no Memory call, and with the switch set to 1 behaviour equals main, proven by tests.
- The relay queue is neither drained nor deleted while the publish-path switch is off, proven by a test.
- Each write's switch choice is justified in the PR, and no new switch exists unless no existing one matches its trigger.
- The PR diff touches only the WRITE PATHS.

## PUBLISH
When done, publish without asking anyone: scoped commit, `python3 ops/autonomy/l4_local.py begin` and `authorize-release` as separate calls, then `PR_REMEDIATE=0 make pr`. Base: main (fetch fresh). Subscribe to the PR, repair CI at the root, resolve every thread, then write `CTO-STATUS: ready-to-merge <pr> <head>` and go idle. Never merge. You still own CG#1634 until it merges.

## OPERATOR DECISIONS (binding)
Your launch brief's decision block still binds, plus MEM11–MEM20. MEM3 and MEM16 are quoted above.
