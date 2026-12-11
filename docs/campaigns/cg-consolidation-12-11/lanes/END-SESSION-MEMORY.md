# Lane END-SESSION-MEMORY — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Copy of the CTO lane spec
(`.l9/cto-mode/lanes/END-SESSION-MEMORY.md` in the CTO workspace).

## Spec

Operator, typed in the master session on 2026-12-11 (verbatim, relayed by master
M-DIR-CG-52): "EndSession should be a memory thing no more briefs it was built to be
that from the start just needs activating".

- End-session is memory. The SessionEnd close (close_session.py: ContinuationCapsuleV2 +
  memory.close) and the session_debt handoff content (handoff.json,
  governance-handoff.json) go to hosted memory as continuation and atomic records. No
  Markdown brief is required or written by default.
- Retire the brief obligations, append-only and citing the ruling: MODE.yaml /
  commands/lcto.md A1 "End-session writes three briefs" (01/02/03 under
  docs/roadmap/end-session-briefs); IDLE STAND-DOWN "publish their 2 end-session briefs";
  and every child, auditor and CTO prompt line requiring briefs. Replace each with
  "end-session writes the continuation and atomic memory records; stand-down = memory
  close + clean ARCHIVE-CHECK".
- Brief 3's CTO content (run_outcome, coordination_stalls, waste, protocol_gaps,
  ranked_changes) becomes atomic memory records (insight and decision), written by
  `session_debt.py handoff` through the existing ops.memory.agent_write builder. Never
  pass `supersedes`; use references. `--briefs-root` stays only as an explicit opt-in.
- The /end-session skill (skills/l9-end-session) writes to memory, not files.
- Tests cover: stand-down and end-session pass with zero brief files; the memory records
  are written (fake writer); the prompts render without the brief requirement. Existing
  session_debt, cto_mode and end-session tests stay green, and no auditor-authored test
  is edited.

Sequencing: governance/cto-mode/MODE.yaml and commands/lcto.md are also edited by lane
MEM-HYDRATE-AT-START. Don't touch MEM-ON's files (law, rules, memory switches,
envelopes, close_session.py next_action).

## Obligations retired

| File | Section | Was | Now |
|---|---|---|---|
| `governance/cto-mode/MODE.yaml` | `operating_protocol.invariants.idle_stand_down_then_fresh_relaunch` | publishes its 2 end-session briefs | writes the continuation and atomic memory records; stand-down = memory close + clean ARCHIVE-CHECK |
| `governance/cto-mode/MODE.yaml` | `operating_protocol.reporting_cto_system_prompt` IDLE STAND-DOWN | same | same, with the ruling quoted |
| `governance/cto-mode/MODE.yaml` | A1 (CP-1) in `operating_protocol` | third end-session brief, `--briefs-root` writes 01/02/03 | CTO findings become insight/decision records; `--briefs-root` opt-in |
| `governance/cto-mode/MODE.yaml` | new `invariants.end_session_is_memory` | — | dated record of the ruling and what it supersedes |
| `governance/lcto-pec-mode/MODE.yaml` | `end_session_briefs`; `sub_cto_system_prompt` IDLE STAND-DOWN | three briefs; publishes its 2 end-session briefs | memory records; stand-down = memory close + clean ARCHIVE-CHECK |
| `commands/lcto.md` | "End-session writes three briefs (A1)"; IDLE STAND-DOWN bullet | three briefs; 2 briefs | "End-session is memory (A1, amended 2026-12-11)" |
| `commands/lcto-pec.md` | End-session (CP-1) row; IDLE STAND-DOWN bullet | three briefs; 2 briefs | memory records |
| `commands/end-session.md` §3; `skills/l9-end-session/SKILL.md` core contract; `references/end-session-protocol.md` §3 | CTO three briefs | memory records via `memory.write_agent`; `--briefs-root` opt-in |

The child and auditor prompts carried no brief line. The operator quotes inside IDLE
STAND-DOWN and ARCHIVE ON STAND-DOWN stay verbatim: they are records of what was said,
and `test_cto_proto_persist.py` pins them.

## How the records reach memory

- The continuation (SessionEnd close) and both handoff files already reach hosted memory
  through their hooks (`session_end_close.py`, `memory_writeback.py`,
  `governance_handoff_writeback.py`).
- `session_debt.py handoff` now builds the atomic records with
  `ops.memory.agent_write.build` (l9.agent_memory_write.v2). In a CTO session that means
  the CTO findings, as insight records, with `ranked_changes` as decision records. In
  every session it means the structured handoff items (not_completed, blocked, decisions,
  human_actions). Records carry `references` (`--memory-reference`) and never
  `supersedes`.
- Writer: the default writer leaves the validated arguments in
  `.l9/memory/end-session-records.json` for the agent to pass to `memory.write_agent`.
  That is the agent lane, the lane for model-authored facts. No hook-lane envelope admits
  insight or decision records for a script, and envelopes are MEM-ON's file. A missing
  identity or namespace is reported NOT WRITTEN and does not fail the handoffs.
