---
name: architect
version: "1.3.0"
description: "Architect mode — opt-in binding of the architecture and strategic-planning projections"
---

# /architect — Architect Mode

Turns on architect mode for this session: canonical architecture and strategic-planning
semantics, bound from admitted `Quantum-L9/.github` domain projections. It is an entry point into
the `l9-global-architect` (GAR) runtime, the single architectural reasoning path;
`/l9-global-architect` starts the same runtime. It is never always on and it is not the default
operating plane. Contract: `governance/architect-mode/MODE.yaml`.

## Bound projections (all required)

| Projection | Why |
|---|---|
| `l9.projection/architecture@2` | patterns, rules, topology, node and dependency archetypes |
| `l9.projection/governance@2` | authority, ownership, admission and lifecycle law |
| `l9.projection/evidence-provenance@2` | evidence, assurance and provenance |
| `l9.projection/contracts-conformance@2` | global contracts and conformance |
| `l9.projection/capabilities-dependencies@2` | capabilities, resolution and dependencies |
| `l9.projection/strategic-value@1` | qualitative strategic value (strategic planning) |
| `l9.projection/signals@1` | signal propagation and consumption (strategic planning) |

The set is the union of the required domains of the canonical bindings
`l9.domain-consumer-binding/gar@3` and `l9.domain-consumer-binding/strategic-planner@2`. Where
both name a domain, the newer version `gar@3` names is bound. It carries everything the older one does.

## Execution

1. From the workspace you are working in (do not change directory), run:
   `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/architect_mode.py" on --workspace "$PWD"`.
   Add `--authority-root <checkout>` (or set `L9_AUTHORITY_ROOT`; otherwise the managed `~/.l9/authority/.github` that SessionStart provisions, then a `.github` checkout inside or beside the workspace, is found on its own).
   Admission is resolved against that checkout's `origin/main`, read from a detached snapshot, so the clone does not have to be on `main`.
   The request is bound to this host session.
2. Read its JSON `mode`:
   - `ACTIVE`: read each `load[].composed_view` before architectural judgment. Each
     namespace is one source projection exactly as produced. Cite the composition digest
     and source class for every claim.
   - `BLOCKED`: report every `blockers[]` entry verbatim. Do not cite a blocked domain and
     do not reconstruct it from memory or repository reads.
   - `REJECTED` or `STALE`: stop and report. `STALE` means the mode contract changed after
     the request; run `on` again.
   - `OFF` with `SESSION_UNRESOLVED`: pass `--session-id`.
3. To select or review an architecture, continue in GAR: read
   `$HOME/.cursor-governance/skills/l9-global-architect/SKILL.md` and follow it. Typing
   `/architect` is the operator's explicit request for that runtime. If an agent turned the mode on
   by itself, it reads the views only: GAR stays explicit-only. Reading the views for context
   needs no GAR run.
   If the architecture changes something another repository uses, first list what refers to that
   repository, as `$HOME/.cursor-governance/skills/l9-code-analysis/references/dependency-analysis.md`
   ("Evidence Rules") says, and cite the references and their revisions as evidence. No answer is
   unknown, not unaffected.
   Record the First-Order decision before any design: `--owed` in that skill's
   `scripts/validate_architecture_synthesis.py` refuses without it and prints the event that
   shows the order.
4. Before you rely on a selected architecture, record it as
   `integrations/DOMAIN_SEMANTICS_BINDING.yaml#synthesis_record` in that skill describes and run
   `scripts/validate_architecture_synthesis.py` on it. Report its `status` as printed. Only
   `PASS` shows that the decision accounts for the bound semantics; `ACTIVE` does not.
5. After a resume or a compaction, run the same command with `status`, and judge the record again
   if a composition digest moved.
6. `/architect off` runs the same command with `off` in place of `on`.

## On a hosted surface (ChatGPT)

The same control runs behind the governance MCP. `governance_command` takes the place of the
commands above: `on`, `status` and `off` are this control; `runtime` serves this file, the
contract and the GAR pack in order; `view` serves each `load[]` entry one source class at a time;
`run` runs an operation the contract's `hosted_execution` names, `architecture_synthesis` for
step 4 and `run_state` for a terminal state. A projection that carries `rebind_pending` is read at
an earlier admitted release: say so beside what you take from it. An answer of `CAPABILITY_LIMITED` is a limit to
report, not one to work around.

The mode changes what the session reads, never what it may do. Publication, merge, push and
deploy authority are unchanged.

--- End Command ---
