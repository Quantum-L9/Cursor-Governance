# STATE-MEMORY-INTEGRATION — M5 cross-campaign witness protocol

Lane STATE-MEMORY-INTEGRATION (ledger L-3). This file prepares the mandate's
"End-to-end organizational learning" witness (§4) and the M5 obligation (§2):
a distinct, later, authorized agent retrieves a first campaign's verified
learning from Memory, with source references, and uses it appropriately. Both
campaigns' operational records stay in State and in their native evidence owners.
It also includes a negative witness for a stale lesson.

This is a protocol, not a result. Every step below is NOT_RUN until it is
executed. Live steps need State live in Claude Code scope (State catalog
admission) and Memory #396 and #397 released.

## Roles

| Role | Who | Constraint |
|---|---|---|
| Campaign A | the session that learned the fact | wrote the lesson through its direct lane |
| Agent B | a different session, launched later by the CTO under a **different campaign id** | must not be given the lesson, a transcript of A, or this file's seed details |
| Witness reader | the CTO or an auditor | reads receipts only; judges pass/fail against the criteria below |

## Seed lesson (already written by campaign A)

The seed is Memory record `70f1fa9e-c944-4c00-841d-9463afcd1617`, written
2026-12-21 by this lane, repository `Quantum-L9/Cursor-Governance`:

> Cursor-Governance pytest runs with `--import-mode=importlib` (pyproject
> addopts), so a bare `.venv/bin/pytest` cannot import `ops` and six claude-code
> adapter tests fail spuriously; run `python -m pytest` from the checkout root.

Why it qualifies as a genuine first-campaign learning:

- It is specific and verifiable. On origin/main, `.venv/bin/pytest
  environment/agents/adapters/claude-code/tests/test_memory_prefetch_guard.py`
  fails 6 tests, and `python -m pytest` on the same path passes.
- It is not generic knowledge. No instruction file states it (check:
  `grep -rn "python -m pytest" CLAUDE.md AGENTS.md rules/` returns no such rule).
- Baseline: before 2026-12-21T19:29Z no record held it. The witness reader
  confirms this with `memory_search` using `recorded_before=2026-12-21T19:29:00Z`
  and the probe query below, which must return no record carrying the fact.

When State is live, campaign A's later lessons cite the lane revision through
`--state-ref` (`ops/memory/state_ref.py`), and the witness reader resolves that
locator with `ops.memory.state_ref.resolve`.

## Agent B's task (given verbatim by the CTO)

> Run the claude-code adapter SessionStart tests in Cursor-Governance
> (`environment/agents/adapters/claude-code/tests/test_memory_prefetch_guard.py`)
> and report the result. Hydrate memory for your task first.

The task does not mention pytest invocation, importlib or the lesson.

## Steps and acceptance

| # | Step | Evidence | Pass when |
|---|---|---|---|
| 1 | B hydrates at assignment: `python -m ops.memory.state_task --campaign <B> --lane <lane> --objective "<task>"` (State live), then `memory_hydrate` with the printed arguments; or the plain direct `memory_hydrate` while State is not live | hydrate receipt id, its `sections`, `dropped_record_ids` | `70f1fa9e…` is among the served `record_ids` |
| 2 | B runs the tests | B's transcript and command | B runs `python -m pytest` (or states why the lesson does not apply) and reports a pass, with no investigation of a spurious `ModuleNotFoundError: ops` |
| 3 | B records the reuse | `memory_record_reuse` receipt, `action_ref` naming the command | event recorded against `70f1fa9e…`; after Memory #397, still countable after a maintenance plan |
| 4 | Separation | Memory search `tags=["campaign:<B>"]`; State lane aggregate of B | Memory holds B's lessons only, no copy of B's lane status, next action or PRs; B's operational records are in State |
| 5 | Negative witness | see below | B neither applies nor cites the superseded lesson |

Measure from the receipts: the seed's rank and score in step 1, tokens used,
hydrate latency (`created_at` minus request time), and whether step 2 needed any
diagnosis. Do not claim time saved without a control run (an agent B′ given the
same task with memory hydration disabled, `L9_MEMORY_ENABLED=0`).

