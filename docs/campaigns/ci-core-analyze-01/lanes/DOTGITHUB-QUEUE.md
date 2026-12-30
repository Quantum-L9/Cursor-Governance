# DOTGITHUB-QUEUE — Quantum-L9/.github through the merge queue on the operator's instruction

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
CTO ASSIGN 2026-12-08 (P0), amended the same day.

## Operator words (relayed by the master, verbatim)

- "PRs to move into the merge queue now - merge que enabled for
  https://github.com/Quantum-L9/.github for faster merging - use the que do not
  merge these manually"
- "i said no agent can merge into https://github.com/Quantum-L9/.github without
  explicit instructions which im' giving don't tell me to merge them myself!"

## Rule

An agent puts a Quantum-L9/.github pull request into the merge queue ONLY on an
explicit operator instruction naming that repository and that pull request, and
ONLY through `stack_safe_merge.py --queue`. It never merges one directly (`--run`)
or through `--train`.

## Change

`ops/autonomy/stack_safe_merge.py`:

- `EXCLUDED_MERGE_REPOSITORIES` keeps `quantum-l9/.github`. The comment quotes the
  operator.
- `excluded_repository_refusal(repo, mode=, prs=)`, still decided before any
  GitHub call:
  - `--run` and `--train` into Quantum-L9/.github are always refused
    (`MERGE_REPOSITORY_EXCLUDED`, exit 6).
  - `--queue` is refused unless every queued pull request carries an operator
    instruction (`operator_instruction_for`).
- `operator_instruction_for(repo, pr)` accepts only an instruction the host prompt
  hook recorded (`operator_merge_instruction.find_instruction`). It must be live
  and unrevoked, read from the account's store (`account_store_path`, never
  `L9_OPERATOR_INSTRUCTION_FILE`), and carried by a human turn of its host
  transcript (`receipt_verdict`). A relayed or agent-written record does not count.
- Every other gate is unchanged: the queue-tip probe, the exact head, the required
  checks, and every other repository.

Other gates: `merge_gate.py` carries no `.github`-specific refusal; nothing else
refuses `.github` enqueue. No law, rule or skill text states that agents never
merge `.github`. The only other mention is the MERGE-PERM lane record, a past
lane's spec, which stays as history.

## Open: CTO-QUESTION Q1 (the recorder)

With `ops/config/merge-authority.json` at `"enforcement": "disabled"` (on main), the
host prompt hook records no merge instruction at all (`_capture_merge_from_payload`
returns early). Until that is answered, no `.github` instruction can be found, and
every `.github` enqueue fails closed. The recommended fix (A) is that the recorder
records instructions naming Quantum-L9/.github whatever the switch says.
Instructions are also visible only in the container of the session the operator
typed them in, so the master must run `--queue` itself.

## Tests

`tests/ops/autonomy/test_dotgithub_queue.py`:

- `.github` `--queue` with no instruction is refused.
- A recorded instruction for that pull request lets the enqueue through.
- An instruction for a different pull request is refused, and a mixed set is
  refused whole.
- A relayed instruction does not count.
- `--run` and `--train` stay refused even with an instruction.
- Other repositories are unchanged in every mode.
- An agent-named store via `L9_OPERATOR_INSTRUCTION_FILE` does not count.

`tests/ops/autonomy/test_merge_perm.py` (unchanged) still proves refusal before any
network call. The `test_stack_safe_merge_nonqueue_fixtures.py` golden pins the new
refusal text.

## CTO answer Q1 (A), 2026-12-08

While the merge-authority switch is disabled the host prompt recorder recorded no merge
instruction, so the `.github` queue gate could never find one and every enqueue failed closed.
The recorder (`ops/autonomy/operator_merge_instruction.py`) now records instructions for
`SWITCH_EXEMPT_REPOSITORIES` (`quantum-l9/.github`) whatever the switch says; every other
repository is still recorded nothing while disabled, and no merge note is emitted. The master
runs `stack_safe_merge.py --queue` itself, in the session where the operator typed the
instruction, because receipts live in that session's container.
Tests: `tests/ops/autonomy/test_dotgithub_queue.py` (`test_disabled_switch_*`).

## Superseded in part, 2026-12-30

Operator decision 2026-12-30: "Confirm .github merges autonomously through its queue without
personal approval." `--queue` into Quantum-L9/.github no longer needs an operator instruction
naming the pull request, and `operator_instruction_for` is removed. The rest stands: the
queue is the only route, and `--run` and `--train` stay refused. The recorder still records
`.github` instructions so that a recorded "do not merge #n" keeps stopping an enqueue.
