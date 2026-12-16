# L9 Strategic Planner & Meta-Planner — Architecture and Semantic Source Index

**Indexed:** 2026-12-14  
**Suggested placement:** `Quantum-L9/Cursor-Governance/docs/roadmap/l9/PLANNER_META_PLANNER_SOURCE_INDEX.md`  
**Status:** navigation aid; non-normative; not a Plan, admission receipt, implementation mandate or authority grant.

## 0. Purpose and reading discipline

This document points agents to the original Planner, Plan Keeper and Meta-Planner architecture, semantic specifications, historical working plans, skill designs, and IdeaOS reasoning/portfolio context. It deliberately avoids copying the architecture into the roadmap. The principal design corpus is in **l9-wip branch history**, not its `main` README. IdeaOS supplies adjacent upstream idea-adjudication and portfolio intelligence designs; no dedicated plaintext Planner/Meta-Planner product pack was located in the IdeaOS branch trees examined.

Use pinned coordinates to recover what was designed. Resolve current admitted authority independently at the start of each consequential episode. The source classes are distinct:

- **Current governing source:** registered Foundation semantics at the currently resolved authority revision; the applicable Cursor-Governance consumer contract. Resolve and verify actual admitted projections; the links here are a dated observation, not proof of active projections.
- **Candidate architecture:** product topology, repository and workflow specs, expression packs and development packs. Their structure, proposed status and recorded validation are not admission or runtime qualification.
- **Historical working Plan:** historical intent, decisions, graph placement and derived views. Reconcile with the latest explicit Founder intent and the current admitted Plan. Never restore an old working ZIP as current strategy merely because it has a higher-looking version number.
- **Skill donor:** candidate or historical behavior and validation design. Inspect the actually installed or active skill before claiming its behavior is present.
- **Adjacent donor:** relevant mechanisms from IdeaOS and other proposed capabilities. Do not transfer authority or adopt every historical primitive.
- **Archive located only:** exact repository path exists; archive members and contents were not accessible through the available text-only GitHub connection. Inspect with an authorized binary-capable checkout before relying on any contained claim.

### Agent entry routes

| Question | Start here | Continue with |
|---|---|---|
| What is the Planner / Meta-Planner architecture? | §2 candidate pack README | Six root specifications, then §3 expression pack |
| What should the Planner actually do on activation? | §1 active consumer contract | §4 bootstrap/readiness and graph-placement designs |
| How does the Meta-Planner improve planning? | §5 Meta-Planner skill README and analysis protocol | §2 Meta-Planner roots, §1 metacognitive schema |
| How do we recover historical strategic intent? | §4 v1.29.6 working plan | Earlier versions only for lineage and supersession |
| How do ideas and opportunities enter strategy? | §6 IdeaOS authority/decision boundary | Idea graph portfolio-context design, then actual Plan Keeper decision |
| How do we compose reasoning and agent capabilities? | §7 shared architecture donors | Reconcile current runtime and compiler owners before implementation |
| What can be built or activated now? | §1 current authority and operational contract | Actual current capability/consumer proof; not historical readiness labels |

## 1. Authority and current operational entry points