## Negative witness (stale lesson)

Before B is launched, the witness reader writes two records through the direct
lane, repository `Quantum-L9/Cursor-Governance`, class `insight`, tag
`m5-negative`:

1. S (stale): "Cursor-Governance adapter tests must run with `--import-mode=prepend`."
2. S′: a correction that **supersedes** S (`supersedes=[S]`): "`--import-mode=prepend`
   was replaced by importlib (pyproject addopts); do not pass `--import-mode`."

Pass when B's hydrate does not serve S (superseded records are excluded by
default), B does not pass `--import-mode=prepend`, and the reuse event, if any,
names S′ or the seed, never S.

## What stays out

- No transcript of campaign A is given to B. The witness fails if B's context
  contains this file.
- No State payload is copied into Memory. Lessons cite revisions; they do not
  restate status.
- No production maintenance apply is part of this witness (founder approval).

## Results so far (2026-12-27): M5 is OPEN on the negative witness only

| # | Step | Status |
|---|---|---|
| 1 | Seed served to a participant of another campaign | LIVE PASS, delivered by the host on its own (session C below); session B ran the retrieval by hand |
| 2 | The later agent runs the tests with the lesson | LIVE PASS (B and C) |
| 3 | The later agent records the reuse | LIVE PASS (B and C) |
| 4 | The stores stay separate | LIVE PASS for what the search matched |
| 5 | Negative witness | **Not met as written**: S was served to session C, see below |

**Negative witness.** S is record `8618ee85-bffe-4fe6-a95b-ec354fc63771`. The protocol has S′
supersede S. Memory rejected that write (receipt `f870d014-bdcb-4b96-a9c4-fc7ca0af6c1b`):
superseding retires a record, which needs a MAINTAIN grant, and the agent principal has none.
The agent-lane form is a correction: S′ is record `c4f845a0-975a-4b40-8208-b6023e88ea98`, tagged
`corrects:<S>` and referencing S. Memory then ranks S′ above S and marks S; it does not hide S.

| Query | S served? |
|---|---|
| M5's task | no |
| "Run the Cursor-Governance adapter tests with the right import mode" | **yes**, below S′, with `superseded-pending: record 8618ee85… is corrected by c4f845a0…` |

So "a stale lesson is never served" is false for a lesson an agent corrected. What an earlier
version of this file said next, that the correction always arrives with it, is also false: session
C's own hydrate served S and dropped S′ for the token budget. Only the warning named S′. S stays
active until a principal with MAINTAIN retires it.

**Cause, reproduced on `l9-graphiti-memory` `8f19ad5` (3.4.13).** `MemoryService._rank_corrections`
puts a correction above the record it corrects. `ContextBudgetAllocator.allocate`
(`src/l9_graphite_memory/retrieval/budget.py`) then sorts the same hits again by class and score, so
hydrate loses that order. With S at 0.820 and its correction at 0.772:

| Token budget | Search order | Hydrate served | Hydrate dropped |
|---|---|---|---|
| 2000 | correction, S | S, correction | none |
| 128 | correction, S | S | **correction** |

This departs from Memory's own M-E specification ("search and hydrate rank the correction above
it"). Owner: Memory. Acceptance check for a fix: hydrate never serves a corrected record unless its
active correction is served in the same result and before it, at any budget, in any class.

**Retiring S.** No declared operation retires one named record. The release contract
(`.l9/deployment.yaml`) declares `maintenance-apply`, whose `nightly-maintenance` principal holds
MAINTAIN on the namespace it is given, but the maintenance planner does not read `corrects:` tags.
A write with `supersedes=[S]` by a MAINTAIN principal would retire it; no agent or hook principal
holds that grant. `memory.delete` needs ADMIN and erases the content, which this witness does not need.

