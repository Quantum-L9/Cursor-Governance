# FR-NEW-REPARENT (P1) — an operator's reparent prompt clears CTO REPARENT

Campaign FACTORY-RELIABILITY-01 · CTO ANSWER to lane SWARM-LAUNCH (CTO session
`session_0144YsRzwidan5yND3hXgRHp`) · Brief-SHA256 prefix of the lane: `ca06137942b4`

## Defect (rule 42, Satisfiability)

`session_role.register_cto` reparents only with `--instruction-id` naming a live receipt in
the CANONICAL_LAW §6.2.13 store (`recorded_instruction`). The only writer, the host prompt
hook in `operator_merge_instruction.py`, records merge and decision prompts only. An operator
prompt such as "you report to the new master cto now" was never recorded, so
`REPARENT_NEEDS_OPERATOR_INSTRUCTION` could not clear. The CTO's own session showed this at
00:00Z. A related hole: any live **merge** receipt id satisfied the reparent check.

## Fix

- The hook records a `reparent` receipt (`KIND_REPARENT`, scope `cto_reparent`) for each
  sentence that instructs reporting to exactly one named master (`CTO REPARENT <session_…>`,
  `report(s) to <session_…>`). The receipt carries the hook's provenance and `reports_to`.
- Pasted, quoted and relayed text is stripped as for merge prompts. A question, a negation,
  a sentence naming no master, or one naming two is a note, never a receipt.
- `session_role.recorded_reparent(id, reports_to)` is now the only reader `register_cto`
  uses. It requires a live `reparent` receipt for that exact master, corroborated as a human
  turn of its session in the host transcript. A merge or decision receipt never reparents,
  and a reparent receipt is never merge authority.

## Bindings (CTO DIRECTIVE M-FR01-017)

`operator_merge_instruction.reparent_verdict`, used by `register_cto` through
`session_role.recorded_reparent`, binds a reparent three ways and spends it once:

| Binding | Refusal |
|---|---|
| Instruction: that exact receipt id, kind `reparent`, live, host-recorded | `NO_RECEIPT` |
| Destination: `reports_to` is the master the receipt names | `DESTINATION_MISMATCH` |
| Identity: typed in the reparenting session itself, as a human turn of its host transcript | `UNBOUND` |
| Once: `register_cto` consumes the receipt; a used one is refused, and repeating the prompt does not re-record it | `REPLAY` |

## Acceptance criteria

- An operator reparent prompt is recorded and clears the gate
  (`test_an_operator_reparent_prompt_is_recorded_and_clears_the_gate`).
- A relayed or agent-written reparent is still refused (`test_a_relayed_reparent_turn_is_refused`,
  `test_a_pasted_cross_session_reparent_is_not_recorded`, `test_an_agent_written_reparent_records_nothing`).
- A merge-only instruction never authorizes a reparent
  (`test_a_merge_only_instruction_never_authorizes_a_reparent`).
- A receipt moves only to the master it names (`test_a_reparent_receipt_moves_only_to_the_master_it_names`).
- A receipt typed in another session never moves this CTO (`test_a_receipt_typed_in_another_session_never_moves_this_cto`).
- A used receipt is a replay, and repeating the prompt does not launder it (`test_a_used_receipt_is_refused_as_a_replay`, `test_repeating_the_prompt_does_not_launder_a_used_receipt`).

## Decisions (lane-local)

- **D1 — the master must be named in the sentence.** "you report to the new master cto now"
  without a session id is a note ("names 0 master sessions"), not a receipt. A receipt that
  does not bind its target could move a sub-CTO to any master. The operator types
  `report to session_<id>`.
- **D2 — `test_session_role.py`'s reparent fixture restated.** It authorized a reparent with a
  merge instruction, the exact behaviour the CTO ruled out. It now records a real reparent
  receipt through the hook. Its assertions are unchanged.
- **D3 — separate PR from main.** The footprint (`operator_merge_instruction.py`,
  `session_role.py`) is disjoint from #1692/#1726/#1734.
