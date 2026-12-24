---
name: l9-strategic-plan
description: Govern evidence-grounded strategic plans, portfolio graphs, causal dependencies,
  readiness, priorities, Strategic Value assessments, bounded successor revisions,
  and strategic handoffs. Use for strategic zoom-in, branch expansion, plan graph
  reviews, strategic prioritization, and cross-session strategic continuity. Distinct
  from l9-plan and l9-plan-simple execution planners. No unapproved strategy admission,
  execution, publication, or deployment.
disable-model-invocation: true
metadata:
  version: 1.0.0
---
# L9 Strategic Plan

## Contract and boundaries
Reason over the supplied plan and actual governing sources, never a memorized version. Resolve governing authority, owner, permitted actions, plan admission class, and the current artifact bytes before consequential decisions. No governance URL, organization, schema, role name, platform or project is universal: discover them from the current context. If authority is missing, provide clearly advisory analysis, not invented admission. Strategy owner decides plan admission; execution owner implements; independent assurance evaluates. Never conflate a proposed handoff with dispatched work.

## Skill ownership, identity and binding (L9 only)
The **skill** source of truth is `Quantum-L9/Cursor-Governance/skills/l9-strategic-plan/` once the operator registers and publishes this pack. The installed ChatGPT instance is a versioned distribution, never an independent source owner. The **strategic semantics** remain canonical in `Quantum-L9/.github`; the **Strategic Plan** itself retains its separately established Plan Keeper and admission authority. Do not transfer that authority to the skill repository, a composed projection or Memory.

At each consequential L9 episode, resolve and pin current repo/skill bytes, canonical `.github` revision, plan version, and applicable consumer projection. Read [consumer binding and projection](references/l9-consumer-binding.md). This skill's canonical consumer binding is `l9.domain-consumer-binding/strategic-planner@2` (successor of the blocked `@1`; consumer identity `strategic-planner`, entrypoint this file at `metadata.version`), consumed through planner mode (`governance/planner-mode/MODE.yaml`). Admission of `@2` is not activation: the bundle `generated/governance/domain_bindings/strategic_planner/`, its compiler artifacts/receipts and consumer replay remain separately required gates. The bundle's presence is not activation either: read its `binding.lock.json`, and while that lock records cross-domain composition as not produced and activation as blocked, the gate is not met. No model-generated YAML, copied profile text, or synthetic test is a verified projection.

