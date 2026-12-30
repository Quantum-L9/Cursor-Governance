# Changelog

This file is historical and non-authoritative. Machine-readable semantic owners declared by `runtime/MANIFEST.yaml` govern runtime behavior.

## Unreleased - 2026-12-30

### GAR consumes gar@3

- `integrations/DOMAIN_SEMANTICS_BINDING.yaml` 0.1.0 -> 0.2.0 names `l9.domain-consumer-binding/gar@3` (`.github` v3.65.0, ADR-060). Architecture, governance, evidence-provenance and capabilities-dependencies move to `@2`; contracts-conformance stays `@2`. The shared selection in `governance/architect-mode/MODE.yaml` moves with it.
- Each `@2` view holds everything its `@1` held and adds admitted sections. A record judged against the earlier architecture view is `SEMANTICS_STALE` and needs a new check.
- The predecessor input stays: gar@3 leaves five predecessor selections undisposed and still blocks `consumer_migration`. Pack version stays 0.8.4, the version gar@3 binds.

## Unreleased - 2026-12-29

### The First-Order decision comes before the design, and the run shows it (GAR-EVAL-066)

- Two fresh evaluation sessions chose a design, wrote the First-Order decision afterwards, and recorded the opposite order. The rule stood in `SKILL.md` step 10; nothing checked it.
- `scripts/validate_architecture_synthesis.py --owed`, the step before any pattern is chosen, now needs `--first-order <decision file>` and refuses without a complete decision. It prints the existing `FIRST_ORDER_DECISION_BOUND` event at its own clock, and only while the record holds no design.
- `scripts/validate_run_state.py` refuses an entry into ARCHITECT without that event before it, a changed decision, and event times that run backwards or fall outside the run (RS-041). No event type or record format is new. The event id is a checksum, not a signature.

## Unreleased - 2026-12-26

### One architectural runtime; architecture must show it used the admitted semantics (L9-GAR-SUCCESSOR-CONVERGENCE-01)

- `integrations/DOMAIN_SEMANTICS_BINDING.yaml`: GAR consumes `l9.domain-consumer-binding/gar@2` through architect mode's existing selection, control and pattern-first procedure. Nothing is copied. The predecessor architecture-intelligence input stays, per FND-D20.
- `contracts/ARCHITECTURAL_INTEGRITY.yaml` 0.7.1 -> 0.8.0: AI-006. A selected L9 architecture is a checked delta over current admitted semantics, inside the bound First-Order intervention.
- `scripts/validate_architecture_synthesis.py` judges the decision's artifact against obligations it recomputes from the verified views. Three recorded tasks live under `fixtures/architecture-synthesis/`.
- Run state gains `$.architecture.synthesis` and RS-040, reason codes `PATTERN_SYNTHESIS_NONCONFORMANT` and `SEMANTIC_BINDING_NOT_CURRENT`, and evals GAR-EVAL-062..066.
- `/architect` is an entry point into this runtime. Invocation permissions are unchanged. Pack version stays 0.8.4, the version gar@2 binds.
- `decisions/ADR-L9-GAR-008.yaml` records the decision.

### A run may claim only the state its record supports (L9-OPS-MCP-CORE-ACTIVATION-01)

