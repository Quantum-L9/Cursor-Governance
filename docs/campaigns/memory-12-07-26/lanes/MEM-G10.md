## LANE MEM-G10 — automatic Memory READ hooks default-off (operator decision MEM3, master answer MEM8)

This lane introduces a repo-wide invariant: no automatic Memory retrieval runs by default.

Two automatic Memory reads are live by default in Cursor-Governance, contrary to MEM3 ("All automatic Memory I/O remains disabled until separately qualified and authorized"):
- R1: Cursor `beforeSubmitPrompt` plan prefetch. `ops/hooks/plan_memory_prefetch.py:79-83` `_enabled()` returns True unless `L9_PLAN_MEMORY_PREFETCH=0`. It is registered by `ops/hooks/hooks.json.template:38-40`.
- R2: Cursor `subagentStart` prefetch. `ops/hooks/lifecycle-subagent-start.sh:26` calls `ops/hooks/graphiti-prefetch.sh`, which gates only on `graphiti_enabled` (`ops/hooks/graphiti_common.sh:58-60`, default on). The envelope text at `ops/config/memory-hook-envelopes.json:35` already calls this caller "GATES-002 opt-in". The code disagrees with that text.

Required change:
1. `plan_memory_prefetch.py`: the plan prefetch runs only when `L9_PLAN_MEMORY_PREFETCH=1` is set explicitly. Unset, empty or any other value means off. Keep the existing memory-disabled check as well.
2. `graphiti-prefetch.sh`: the prefetch runs only when the documented GATES-002 opt-in is on, i.e. `L9_MEMORY_WRITE_GATES=1` (legacy alias `GRAPHITI_WRITE_GATES=1`), the same switch the write gate reads (rules/98; `ops/memory/session_state.py`). The write gate needs a child receipt only when gates are on, so gates-on behaviour is unchanged. Do NOT change `graphiti_common.sh` `graphiti_enabled`: it also gates `graphiti-session-end.sh` and `session_start_memory_orchestrator.sh`, which are hook-lane WRITE/health paths the operator has not ruled on (MEM8 writes stay unchanged).
3. `memory-hook-envelopes.json`: correct the `cursor-session-start` caller text so it states both opt-ins exactly as the code now enforces them. Change no operation, class or bound.
4. Tests: extend `tests/ops/hooks/test_plan_memory_prefetch.py` (default unset means no call; explicit 1 means a call) and `tests/ops/hooks/test_subagent_prefetch_close.py` (gates off means no compile is invoked; gates on means unchanged behaviour). Never weaken an existing assertion. Update an assertion that encoded default-on only where it encodes the retired default, and say so in the PR.
5. Commit the lane spec (this lane section, verbatim) at `docs/campaigns/memory-12-07-26/lanes/MEM-G10.md`.