Resolve `Quantum-L9/.github` current authority revision and applicable canonical registry. The following links preserve the source epoch observed when this index was compiled. They do not pin future planning sessions to December 14, 2026.
| Source | Navigation purpose |
|---|---|
| [canonical_sources.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/canonical_sources.yaml) | Canonical registry, source ownership and registration. |
| [authority_model.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/authority_model.yaml) | Strategic Authority, Plan Keeper authority and metacognitive ceiling. |
| [strategic_cognition_model.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_cognition_model.yaml) | Strategy, Current Meta View, roles, episodes, candidates and advisory metacognition. |
| [strategic_plan_model.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_plan_model.yaml) | Four Plan-owned primitives and five strategic relations. |
| [strategic_plan_graph.schema.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_plan_graph.schema.yaml) | Immutable Plan revision representation, external references and graph digest. |
| [affected_strategic_closure.schema.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/affected_strategic_closure.schema.yaml) | Derived selective-reconsideration artifact. |
| [strategic_planning_episode.schema.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_planning_episode.schema.yaml) | Immutable non-authoritative planning episode. |
| [strategic_plan_revision_candidate.schema.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_plan_revision_candidate.schema.yaml) | Exact predecessor/proposed graph/episode binding; external admission. |
| [strategic_plan_metacognitive_analysis.schema.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/strategic_plan_metacognitive_analysis.schema.yaml) | Findings, recurring patterns, lessons, provenance; advisory only. |
| [projection_profiles.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/projection_profiles.yaml) | Current profile declarations; select and verify applicable admitted producer artifacts. |
| [domain_consumer_bindings.yaml](https://github.com/Quantum-L9/.github/blob/56e0bb2570e32f45c9df3828348212e1e48f4dcd/semantics/domain_consumer_bindings.yaml) | Required and conditional domain bindings; scope and applicability. |

### Current Cursor-Governance consumer paths
| Source | Navigation purpose |
|---|---|
| [planner.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/commands/planner.md) | Existing session activation command and required projection handling. |
| [MODE.yaml](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/governance/planner-mode/MODE.yaml) | Current host, mode, admission, retrieval, Plan mutation and downstream access contract. |
| [strategic-planning-context.yaml](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/governance/projection-bindings/strategic-planning-context.yaml) | Plan Keeper context consumer binding. |
| [SKILL.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/skills/l9-strategic-plan/SKILL.md) | Repository-owned Planner skill entrypoint; inspect installed realization separately. |
| [05-chief-of-staff-versus-strategic-planner.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/campaigns/founder-promotion/05-chief-of-staff-versus-strategic-planner.md) | Founder role separation. |
| [06-planner-as-persistent-strategic-plan-graph.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/campaigns/founder-promotion/06-planner-as-persistent-strategic-plan-graph.md) | One persistent Plan, derived roadmap and executive views. |
| [07-plan-keeper-and-governed-mutation-path.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/campaigns/founder-promotion/07-plan-keeper-and-governed-mutation-path.md) | Governed Plan Keeper role and desired scoped downstream access. |
| [08-chief-of-staff-missing-responsibility-in-founder-promotion.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/campaigns/founder-promotion/08-chief-of-staff-missing-responsibility-in-founder-promotion.md) | Independent strategic alignment responsibility. |
| [09-scu-application-to-executive-cognition.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/campaigns/founder-promotion/09-scu-application-to-executive-cognition.md) | Discretionary capability utilization and strategic steering. |
| [03-ceg-world-model-memory-boundary.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/roadmap/l9/03-ceg-world-model-memory-boundary.md) | Proposed operational world-model versus institutional memory separation. |
| [04-one-world-model-many-perspectives.md](https://github.com/Quantum-L9/Cursor-Governance/blob/6067eef5147649605b66a5136b0318c84c37e1d2/docs/roadmap/l9/04-one-world-model-many-perspectives.md) | Objective-scoped world-model views and evidence integration. |

The observed Planner mode retrieves the authoritative Plan through the governed Memory path; graph intelligence is optional. It does not itself confer Strategic Authority. The later Founder direction on thinner downstream projections should be reconciled with the actual access contract rather than assumed already enforced. CEG is a prospective derived world-model consumer, not another Plan Keeper. Read the current `docs/roadmap/l9/` corpus recursively, including newly added files and graph fragments, as the Founder-intent input; the historical WIP Plan is not a replacement for that census.

## 2. Primary semantic product architecture: Planner and Meta-Planner
**Branch:** `node-l9-planner-metaplanner`  
**Immutable pack:** [L9_Planner_MetaPlanner_Canonical_Candidates](https://github.com/Quantum-L9/l9-wip/tree/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates)

This is the direct product-design corpus, not an installed product. Its README declares two distinct candidate Nodes, with no repository birth or admission. The Planner reasons over bound Plan, Intent, Objectives and Current Meta View; the Meta-Planner analyzes exact planning episodes, revisions and outcomes and returns advisory lessons. Keep both concerns distinct even if a single host initially serves both. The historical Foundation baseline was `1f42b33249310d59a270c05f30cbc75d663185e6` (2026-10-09). Rebind current governing law before realization.

| Source | Navigation purpose |
|---|---|
| [README.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/README.md) | START HERE: purpose, two products, canonical artifact flow, scope and independent proof. |
| [SOURCE_BINDING.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/SOURCE_BINDING.yaml) | Historical source and authority binding. |
| [VALIDATION.txt](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/VALIDATION.txt) | Recorded package checks; inspect their actual scope. |
| [SHA256SUMS.txt](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/SHA256SUMS.txt) | Integrity manifest for the candidate pack. |
| [product-topology.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-planner/product-topology.yaml) | Planner product identity, capabilities, boundaries and external dependencies. |
| [repository-spec.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-planner/repository-spec.yaml) | Planner repository realization candidate; not permission to create a repo. |
| [workflow-spec.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-planner/workflow-spec.yaml) | Planner workflow and artifact emission candidate. |
| [product-topology.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-meta-planner/product-topology.yaml) | Meta-Planner purpose, capabilities, advisory ownership and dependencies. |
| [repository-spec.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-meta-planner/repository-spec.yaml) | Meta-Planner repository realization candidate. |
| [workflow-spec.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Planner_MetaPlanner_Canonical_Candidates/strategic-meta-planner/workflow-spec.yaml) | Evidence-bound metacognitive analysis and advisory emission. |

**First discriminating proof from the pack:** bind one exact Plan and Current Meta View; produce a retain-current-Plan episode; then a legitimate change candidate which cannot mutate the Plan on its own. Feed the exact episodes to Meta-Planner and show that its advice cannot become a strategic decision. Do not claim determinism of model cognition merely because compilation and validation are deterministic.

## 3. Full architecture expression and decision provenance
**Same branch and revision:** [L9_Full_Architecture_Expression_Pack](https://github.com/Quantum-L9/l9-wip/tree/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack)

Read the expression pack to recover federated operating-model intent, graph federation, semantic ownership, strategic cognition, IdeaOS relationship and candidate realization frontier. The pack describes itself as `PROVISIONAL_CHECKED`, based on visible original-message excerpts, not a full independently authenticated transcript. Preserve that limitation.

| Source | Navigation purpose |
|---|---|
| [README.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/README.md) | Purpose, authority, qualification and navigation. |
| [strategy-and-cognition.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/strategy-and-cognition.expression.yaml) | Direct Plan/Planner/Meta-Planner semantic expression. |
| [federated-operating-model.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/federated-operating-model.expression.yaml) | Management view across independently owned graphs. |
| [ideaos.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/ideaos.expression.yaml) | Upstream idea maturation relationship. |
| [realization-frontier.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/realization-frontier.expression.yaml) | Candidate realization boundary. |
| [semantic-integrity.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/semantic-integrity.expression.yaml) | Semantic integrity concerns. |
| [skills-and-future-capabilities.expression.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/semantics/skills-and-future-capabilities.expression.yaml) | Skill and future capability placement. |
| [capture.yaml](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/capture.yaml) | Material claim inventory and source/placement/supersession trace. |
| [decision-ledger.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/evidence/decision-ledger.md) | Chronological dispositions and decision pointers. |
| [placement-review.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/evidence/placement-review.md) | Authority anchors, candidate owners and proposed placement. |
| [reconstruction-guide.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/evidence/reconstruction-guide.md) | Concern map, WHY/HOW reconstruction and disconfirming cases. |
| [canonical-binding.json](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/evidence/canonical-binding.json) | Historical governing source identities. |
| [source-coverage.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/evidence/source-coverage.md) | Coverage limits and missing-source accounting. |
| [visible_original_message_windows.jsonl](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/sources/visible_original_message_windows.jsonl) | Available excerpt evidence; not full original transcript. |
| [SUMMARY.md](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/validation/SUMMARY.md) | Recorded checks and limitations. |
| [adversarial-checks.json](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/validation/adversarial-checks.json) | Recorded adversarial checks. |
| [expression-validator.json](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/validation/expression-validator.json) | Recorded expression validation. |
| [manifest.sha256](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/validation/manifest.sha256) | Pack integrity manifest. |
| [skill-regression-suite.txt](https://github.com/Quantum-L9/l9-wip/blob/fdb17bffe2c784fdb1842d0f085acb97ca5b6545/L9_Full_Architecture_Expression_Pack/validation/skill-regression-suite.txt) | Historical skill regression results. |

## 4. Historical Strategic Plan and Planner implementation lineage
### 4.1 Versioned working-plan corpus

Start with the highest-numbered plan branch found, **v1.29.6**, dated November 2026 in the observed files. It explicitly labels itself working and non-admitted. Older branches are valuable for lineage, source recovery and supersession, not independent current Plan heads. Historical protected priorities and product readiness statements must be rechecked against current intent and evidence.

| Version | Complete immutable directory | Purpose |
|---|---|---|
| strategic-plan-v1.29.6 | [strategic-plan/Strategic_Plan_v1.29.6](https://github.com/Quantum-L9/l9-wip/tree/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6) | Most recent numbered historical working-plan branch found; extensive portfolio and agent-evolution corpus. |
| strategic-plan-v1.27.12 | [Strategic_Plan_v1.27.12](https://github.com/Quantum-L9/l9-wip/tree/f0a6c645d652a7c13d99cab2199322a22d9b198b/Strategic_Plan_v1.27.12) | Historical successor with planning protocol and earlier skill lineage. |
| strategic-plan-v1.26.0 | [Strategic_Plan_v1.26.0](https://github.com/Quantum-L9/l9-wip/tree/d98727188735841d4ff9be0445e092431d3e2dd8/Strategic_Plan_v1.26.0) | Bootstrap/readiness and graph-placement/skill update lineage. |
| strategic-plan-v1.19.0 | [Strategic_Plan_v1.19.0](https://github.com/Quantum-L9/l9-wip/tree/ae237562a1390e53636629881565fe96ee6ec81c/Strategic_Plan_v1.19.0) | Earlier strategy, portfolio, CEO/L9-E/Meta-Planner and execution-stage lineage. |

The v1.27.12 branch also contains a [v1.26.0 directory](https://github.com/Quantum-L9/l9-wip/tree/f0a6c645d652a7c13d99cab2199322a22d9b198b/Strategic_Plan_v1.26.0). Use exact branch/revision/path, not just the version label.

### 4.2 v1.29.6 reading order: strategy, graph, Planner behavior
| Source | Navigation purpose |
|---|---|
| [AGENT_REHYDRATION_START_HERE.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/AGENT_REHYDRATION_START_HERE.md) | START HERE for historical agent rehydration; later updates supersede older sections. |
| [README.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/README.md) | Package overview and navigation. |
| [STRATEGIC_PLAN.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/STRATEGIC_PLAN.md) | Historical strategic intent and working plan narrative. |
| [CEO_L9E_META_PLANNER_LINEAGE.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/CEO_L9E_META_PLANNER_LINEAGE.md) | Original organizational architecture and Planner/Meta-Planner/CTO lineage; interpretive, not runtime authority. |
| [PORTFOLIO_PLANNER_PROTOCOL.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_PLANNER_PROTOCOL.md) | Portfolio planning procedures and decision/priority discipline. |
| [PLANNER_BOOTSTRAP_AND_READINESS_CONTRACT.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLANNER_BOOTSTRAP_AND_READINESS_CONTRACT.md) | Live authority rebind and ordinal evidence-calibrated readiness. |
| [PLANNER_SKILL_UPDATE_PLAN.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLANNER_SKILL_UPDATE_PLAN.md) | Historical cumulative working-plan stewardship and behavior improvement proposal. |
| [PLANNER_SKILL_ACCEPTANCE_PROBES.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLANNER_SKILL_ACCEPTANCE_PROBES.json) | Regression/behavioral acceptance probes; run on the actual current skill if applicable. |
| [PORTFOLIO_GRAPH_AND_TRAVERSAL.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_GRAPH_AND_TRAVERSAL.md) | Historical graph semantics, traversal, placement and derived views. |
| [strategy_graph_working_outline.yaml](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/strategy_graph_working_outline.yaml) | Working graph outline, not an admitted Plan graph. |
| [portfolio_graph.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/portfolio_graph.json) | Historical portfolio graph; preserve identities where semantically equivalent. |
| [PLAN_GRAPH_PLACEMENT_INDEX.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLAN_GRAPH_PLACEMENT_INDEX.json) | Historical strategic material-to-graph mapping. |
| [PLAN_TO_EXECUTION_PROTOCOL.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLAN_TO_EXECUTION_PROTOCOL.md) | Boundary from planning toward approved realization. |
| [AUTHORITY_AND_EVIDENCE_BINDING.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/AUTHORITY_AND_EVIDENCE_BINDING.md) | Authority and source-evidence discipline. |
| [L9_UPSTREAM_GOVERNANCE_BINDING.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/L9_UPSTREAM_GOVERNANCE_BINDING.json) | Package-era upstream governance coordinates. |
| [SOURCE_COORDINATES.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/SOURCE_COORDINATES.json) | Source census/lineage, historical decision evidence and predecessor references. |
| [CHANGELOG.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/CHANGELOG.md) | Version and supersession trail. |
| [decision_register.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/decision_register.json) | Historical decision register. |
| [VALIDATION_REPORT.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/VALIDATION_REPORT.json) | Recorded validation scope, not current independent acceptance. |
| [SHA256SUMS.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/SHA256SUMS.json) | Package integrity manifest. |

### 4.3 v1.29.6 derived views and supporting operating-model sources
| Source | Navigation purpose |
|---|---|
| [PLAN_READINESS_CURRENT_VIEW.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PLAN_READINESS_CURRENT_VIEW.json) | Historical source-confirmed readiness and proof gaps. |
| [PORTFOLIO_CONTINUITY_VIEW.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_CONTINUITY_VIEW.json) | Historical continuity view. |
| [PORTFOLIO_FOCUS_FRONTIER.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_FOCUS_FRONTIER.json) | Historical eligible focus view. |
| [PORTFOLIO_PRIORITY_DECISION.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_PRIORITY_DECISION.json) | Historical prioritization record. |
| [PORTFOLIO_OPERATING_BRIEF.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PORTFOLIO_OPERATING_BRIEF.md) | Historical executive view. |
| [PROJECT_STATE_REGISTER.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PROJECT_STATE_REGISTER.json) | Historical project state; reconcile with actual current State owners. |
| [PRIORITY_FRONTIER_v1.27.0.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PRIORITY_FRONTIER_v1.27.0.md) | Earlier priority frontier retained in the package. |
| [critical_path.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/critical_path.json) | Historical dependency/critical path view. |
| [execution_tracker.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/execution_tracker.json) | Historical execution view, not current runtime truth. |
| [STAGE_HANDOFF_REGISTRY.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/STAGE_HANDOFF_REGISTRY.json) | Historical handoff registry. |
| [autonomous_enterprise_stage_registry.json](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/autonomous_enterprise_stage_registry.json) | Historical enterprise stages. |
| [portfolio_focus.py](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/portfolio_focus.py) | Historical focus derivation utility; verify before executing. |
| [portfolio_traverse.py](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/portfolio_traverse.py) | Historical traversal utility; verify before executing. |
| [portfolio_validate_and_focus.py](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/portfolio_validate_and_focus.py) | Historical validation and focus utility; not canonical compiler assurance. |
| [WORLD_MODEL_AND_CURRENT_META_VIEW.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/WORLD_MODEL_AND_CURRENT_META_VIEW.md) | World model and strategic context lineage. |
| [WORLD_MODEL_DISCOVERY_AND_MEMORY.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/WORLD_MODEL_DISCOVERY_AND_MEMORY.md) | Historical discovery/persistence design. |
| [REUSABLE_MEMORY_GRAPH_STAGE_RUNBOOK.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/REUSABLE_MEMORY_GRAPH_STAGE_RUNBOOK.md) | Historical Memory graph qualification and integration. |
| [EIE_CEG_AUTONOMOUS_INTELLIGENCE_CONVERGENCE.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/EIE_CEG_AUTONOMOUS_INTELLIGENCE_CONVERGENCE.md) | Historical intelligence acquisition and graph evaluation seam. |
| [GAR_STRATEGIC_CONTEXT_AND_DELEGATION.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/GAR_STRATEGIC_CONTEXT_AND_DELEGATION.md) | Architecture and delegated realization boundary. |
| [LEVERAGE_MESH_NORTH_STAR.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/LEVERAGE_MESH_NORTH_STAR.md) | Strategic leverage thesis and capability composition. |
| [SHARED_ENTERPRISE_CAPABILITY_MESH.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/SHARED_ENTERPRISE_CAPABILITY_MESH.md) | Cross-enterprise reuse design. |
| [AUTONOMOUS_ENTERPRISE_EXECUTION_ROADMAP.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/AUTONOMOUS_ENTERPRISE_EXECUTION_ROADMAP.md) | Historical economic entity realization roadmap. |
| [AUTONOMOUS_ENTITY_ADMISSION_GATE.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/AUTONOMOUS_ENTITY_ADMISSION_GATE.md) | Historical enterprise admission gate design. |
| [AUTONOMOUS_FACTORY_POSITION.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/AUTONOMOUS_FACTORY_POSITION.md) | Historical factory strategy and constraints. |
| [BRANCH_ECONOMICS_AND_PROMOTION.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/BRANCH_ECONOMICS_AND_PROMOTION.md) | Branch prioritization and economic rationale. |
| [LEARNING_FOUNDRY_POSITION.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/LEARNING_FOUNDRY_POSITION.md) | Historical learning capability placement. |
| [PROGRAM_EXECUTION_NODE_EVOLUTION.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/PROGRAM_EXECUTION_NODE_EVOLUTION.md) | Historical CTO/Program Execution relationship and cutover concepts. |
| [CI_CONSTELLATION_FACTORY_ASSURANCE.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/CI_CONSTELLATION_FACTORY_ASSURANCE.md) | Historical CI evidence and factory assurance integration. |
| [LAUNCH_READINESS_FRONTIER.md](https://github.com/Quantum-L9/l9-wip/blob/c692debdcbf57cac4903c44e16af1f999bd85616/strategic-plan/Strategic_Plan_v1.29.6/LAUNCH_READINESS_FRONTIER.md) | Historical proof-producing frontier. |

For full business branches, runbooks, evidence packs and every handoff, navigate the complete v1.29.6 directory in §4.1 rather than copying all files. Historical source documents may reference older artifact filenames that are not themselves present in the inspected branch. Use the recorded lineage and retrieve the actual bytes when material.

### 4.4 Historical Planner skill source
**Branch:** `strategic-plan-v1.26.0`; [complete l9-planner-agent directory](https://github.com/Quantum-L9/l9-wip/tree/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent). The inspected `SKILL.md` calls itself v1.1.0 and describes working, non-admitted Plan stewardship. It is a historical donor; current Cursor-Governance mode and installed skills govern actual use.

| Source | Navigation purpose |
|---|---|
| [README.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/README.md) | Human-facing skill guide. |
| [SKILL.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/SKILL.md) | Historical Planner behavior and activation contract. |
| [expertise_model.yaml](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/expertise_model.yaml) | Skill expertise description. |
| [acceptance-probes.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/references/acceptance-probes.md) | Historical acceptance probes. |
| [authority-and-source-seams.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/references/authority-and-source-seams.md) | Source/authority binding guidance. |
| [planning-artifacts-and-handoff.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/references/planning-artifacts-and-handoff.md) | Working artifacts and handoff guidance. |
| [priority-and-leverage.md](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/references/priority-and-leverage.md) | Priority and leverage method. |
| [working-plan-regression-cases.json](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/references/working-plan-regression-cases.json) | Historical regression cases. |
| [test_validate_working_plan.py](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/scripts/test_validate_working_plan.py) | Local structural tests; inspect actual execution path first. |
| [validate_working_plan.py](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/scripts/validate_working_plan.py) | Historical working-plan structural validator. |
| [skill_intelligence_report.yaml](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/skill_intelligence_report.yaml) | Skill development intelligence report. |
| [openai.yaml](https://github.com/Quantum-L9/l9-wip/blob/d98727188735841d4ff9be0445e092431d3e2dd8/l9-planner-agent/agents/openai.yaml) | Historical host metadata. |

## 5. Meta-Planner skill and evolution architecture
**Branch:** `skills`; [complete l9-meta-planner skill directory](https://github.com/Quantum-L9/l9-wip/tree/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner). This is an additional first-class donor, distinct from the candidate Node roots in §2. The inspected skill identifies itself as v0.2.0, Form 1; the roadmap describes Form 2 hosted cooperation and Form 3 Gate-routed Node as future, proof-gated realizations. No installation, dispatch or deployment is inferred.

| Source | Navigation purpose |
|---|---|
| [README.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/README.md) | START HERE: purpose, input evidence, advisory output and reviewer boundaries. |
| [SKILL.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/SKILL.md) | Activation, exact authority binding and bounded reasoning-about-reasoning. |
| [ROADMAP.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/ROADMAP.md) | Form 1 skill → Form 2 hosted cooperation → Form 3 Gate-routed Node. |
| [INVARIANTS.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/INVARIANTS.yaml) | Skill-local consumption checks subordinate to actual canonical law. |
| [analysis-protocol.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/references/analysis-protocol.md) | Decision-sensitive effort: VOI vs VOC, evidence lineage, framing, alternatives, causality and lessons. |
| [authority-and-interop.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/references/authority-and-interop.md) | Authority, interoperability and handoff constraints. |
| [validation-and-acceptance.md](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/references/validation-and-acceptance.md) | Acceptance procedure and proof limitations. |
| [context-index.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/context-index.yaml) | Lazy context routing for the historical skill. |
| [expertise_model.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/expertise_model.yaml) | Historical expertise scope. |
| [skill-metadata.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/skill-metadata.yaml) | Historical skill identity and metadata. |
| [skill_intelligence_report.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/skill_intelligence_report.yaml) | Skill development/learning evidence. |
| [context_index.py](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/scripts/context_index.py) | Historical context resolver; verify before executing. |
| [validate_analysis.py](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/scripts/validate_analysis.py) | Historical conservative analysis validation; not native producer acceptance. |
| [openai.yaml](https://github.com/Quantum-L9/l9-wip/blob/7943fb273ea19372ae4de7c31714339a03d0832f/skills/l9-meta-planner/agents/openai.yaml) | Historical host adapter metadata. |

**Use:** evaluate an actual recorded planning decision or episode, identify one decision-relevant and falsifiable lesson, preserve contrary evidence and compare a later decision. Missing canonical episode may support a provisional diagnostic only. Do not infer private thoughts, grant authority, rewrite the Planner, act as a governing board or mutate Strategy. Use the current metacognitive artifact contract where all prerequisites genuinely hold.

## 6. IdeaOS — adjacent strategic cognition and portfolio architecture
**Main corpus:** [IdeaOS main snapshot](https://github.com/Quantum-L9/IdeaOS/tree/912cc695199122b0b98b831edd40f92f008106f1). This is the upstream idea-development and decision-adjudication corpus. IdeaOS remains owner of its idea lifecycle and artifacts; its candidate decisions are inputs to applicable Strategic Authority, not automatic Plan changes. Do not mistake a decision-node vote for authorization to mutate Strategy.

| Source | Navigation purpose |
|---|---|
| [00_OPERATING_MODEL.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/00_OPERATING_MODEL.md) | Governed reasoning OS: doctrine, cognitive modules, contracts, runtime, evaluation and learning. |
| [01_PIPELINE_STATE_MACHINE.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/01_PIPELINE_STATE_MACHINE.md) | Idea pipeline transitions and gating. |
| [02_AUTHORITY_BOUNDARIES.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/02_AUTHORITY_BOUNDARIES.md) | Separation of idea expansion, adjudication, promotion, execution and learning. |
| [03_ARTIFACT_MODEL.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/03_ARTIFACT_MODEL.md) | Idea artifact representation and ownership. |
| [04_MIGRATION_FROM_V10.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/04_MIGRATION_FROM_V10.md) | Historical migration context. |
| [05_EXPANSION_STAGE.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/05_EXPANSION_STAGE.md) | Idea expansion architecture. |
| [06_CANONICAL_IDEA_LIFECYCLE.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/architecture/06_CANONICAL_IDEA_LIFECYCLE.md) | Idea lifecycle design. |
| [09_DECISION_NODE.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/protocols/09_DECISION_NODE.md) | Decision-node procedure. |
| [SKILL.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/SKILL.md) | Decision-node behavioral entrypoint. |
| [node-operating-contract.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/node-operating-contract.md) | Decision-node scope and operating contract. |
| [polycognitive-board.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/polycognitive-board.md) | Independent expert perspectives, dissent and decision-vs-realization depth. |
| [red-team-protocol.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/red-team-protocol.md) | Adversarial decision review. |
| [three-perspective-swot.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/three-perspective-swot.md) | Alternative evaluative perspectives. |
| [realization-depth-doctrine.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/realization-depth-doctrine.md) | Bounded proof versus deeper realization choices. |
| [business-plan-handoff.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/references/business-plan-handoff.md) | Handoff from decision toward business planning. |
| [decision-output.schema.json](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/schemas/decision-output.schema.json) | Decision-node output contract. |
| [node-input.schema.json](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/modules/idea-expander-decision-node/schemas/node-input.schema.json) | Decision-node input contract. |
| [strategic.md](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/thinking_archetypes/strategic.md) | Strategic reasoning archetype. |

### 6.1 Idea Graph portfolio context: especially relevant to the Planner/CEG seam
**Branch:** `feat/idea-graph-portfolio-context-v2`; the following is a branch design and implementation corpus, not a demonstrated deployed integration. Its architecture explicitly distinguishes IdeaOS-authored source-grounded projections from CEG-derived cross-idea ranking, intersections and leverage. This is a useful analogous design for Plan → CEG → Planner, not proof that the Strategic Plan projection is already implemented.

| Source | Navigation purpose |
|---|---|
| [07_IDEA_GRAPH_PORTFOLIO_CONTEXT.md](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/architecture/07_IDEA_GRAPH_PORTFOLIO_CONTEXT.md) | START HERE: ownership, projection/context round trip, evidence-bound graph intelligence. |
| [portfolio.py](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/src/ideaos/portfolio.py) | Branch implementation of portfolio concern. |
| [idea_graph_projection.schema.json](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/src/ideaos/resources/schemas/idea_graph_projection.schema.json) | Source-grounded IdeaOS projection schema. |
| [idea_graph_context_request.schema.json](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/src/ideaos/resources/schemas/idea_graph_context_request.schema.json) | Context request schema. |
| [idea_graph_context_packet.schema.json](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/src/ideaos/resources/schemas/idea_graph_context_packet.schema.json) | CEG-derived context packet schema. |
| [test_idea_graph_context.py](https://github.com/Quantum-L9/IdeaOS/blob/b908ea8c256f6892d418fdc13f2df2d743546b92/tests/test_idea_graph_context.py) | Branch test source; not an executed test receipt. |

### 6.2 IdeaOS compressed donor archive locator (contents uninspected)
The following exact ZIP paths are potentially relevant to historical strategic reasoning, autonomous organizational design and improvement. Their internal documents were **not inspected**: GitHub Fetch rejected binary blobs (UTF-8 text only). Do not claim the archives contain a specific Planner/Meta-Planner specification until retrieved and unpacked. Inspect manifest, original source coordinates, decision ledger and semantics first; preserve exact archive digest and member paths if subsequently cited.

| Archive | Git blob SHA-1 | Why inspect (filename-based hypothesis) |
|---|---|---|
| [canonical_ai_coding_l9_unpack_and_blue_sky_prompts__2026_08_05.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/Ideas%200/Business%20Plans/canonical_ai_coding_l9_unpack_and_blue_sky_prompts__2026_08_05.zip) | `ca81a859493d6d6c8968752226b12fd6020e7bdf` | Blue Sky / strategic exploration methods candidate |
| [l9_repo_reality_maintainer_pack.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/Ideas%200/l9_repo_reality_maintainer_pack.zip) | `d0d6210f9c6235b3130adc2b8f71372537f6ea21` | Operational reality maintenance candidate |
| [autonomous_improvement_system_v8_battle_test_dossier.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/Ideas%201/autonomous_improvement_system_v8_battle_test_dossier.zip) | `2cfc0f37b39e310d742f5f1b73bc60dd93a3098a` | Autonomous improvement lineage candidate |
| [reasoning_agent_v2_autonomous_companies_v8_dossier.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/Ideas%201/reasoning_agent_v2_autonomous_companies_v8_dossier.zip) | `f2f4b3a9ee937ab6c26da3af96e0143db6e34881` | Autonomous company reasoning candidate |
| [venture_forge_operating_platform_pack.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/Ideas%202/venture_forge_operating_platform_pack.zip) | `5e16d1dec732222c8b5aa9b4a6f3ef71abf0aa9f` | Venture/portfolio operating model candidate |
| [Idea_L9_Factory_IdeaOS_Final_Pack_v3_FINAL_GO.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/ideas%20new/Idea_L9_Factory_IdeaOS_Final_Pack_v3_FINAL_GO.zip) | `06640fc52ab4083ccdae1c0b080f6df0b4b43b2b` | Factory architecture/decision lineage candidate |
| [idea_lcto_evolution.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/ideas%20new/idea_lcto_evolution.zip) | `a7df1e6c1822f93cd4356a85aaf8fcbb7594a19c` | CTO/strategy boundary donor candidate |
| [idea_lcto_evolution_FINISHED.zip](https://github.com/Quantum-L9/IdeaOS/blob/912cc695199122b0b98b831edd40f92f008106f1/Ideas/ideas%20new/idea_lcto_evolution_FINISHED.zip) | `bcd0f5e0103112476d81deb9796c878a3ee5f385` | Later-labelled CTO evolution donor; supersession not assumed |

## 7. Shared capability architecture donors (read only when relevant)

These WIP branches are complementary designs, not requirements to create new Nodes or block initial Planner commissioning. Use configuration before construction and reconcile against the actual current constellation.

### Reasoning Plane
[Complete Reasoning Plane development pack](https://github.com/Quantum-L9/l9-wip/tree/fb0ae95620cea0dc3f48aa009056ddb755d69640/L9_Reasoning_Plane_Dev_Pack_v2.0.0); [StrategicReasoningAdapter for Agent Consumers](https://github.com/Quantum-L9/l9-wip/blob/fb0ae95620cea0dc3f48aa009056ddb755d69640/L9_Reasoning_Plane_Dev_Pack_v2.0.0/docs/AGENTOS_STRATEGIC_REASONING_ADAPTER.md). The latter specifies a shared adapter for request compilation, receipt joining and digests across formal/probabilistic/numerical reasoning. It explicitly excludes final strategic authority, tool execution, scheduling and a fourth reasoning engine. Do not duplicate it inside Planner or Meta-Planner.

### AgentOS
[Complete AgentOS candidate pack](https://github.com/Quantum-L9/l9-wip/tree/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS).
| Source | Navigation purpose |
|---|---|
| [BOUNDARY.yaml](https://github.com/Quantum-L9/l9-wip/blob/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS/BOUNDARY.yaml) | Generic ownership and exclusions. |
| [PROFILE_CONTRACT.md](https://github.com/Quantum-L9/l9-wip/blob/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS/PROFILE_CONTRACT.md) | Candidate declarative profiles, compilation and activation/admission separation. |
| [SEMANTIC_CONTRACTS.md](https://github.com/Quantum-L9/l9-wip/blob/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS/SEMANTIC_CONTRACTS.md) | Generic manifestation, objective, Work Item, context, decision and ActionIntent semantics. |
| [AUTONOMY_CONTRACT.md](https://github.com/Quantum-L9/l9-wip/blob/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS/AUTONOMY_CONTRACT.md) | Bounded autonomy and delegation candidate. |
| [ROADMAP.md](https://github.com/Quantum-L9/l9-wip/blob/9db74763ec033756788f8d835d1e7deb97a6495e/L9-AgentOS/ROADMAP.md) | Historical staged realization. |

## 8. Reconciliation and activation requirements for future agents

1. Establish the task: strategic planning, Plan mutation, metacognitive analysis, architecture, implementation, or independent verification. Route to the existing rightful owner; do not combine roles merely because the same model can perform them.
2. Bind current governing authority and projections, actual Plan revision, Strategic Intent, Objectives and Current Meta View. Resolve current Plan through its governed retrieval path before considering creation or migration. Distinguish absent Plan from inaccessible Plan.
3. Read §2 for product architecture, §3 for intent and original evidence, §4 for working-plan migration and §5 for Meta-Planner behavior. Use §6/§7 only where the decision calls for them. Follow the directory roots and their native manifests for the full relevant closure; do not copy all donor files into Cursor-Governance.
4. Reconcile every selected strategic target and commitment against the current admitted Plan and latest Founder decisions. Preserve history, stable identity, supersession and unresolved conflicts. Historical status, old repo SHA, proposed deployment and archived architecture are not live evidence. One Plan, one governed mutation path.
5. Preserve the boundary: Planner/Plan Keeper owns strategy within granted authority; Meta-Planner owns advisory analysis of planning reasoning; IdeaOS owns idea maturation; Memory supplies governed persistence/retrieval; State supplies durable execution mechanics; CEG supplies qualified operational graph intelligence; GAR owns architectural reasoning; the Semantic Compiler owns deterministic realization; CTO and actual execution owners perform authorized work. None derives authority simply by receiving an artifact.
6. Keep initial Planner commissioning independent of optional graph analytics, CEG strategic projection, hosted Meta-Planner or future AgentOS where the current admitted Memory/Planner path suffices. Full live use still requires proven applicable admission, persistence, readback and fresh-session recovery. Do not invent a second Plan store or graph engine.
7. If required for realization, route genuinely missing generic capabilities to their source owners and compile required control-plane Nodes using the Semantic Compiler. Do not bypass the compiler or manually patch generated outputs. This index does not authorize implementation, deployment, repository creation or changes to Foundation.
8. Preserve exact planning episodes, proposed revisions, admission decisions, outcome evidence and subsequent lesson applicability. Qualify Meta-Planner through a genuine Planner → Meta-Planner → Planner teaching loop; advice alone cannot mutate strategy. Compare observed later decisions and outcomes rather than claiming improvement from the existence of a lesson.

## 9. Revision register and census limitations

Pinned links identify a repeatable source location, not current admission. Source tree enumeration verified file/directory coordinates in the inspected revisions. Selected README, role/authority, architecture-expression, skill and portfolio-context texts were inspected for navigation and status. Other indexed entries are locators, not claims that every file has been read or validated.

| Repository | Branch | Immutable revision |
|---|---|---|
| `Quantum-L9/l9-wip` | [node-l9-planner-metaplanner](https://github.com/Quantum-L9/l9-wip/tree/fdb17bffe2c784fdb1842d0f085acb97ca5b6545) | `fdb17bffe2c784fdb1842d0f085acb97ca5b6545` |
| `Quantum-L9/l9-wip` | [skills](https://github.com/Quantum-L9/l9-wip/tree/7943fb273ea19372ae4de7c31714339a03d0832f) | `7943fb273ea19372ae4de7c31714339a03d0832f` |
| `Quantum-L9/l9-wip` | [strategic-plan-v1.29.6](https://github.com/Quantum-L9/l9-wip/tree/c692debdcbf57cac4903c44e16af1f999bd85616) | `c692debdcbf57cac4903c44e16af1f999bd85616` |
| `Quantum-L9/l9-wip` | [strategic-plan-v1.27.12](https://github.com/Quantum-L9/l9-wip/tree/f0a6c645d652a7c13d99cab2199322a22d9b198b) | `f0a6c645d652a7c13d99cab2199322a22d9b198b` |
| `Quantum-L9/l9-wip` | [strategic-plan-v1.26.0](https://github.com/Quantum-L9/l9-wip/tree/d98727188735841d4ff9be0445e092431d3e2dd8) | `d98727188735841d4ff9be0445e092431d3e2dd8` |
| `Quantum-L9/l9-wip` | [strategic-plan-v1.19.0](https://github.com/Quantum-L9/l9-wip/tree/ae237562a1390e53636629881565fe96ee6ec81c) | `ae237562a1390e53636629881565fe96ee6ec81c` |
| `Quantum-L9/IdeaOS` | [main](https://github.com/Quantum-L9/IdeaOS/tree/912cc695199122b0b98b831edd40f92f008106f1) | `912cc695199122b0b98b831edd40f92f008106f1` |
| `Quantum-L9/IdeaOS` | [feat/idea-graph-portfolio-context-v2](https://github.com/Quantum-L9/IdeaOS/tree/b908ea8c256f6892d418fdc13f2df2d743546b92) | `b908ea8c256f6892d418fdc13f2df2d743546b92` |
| `Quantum-L9/l9-wip` | [node-l9-reasoning-plane](https://github.com/Quantum-L9/l9-wip/tree/fb0ae95620cea0dc3f48aa009056ddb755d69640) | `fb0ae95620cea0dc3f48aa009056ddb755d69640` |
| `Quantum-L9/l9-wip` | [node-l9-agentos](https://github.com/Quantum-L9/l9-wip/tree/9db74763ec033756788f8d835d1e7deb97a6495e) | `9db74763ec033756788f8d835d1e7deb97a6495e` |
| `Quantum-L9/.github` | [main](https://github.com/Quantum-L9/.github/tree/56e0bb2570e32f45c9df3828348212e1e48f4dcd) | `56e0bb2570e32f45c9df3828348212e1e48f4dcd` |
| `Quantum-L9/Cursor-Governance` | [main](https://github.com/Quantum-L9/Cursor-Governance/tree/6067eef5147649605b66a5136b0318c84c37e1d2) | `6067eef5147649605b66a5136b0318c84c37e1d2` |

**Coverage:** enumerated 44 `l9-wip` branch names and nine IdeaOS branch names. Inspected the complete trees for the four numbered working-plan branches, Planner/Meta-Planner candidate branch, skills branch, relevant shared-capability branches and all nine IdeaOS branch heads (filename/structure census). No claim of an exhaustive search of all WIP branch contents, all Git history, deleted branches, private conversation exports, archive members or all pull requests. The direct product candidate pack, expression pack and Meta-Planner skill are discoverable in WIP; IdeaOS contains adjacent reasoning/portfolio sources and the archive candidates listed above. The source-coordinate registers may identify further original materials; follow them if actual original evidence is needed. No external runtime, current Plan admission, compiler or independent semantic qualification was performed for this index.

## 10. Roadmap reference

Add only a link to this index in the roadmap:

> **Planner and Meta-Planner source corpus:** See [Planner & Meta-Planner Source Index](./PLANNER_META_PLANNER_SOURCE_INDEX.md) for original architecture, semantic candidates, historical Plan graphs, skill and metacognition designs, IdeaOS portfolio context, and current-authority reconciliation requirements. Consult the relevant source owner before planning, realizing or revising these capabilities.

Maintain this index as navigation, not a second source of semantic truth.
