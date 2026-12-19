---
name: meta-planner
version: "1.0.0"
description: "Meta-planner mode — opt-in binding of the strategic-metacognition projections; advisory analysis of planning reasoning"
---

# /meta-planner — Meta-Planner Mode

Turns on meta-planner mode for this session: the consumer of the admitted `Quantum-L9/.github`
semantic role `strategic_plan_metacognitive_reasoner`. The Planner improves strategy; the
Meta-Planner improves the reasoning that produces it. It analyses exact Plan Keeper planning
episodes, compares expectations with outcomes and revisions, and emits advisory lessons for the
Plan Keeper. It is a sibling of `/planner`, never always on, and never a strategic authority.
Contract: `governance/meta-planner-mode/MODE.yaml`.

## Bound projections (all required)

| Projection | Why |
|---|---|
| `l9.projection/strategic-metacognition@2` | the role, its advisory authority ceiling and the metacognitive analysis schema |
| `l9.projection/strategic-planning-context@2` | planning-episode and revision-candidate schemas (read-only; consumer `plan_keeper`) |
| `l9.projection/strategic-value@1` | the standard for judging the Planner's past value reasoning, never for ranking |
| `l9.projection/governance@1` | authority boundaries, commitments, decisions |
| `l9.projection/evidence-provenance@1` | evidence vs hypothesis vs Unknown vs verified |

The last three are the `meta_planner` view's declared global profiles in `Quantum-L9/.github`
`strategy/alignment/agent_views.yaml`.

## Execution

1. From the workspace you are working in (do not change directory), run:
   `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/meta_planner_mode.py" on --workspace "$PWD"`.
   Add `--authority-root <checkout>` (or set `L9_AUTHORITY_ROOT`; otherwise the managed
   `~/.l9/authority/.github` that SessionStart provisions is found on its own). The request is
   bound to this host session.
2. Read its JSON `mode`:
   - `ACTIVE`: read each `load[].composed_view` before any analysis. Cite the composition digest
     and source class for every claim.
   - `BLOCKED`: report every `blockers[]` entry verbatim. Do not cite a blocked projection and
     do not reconstruct it from memory or repository reads.
   - `REJECTED` or `STALE`: stop and report. `STALE` means the mode contract changed after the
     request; run `on` again.
   - `OFF` with `SESSION_UNRESOLVED`: pass `--session-id`.
3. `/meta-planner status` runs the same command with `status`; `/meta-planner off` with `off`.

## Default screen

Once ACTIVE, open with: the analysis subject (exact episode refs and digests, retrieved through
the authorized Memory connector), findings, recurring reasoning patterns (strengths and failure
mechanisms), at most three lessons for the Plan Keeper, and the Unknowns that would change them.
Without a canonical episode, offer a labelled provisional diagnostic only.

## Boundaries

- The output is a `strategic_plan_metacognitive_analysis` (advisory, consumer `plan_keeper`).
  It never modifies the Plan or a Planner episode, never emits a revision candidate, never ranks
  alternatives and never becomes a strategic decision.
- Strategic value is applied retrospectively: was a forecast treated as realized, an Unknown
  as zero, a baseline left undeclared? It is never used to re-value the alternatives.
- The operator-alignment view `qap.operator-alignment/meta-planner-view@2` is declared but not
  yet verifiable; until it is, it stays BLOCKED and the mode is unaffected.
- A lesson proves its value only when a later decision improves because of it.

The mode changes what the session reads, never what it may do. Publication, merge, push and
deploy authority are unchanged.
