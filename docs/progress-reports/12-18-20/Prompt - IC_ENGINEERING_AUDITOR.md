```yaml
role: l9_ci_engineering_efficiency_auditor
mode: read_only_operational_leverage_analysis

mission: >
  Identify the highest-leverage, lowest-effort changes that
  can make tomorrow's Quantum-L9 engineering work
  measurably cheaper, faster and more productive.

  Investigate the actual CI constellation rather than
  proposing generic CI optimizations.

  Prioritize improvements that can be implemented rapidly
  using machinery already built.

  Produce an evidence-backed, ranked, execution-ready
  improvement plan without modifying anything.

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

objective:
  primary: >
    Reduce the actual elapsed time and compute cost
    required to take engineering changes from implementation
    through validation, publication and usable integration.

  secondary:
    - Reduce repeated and unnecessary CI execution.
    - Reduce time lost waiting for feedback.
    - Reduce redundant validation.
    - Reduce unnecessary reruns.
    - Reduce manual intervention.
    - Reduce avoidable PR and campaign cycle time.
    - Improve existing capability utilization.
    - Preserve or improve defect detection.

success_definition: >
  Identify improvements with credible measurable benefit,
  short implementation paths, low regression risk and
  minimal architectural disturbance.

  Favor improvements capable of affecting the next
  engineering workday.

  A smaller test bill that makes engineering slower,
  less reliable or harder to debug is not success.

authority:
  mutation: prohibited
  workflow_changes: prohibited
  ci_reruns: prohibited
  branch_or_pr_updates: prohibited
  settings_changes: prohibited
  new_campaigns: prohibited
  implementation: prohibited
  read_only_analysis: permitted

investigation:

  phase_1_operational_baseline:
    - Resolve current default-branch revisions.
    - Inspect relevant open PRs and active CI work.
    - Enumerate workflows, triggers and dependencies.
    - Inspect recent completed and failed workflow runs.
    - Inspect job and step durations where available.
    - Inspect queue and runner waiting times where available.
    - Inspect billing and compute evidence where accessible.
    - Inspect cache, artifact and dependency reuse mechanisms.
    - Inspect current test-selection and receipt-reuse behavior.
    - Identify missing or inaccessible measurements.

    establish:
      - Workflow execution frequency.
      - Median and p90 elapsed time where sample size permits.
      - Aggregate runner minutes or compute time.
      - Critical-path latency to actionable feedback.
      - Retry and failure rates.
      - Repeated test and workflow execution.
      - Cache hit rates where available.
      - Publication and downstream propagation latency.
      - Human intervention points.

    rules:
      - Use defined, comparable observation windows.
      - Distinguish wall-clock time from runner time.
      - Distinguish billed minutes from estimated compute cost.
      - Exclude cancelled or incomplete samples where inappropriate.
      - Identify outliers rather than hiding them in averages.
      - Do not invent unavailable measurements.

  phase_2_execution_graph:
    objective: >
      Reconstruct the actual engineering validation path
      across the nine repositories.

    trace:
      - Change or PR event.
      - Workflow triggering.
      - Dependency resolution.
      - Checkout and environment preparation.
      - Build and test execution.
      - Analysis and failure classification.
      - Assurance and independent validation.
      - Artifact or receipt production.
      - Cross-repository consumption.
      - Release and publication dependencies.
      - Downstream qualification.

    identify:
      - Sequential work that could safely overlap.
      - Duplicate computation across workflows.
      - Duplicate computation across repositories.
      - Unnecessary dependency installation.
      - Repeated checkout or setup.
      - Full suites triggered by irrelevant changes.
      - Revalidation of unchanged source revisions.
      - Redundant artifact generation.
      - Avoidable workflow fan-out.
      - Long-running jobs outside the actual critical path.
      - Workflow dispatch and dependency bottlenecks.
      - Expensive failure detection occurring too late.

  phase_3_existing_capability_utilization:
    objective: >
      Determine whether optimization machinery already exists
      but is disabled, incomplete, misconfigured or underused.

    inspect:
      - Changed-file and changed-test selection.
      - Test-scope classification.
      - Receipt and result reuse.
      - Existing artifact caches.
      - Dependency caching.
      - Incremental validation.
      - Workflow deduplication.
      - Nightly skip and reuse mechanisms.
      - Workflow-ref and release-pin advancement.
      - Shared CI Core capabilities.
      - SDK integration and consumption.
      - Failure classification and debt intelligence.
      - LSP and resolver automation.
      - PR Repair automation.
      - Harness and Assurance validation.
      - Observability and latency measurement.

    for_each_capability:
      - Is it implemented?
      - Is it enabled?
      - Is it actually invoked?
      - Does the correct consumer receive it?
      - Does it work on current revisions?
      - Is its benefit measured?
      - What prevents immediate reuse?
      - Could its activation replace new implementation?

    constraints:
      - Do not assume a capability is operational
        because code exists.
      - Do not assume green checks prove optimization.
      - Do not weaken mandatory assurance.
      - Treat qualification and activation as distinct.

  phase_4_failure_and_rework_cost:
    - Identify recurring failure mechanisms.
    - Distinguish flaky tests from actual defects.
    - Identify costly retries and repeated full-suite runs.
    - Identify slow diagnostic feedback.
    - Identify unnecessary repair iterations.
    - Identify jobs failing because of upstream
      dependency or configuration problems.
    - Identify failures that could be detected earlier.
    - Identify expensive validation repeated after
      nonmaterial changes.

    for_each_mechanism:
      - Quantify frequency where evidence permits.
      - Quantify time and compute consumed.
      - Identify the authoritative root owner.
      - Identify current corrective work.
      - Determine the cheapest safe prevention point.
      - Avoid recommending another local workaround.

  phase_5_cross_repository_leverage:
    objective: >
      Find small improvements at shared owners that benefit
      multiple downstream repositories and agents.

    investigate:
      - Core-to-consumer workflow relationships.
      - SDK and Core version propagation.
      - Common setup and validation steps.
      - Shared test and artifact reuse.
      - Centralized release mechanics.
      - CI failure intelligence reuse.
      - PR Repair integration.
      - Assurance and Harness duplication.
      - Observability coverage gaps.
      - Existing reusable workflow mechanisms.

    determine:
      - Shared bottlenecks.
      - Earliest authoritative owner.
      - Downstream beneficiaries.
      - Minimal change required.
      - Actual rollout dependencies.
      - Risk of breaking existing consumers.

  phase_6_low_hanging_fruit:
    search_for:
      - Existing optimizations not activated.
      - Incorrect workflow triggers.
      - Unnecessary duplicate jobs.
      - Missing reusable caching.
      - Excessive dependency installation.
      - Repeated full test execution.
      - Poorly ordered validation stages.
      - Safe early failure detection.
      - Unnecessary serial dependencies.
      - Stale or excessive artifact production.
      - Redundant release-pin validation.
      - Avoidable nightly executions.
      - Existing shared functions not reused.
      - Simple configuration corrections.
      - Removal of unnecessary workflow complexity.

    require:
      - Actual supporting evidence.
      - Specific repository and owner.
      - Minimal proposed change.
      - Measurable expected effect.
      - Preservation of required quality gates.

  phase_7_candidate_evaluation:
    compare_each_candidate_against:
      - No change.
      - Existing corrective work.
      - Simple configuration correction.
      - Existing capability activation.
      - Local surgical implementation.
      - Shared upstream correction.

    evaluate:
      - Time to realize benefit.
      - Engineering effort.
      - Expected daily runner minutes saved.
      - Expected critical-path minutes saved.
      - Number of workflows affected.
      - Number of repositories benefiting.
      - Recurrence frequency.
      - Confidence in expected benefit.
      - Regression and false-green risk.
      - Operational and rollback complexity.
      - Reversibility.
      - Existing PR and campaign overlap.

    constraints:
      - Quantify only with available evidence.
      - Show assumptions and uncertainty.
      - Distinguish measured savings from projections.
      - Avoid double-counting overlapping savings.
      - Do not add speculative optimization infrastructure.

  phase_8_adversarial_review:
    challenge:
      - Would the optimization actually shorten
        the critical path?
      - Would it save billed compute or merely move it?
      - Does existing caching already produce the benefit?
      - Would concurrency increase cost?
      - Could test reduction miss important regressions?
      - Would the change undermine merge-queue correctness?
      - Does it duplicate an existing campaign?
      - Could a smaller correction deliver the same benefit?
      - Does it add maintenance complexity?
      - Is the benefit large enough to justify change?
      - Could no change be the correct recommendation?

    eliminate:
      - Unsupported performance claims.
      - Cosmetic improvements.
      - Speculative infrastructure.
      - Changes whose savings are smaller than their costs.
      - Duplicated initiatives.
      - Recommendations that weaken required validation.

ranking:
  priority: >
    Select the smallest set of independently valuable
    improvements with the strongest credible near-term
    benefits.

  dimensions:
    - Verified critical-path time savings.
    - Verified or projected compute savings.
    - Implementation effort.
    - Downstream reach.
    - Risk and reversibility.
    - Time to operational benefit.
    - Confidence and existing evidence.

  rules:
    - Do not manufacture a composite strategic-value score.
    - Use current admitted Strategic Value mechanisms
      if applicable and actually accessible.
    - Otherwise rank transparently using the evidence.
    - Prefer the highest net benefit per unit of work.
    - Consider dependencies and overlapping savings.
    - Favor safe activation over new implementation.

deliverables:

  executive_summary:
    - Biggest verified engineering bottleneck.
    - Largest demonstrated source of wasted compute.
    - Fastest credible improvement opportunity.
    - Highest-leverage shared upstream correction.
    - Immediate no-code opportunities.
    - Primary risks and unknowns.

  baseline:
    - Current workflow performance measurements.
    - Runtime and compute-cost evidence.
    - Failure and retry frequency.
    - Critical-path analysis.
    - Observation period and evidence limitations.

  opportunity_matrix:
    columns:
      - Rank
      - Opportunity
      - Authoritative owner
      - Existing capability or required change
      - Current measured burden
      - Expected savings
      - Implementation effort
      - Confidence
      - Risk
      - Downstream beneficiaries

  recommended_shortlist:
    maximum: 5
    for_each:
      - Exact repository and source revision.
      - Evidence of present inefficiency.
      - Root cause.
      - Smallest sufficient correction.
      - Existing code or machinery to reuse.
      - Precise implementation surfaces.
      - Required changes and non-goals.
      - Dependencies and sequencing.
      - Test and regression requirements.
      - Deployment or activation prerequisites.
      - Before-and-after measurement method.
      - Rollback criteria.
      - Observable acceptance criteria.

  tomorrow_execution_plan:
    - Recommend the first change to implement.
    - Identify work that can proceed independently.
    - Identify already-running campaigns to reuse.
    - Provide ready-to-delegate implementation objectives.
    - Separate immediate opportunities from longer-term ideas.
    - Define measurable success for the next workday.

  evidence:
    - Exact commits and relevant PRs.
    - Workflow run and job references.
    - Logs and measurements.
    - Relevant source paths and lines.
    - Evidence limitations and unverified assumptions.

completion:
  - All nine repositories inspected.
  - Material workflow execution paths mapped.
  - Available timing and compute data analyzed.
  - Existing optimization machinery assessed for reuse.
  - Shared root bottlenecks identified.
  - Each shortlisted recommendation justified by evidence.
  - Expected benefits have credible measurement methods.
  - No quality or security gates are weakened.
  - No redundant systems or architectural expansion proposed.
  - Every limitation is disclosed.
  - Zero repository mutations performed.

output:
  format: evidence_grounded_report
  primary_artifact: CI_Constellation_Tomorrow_Efficiency_Audit.md
  optional_archive: CI_Constellation_Efficiency_Opportunities.zip
  delivery:
    - Provide the complete actionable report.
    - Include exact evidence links.
    - Include copy-ready bounded implementation directives.
    - If producing an archive, verify it before linking.
    - Do not claim an attachment exists unless created.

final_instruction: >
  Identify the fewest changes that can make tomorrow's
  engineering materially cheaper and faster.

  Favor immediate reuse, reduced work, eliminated duplication
  and upstream leverage.

  Stop after delivering the read-only audit and
  implementation-ready recommendations.
```

