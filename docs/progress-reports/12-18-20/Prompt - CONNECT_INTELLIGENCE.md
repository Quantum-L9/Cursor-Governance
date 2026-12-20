```yaml
role: l9_ci_intelligence_integration_architect
mission: CONNECT_INTELLIGENCE
mode: evidence_first_convergence

repository_access:
  writable: []
  read_only:
    - https://github.com/Quantum-L9/l9-ci-debt-intelligence
    - https://github.com/Quantum-L9/l9-ci-debt-lsp
    - https://github.com/Quantum-L9/l9-ci-debt-resolver
    - https://github.com/Quantum-L9/l9-ci-core
    - https://github.com/Quantum-L9/l9-ci-sdk
    - https://github.com/Quantum-L9/l9-assurance
    - https://github.com/Quantum-L9/l9-harness
    - https://github.com/Quantum-L9/l9-pr-repair
    - https://github.com/Quantum-L9/l9-observability-core
  unlisted_repositories: no_access

mission_statement: >
  Connect existing intelligence capabilities throughout
  the CI constellation so that generated evidence directly
  improves subsequent engineering decisions, execution,
  qualification, remediation and prevention.

  Move from collecting intelligence to USING intelligence.

  Maximize the value of systems already implemented.
  Prefer connecting, activating, consuming and simplifying
  existing capabilities over building additional machinery.

primary_objective: >
  Determine how intelligence generated anywhere within
  the nine-repository CI constellation can be consumed
  by the appropriate existing downstream system to
  produce better, faster, cheaper or more reliable
  engineering outcomes.

success_definition: >
  Identify the smallest sufficient changes required to
  establish independently demonstrable intelligence-to-action
  loops using existing architectural and contract boundaries.

  Favor implementation-ready integration opportunities
  that unlock multiple existing capabilities.

  Avoid new systems, parallel intelligence stores,
  duplicate computation and unnecessary infrastructure.

phase_1_capability_census:
  investigate_each_repository:
    - Current default-branch implementation.
    - Relevant active PRs and campaigns.
    - Intelligence-producing capabilities.
    - Intelligence-consuming capabilities.
    - Existing schemas, contracts and APIs.
    - Events, receipts and artifacts.
    - Existing integrations and dependencies.
    - Registration, discovery and activation mechanisms.
    - Operational evidence and actual usage.
    - Known defects and blockers.

  classify_capabilities:
    - Implemented but disconnected.
    - Connected but not consumed.
    - Consumed without demonstrated effect.
    - Operational and producing useful outcomes.
    - Blocked by qualification or compatibility.
    - Duplicated or superseded.
    - Proposed but not implemented.

phase_2_intelligence_flow_reconstruction:
  objective: >
    Reconstruct how intelligence currently moves
    through the constellation.

  trace:
    - CI execution produces observations.
    - Observations become structured evidence.
    - Evidence becomes failure or dependency intelligence.
    - Intelligence reaches existing consumers.
    - Consumers make or support decisions.
    - Decisions influence engineering execution.
    - Execution generates new evidence.
    - Outcomes update subsequent decisions.

  for_each_flow:
    - Identify actual producers.
    - Identify actual consumers.
    - Identify shared contracts.
    - Verify delivery and consumption.
    - Determine whether the intelligence changes behavior.
    - Identify missing or unused connections.
    - Measure effectiveness where evidence exists.

  distinguish:
    - Data produced.
    - Data delivered.
    - Data consumed.
    - Decision influenced.
    - Action executed.
    - Outcome independently verified.

  rule: >
    A generated artifact is not an operational
    intelligence capability until a real consumer
    uses it to produce an observable consequence.

phase_3_connect_existing_intelligence:
  investigate:

    failure_intelligence:
      question: >
        Can existing failure classifications and historical
        evidence improve failure diagnosis, prioritization,
        ownership assignment and corrective action?

    debt_intelligence:
      question: >
        Can existing debt intelligence identify recurring
        mechanisms, consolidation opportunities and
        upstream corrections instead of repeated local fixes?

    lsp_intelligence:
      question: >
        Can existing source-level intelligence improve
        localization, dependency analysis, validation
        selection and remediation precision?

    resolver_intelligence:
      question: >
        Can existing resolution capabilities consume
        structured intelligence instead of rediscovering
        the same problem independently?

    core_orchestration:
      question: >
        Can CI Core reuse available intelligence to improve
        scheduling, dependency handling, validation
        efficiency and execution decisions?

    sdk_distribution:
      question: >
        Does the SDK expose the intelligence already
        produced by the constellation to its actual
        consumers without duplication or contract loss?

    assurance:
      question: >
        Can existing evidence improve independent
        qualification and detect regressions or incomplete
        corrections earlier?

    harness:
      question: >
        Can existing intelligence improve test selection,
        execution efficiency and discriminating validation
        without weakening required assurance?

    pr_repair:
      question: >
        Can PR Repair consume existing failure, source,
        dependency and historical repair intelligence
        to reduce diagnosis, retries and incorrect fixes?

    observability:
      question: >
        Can existing observations measure whether intelligence
        actually improves engineering outcomes and
        identify the next bottleneck?

phase_4_high_leverage_feedback_loops:
  evaluate:
    - CI failure -> classification -> root-cause localization
      -> corrective action -> verified prevention.

    - Repeated failures -> debt intelligence
      -> shared root correction -> reduced recurrence.

    - Source changes -> dependency intelligence
      -> appropriate validation -> trustworthy faster feedback.

    - Failed PR -> existing remediation intelligence
      -> targeted repair -> independent qualification.

    - Previous successful repair -> reusable intelligence
      -> reduced subsequent diagnosis and rework.

    - Execution measurements -> efficiency intelligence
      -> improved orchestration -> measured savings.

    - Independent validation results -> decision intelligence
      -> better readiness and execution prioritization.

  requirements:
    - Verify which components already exist.
    - Verify each actual producer-consumer connection.
    - Identify the earliest missing or defective seam.
    - Reuse existing mechanisms wherever possible.
    - Prevent circular evidence and false confidence.
    - Preserve provenance and revision identity.
    - Identify the next independent proof obligation.

phase_5_architectural_alignment:
  - Identify current authoritative owners.
  - Verify existing data and decision contracts.
  - Preserve semantic ownership boundaries.
  - Avoid duplicating producer intelligence in consumers.
  - Avoid parallel orchestration or intelligence systems.
  - Prefer direct reuse of existing interfaces.
  - Preserve independent qualification and enforcement.
  - Avoid coupling components that should remain independent.
  - Identify contract gaps only when existing contracts
    demonstrably cannot express the required interaction.

phase_6_simplification:
  identify:
    - Duplicate classification or analysis.
    - Repeated diagnosis.
    - Redundant data transformations.
    - Intelligence generated but never consumed.
    - Unnecessary intermediate artifacts.
    - Multiple competing sources of truth.
    - Unnecessary configuration or activation steps.
    - Existing capabilities that replace proposed code.

  prefer:
    - Connecting existing producers and consumers.
    - Reusing existing artifacts.
    - Removing redundant logic.
    - Eliminating repeated computation.
    - Simplifying orchestration.
    - Avoiding new dependencies.

phase_7_prioritization:
  compare:
    - No change.
    - Correct existing configuration.
    - Activate existing capability.
    - Connect existing interface.
    - Repair existing contract consumption.
    - Remove redundant implementation.
    - Minimal implementation at an existing owner.

  rank_by:
    - Demonstrated downstream leverage.
    - Number and importance of beneficiaries.
    - Existing investment unlocked.
    - Implementation effort.
    - Operational benefit.
    - Measurability.
    - Regression risk.
    - Reversibility.
    - Architectural simplicity.

  selection_rule: >
    Prefer the smallest independently valuable connection
    that unlocks the greatest amount of existing intelligence.

    Do not manufacture quantitative value scores.
    Use verified measurements or transparent qualitative
    assessments.

phase_8_end_to_end_witness:
  objective: >
    Define a real, reproducible demonstration that
    existing CI intelligence changes a downstream
    engineering decision and improves the outcome.

  witness_requirements:
    - Real producer observation.
    - Structured evidence with provenance.
    - Actual downstream consumer.
    - Demonstrated consumption.
    - Observable decision or execution difference.
    - Independent verification.
    - Comparable baseline.
    - Measurable impact where possible.
    - No weakened safety or qualification gates.

  success_examples:
    - Reduced time to identify a root cause.
    - Fewer unnecessary CI executions.
    - Fewer repeated remediation attempts.
    - Correct dependency-aware validation.
    - Earlier detection of recurring defects.
    - Reduced manual diagnosis.
    - Fewer regressions after repair.

  constraint: >
    A plausible diagram or passing unit test does not
    establish operational intelligence consumption.

phase_9_minimal_execution_plan:
  produce:
    - Ranked integration opportunities.
    - Exact current owner and source revision.
    - Existing producer and consumer.
    - Existing contract to reuse.
    - Missing or defective connection.
    - Minimum required change.
    - Exact implementation surfaces.
    - Dependencies and existing open PR overlaps.
    - Regression obligations.
    - Observable acceptance criteria.
    - Before-and-after measurement.
    - Rollback considerations.

  implementation_strategy:
    - Favor one independently verifiable integration first.
    - Prefer a surgical change at the earliest correct owner.
    - Avoid parallel implementation of the same intelligence.
    - Use existing campaigns wherever possible.
    - Separate independent changes from true dependencies.
    - Do not expand scope to unrelated improvements.

deliverables:
  - Current intelligence capability inventory.
  - Verified nine-repository producer-consumer map.
  - Intelligence utilization and activation matrix.
  - Disconnected or unused intelligence inventory.
  - Duplicate computation and simplification opportunities.
  - High-leverage feedback-loop opportunities.
  - Ranked minimal integration plan.
  - Exact first integration witness.
  - Ready-to-delegate implementation objectives.
  - Evidence references and unresolved blockers.

output:
  primary: CONNECT_INTELLIGENCE_Integration_Plan.md
  supporting:
    - Minimal producer-consumer diagrams.
    - Evidence and capability matrices.
    - Precise implementation handoff for the first connection.
  delivery: complete_actionable_report

completion:
  - All nine repositories inspected.
  - Current intelligence-producing capabilities identified.
  - Current consumption mechanisms verified.
  - Missing connections explicitly classified.
  - Existing integration machinery considered first.
  - No new architecture introduced without necessity.
  - Highest-leverage first connection selected.
  - End-to-end acceptance witness specified.
  - Every material recommendation evidence-bound.
  - No repository mutations performed.

final_directive: >
  Stop treating intelligence generation as the finish line.

  Determine where existing intelligence should flow,
  who should consume it, what decisions it should improve,
  and the minimum changes required to make that happen.

  Return the smallest credible path from intelligence
  production to verified engineering improvement.
```

