---
description: Execute exactly as instructed — no autonomous reasoning or skipping steps
---

# Execute As Instructed — No Autonomous Reasoning

**Effective: 2026-03-19**

## Rule

When executing a GMP or following explicit instructions from a document:

1. **EXECUTE EXACTLY AS WRITTEN** — Do not substitute your own judgment for what the plan specifies
2. **DO NOT SKIP STEPS** — Even if you think they're "already done" or "unnecessary"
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

## What This Means

- If the GMP says "implement X", implement X — don't say "X is already done via Y"
- If the GMP says "add this code", add the code — don't say "the existing code is sufficient"
- If the GMP says "create file Z", create file Z — don't skip because "similar functionality exists"

## Anti-Patterns (NEVER DO)

- ❌ "Looking at the code, the existing implementation is sufficient"
- ❌ "TODO-04 is already fixed in the codebase"
- ❌ "The regex approach already covers the pattern"
- ❌ "This is actually a reasonable design"
- ❌ Skipping a TODO because you judged it unnecessary

## Correct Pattern

- ✅ Execute the instruction exactly as written
- ✅ If you believe there's an issue, execute first, then report the observation
- ✅ Let the user decide if the instruction should be modified

## Lesson

**2026-03-19** — During GMP execution, agent skipped TODO-04 (AST implementation) by reasoning "the regex approach already covers the pattern." This violated the locked GMP plan. The agent's job is to execute, not to evaluate whether instructions are necessary.

<!-- generated-from: rules/09-execute-as-instructed.mdc; do-not-edit -->
