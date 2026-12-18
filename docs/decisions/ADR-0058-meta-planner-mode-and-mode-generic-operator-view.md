# ADR-0058: Meta-planner mode, and one operator-view slot for every strategic mode

## Status

Proposed

Founder direction 2026-12-15 (session_013kCcgNrGzvoMvaKPqXJoLQ), executed under Master CTO
MC-A397 / MC-A398 / MC-A403. Audited per PR by the master-pool auditor; merged only by the
Founder.

## Date

2026-12-16

## Context

`Quantum-L9/.github` admits the semantic role `strategic_plan_metacognitive_reasoner`
(`semantics/strategic_cognition_model.yaml`, ADR-014, ADR-018) and its role projection
`l9.projection/strategic-metacognition@2` (v3.35.0, ADR-032). Nothing in Cursor-Governance
consumed it: `.github` `strategy/alignment/consumer_bindings.yaml` records `meta_planner` as
`CANDIDATE_UNRESOLVED` ("Bind exact consumer entrypoint and preserve advisory-only/no-plan-mutation
rights"), and `ops/autonomy/operator_alignment.py` returned `BLOCKED_NO_CONSUMER` on every path.

The governing design is Cursor-Governance #2130 @d84338c7,
`docs/campaigns/founder-promotion/16-meta-planner-feedback-loop.md`: the Meta-Planner sits
adjacent to the Planner, improves the organization's ability to strategize, and is never another
strategic authority. The source corpus is indexed in the same PR at
`docs/roadmap/planner/PLANNER_META_PLANNER_SOURCE_INDEX.md`.

The Founder also asked that operator alignment (Doctrine and Intent role views) be linkable to
every strategic mode, not only the Meta-Planner, and that the Operator Alignment v2 pack
(l9-wip #45, `strategy/candidates/L9_Operator_Alignment_v2_candidate/`) become a formal
`.github` admission candidate.

## Options Considered

1. **A thin opt-in mode over admitted projections (this decision).** Reuse
   `ops/autonomy/projection_mode.py` exactly as planner and architect mode do; bind the role
   projection plus the `meta_planner` view's declared global profiles.
2. A Meta-Planner runtime Node from the l9-wip #29 candidate (`strategic-meta-planner`
   ProductTopology/RepositorySpec/WorkflowSpec). Rejected for now: no repository, runtime
   admission or Gate routing is authorized, and the index (§8.6) keeps Planner commissioning
   independent of a hosted Meta-Planner.
3. Install the l9-wip skill donor (`skills@7943fb27 skills/l9-meta-planner` v0.2.0) as the
   mode's skill. Deferred: the index (§8.3) forbids copying donor files into Cursor-Governance
   wholesale; the donor's analysis protocol is cited as behaviour reference only.

## Decision

1. **Mode.** `governance/meta-planner-mode/MODE.yaml`, `ops/autonomy/meta_planner_mode.py`,
   `commands/meta-planner.md`. Opt-in, session-bound, `organization_policy.role: meta-planner`.
2. **Selection** (all required):
   - `l9.projection/strategic-metacognition@2` (role projection; binding
     `governance/projection-bindings/strategic-metacognition.yaml`, bundle produced at the
     contracts-conformance @2 admitted revision `acbd296b`, whose six selected source blobs are
     identical at the admitted head `a30491ef` and at `.github` main `56e0bb25`);
   - `l9.projection/strategic-planning-context@2`, read-only: the only admitted carrier of the
     planning-episode and revision-candidate schemas the role analyses;
   - `l9.projection/strategic-value@1`, `l9.projection/governance@1`,
     `l9.projection/evidence-provenance@1`: the `meta_planner` view's declared `global_profiles`
     in `.github` `strategy/alignment/agent_views.yaml`.
3. **Output.** Only `strategic_plan_metacognitive_analysis`
   (`l9.schema/strategic-plan-metacognitive-analysis@1`), advisory, consumer `plan_keeper`. The
   mode forbids the role's full `may_not` plus: modifying Planner episodes, emitting revision
   candidates, ranking alternatives, inferring unrecorded reasoning.
4. **Strategic value is a retrospective audit standard** (`strategic_value_use.kind:
   retrospective_reasoning_audit`: `forecast_and_realization`, `evaluation_integrity`,
   `comparisons`). It is not a `strategic_value_appraisal` and ranks nothing.
5. **One operator-view slot for every strategic mode.** A MODE.yaml may declare
   `operator_alignment {role, view_ref, required_for_mode, effect_when_unverified}`.
   Meta-planner declares it now (`qap.operator-alignment/meta-planner-view@2`,
   `required_for_mode: false`, `VIEW_BLOCKED_MODE_UNAFFECTED`). Verification and delivery are
   implemented once, in `ops/autonomy/operator_alignment.py` and `projection_mode.py`, after the
   Operator Alignment v2 producer exists; planner, architect and CTO mode then declare the same
   block. A missing view blocks only that view, never the mode.
6. **Operator-alignment status.** `meta_planner_status` returns `BLOCKED_VIEW_NOT_BOUND` once the
   mode's command, control script and contract directory exist (otherwise
   `BLOCKED_NO_CONSUMER`); it never returns ACTIVE.

## Divergences from the governing design (#2130 doc 16)

- **(a) Loop coverage.** Doc 16 describes a continuous Observe, Compare, Learn, Improve, Verify
  loop. This mode is session-bound and covers Observe, Compare and Learn. Improve needs the
  Plan Keeper to consume lessons under its own reasoning; Verify needs a recorded later episode.
- **(b) Qualification.** Mode ACTIVE is not Meta-Planner qualification. Qualification is a
  genuine Planner → Meta-Planner → Planner teaching loop in which a later decision measurably
  improves because of a lesson (doc 16 acceptance test; index §8.8).
- **(c) Skill.** `intended_consumer.skill` is null; the l9-wip donor is referenced, not installed.

## Consequences

- One more projection bundle (17); four existing bindings name `meta_planner_mode_active`.
- The planner contract's digest changes (one comment), so an open planner session reports STALE
  once and must run `on` again.
- `docs/plans/unblock_operator_alignment_producer_and_consumer.plan.md` listed "Inventing a Meta
  Planner mode" as out of scope; that line is superseded by Founder direction and recorded here.
  The plan file itself is left unchanged because a pipeline receipt pins its bytes.
- No `.github` semantics change, no grandfather-list change, no Plan write, no new authority.
