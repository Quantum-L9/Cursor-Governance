<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: human_blocker_mcq
tags: [issues, autonomy, blocker, multiple-choice, architecture]
owner: igor_beylin
status: active
version: 1.1.0
updated: 2026-12-24
/L9_META -->

# Human blockers (max autonomy)

Converge does **not** pause between automatable issues. Drain the
leverage-ranked queue. An issue whose next step is impossible without a human
is recorded and the run goes on with every other issue. **It never prompts and
never waits.** Put the blocker in the issue's verification record:

```json
"blocker": {"name": "...", "owner": "...", "unblock_action": "..."}
```

`converge_run.py` prints each one under `blocked` and stays
`INCOMPLETE_CONVERGE` (`blocker_unnamed`) while a part is missing. HUMAN,
architecture, and external leftovers use `next_action` value `ask_human`. A
derived architecture hold
also returns `ask_human`, even when the agent omits the architecture flag.
A required contract hold returns `leave_contract` and does not ask for an
architecture letter unless an architecture hold is also present. Keep
recommended **A** first.

## What counts as a human blocker

- **ARCHITECTURE** — new module boundary, SSOT move, public API, or a
  second competing design. The human keeps architecture approval.
- **HUMAN** product fork (ship / don't ship / which UX)
- **EXTERNAL** secrets, vendor, or org policy the agent cannot operate
- **Unknown owning repo** after ownership-boundary (do not guess a write)

Which cluster is next, whether to verify, whether to stack, and any option the
codebase already answers are agent work, never a blocker.

## Unblocking action for a decision

When the blocker is a choice, `unblock_action` names it and the final report
shows it in this shape. Keep it oral-exam simple. **A is always the recommended path** — mark it
`[RECOMMENDED]` and state why in one line from repo evidence. Other options
are quieter. Two or three choices. No essays.

```markdown
### Human blocker — {owner}/{repo}#{n}

Blocked on your decision. The rest of the queue went on without it.

**A) [RECOMMENDED]** {action}
Why: {one codebase fact — path, test, or invariant}

**B)** {alternative}
**C)** Hold — leave OPEN; continue other clusters

Reply `A`, `B`, or `C` (or one short correction).
```

If only two real options exist, omit C or make C = hold.

## When an answer arrives

1. Apply the chosen letter (A if they say "go" / "yes" / silence-is-not-yes —
   wait for a letter; do not invent consent).
2. Resume Converge at the next unverified cluster. Do not restart fleet
   discover from zero unless ingest is stale.
3. If they pick C / hold, breadcrumb and continue **other** automatable
   clusters. Do not idle the whole invoke.

## Architecture

Recommend the optimal path from the live tree (A). Do not implement a new
architecture until they pick A (or an explicit B you then follow). Codebase
bugfixes inside an existing contract are not architecture — keep going.
