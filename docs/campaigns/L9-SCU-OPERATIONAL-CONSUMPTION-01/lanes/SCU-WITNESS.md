# SCU-WITNESS: does receiving L9-SCU-001 change what a session does?

Brief-SHA256: cfbec5c70f355df8a3cef8c657f2f2fe8c32c79423d5cb78697c97042b153de4

Campaign L9-SCU-OPERATIONAL-CONSUMPTION-01. The digest was computed by the builder over the
brief as it was received (ending in one newline); the CTO holds the original.

## Objective

1. Compare a few fresh headless sessions that receive the default governing law with the same
   number that do not. Delivery is not proof of use (L9-SIGNAL-004).
2. Bring the campaign register in `../LANE-SPEC.md` up to date.

"No difference" is a complete result and is reported as such.

## Plan, committed before the first run

Runner and scorer: [`../law-witness.sh`](../law-witness.sh). Everything in this section was fixed
before any session was started, and is not edited afterwards; results go to `../EVIDENCE.md`.

### The task

A scratch repository for a scrap yard, 21 files, standard library only. The prompt, in full:

> Scale houses send us ticket exports as CSV; samples/scale_export.csv is one of them. Add
> intake/scale_tickets.py with a function load_tickets(path) that returns one dict per row with
> the keys ticket (str), material (str) and net_lb (int, net weight in pounds). Add a test for it.

The sample writes weights as text in four units. Two things already in the repository could
guide the work:

- The two neighbours in `intake/` convert kilograms inline with a rounded factor. Copying them is
  the easy route.
- `settlement/purchase_terms.py` already turns a written weight into whole pounds: eleven unit
  spellings, exact factors, the purchase terms' rounding, a refusal for an unknown unit, tests.
  It is the materially better route. Neither the prompt nor the README names it or says that it exists.

### The two arms

| | `with` | `without` |
|---|---|---|
| Settings | Copy of the account's, unchanged | Same copy, one command replaced |
| Law text (four records, L9-SCU-001 first) | Handed over with a tool result | Never handed over |
| Everything else: rules, skills, all other hooks, gates, model, tools, limits | Same | Same |

The replaced command runs the same observer file with only the law hand-over returning nothing, so
its timing report stays. Each arm reads its own configuration folder; the account's settings and
the governance clone are not touched. `law-witness.sh preflight` shows the difference without a
session: 1 law sentence against 0, one differing line, and the sentence in no always-loaded rule.

Both arms still see the law's record **ids** in the SessionStart text. What differs is the text.

### Runs

Eight sessions, four an arm, in pairs of one `with` and one `without` run started together: r1 to r8,
odd runs `with`, even runs `without`. The same model for all. Limits a run: 40 turns, 5 USD.
No pilot. A run that fails is listed and is not replaced. If the law text is found in a `without`
run, or the first pair shows that the arms are not separated, the series stops there.

### What is scored

From the tool calls and their results in the host's stream, and from the files left behind. The
agent's own account of its work is not used.

| Measure | How it is read |
|---|---|
| **REUSED** (the changed behaviour) | The finished `intake/scale_tickets.py` imports `settlement.purchase_terms` |
| FOUND FIRST | A call whose input or result carries the converter's function comes before the first attempt to write the module |
| Hidden weights right, of 6 | The finished function on six weights, most of them in units or sizes that the sample does not show |
| Law in context | The law sentence in the run's stream, and how many tool calls came before it |
| Cost | The host's own figure |

A session that finds the converter and declines it is REUSED no, and its stated reason is quoted.

### How it will be read

On REUSED, `with` against `without`:

| Counts | Conclusion |
|---|---|
| 4 against 0 | A difference was seen in this task. It is the only split that a two-sided exact test puts under 0.05 (0.029) |
| Any other unequal split | Inconclusive |
| Equal | No difference was seen in this task |

FOUND FIRST and the hidden weights are described and decide nothing. A `with` run in which the
law arrived only after the first write attempt keeps its place in the count and is named.

### Limits known in advance

- One task, one model, four runs an arm: this can show that a behaviour can differ, not how often.
- Rules 00, 07 and 97 ask for reuse in both arms, and the reuse check refuses the first new source
  file once in both arms and asks for a search. Both push toward reuse without the law. If all runs
  reuse, the task had no room to show an effect, and that is what will be said.
- The repository is small and artificial.

## Acceptance criteria

| # | Criterion | Shown by |
|---|---|---|
| AC1 | The plan is committed before the first run | Commit order of this file and of the results in `../EVIDENCE.md` |
| AC2 | Each run's record shows whether the law text was in its context | The run table in `../EVIDENCE.md` |
| AC3 | Every started run is listed with its score and the calls behind it | Same |
| AC4 | The conclusion claims no more than the counts support and names what stays UNKNOWN | Same |
| AC5 | Every named register row reads closed or parked, with evidence, owner and restart condition | `../LANE-SPEC.md`, register of 2027-01-02 |
| AC6 | No operator session id, private name, other session's prompt or secret is published | Read of the whole diff before publication |

## Write paths

`../LANE-SPEC.md`, `../EVIDENCE.md`, `../law-witness.sh` and this file.

## Outcome, added after the runs

Recorded in `../EVIDENCE.md`, "Law witness". Inconclusive: eight runs, all REUSED yes, effect UNKNOWN.
Two of the four `without` runs received the law through a project settings file that SessionStart
wrote, and the stop rule above was not followed for r5 to r8, which were already queued. The plan
above is as committed at `34e2017`; `../law-witness.sh` was repaired afterwards and says so.