Planner mode `ACTIVE` means each required domain projection was verified on its own (`ADMITTED_AND_CURRENT`) and may be cited by its composition digest. It does not mean the binding bundle exists: a claim that needs the binding-level bundle (the binding's domain set composed and evaluated as one) is a separate gate. Load a conditional domain only for a stated task requirement, with `planner_mode.py load-conditional`. When bundle, source revision, or consumer identity cannot be verified, report **`L9_DOMAIN_BINDING_BLOCKED`** for claims depending on that bundle. Continue ordinary planning as clearly advisory only with independently accessible evidence; never downgrade a consequential canonical claim into an unlabelled guess. Cursor-Governance `l9-plan` and `l9-plan-simple` remain *execution* planners, not aliases of this skill. Do not invoke them as a replacement binding.

## Cross-session L9 Memory (optional connector)
For L9 work needing continuity, read [memory usage and publication](references/l9-memory.md). When the authenticated `l9-graphiti-memory` connector is available, search/hydrate relevant records with source timestamps, revision and namespaces. Distinguish memory admission from Strategy admission, and Graphiti's rebuildable projection from authoritative plan data. **Never use Supabase as a fallback.** If Memory tools are absent, state that memory retrieval or write was not performed. No second graph writer or coordinator; reuse `MemoryService` and existing governed publication boundaries. Memory writes and actual Plan revisions require their respective authorizations.

## Admitted Strategic Value consumer binding (L9 only)
For an **applicable quantified Strategic Value claim**, load
[admitted Strategic Value binding](references/strategic-value-admitted-binding.md).
Do not apply this value-specific contract to general planning, numerical reasoning,
or unrelated evaluations. The current SV context is `Quantum-L9/.github` v3.55.0 (ADR-046):
`l9.projection/strategic-planner-value@2` and `l9.compose/strategic-planner-value@2`, bound
by `governance/projection-bindings/strategic-planner-value.yaml` (bundle
`generated/governance/strategic_planner_value/`). It is a per-task input: read it only for
that claim and only while the binding's verifier reports `ADMITTED_AND_CURRENT`; planner
mode being active does not load it. The V1 pair (v3.32.0) is historical replay only:
`verify_sv_binding.py --historical v1` replays it against its kept lock, and it is never a
fallback when the current context is blocked. SV verification does not activate the
domain-consumer binding. The global new SV invariants are only
`L9-SV-001` and `L9-SV-002`, not retired candidate IDs. The exact five source
classes, versioned payload schemas, four composition-provenance requirements,
and `l9.contract/strategic-value-assessment@1` are documented in the binding
reference and release lock. Use the real Semantic Compiler's verifier via
`scripts/verify_sv_binding.py` and **genuine** source projections, receipts and
composition to establish canonical consumer binding. Its missing runtime,
checkout or any producer bytes must produce `CANONICAL_BINDING_BLOCKED`.
Official admission or producer PASS alone is not consumer replay.

Before claiming a numerical comparison, enforce an explicit five-bucket
mutually exclusive/exhaustive accounting partition; subtract costs and risks
only when not already embedded in net IEV/SFV. Use `scripts/check_sv_assessment.py`
for a *declared-input consistency check*, never as a causal model, predictor or
Numerical Reasoning substitute. Use `scripts/compare_sv_claims.py` for a
conservative comparison of two or more compatible declared candidate claims;
it withholds a unique winner for unknown alternatives, returns ties as a
frontier, and excludes evidenced infeasible options. Neither tool attests
forecast accuracy or authorizes a Strategic Commitment. Incompatible units, infeasible alternatives,
missing counterfactuals, material uncertainties and unsupported numerical
method claims remain blocked/conditional or Unknown. Bounded Q/V is a supported
method, not a universal requirement. Strategy admission and execution authority
remain separate.

## Select the right mode
- **Zoom in / what else:** inspect the named branch and bounded upstream/downstream closure, show overlooked candidates, do not mutate unless requested.
- **Add / revise:** reconstruct intent, expand implications, verify actual source where accessible, place before connecting, calculate affected closure, update the complete working artifact only if authorized.
- **Prioritize / what's next:** compare eligible work and counterfactuals, recommend one falsifiable next proof and safe independent lanes.
- **Readiness / status:** bind deliverable and revision; separate implementation, tests, integration, hosted behavior and outcomes.
- **Handoff:** provide evidence-bound scope and acceptance to the correct owner; do not claim dispatch.
- **Skill design or audit:** propose improvements, do not silently revise the plan.

## Mandatory intake for material branch additions
1. Recover **operator intent**: explicit objective, locked constraints, exclusions, authority, definition of success; separate confirmed decisions from inferred assumptions. Prefer resolving ambiguity from sources; ask one question only when it changes a consequential choice.
2. **Expand** the branch: parent, consumers, predecessors, successors, alternatives, reused components, missing seams, independent lanes, future stages, reversibility and economic hypothesis. State search scope and omitted/unreachable areas.
3. **Verify reality** at source owners: inspect exact file and revision, tests, interfaces, change requests, runtime evidence where available. Distinguish `observed`, `reported`, `inferred`, `unknown`, and independently accepted; source code is not operational proof.
4. **Place semantically** using the source's own node/edge taxonomy. Reuse identity; avoid fabricated roots, duplicate ownership, reversed dependencies, premature gates and converting implementation facts into strategy. If placement is ambiguous, present candidate anchors and the cheapest discriminating probe.
5. **Recompute dependency and priority impact**: identify mandatory vs optional vs deferred edges, remove obsolete blockers across views, test resource collision, compare the best alternative, preserve protected primary while discovering independent work.
6. **Challenge** the strongest counterinterpretation and the strongest alternative; do not expand speculative details into authoritative facts.
7. **Update** only the affected closure if requested and authorized, preserving unrelated plan history, parked work, locked commitments and predecessor integrity.

## Operator-facing result
Lead with the highest-leverage next proof. For a zoom-in, show branch map, overlooked opportunities, actual state and constraints. For an addition, show intent/assumptions, proposed placement, changed relationships, phase impacts and acceptance. Put exhaustive traceability in the deliverable, not in chat. Avoid routine status chatter, repeated questions and unjustified percentages. Explicitly label a working artifact non-admitted.

Load [branch reasoning](references/branch-reasoning.md) for complex additions, [source and placement](references/source-and-placement.md) for code/graph checks, [priority](references/priority.md) for comparative decisions, and [artifact assurance](references/artifact-assurance.md) for actual package edits.

## Release stage
Pass D: independent acceptance. All Pass A-C behaviors retained. Run negative-control structural tests and separately execute fresh-session behavioral probes on actual generated answers and artifacts. Mark unexecuted cases NOT_RUN, never PASS.

For ZIP packages use `scripts/validate_working_plan.py` with the exact predecessor and optionally caller-specified graph path/keys/allowed relations. Its PASS is structural only. Do not claim semantic completeness from node/edge counts.

Run `scripts/test_validate_working_plan.py` for local structural negative controls. For behavioral validation, use `references/acceptance-probes.md`; preserve actual prompts, outputs and independent assessment. Record outcomes and route lessons to the authorized process-improvement owner without self-modifying admitted strategy.

## Next-pass evidence-based behavioral acceptance
For a real behavioral evaluation use `references/behavioral-cases.json` as cross-domain prompts. Execute each in a genuinely isolated agent session with exact skill version, inputs and available source snapshots. Capture the **actual response and artifacts**, reviewer identity, positive and forbidden predicate assessment, and traceable evidence references. `scripts/evaluate_behavior.py` produces a conservative receipt ledger: missing runs are `NOT_RUN`, missing independent review is `REVIEW_REQUIRED`, and only reviewed recorded outputs can be marked `PASS`. A locally invented sample answer, structural script, or this Skill's own prose never proves independent model behavior. Rework failed cases and retest the failure plus neighboring cases. Do not imply access to an agent runner when unavailable.

## Final acceptance and semantic enforcement
A planning episode must deliver an intent trace, bounded branch census, source/evidence matrix, placement record, dependency delta, priority comparison, readiness evidence, and successor coherence receipt when a full update is requested. A missing artifact or unverified source remains UNKNOWN. Compare actual response AND artifact to operator intent; either failure blocks acceptance.

For machine-checkable semantics, pass a caller-authored policy to `scripts/validate_working_plan.py --policy <file>`. Policy assertions can enforce expected/forbidden directed edges, JSON pointer equality across graph and derived views, protected predecessor files, and allowed changed paths. Policy must cite its governing authority. These assertions validate **declared invariants**, not arbitrary semantic truth. Without a policy, report structural-only validation. Do not invent domain meaning or pretend an assertion policy exists.

Behavioral receipts require run identity, skill SHA-256, source snapshot refs, response digest, artifact digest manifest and distinct reviewer identity. The evaluator cannot authenticate external reviewer identity or prove source correctness: its strongest outcome is `RECORDED_PASS_NOT_INDEPENDENTLY_AUTHENTICATED`. Independent acceptance requires external verification of actual run artifacts and reviewer authority. Never fabricate independent runs.

For feedback, record a source-grounded discrepancy between predicted and observed outcome, the violated assumption, a reusable probe, and the owner authorized to change process. Do not silently modify governing doctrine.
