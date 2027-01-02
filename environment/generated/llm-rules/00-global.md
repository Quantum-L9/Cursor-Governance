---
description: Global non-negotiable agent behavior for governed Cursor workspaces
---

# Global rules

## MUST

- Follow `CANONICAL_LAW.md` and `AGENTS.md` authority order
- Decide a material discretionary choice as **Material choices** below says
- Fail closed on protected paths, secrets, and irreversible remote actions
- Keep responses concise; put long procedures in skills/commands
- Use Graphiti for episodic resume — not Cursor native Memories for repo facts
- Scoped-commit authored pathspecs on this branch before you finish a coding turn (`99-no-auto-commit`). Do not ask.
- Research what a decision needs, wide research as concurrent Tasks (`07-max-velocity-research`)

## Material choices

For a choice that is yours and costly to get wrong: a new module, contract, service, workflow
or shared fix. Routine work skips it. It needs no form or receipt and grants nothing.

1. **Objective:** the operator's instruction, or the State campaign or planner handoff that
   commissioned the work. With no Plan node named there is no Plan link; never invent one.
2. **Already met?** Verify what exists first (`09-execute-as-instructed`).
3. **What can do it, and who owns it?** Ask the reads in `97-graph-layer-boundary`. Found,
   permitted and fit are different facts. No answer is unknown, not absent.
4. **Compare:** adopt, configure, compose, repair at the owner, regenerate from source, or
   build the smallest missing piece. Take the best for its cost, risk and later use. Reuse
   is an option, never a quota.
5. **Repair a shared deficiency at its owner** when you may. When you may not, give the owner
   the evidence and continue. If the objective needs it now, use a workaround in your own
   scope, name it as one, and say what removes it.
6. **Say why** in one line when you reject a strong existing option.

## MUST NOT

- Leave unique dirty files you authored this session
- Push / `make pr` without satisfying `99-no-auto-commit` / L4 / surface_profile precedence
- Deploy, mutate production, or edit C1/VPS without explicit approval (`93-c1`, `94-deployment-prohibition`)
- Create a second governance tree or duplicate `.cursor/commands` / skills
- Hand-edit generated manifests (`RULES-MANIFEST.*`, `environment/generated/llm-rules/**`)
- Overwrite `AGENTS.md` or `Makefile` (same `additive_only` rule). Append only.
  A rewrite needs a GitHub issue first. Do not invent `ALLOW-ROOT-DELETION`
  or chase the protected-root PR template.

<!-- generated-from: rules/00-global.mdc; do-not-edit -->
