# MERGE-INSTRUCTION-PARSE — operator merge lists bind every named PR, or say which they could not

Campaign `ci-core-analyze-01`, CTO message `[M-111]`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Priority P0, fix-first.

## Defect (Foundation finding)

`ops/autonomy/operator_merge_instruction.py` `parse_prompt` recorded nothing, or
only the first PR, for merge lists phrased as:

- `Batch 1: Immediately eligible: #335, #308, …`
- `merge Quantum-L9/.github PRs #a, #b`
- a repository named before the list (`In owner/repo: merge #a, #b`)

It also stopped after the first number of a space-separated list
(`merge #12 #14 #15`), and in `owner/repo#101, #102` it bound `#102` to the
workspace repository instead of `owner/repo`. Witness: instruction
`ab35c70316d11dc4` captured only "Merge #335 first." from an 18-PR operator
message; the other 17 were refused `MERGE_REPOSITORY_EXCLUDED`. Lines naming PRs
that were not read as instructions left no note, so the hook was silent.

## Fix

1. Parse the list forms. Comma- or space-separated `#N` lists after a merge verb
   (on the same line, or on the lines after a merge line ending in a colon) or
   after a batch/eligible header. A repository stated once applies to the list:
   before it (`In owner/repo:`, `owner/repo —`, `For owner/repo,`, a
   `Repository: owner/repo` line) or as its lead (`owner/repo PRs #a, #b`).
   `owner/repo#N` and full PR URLs carry their own repository, and a bare `#N`
   after one in the same list inherits it.
2. Unbound PRs are reported. When a prompt carries merge intent, every PR
   reference in the operator's own text that no instruction bound is listed by
   number in the notes the hook shows ("named but not bound: #400, #401").
   Nothing is recorded silently or partially without saying so.
3. No widening of authority. Every recorded PR is named explicitly in the
   operator's text. A batch header records only when the same prompt directs a
   merge and cancels nothing. A header that says blocked, hold, skip,
   not/ineligible, excluded, defer, wait or do-not records nothing; its numbers
   are reported as unbound. A space-separated continuation needs its `#`, and
   "all open" is never expanded into numbers. The existing rules stand: the
   `.github` queue-only rule, the merge-intent verbs, questions, negations,
   presented material, relay markers, and the §6.2.14 cohort path, which this
   lane leaves unchanged (see Decisions).

## Acceptance criteria (failing-first tests)

`tests/ops/autonomy/test_operator_merge_instruction_lists.py`:

- a representative 18-PR batch message in the witness's shape records all 18;
- each phrasing above, and the repository named before the list;
- named-but-unbound PRs are reported by number;
- text naming no PR records no PR;
- "all open PRs" is never expanded into PR numbers.

Required CI green.

## Decisions (lane-local)

- **Cohorts are law, not a list.** The brief's "'all open PRs' records nothing"
  conflicts with CANONICAL_LAW §6.2.14, which records an open-PR cohort for
  "merge all open PRs" (repository from the prompt or workspace), snapshotted at
  record time. Existing tests pin it. This lane never turns "all open" into PR
  numbers and adds no new inference. Removing or narrowing the cohort itself is a
  law amendment, raised as a CTO-QUESTION.
- **Batch headers are gated on the prompt's own direction.** A line such as
  `Batch 2: Eligible after #335 lands: #321, …` authorizes its list only when the
  same prompt carries an affirmative merge instruction directed at the agent and
  no cancellation. PR numbers inside the header itself (the `#335` in "after #335
  lands") are conditions, not targets.
- **Ordering phrases are not recorded as conditions.** "after #335 lands" is
  sequencing for the merge train; the merge path's readiness board still gates
  each PR at its live head.

## Remediation (PROTO-SWARM item 2, campaign FACTORY-RELIABILITY-01)

Brief-SHA256: 9093562850e8 (prefix). "Batch merge lists must never be partially
parsed silently; every named PR binds or the whole instruction is refused with the
unparsed token named." A directed list (a merge verb's object, the lines after
"Merge these:", or a directed batch line) whose run is cut short by an entry that
is not a pull-request reference (`merge #12, #14, 1x5, #15`, `- #5x2`,
`Batch 1: eligible: #335, #3o8`) now records no authorization from the prompt,
and the notes name the entry. Revocations stand. A withheld or undirected batch
line is unchanged (reported, never refused). Tests:
`tests/ops/autonomy/test_operator_merge_instruction_list_refusal.py`.
