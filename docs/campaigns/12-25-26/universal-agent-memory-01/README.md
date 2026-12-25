# L9-UNIVERSAL-AGENT-MEMORY-01

Every ordinary Claude Code session should use Memory before it works, and leave State that a
successor can resume from, with no agent mode, handoff file or instruction to do so.

The services and most of the mechanism already existed. The baseline session of 2026-12-25
showed the failures are at the consumer boundary in this repository.
[`register.yaml`](register.yaml) is the source for every gap, slice, receipt, witness and
residual; this page only says how to read it.

| Slice | Closes | Reuses |
|---|---|---|
| PR-1 reach the services | G2, G3, G10 | `ops/autonomy/session_state.py`, `session_state_hook.py` |
| PR-2 retrieve before work | G4, G5, G6, G7 (read) | `ops/hooks/plan_memory_prefetch.py`, `memory_prefetch.py` |
| PR-3 State worth resuming | G8, G11 | the admitted session aggregate, unchanged |
| PR-4 find the predecessor | G9 | `state.events`, claims, `ops/memory/state_ref.py` |
| PR-5 learning and measurement | G7 (write), G12 | `L9_MEMORY_STATE_SESSION_CLOSE`, `hook_timings.py` |

The campaign is done when the witnesses in the register are proven in real sessions, not when the
code merges.
