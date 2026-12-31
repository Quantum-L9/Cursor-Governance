# Lane CG-CURRENTNESS-CONSUMERS: the graph's readers say how current each fact is

Campaign: L9-DOMAIN-OPERATIONALIZATION-01. Assigned by the CTO, session_01X2K62GfAezbcF68WRQL2Li, on 2026-12-31.

Brief-SHA256: 74aa6b6f40262da4361487b751c7a0d3fd0680ec98ad2e6101646f5c0bc4a953

The CTO supplied this digest with the brief.

## Objective

Make this repository's readers of L9's graph say for every fact whether it is confirmed, observed earlier but
unconfirmed, or retired on evidence. A fact that an observation leaves out is never presented as removed.

## Acceptance criteria

- AC-1: `ask` and `dependents` show the status of every row and list retired ones apart, with the observation that
  authorized the retirement. A cut list of facts or of retired rows is shown as cut.
- AC-2: an answer without `fact_status` (l9-ops 0.8.0) is shown as "status not known".
- AC-3: no output says that an unconfirmed fact ended. `no_longer_stated` is renamed and its readers are moved.
- AC-4: `verify` still checks that this run's providers arrived. One that comes back unconfirmed or retired is a defect.
- AC-5: this spec says what `feed` must keep between runs, who keeps it and what is lost without it.
- AC-6: the tests use answers in both shapes, and fail on main where the behaviour changes.

## The contract

The contract is CEG's: "Fact status contract v1" in Cognitive.Engine.Graphs, pinned at commit
`b86f8b6dacb71304a0d737bfec92ed1bfb7e8580`,
`docs/campaigns/l9-domain-operationalization-01-12-26-26/lanes/CEG-PACK-CURRENTNESS.md`.

## What changes

`ops/autonomy/topology_ceg.py`:

| Command | Before | Now |
|---|---|---|
| `ask`, `dependents` | no status | each row has `fact_status`, and `facts` with `facts_truncated` when CEG sends them; `status_means` explains each status shown |
| `ask`, `dependents` | no retired rows | `retired` with the withdrawal of each fact, and `retired_possibly_cut_off`; both null when CEG sends no such list |
| `ask` | `limits` warns that a repository may have stopped providing | the same for an answer without status; with statuses it says that a status is what the packets state |
| `ask` | a score that CEG does not know is printed as 0.0 | printed as null, read from `dimension_known` |
| `dependents` | group `no_longer_stated` | group `unconfirmed` |
| `dependents` | only retired references would read as nothing observed | `OK`, with the retired list |
| `verify` | `missing`, `not_in_this_run` | also `unconfirmed` and `retired` (both give `INCOMPLETE`) and `status_not_known`, a count that fails nothing |
| `feed` | `missing` | also the counts `not_confirmed` and `status_not_known` |

Decisions taken in this lane:

- A row that carries status `retired` among the candidates is moved to `retired`. It is never offered.
- An answer that breaks the contract is no answer (`CEG_UNAVAILABLE`, "malformed answer"): an unknown status, a missing
  `truncated`, one candidate both offered and retired, a retirement that names no observation, or a status that the
  row's own whole list of facts contradicts (audit finding F-2502-1).
- Which fact decides: the best one. For `dependents` it is `DECLARED_IN`, and a reference is retired as a whole or not
  at all. A cut list of facts is not judged, because the deciding fact may be missing from it.
- `status_means` explains every status that a row or one of its facts shows (audit finding F-2502-2).
- A fact is rebuilt from its named fields, and each must be a plain value: text, or a whole number for
  `withdrawn.version`. An answer with anything else is malformed. So is a reference, live or retired, whose own field or
  whose facts name another repository than the one asked. Both come from the audit of L9-Ops-MCP #69 (F-69-1, F-69-2).
- A row and the answer are rebuilt from named fields too, and each value is checked: a number, a flag, or one word (an id,
  a code or a time). Only `source_path` may hold a space. Any other field is dropped, and a row that CEG marks as not
  eligible is malformed. This comes from the audit of L9-Ops-MCP #69 (F-69-3).
- `fact_status_gaps` is shown as CEG sends it: what CEG could not read, the list of retired candidates or a candidate's
  id. It is an empty list when CEG sends none.
- A measured `current_statement` of 0 makes a reference `unconfirmed` with or without `fact_status`. A 1 without
  `fact_status` is `not_known`, never `confirmed`.
- `current_statement` is read only when it is there (pack 0.10.0 no longer sends it). A reference with neither it nor a
  `fact_status` is `not_known`, never `confirmed`, and the other rows stay (audit finding F-2502-4).
- A row that CEG names in `fact_status_gaps` also has `status_gap`, which says that its status could not be read.
- When the score and the status disagree, the weaker of the two is shown. The answer is not refused for it.
- `verify` compares repository names, as before. It does not compare single capabilities of a repository.

The only reader of the key `no_longer_stated` in this repository was this module and its test.
`skills/l9-code-analysis/references/dependency-analysis.md` explained the output and now explains the statuses. The
SessionStart text, `AGENTS.md` and rule 97 name the commands but none of the changed words, so they stay.

## `planner_ceg.py` is unchanged

It prints counts of `strategic_frontier` per Plan node. One of them, `capability_support`, rests on observed facts: it
counts every capability ever observed at the repositories a node relies on, confirmed or not. The program and
`commands/planner.md` call these "observed capabilities", which stays true, and its `claim` says that they are graph
counts and prove no readiness. It names no provider and no time. Its word `CURRENT` compares the projected Plan with the
verified Plan, not a repository fact. A score of 0 is already read as "not recorded". It claims nothing about
currentness, so there is nothing to correct. If CEG later limits that count to confirmed capabilities, this text and
`commands/planner.md` should say so.

## What `feed` must keep between runs

The lowering tool can compare two runs only when it gets the earlier run's output directory (`--previous`). `feed` calls
it without one and keeps nothing, so today no withdrawal of any kind can come from it.

- **What:** `manifest.jsonl` and `batches.jsonl` of the last run that was sent live and passed `verify`. A run that was
  only lowered, stopped or failed `verify` must not replace it: the graph does not hold it.
- **Who:** the scheduled job that runs `feed`, because only it knows which run was applied. `feed` takes the directory
  and writes it. The files name repositories, files and lines, also of private repositories, so they belong in private
  storage of that job and never in a public log or artifact.
- **Without it:** nothing false is stated. Each fact that a later packet leaves out stays `unconfirmed`, without end,
  because no two runs can be compared and no retirement can be qualified. A lost copy costs the comparison across that
  gap; the next live run starts a new one.

This part is described, not built. It waits for the final options of the lowering tool.

## Evidence

- The tests in `tests/ops/autonomy/test_topology_ceg.py` use answers written from currentness contract v1 and from the
  0.8.0 shape. They are not captured from a live graph: no live call was made in this lane.
- The new tests fail on main where the behaviour changes, and pass here.

## Not in this lane

No hook, gate, role or launch file. No live feed, production sync or workflow dispatch. The hosted tool that offers the
same two reads is in another repository and is not changed here.
