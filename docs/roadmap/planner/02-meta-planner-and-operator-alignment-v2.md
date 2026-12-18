# Meta-Planner mode and Operator Alignment v2

Status: founder direction (2026-12-15, session_013kCcgNrGzvoMvaKPqXJoLQ), executed under Master
CTO MC-A397 / MC-A398 / MC-A403. Non-normative roadmap: authority stays with `Quantum-L9/.github`,
`CANONICAL_LAW.md`, `AGENTS.md` and the mode contracts. Decision record:
[ADR-0058](../../decisions/ADR-0058-meta-planner-mode-and-mode-generic-operator-view.md).

## Governing sources

- **Design:** Cursor-Governance #2130 @d84338c7,
  [`docs/campaigns/founder-promotion/16-meta-planner-feedback-loop.md`](https://github.com/Quantum-L9/Cursor-Governance/blob/d84338c74e/docs/campaigns/founder-promotion/16-meta-planner-feedback-loop.md):
  the Planner improves strategy; the Meta-Planner improves strategic reasoning, adjacent to the
  Planner and never above it.
- **Source corpus:** #2130 @d84338c7,
  [`docs/roadmap/planner/PLANNER_META_PLANNER_SOURCE_INDEX.md`](https://github.com/Quantum-L9/Cursor-Governance/blob/d84338c74e/docs/roadmap/planner/PLANNER_META_PLANNER_SOURCE_INDEX.md).
  When #2130 merges, these links become main paths.
- **Founder role separation:** `docs/campaigns/founder-promotion/05`–`09` on main.
- **Admitted semantics:** `.github` `semantics/strategic_cognition_model.yaml`
  (`strategic_plan_metacognitive_reasoner`), `strategic_plan_metacognitive_analysis.schema.yaml`,
  `projection_profiles.yaml` (`l9.projection/strategic-metacognition@2`, ADR-032).
- **Operator alignment:** `.github` `strategy/alignment/*` (v1, admitted operator-scoped) and the
  v2 candidate pack in l9-wip #45 (`strategy/candidates/L9_Operator_Alignment_v2_candidate/`).

## Divergences from the design, stated

- (a) The mode is session-bound and opt-in. It covers Observe, Compare and Learn of doc 16's
  five-step loop; Improve and Verify follow from Planner consumption and a later episode.
- (b) Mode ACTIVE is not qualification. Qualification is M6 below.
- (c) The l9-wip skill donor (`skills@7943fb27 skills/l9-meta-planner` v0.2.0) is cited as
  behaviour reference; it is not installed.

## Lanes

Every Cursor-Governance and `.github` PR: master-pool auditor PASS at its exact head, then the
Founder merges. No agent merge, no merge queue, no auto-merge. Open PRs never block work: stack,
or publish against main with an overlap waiver naming the conflicting PR (MC-A403).

| Lane | What | Where | State |
|---|---|---|---|
| L2 | `strategic-metacognition@2` binding and bundle (17th bundle) | CG #2154 | published; awaiting CI and audit |
| L3 | `/meta-planner` mode, org role, binding consumer lists, operator status | CG, stacked on #2154 | built; live ACTIVE (5/5 `ADMITTED_AND_CURRENT`) |
| L0 | this roadmap, ADR-0058, implementation guide, TODO | CG | this PR |
| L4 | Operator Alignment v2 as a formal `.github` admission candidate | `.github` `docs/candidates/L9_Operator_Alignment_v2_Admission_v2.0.0/` | next |
| L5 | `operator_source` v2 producer: adopted Intent and reproducible role views | l9-semantic-compiler-engine | starts on a Master CTO go (MI Lane A owns `passes/operator_source.py` now) |
| L6 | one mode-generic operator-view consumer (`operator_alignment.py`, `projection_mode.py`); planner, architect and CTO declare the slot | CG | after the L5 interface |
| L7 | Founder exact-subject admission of the L4 candidate; `.github` follow-up flips `meta_planner` binding | `.github` | Founder |
| L8 | per-mode, opt-in view activation | CG | last |

## Milestones and exit evidence

| | Milestone | Exit evidence |
|---|---|---|
| M1 | Meta-planner mode ACTIVE on admitted projections | `meta_planner_mode.py on` → ACTIVE, 5 `load[]` with composition digests; auditor PASS on L2 and L3 |
| M2 | Operator Alignment v2 admission-ready | L4 PR green, current, auditor PASS at head; `validate_v2.py` passes; previews re-render byte-identical; manifest digests equal the overlay bytes |
| M3 | v2 admitted | Founder's exact-subject decision recorded on the `subject_digest`; `.github` merge |
| M4 | producer qualified | negative controls pass: substituted view bytes with a valid source receipt, wrong role, selector, source, revision, grant |
| M5 | first verified operator view | `/meta-planner` reports `operator_view` verified; then `/planner`, `/architect`, `/lcto`. coding-agent stays `BLOCKED_PRIVACY` |
| M6 | Meta-Planner qualified | one genuine Planner → Meta-Planner → Planner loop: an exact episode, an evidence-grounded lesson, and a later decision that measurably improved because of it |

## Out of scope

- A Meta-Planner runtime Node (l9-wip #29 stays a candidate).
- Installing the l9-wip skill donor.
- Foundation II's six proposed definitions and two conditional obligations (review annex only).
- Any Plan write, any Strategic Authority, any view ACTIVE before M5.
