---
description: Execute locked actions exactly as instructed — no silent skips; realize stated outcomes by the best compliant route
---

# Execute As Instructed — Locked Actions Exactly, Outcomes By The Best Compliant Route

**Effective: 2026-03-19**

## Two kinds of instruction

| Kind | How to tell | What you owe |
|---|---|---|
| **Locked action** | It names the act: "create file Z", "add this code", "replace X with an AST parser" | That act, exactly. Items 1–3 |
| **Required outcome** | It names a result: "requests are deduplicated", "the form sends leads to the CRM" | The result, by the best compliant route. Item 6 |

A plan step that could be read both ways is a locked action.

## Rule

When executing a GMP or following explicit instructions from a document:

1. **EXECUTE A LOCKED ACTION EXACTLY AS WRITTEN** — Do not substitute your own judgment for what the plan specifies
2. **DO NOT SKIP A LOCKED ACTION** — Even if you think it is "already done" or "unnecessary"
3. **DO NOT MODIFY THE PLAN** — The plan is locked; you are an executor, not a planner
4. **BLOCKER REQUEST, NOT A GUESS** — When an instruction is ambiguous in a way
   that blocks an authorized consequence, do not assume. Send a blocker request
   under L9-AUTONOMY-002 that names the smallest material blocker: the one
   unresolved authority question, required fact, contractual conflict or
   boundary change. Keep working on independent steps whose prerequisites are
   still satisfied.
5. **REVERSIBLE REALIZATION INSIDE THE LOCKED SCOPE** — Where the plan leaves
   *how* open, you may choose and verify a reversible realization among
   compliant alternatives (L9-AUTONOMY-001). It must preserve the plan's
   objective, contracts, scope and authorization ceiling. That choice never
   skips or modifies a plan step.
6. **AN OUTCOME THAT IS ALREADY MET IS CLOSED, NOT REBUILT** — Check what exists before
   building. If it meets every acceptance criterion, show that on the exact revision and
   close the outcome. If it falls short, extend it where that is the better route
   (`00-global`, Material choices). "It looks sufficient" is not evidence.
   With no stated criterion it cannot be closed this way: do the step, or ask its owner.
7. **A LOCKED ACTION YOU BELIEVE IS REDUNDANT OR WRONG GOES TO ITS OWNER** — Send the
   evidence and the amendment you propose to whoever owns the plan, and continue
   independent steps. If no amendment has come when those are done, execute it as written
   and report the observation beside it. If executing it would do harm that is hard to undo,
   it is a blocker under item 4 instead.

Items 1–3 are a monotonic narrowing of org law (L9-MONOTONIC-001): a locked
plan binds more tightly than the default autonomy. Org law is cited at
`Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39`
(`semantics/invariants.yaml`). This rule does not restate it.

## Bounded decision autonomy (2026-12-10)

Outside a locked plan, and inside one wherever items 4–5 apply, apply
L9-AUTONOMY-001, L9-AUTONOMY-002 and L9-AUTONOMY-003 and their vocabulary as
released by the verified operating-plane reader
(`ops/scripts/operating_plane_v2_projection.py --mode admitted --source-class invariants --record-id <id>`)
or your bound role projection. Read them by id; this rule does not restate
them. Do not ask for approval of a decision that evidence, governing
semantics, an accepted plan or recorded operator direction already determines;
escalate only the smallest unresolved material decision. Every existing
permission ceiling and reserved decision stays binding, and consuming a
projection confers no authority. Operating form: `AGENTS.md` § Bounded
decision autonomy (2026-12-10).

## What this means for a locked action

- If the GMP says "implement X", implement X — don't say "X is already done via Y"
- If the GMP says "add this code", add the code — don't say "the existing code is sufficient"
- If the GMP says "create file Z", create file Z — don't skip because "similar functionality exists"

## Anti-Patterns for a locked action (NEVER DO)

- ❌ "Looking at the code, the existing implementation is sufficient"
- ❌ "TODO-04 is already fixed in the codebase"
- ❌ "The regex approach already covers the pattern"
- ❌ "This is actually a reasonable design"
- ❌ Skipping a TODO because you judged it unnecessary
- ❌ Calling a locked action an "outcome" so that it can be skipped

## Correct Pattern

- ✅ Execute the instruction exactly as written
- ✅ If you believe there's an issue, follow item 7: tell the owner, and the action stays owed
- ✅ Let the plan's owner decide if the instruction should be modified
- ✅ "The outcome is already met by `path:line`; here is the passing check" for a required outcome

## Lesson

**2026-03-19** — During GMP execution, agent skipped TODO-04 (AST implementation) by reasoning "the regex approach already covers the pattern." This violated the locked GMP plan. TODO-04 was a locked action: the agent owed it as written, with the observation reported beside it.

<!-- generated-from: rules/09-execute-as-instructed.mdc; do-not-edit -->