- `scripts/validate_run_state.py` executes the predicates the state machine, evaluator registry, run-state and convergence contracts already declared. It verifies the architecture-intelligence and domain bindings itself instead of trusting the run; an unreadable predicate is UNKNOWN and blocks. No contract changed.
- The governance MCP serves this pack to a host without a checkout (`governance_command`, under architect mode's `hosted_execution`). It carries the files and runs the scripts here; it holds no GAR rule.

## Unreleased - 2026-10-21

### Architectural integrity clauses at top level (2026-10-24)

- `contracts/ARCHITECTURAL_INTEGRITY.yaml` 0.7.0 -> 0.7.1: core clauses AI-001..AI-005 were indented under `scope:` instead of the top-level `normative_clauses` the inherited governance-contract schema reads. They move to top level unchanged; `cross_rules` and everything else in the contract are untouched.

### One shared verifier; architecture intelligence admitted

- `scripts/verify_architecture_intelligence.py` is a thin adapter over `skills/l9-coding-agent/scripts/verify_canonical_binding.py`: every component, receipt, authority and admission check is the shared one. GAR keeps only the composed view, the run-state slot and citation.
- Strengthened by convergence: receipt inputs, artifact and lock producer, and the composition receipt's input binding are checked; currency reads hash-checked commit objects; an admitted bundle is re-verified against authority main (canonical origin, clean `semantics/`, producer role from `semantics/vocabulary.yaml`, upstream receipt schema).
- Admission uses the shared `resolve_admission`: an explicit decision record per exact candidate digest (AdmissionDecisionPacket semantics). The binding records the owner's 2026-10-21 decision for both candidates at `.github` main `7252e3b`. Live result: `ADMITTED_AND_CURRENT`, `LOADED`, authoritative citations.
- Reason codes for component and composition receipts are the shared verifier's (`RECEIPT_NOT_A_PASSING_PROJECTION`/`_COMPOSITION`, `RECEIPT_PAYLOAD_SCHEMA_MISMATCH`); an integrated revision without a decision is `ADMISSION_DECISION_RECORD_ABSENT`.
- CI's admitted-mode step requires `ADMITTED_AND_CURRENT`. ADR-L9-GAR-007 amended; AIB-009 added.

## 0.8.4 - 2026-10-15

### Architecture intelligence authority separation (audit remediation)

- The verifier now distinguishes `BUNDLE_VERIFIED` (coherent and current at the revision the bundle names) from `ADMITTED_AND_CURRENT` (admission resolved independently of `bundle.lock.json`). Only the latter is read as admitted law. `BOUND` is retired.
- Mode `admitted` (default) requires an authority checkout and resolves `refs/remotes/origin/main` itself. Mode `candidate` permits non-authoritative inspection only.
- Admission needs integration into authority main, currency at its tip, and an admission decision record. `Quantum-L9/.github` defines no such record, so integrated revisions are `ADMISSION_UNRESOLVED`; nothing is invented.
- Source-set closure: `expected_source_classes` must equal the pinned profile's sources at the authority revision (`EXPECTED_SOURCE_SET_MISMATCH`).
- `--cite SOURCE_CLASS:/POINTER` reads one namespaced fact with its exact source provenance; run state gains `citations`, `component_sources`, `mode`, `authoritative` and `assurance_limitations`, and RS-034 is tightened.
- Added a coherent-forgery regression: a bundle rewritten with every digest recomputed passes the hash checks but fails the canonical-producer replay.
- Amended `decisions/ADR-L9-GAR-007.yaml` with the dated audit-remediation decision.

## 0.8.3 - 2026-10-15

### Architecture intelligence input

- Added `integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml`: canonical architecture intelligence from `Quantum-L9/.github` (`l9.projection/architecture-intelligence@1` composed by `l9.compose/architecture-intelligence@1`) as a separate, explicitly loaded input, pinned by profile, composition, payload-schema, and source-class identity.
- Added `scripts/verify_architecture_intelligence.py`, the consumer verifier (BOUND / REJECTED / BLOCKED / STALE). It checks the producer's claims and implements no selector or composition semantics.
- Added the optional load `architecture_intelligence`, the run-state slot `$.architecture_intelligence`, its status enum and events, and RS-034. There is no fallback to the historical observer projection.
- `contracts/L9_ARCHITECTURE_PROFILE.yaml` is unchanged and keeps its runtime role.
- Added `decisions/ADR-L9-GAR-007.yaml`.

## 0.8.2 - 2026-09-27

### Validate & Repair hardening

- Applied `validate_repair_complete_align_and_harden` v1.0 against the complete v0.8.1 skill pack in full-readiness mode with modification explicitly authorized.
- Corrected release-version coupling in `validate_runtime_alignment.py`: the pack release version is now bound to `SKILL.md` and `runtime/MANIFEST.yaml`, while independently owned semantic artifacts keep their own versions unless their semantics change. Runtime compatibility is checked explicitly instead of forcing unrelated version churn.
- Made previously ad hoc readiness evidence reproducible in the shipped validator by checking state/action/transition integrity, required contract resolution, registered evaluator resolution, optional/historical manifest references, JSON Schema meta-validity, product-decision positive and negative behavior, and final-state hygiene.
- Fixed the ineffective unfinished-work marker regex, then hardened marker and residue detection without treating legitimate thin adapters, declarations, historical ADR text, or vendored reasoning source as defects.
- Added `ADR-L9-GAR-006.yaml` with finding-to-repair-to-validation traceability for this pass.
- Preserved all runtime architecture, L9 Architecture Profile, Reasoning Foursome source snapshots, intervention semantics, and product-decision schema v3 unchanged.

## 0.8.1 - 2026-09-27

### Recursive Alignment hardening

- Applied `recursive_architecture_alignment_auditor` v1.0 against the complete v0.8.0 skill pack with implementation explicitly authorized.
- Added first-class exact target binding to run state and intake: target identity, artifact type, material revision/version, inspection scope, correction scope, exclusions, inaccessible areas, ambiguity, and direct evidence must be explicit before whole-target claims or mutation.
- Added `TARGET_BINDING_UNRESOLVED`, target-bound convergence proof, and false-completion protection against similarly named target substitution or ambiguous scope.
- Separated inspection scope from correction scope so read authority cannot silently become mutation authority.
- Sharpened Signal Leverage versus Gate semantics: Signal Leverage owns semantic propagation eligibility/topology properties; Constellation.Gate retains concrete inter-node route selection, admission, routability, and routing-seam trust; Gate_SDK retains transport contract and client integration.
- Added conditional `CONTRACT_AND_CONFIGURATION` and `SECURITY` architecture lenses to cover canonical contract ownership, compatibility, configuration source-of-truth, trust boundaries, authn/authz, least privilege, unsafe execution surfaces, sensitive-data handling, and auditability when material; active material lens obligations now block STANDARD/DEEP plan promotion until evaluated and resolved or explicitly bounded.
- Expanded the system model to represent contracts, configuration authority, security boundaries, observability semantics, and validation ownership explicitly.
- Corrected stale reason-code wording that still referred to the retired GAR-owned First-Order architecture question.
- Added blocking evals `GAR-EVAL-057` through `GAR-EVAL-061` and deterministic runtime-alignment validation.
- Added `ADR-L9-GAR-005.yaml` documenting the root causes, rejected over-expansion, exact corrections, and validation evidence.

## 0.8.0 - 2026-09-26

### Added

- Promoted Signal Leverage to a first-class external reasoning primitive alongside First-Order, Second-Order, and Leverage.
- Vendored the complete `L9_REASONING_FOURSOME_PACK_v1.0.0` under `references/reasoning-foursome/`, including the standalone Signal Leverage kernel, foursome ownership matrix, validation gates, binding contract, and canonical leverage law.
- Added first-class run-state receipts for prediction propagation, observation propagation, signal write-back, topology observation, signal drag, validated shared gains, and unresolved propagation gaps.
- Added blocking evals `GAR-EVAL-052` through `GAR-EVAL-056` and signal-specific kill patterns for connectivity theater, authority laundering, runaway loops, and trapped shared gains.
- Added `decisions/ADR-L9-GAR-004.yaml` documenting the Triad-to-Foursome evolution and non-collision boundaries.

### Changed

- Replaced `REASONING_TRIAD_BINDING` with `REASONING_FOURSOME_BINDING`.
- Pre-architecture material reasoning now flows Second-Order BEFORE -> Signal Leverage propagation -> predicted Leverage before GAR may architect.
- Post-execution reasoning now flows Second-Order AFTER -> Signal Leverage observation propagation -> realized Leverage -> Signal Leverage evidence-bound write-back before convergence.
- Leverage no longer owns routing, signal topology, or write-back semantics; it owns systemic value, rank, score, fingerprint, compounding, and eligible shared-gain identification.
- Product Architecture Decision advances to schema v3 so material pre-architecture decisions project the Signal Leverage prediction-propagation receipt.
- The L9 Architecture Profile may constrain signal eligibility and boundaries when applicable but cannot choose topology, assert delivery, or promote returned evidence into authority.

### Preserved

- First-Order remains the sole intervention selector.
- Second-Order remains the sole consequence-model owner.
- GAR remains the architecture-realization owner and does not become a reasoning kernel.
- The L9 Architecture Profile remains architecture law and role hydration, not live inventory or signal runtime state.

## 0.7.0 - 2026-09-26

### Added

- Added `contracts/L9_ARCHITECTURE_PROFILE.yaml`, a conditional L9 constitution that hydrates GAR with eight hardened architecture invariants, an explicit semantic-collision map, canonical vocabulary, role semantics, and canonical flows without becoming a live asset inventory.
- Added profile-aware run state, First-Order handoff constraints, architecture-compliance gates, RAPID-mode hydration, and current-evidence role binding.
- Added `fixtures/l9-architecture-profile-hydration.json` and blocking behavior regressions `GAR-EVAL-042` through `GAR-EVAL-051`.
- Added high-signal kill patterns for profile-as-inventory, supporting-plane role collapse, participation-truth collapse, and participation control-plane leakage into steady-state execution.
- Added `decisions/ADR-L9-GAR-003.yaml` documenting the donor harvest, compression decision, rejected domain drift, runtime binding, and future repair map.

### Changed

- L9 architectural constraints now load before the Reasoning Triad so First-Order can reject architecturally illegal interventions before GAR realizes them.
- GAR now separates stable L9 role knowledge from current role-instance evidence, so it can understand Gate, Gate_SDK, Chassis, State, Evidence, Memory, Context, Research, Formal Reasoning, Reconciler, AgentOS, AgentProfile, communication, documentation, and semantic engines without inventing current topology.
- `AI-Q002` now evaluates the conditional L9 profile plus verified current constellation evidence rather than relying on stale prose-law sources.
- Participation and capability truth now remain explicitly multi-dimensional: implementation, ownership, advertisement, registration, routability, admission, and currentness cannot collapse into one boolean.
- The v0.7 harvest compressed broad donor material into existing semantic owners instead of expanding a large invariant catalog.

### Preserved

- The Reasoning Triad still owns intervention selection, consequences, and leverage. The L9 profile supplies hard feasibility constraints but never ranks interventions.
- Generic GAR epistemic discipline, convergence, and workflow routing remain their existing owners.
- L9 profile applicability remains independent from `L9_RUNTIME_BINDING` activation and orchestration-authority transfer.
- Current repository inventory, versions, provider availability, capability availability, Gate registration, routability, and runtime health still require current evidence.

## 0.6.0 - 2026-09-26

### Fixed

- Corrected the intervention-selection ownership defect that allowed GAR to perform excellent architectural work inside an unproven solution class.
- Prevented implicit `HARVEST_SEMANTICS` or `BUILD_NEW` routing before a current First-Order intervention decision is bound when the reasoning overlay is applicable.
- Prevented GAR from silently changing intervention classes when new evidence favors a materially different move.
- Closed the RAPID-mode escape where a required solution-surface census could otherwise be demanded without a state that produced it.
- Bound non-mutating architectural decisions to intervention fidelity instead of allowing decision-only work to bypass the overlay.
- Prevented execution success from being treated as proof of realized leverage when post-execution consequence/leverage closure is material.

### Added

- `integrations/REASONING_TRIAD_BINDING.yaml` as the non-owning boundary between GAR and the First-Order, Second-Order, and Leverage semantic owners.
- Pinned Reasoning Triad source snapshots under `references/reasoning-triad/` for provenance and stable binding.
- Bounded solution-surface census state for existing local owners, constellation owners, tools, packages, APIs, SDKs, CLIs, services, vendorable implementations, transplantable code, semantic-only donor value, and unresolved capability evidence.
- Intervention-fidelity state and explicit First-Order reconsideration handback.
- Post-execution Second-Order and realized-Leverage receipt tracking.
- Blocking behavior regressions through `GAR-EVAL-041`, including the canonical `excellent_wrong_work` failure.
- `fixtures/upstream-capability-vs-harvest.json` for direct-consumption-vs-harvest regression coverage.
- `decisions/ADR-L9-GAR-002.yaml` documenting the v0.6 problem, decision, rejected alternatives, validation, and future repair map.

### Changed

- GAR's former independent First-Order architecture question became an intervention-fidelity proof against the externally owned First-Order decision.
- Existing-mechanism search now produces evidence for intervention reasoning rather than silently owning the intervention class.
- Product architecture decisions now project a selected intervention instead of encoding `HARVEST_THEN_DECIDE` behavior.
- Convergence now distinguishes realized outcome correctness from predicted and realized systemic leverage where the overlay is material.

### Breaking

- `schemas/product-architecture-decision.schema.json` advances from `l9.gar.product-architecture-decision/v1` to `v2`.
- `HARVEST_THEN_DECIDE` is intentionally invalid under the v2 decision schema.
- Producers of product architecture decisions must emit the v2 intervention projection and supporting reasoning/currentness fields.

### Preserved

- `l9-intelligence-harvest` remains a narrow semantic-harvest capability rather than becoming a general intervention router.
- GAR remains the architectural realization owner beneath the Reasoning Triad rather than absorbing First-Order, Second-Order, or Leverage semantics.
- Reuse is not hard-coded as the winner. Upstream consumption, adaptation, vendoring, transplant, semantic harvest, local build, and no-action remain evidence-tested intervention candidates.

## 0.5.0 - 2026-08-26

- Established the machine-readable GAR runtime, guarded state-machine routing, explicit run state, evaluator registry, evidence discipline, architectural integrity, outcome accountability, convergence law, and host/runtime integration boundary.
- Made convergence the sole success definition and separated outcome accountability from execution capability.
- Established single-owner machine-readable runtime semantics with `SKILL.md` as a thin bootloader.