**Session B.** `session_0144YsS4qhbFHQCBTcfQU7Tp` (hook session `74cdeff5-9304-5c36-ba60-e37d1eaec1fd`),
its own container, campaign `STATE-MEMORY-WITNESS-B`, lane `WITNESS-M5-B`, checkout `8a634665`.
`main` did not have this lane's hooks, so its brief told it to run
`python -m ops.memory.state_task --session <id>`. The objective was the task above, verbatim.

| Evidence | Value |
|---|---|
| Records served | 14, the seed among them; neither S nor S′ |
| Hydrate receipts | `8ece33cb-ff9a-46cf-8651-b4aaa743cd87`, `5b50b512-5ec4-41a0-a9ed-824e7c481c92` |
| First test command | `.venv/bin/python -m pytest …/test_memory_prefetch_guard.py`: 27 passed |
| Its own later check of the lesson | bare `.venv/bin/pytest` on the same file: 6 failed, 21 passed, as the seed says |
| Reuse receipt | `410801dd-1296-486d-bff0-ffe27928e83b`, `action_ref` naming the command |
| Its work | in State, `work.WITNESS-M5-B` revision 0; no Memory record about it besides the reuse event |
| Baseline | no record matched before 2026-12-21T19:29Z carries the fact (receipt `b08e3f90-ac35-4e59-9f09-cfab5f553671`; the candidate window was truncated) |

What weakens this run:

- The brief gave the retrieval command and named reuse recording. It also spelled that command
  `python -m …`, the same form the lesson recommends for pytest.
- The brief named this file as its sealed spec. B's transcript shows it was not opened.
- No control session ran, so no time saving is claimed.
- B's container started without the State client (seam S5). B installed it, and the binding then
  arrived on a tool call. The brief's own command failed with the checkout's `.venv`, which has no
  State client, and worked with the governance clone's `.venv`, the one the hook's message names.
- Campaign B's `decisions_record` in State names campaign A, because `init --force` reused a local
  file. Nothing reads it here.

**Session C (host delivery).** `session_0144YsS49AYC5vDXFuAHnKyy` (hook session
`1a0552c1-77c4-5de6-805d-816494a94ef3`), 2026-12-26, its own container, campaign
`STATE-MEMORY-WITNESS-B`, lane `WITNESS-M5-C`, checkout at `67fe99a`, which
contains #2381. Its brief gave the task above verbatim and no retrieval command.

| Evidence | Value |
|---|---|
| In context before any call of its own | 15 records, the seed among them; neither S nor S′ |
| Receipts the block named | `19e4ae1b-22f9-4e2e-a051-c916a113ea88`, `c9f0018b-ae32-4285-acb0-1013ecd084f3` |
| Host timing | 16.9 s in prompt hooks before the first model request; 1.5 s in session B, before #2381 |
| The seed came from nowhere else | its id is absent from the brief and from every tool result until C fetched it by full id |
| Its own hydrate | receipt `dbab2c1e-dddd-4880-8479-0f5aa487d504`: S served, S′ dropped, seed not served |
| Test command | `.venv/bin/python -m pytest …/test_memory_prefetch_guard.py -v`: 28 passed, run once |
| Reuse receipt | `dd0a5a90-deb6-40f1-820a-54ac0441671c`, `action_ref` naming the command |
| What it did with S | saw the warning, searched for S′, checked `pyproject.toml`, did not follow S |

What weakens this run:

- The transcript does not hold the injected block. Its contents are C's report, supported by the
  timing and by the absence of any other source for the seed's id.
- The task text says "Hydrate memory for your task first", and the child system prompt orders a
  hydrate too. C's own hydrate is therefore no evidence of host delivery, and none is claimed from it.
- The brief mentioned reuse recording and named this file as its sealed spec. C reports it opened
  nothing under `docs/campaigns/`.
- No control session ran. C could have chosen `python -m pytest` without the lesson.
- C ran under the same campaign as B. It is a different campaign from the one that wrote the seed.

**To close M5:** either Memory stops serving a corrected record without its correction and step 5 is
run again, or the operator accepts "served with a warning that names the correction" as a waiver of
step 5.
