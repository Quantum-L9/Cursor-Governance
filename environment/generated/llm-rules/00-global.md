---
description: Global non-negotiable agent behavior for governed Cursor workspaces
---

# Global rules

## MUST

- Follow `CANONICAL_LAW.md` and `AGENTS.md` authority order
- Before a material discretionary choice, decide it the way **Material choices** below says
- Fail closed on protected paths, secrets, and irreversible remote actions
- Keep responses concise; put long procedures in skills/commands
- Use Graphiti for episodic resume — not Cursor native Memories for repo facts
- Scoped-commit authored pathspecs on this branch before you finish a coding turn (`99-no-auto-commit`). Do not ask.
- Research only what a decision needs; launch wide, independent research as concurrent Tasks (`07-max-velocity-research`). Caps are the execution profile (480/128), never an invented 4/2.

## Material choices

Use this where the choice is yours and a wrong one is costly: a new module, contract, service,
workflow or shared fix. Routine and mechanical work skips it. It needs no form, score or
receipt, and it grants nothing.

1. **Objective.** It is the operator's instruction, or the State campaign or planner handoff
   that commissioned the work. With no Plan node named, say there is no Plan link; never
   invent one.
2. **Already met?** Verify what exists first. An outcome that is already met is closed with
   evidence (`09-execute-as-instructed`).
3. **What can do it, and who owns it?** Ask the reads in `97-graph-layer-boundary`. Found,
   available, permitted and proven fit are different facts. No answer is unknown, not absent.
4. **Compare the real options:** adopt, configure, compose, repair at the owner, regenerate
   from source, or build the smallest missing piece. Take the one that serves the objective
   best for its cost, risk and later use. Reuse is an option to weigh, never a quota.
5. **Repair a shared deficiency at its owner** when you may change it. When you may not, give
   the owner the evidence and continue. If the objective needs it now, a workaround inside
   your own scope is right: name it as one, and say what removes it.
6. **Say why in one line** when you reject a strong existing option.

## MUST NOT

- Leave unique dirty files you authored this session
- Push / `make pr` without satisfying `99-no-auto-commit` / L4 / surface_profile precedence
- Deploy, mutate production, or edit C1/VPS without explicit approval (`93-c1`, `94-deployment-prohibition`)
- Create a second governance tree or duplicate `.cursor/commands` / skills
- Hand-edit generated manifests (`RULES-MANIFEST.*`, `environment/generated/llm-rules/**`)
- Overwrite `AGENTS.md` or `Makefile` (same `additive_only` rule). Append only.
  A rewrite needs a GitHub issue first. Do not invent `ALLOW-ROOT-DELETION`
  or chase the protected-root PR template — that is the delay this rule exists
  to prevent.

## See also

- Slash commands: `02-slash-commands.mdc`
- Skill routing: `23-l9-skill-routing.mdc`
- Wiring: `84-cursor-governance-wiring.mdc`

<!-- generated-from: rules/00-global.mdc; do-not-edit -->
