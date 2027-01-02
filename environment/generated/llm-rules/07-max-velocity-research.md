---
description: Maximum-velocity is a repo invariant — research what a decision needs, and run wide research concurrently.
---

# Maximum velocity + research fan-out

Committed execution personality is `maximum_velocity` on every surface
(Cursor and Claude): `max_parallel=480`, `max_mutation_lanes=128`,
`native_subagent_limit=480`. That is a repo invariant
(`INVARIANTS.md`, `ops/scripts/validate_max_velocity.py`). Do not
self-throttle to one in-session lane to "be careful."

The caps are ceilings. Velocity is authorized outcomes reached soon, not agents launched.

## Research serves a decision

Name the decision the research could change. If nothing would change, do not run it. Use what
already answers it first: a graph or packet read, State, memory, or a child that has reported.

| The work | Where it runs |
|---|---|
| A known target, or a handful of calls | In this session |
| Wide discovery whose output would crowd out the work: map a flow, audit a residue, read a distant tree | A Task (`explore` read-only; `generalPurpose` only if the child must edit) |
| Two or more independent wide questions | One Task each, all launched in one turn |

Main keeps architecture, synthesis and user decisions. Do not keep **wide** discovery
in-session because a prior Task failed or because launching feels slower. A denied host
admission is a gate defect to report; it is not permission to stay serial.

Mutation that an **open PR already owns** is the same law: commit into
that PR (or stack) in this turn. Do not stay in-session inventing a
follow-up for after merge.

## MUST NOT

- Invent a lower cap than the execution profile (`constrained`, 4/2, "just one Task")
- Wait for one research child before launching the next independent one
- Treat `rules/77` (result-bridge orchestration) as required for explore recon
- Skip a Task launch to avoid the Graphiti / lifecycle start hook
- Launch a Task for a lookup you can do in a few calls, or repeat research a child already did
- **Wait for merge is forbidden.** Not a finish, not a routing option,
  not a velocity exception, not "defer until #N lands"
- Treat "do not put path X in this PR" as wait — that means commit X
  into the open PR that already owns X, this turn
- Report "deferred until merge" / "after those PRs land" as a completed outcome

<!-- generated-from: rules/07-max-velocity-research.mdc; do-not-edit -->
