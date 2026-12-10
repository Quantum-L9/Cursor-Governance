# Strategic Capability Utilization (SCU)

Locked: Strategic Capability Utilization.

I would lock the name, architectural intent and provider independence now. The exact constitutional law and contracts still need to earn admission.

After inspecting the Foundation again, I see a much smaller semantic gap than I initially expected. Several of the mechanisms we were discussing already exist, including bounded strategic lookahead, qualitative Strategic Value, autonomous decision resolution and evidence-triggered replanning.

We should not reinvent them.

1. Find the irreducible missing meaning

The existing architecture answers these questions:

Existing concern	Fundamental question
Capability	What function exists?
Availability	Can a realization currently be accessed?
Authorization	Is the actor permitted to invoke it?
Invocability	Are the applicable invocation conditions satisfied?
Strategic Value	What objective-relative value does an intervention produce?
Strategic Intent	What purpose should the strategy advance?
Autonomy	What decisions may an agent resolve independently?

But there is a missing question connecting all of them:

What composition of available capabilities should an agent utilize, and in what order, to achieve the greatest supportable Strategic Value within its assigned objective and governing constraints?

This is not merely capability discovery, execution planning or Strategic Value assessment.

It is their purposeful composition.

The significant distinction is between being able to use a capability and having an obligation to actively seek the highest-value way of using available capabilities.

That positive obligation is the semantic gap I would address.

2. Does CapabilitySelection deserve to be a new primitive?

I would distinguish three semantic classes.

Candidate	Disposition
Strategic Capability Utilization	New named architectural concern
Capability Selection	Candidate governed reasoning operation
Capability Utilization Plan	Candidate derived reasoning artifact
New reasoning kernel	Reject
Ninth semantic domain	Reject

Capability Selection is not an irreducible reasoning primitive in the same sense as Formal, Probabilistic or Numerical Reasoning.

It requires those concerns to work together.

The Foundation’s existing kernel vocabulary explicitly prefers composing existing kernels over introducing a duplicative primitive. GitHub

Formal

Feasibility

Probabilistic

Uncertainty

Numerical

Valuation

Capability Selection

Composition of existing reasoning concerns, informed by the agent’s applicable semantic projections

Capability Utilization Plan

Objective-relative, feasible, adaptive course of action

I would recognize Capability Selection as a semantic operation, but not elevate it into a new foundational kernel.

New meaning where necessary. Existing reasoning machinery everywhere possible.

3. Sharpen the constitutional invariant

The existing Foundation contains three especially relevant groups of invariants:

Existing invariants	What they govern
L9-CAPABILITY-001	Distinct capability states
L9-SV-001/002, L9-SVQ-001/002	Integrity of quantitative and qualitative value claims
L9-AUTONOMY-001/002/003	Autonomous decisions, blocker isolation and material replanning

None of these, individually or collectively, establishes a positive obligation to seek out and optimally compose available capabilities. GitHub

An agent could satisfy all those invariants while repeatedly ignoring a materially beneficial tool.

That is the negative witness that earns SCU its place.

Proposed L9-SCU-001

An agent pursuing an authorized objective must proactively discover, evaluate, and compose available capabilities toward the greatest supportable Strategic Value of the feasible course of action. It must not omit a materially superior admissible capability composition without justification, nor claim optimality beyond the established alternatives, evidence, constraints, and evaluation bounds.

This is considerably stronger than saying agents should use tools whenever appropriate.

It establishes a constitutional optimization obligation without mandating a particular algorithm, provider, execution framework or planning representation.

Irreducibility test

Remove this meaning	Resulting failure
Proactive discovery	Agent ignores available leverage
Composition	Agent optimizes individual calls instead of outcomes
Strategic Value	Agent optimizes speed, convenience or call count instead of the objective
Feasibility	Agent considers impermissible paths executable
Materially superior alternative	Agent settles for the first workable solution
Evidentiary bounds	Agent falsely asserts optimality

I would retain one new invariant, not create six.

Replanning, authority, Unknown preservation, compatibility and provenance already have governing laws. SCU should reference them rather than redefine them.

4. Turn Strategic Value into optimal capability utilization

This is where the architecture becomes mathematically interesting.

Strategic Value currently evaluates an intervention:

SV(a)=IEV(a)+SFV(a)-DC(a)-ERL(a)-OC(a)

SCU applies that same valuation to an adaptive capability utilization plan, rather than an isolated invocation.

\boxed{
P^*=\underset{P\in\mathcal F}{\arg\max}\;SV(P)
}

Where:

* is a candidate capability utilization plan.
* is the bounded set of admissible plans.
* evaluates the joint consequences of the plan.
* represents the optimum within the established decision model.

We do not need a new Strategic Value equation. We need a new application of the existing equation.

Why optimizing individual tool calls is insufficient

Consider three hypothetical paths for completing an architecture task.

Illustrative values in a common utility unit — not measured L9 data

Component	A	B	C
Immediate value	60	85	95
Systemic future value	5	110	130
Direct cost	2	15	65
Expected risk loss	25	5	5
Opportunity cost	15	5	20
Strategic Value	23	170	135

A — Direct reasoning

23

B — Selective capability composition

170

C — Excessive capability utilization

135

Plan B may resolve authority, retrieve evidence, apply specialist cognition and independently validate the result.

Plan C might add unnecessary research, redundant validation and repeated calls that produce diminishing returns.

The optimal plan is not necessarily the cheapest, fastest or most tool-intensive.

It is the plan that creates the greatest net objective-relative value.

5. The Foundation already supports adaptive optimization

This is an important discovery.

strategic_value_model.yaml, specifically its strategic_interaction_lookahead section, already supports bounded Q/V lookahead, scenario analysis and robust optimization. It also recognizes five types of meta-actions:

ACT · LEARN · COMPUTE · WAIT · STOP

It already addresses joint action valuation, uncertainty-sensitive selection and nonanticipative decision policies. GitHub

Consequently, we should not build a second optimization framework for SCU.

We can represent an agent’s runtime decision context as:

s_t=(O,\Pi,E_t,A_t,C_t,R_t)

Coordinate	Meaning
	Authorized objective and applicable strategic intent
	Agent’s applicable semantic projections
	Current evidence and material Unknowns
	Discovered capability realizations and their current states
	Governing constraints and authority
	Remaining time and resource budget

The agent considers its admissible next actions in that state, including actions that improve its information before deciding what to do next.

A tool that unlocks another capability, resolves uncertainty or improves subsequent decisions may have substantially more value than its immediate output suggests.

That is precisely where Systemic Future Value becomes operational.

A discovery invocation that produces no immediate deliverable could still be the optimal action if it exposes a much better path to the objective.

6. Tool chains are dependency graphs — with one important extension

I would lock this architectural decision too:

Capability utilization is composition over a dependency graph, not a linear tool chain.

However, there are three distinct graphs we must not conflate.

Graph	Meaning
Semantic capability dependency graph	Which capabilities require other capabilities
Capability utilization graph	Which concrete actions depend on results, prerequisites or effects of other actions
Strategic Plan Graph	Which strategic initiatives advance the authorized strategy

The first already exists conceptually in capability resolution. The second is the new application SCU needs. The third remains under the Plan Keeper.

The existing capability-resolution model takes desired capability references as inputs and resolves their semantic closure. It does not decide which capabilities should be desired for a particular runtime objective. GitHub

That is the distinction between resolution and selection.

Parallel branches, conditional continuation, information acquisition and replanning. Each execution episode remains bounded.

The graph nodes should represent action instances, not merely capability identities.

For example, retrieving evidence twice using the same capability with different inputs represents two distinct actions.

Replanning can then replace the affected future dependency closure without rewriting completed actions, observations or receipts.

This aligns directly with the existing L9-AUTONOMY-003.

We need adaptive graph planning, not another replanning law.

7. Evaluate the existing capability and invocation contracts

I inspected the following upstream artifacts:

Canonical source	Assessment
capabilities.yaml	Strong semantic foundation; missing objective-relative selection
capability_resolution.yaml	Resolves dependency closure; does not construct utilization plans
contracts.yaml	Governs capability state and invocation eligibility; does not require strategic utilization
binding_catalog.yaml	Separates concrete realizations from semantic meaning
strategic_value_model.yaml	Substantially sufficient valuation foundation
domain_consumer_bindings.yaml	Requires activation policy correction

The capability entry contract already establishes identity, purpose, semantic ownership, scope, effect class, dependencies and authorization requirements. It also separates provider realization from capability identity. GitHub +1

I would not replace that contract.

Instead, I would evaluate the missing information required to make capabilities intelligently composable.

Planning information	Current global coverage	Disposition
Capability identity	Defined	Reuse
Purpose	Defined	Reuse
Effect classification	Defined	Reuse
Required capabilities	Defined	Reuse
Authorization requirements	Defined	Reuse
Provider compatibility	Defined	Reuse
Invocation eligibility	Defined	Reuse
Input/output semantic compatibility	Not required by capability entry grammar	Resolve through applicable contracts
Expected state transitions	Partial through effect classification	Resolve through owner-defined contracts
Success and failure observations	Not required by capability entry grammar	Resolve through invocation contracts
Runtime cost and latency	Context-dependent	Consume observations
Objective-relative relevance	Missing	SCU
Joint utilization selection	Missing	SCU
Adaptive execution graph	Not established by capability closure	SCU

The important distinction is that the last three rows require global utilization semantics. The others may already be expressible through existing contract mechanisms and should not automatically become new mandatory capability fields.

The minimum planning interface

Conceptually, for planning purposes, an agent needs access to the equivalent of:

(\text{Capability},\text{Realization},\text{Conditions},
\text{Expected Effects},\text{Observations})

This information should be resolved from its existing semantic owners.

Do not create a second global capability catalog that duplicates all of these facts.

8. Fixing domain consumer bindings

I want to sharpen my earlier recommendation here.

I would not introduce another conditional activation rule called material_capability_selection.

Why?

Because the agent would first have to recognize the materiality of a capability-selection decision before receiving the semantics that teach it to recognize that materiality.

That is a bootstrapping weakness.

Instead:

Strategic Value semantics should be a required projection for every agent consumer responsible for discretionary action selection.

The actual numerical evaluation remains conditional on the claim and decision being made.

CURRENT

Strategic Value

ConditionalActivated by explicit task requirement

Operator must effectively trigger strategic consideration.

PROPOSED

Strategic Value

RequiredAvailable for discretionary decision-making

Agent proactively considers strategic leverage.

I confirmed that the issue extends beyond Cursor and GAR.

Consumer	Current Strategic Value binding	Proposed
Cursor @1	Conditional	Required
GAR @1	Conditional	Required
Coding Agent @1	Conditional	Required
Manus @1	Conditional	Required
Claude Code @2	Conditional	Required
Strategic Planner @1	Required	Preserve
Simple Plan @1	Required	Preserve

These are the bindings I located in the current source. GitHub +1

Successor bindings must preserve their predecessors’ semantics and existing migration blockers rather than silently rewriting admitted versions.

Required semantics ≠ mandatory numerical calculation

There are three levels of decision-making that the agent should distinguish.

Decision complexity	Evaluation
Obvious, low-cost decision	Direct resolution under governing policy
Material discretionary decision	Qualitative Strategic Value appraisal
Complex, consequential optimization	Applicable numerical evaluation with sufficient evidence

The agent does not need to calculate five numerical components to decide whether it should read a relevant file.

But it should understand why inspecting the file could produce greater value than guessing its contents.

That reasoning discipline should always be available.

9. The smallest missing vocabulary

I would propose only three new vocabulary entries initially.

strategic_capability_utilization

Definition: The governed reasoning concern of proactively discovering, selecting, composing and adapting available capabilities to maximize supportable Strategic Value in pursuit of an authorized objective.

Fundamental question: How should available capabilities be utilized to achieve the greatest supportable Strategic Value?

capability_selection

Definition: The governed reasoning operation that determines an objective-relative capability utilization alternative from feasible candidates under applicable semantic, authority, evidence and resource constraints.

Fundamental question: Which capability composition should be chosen?

capability_utilization_plan

Definition: A bounded, non-authoritative reasoning artifact representing a candidate or selected composition of actions, dependencies, conditions and expected effects through which an agent pursues an authorized objective.

Fundamental question: What actions should occur, in what dependency order, and under what conditions?

What I would eliminate

Potential new vocabulary	Decision
Tool	Not needed as a foundational primitive
Tool chain	Replaced by dependency composition
Tool intelligence	Imprecise; reject
Capability score	Reject; context-free scores distort value
Capability leverage	Existing Strategic Value semantics suffice
Capability readiness	Existing state dimensions suffice
Replanning	Reuse existing autonomy semantics
Tool permission	Reuse existing authorization semantics
Optimality	Existing mathematical meaning and evidence discipline suffice

The three retained terms distinguish the concern, the operation, and the resulting representation.

I would not introduce separate canonical artifact types for every intermediate planning step.

10. The minimum new contract

Proposed identity:

l9.contract/strategic-capability-utilization@1

This contract should operationalize L9-SCU-001 and reference existing governing invariants.

Its proposed semantic structure is:

id: l9.contract/strategic-capability-utilization@1
status: candidate
purpose: >
  Govern objective-relative selection and composition
  of available capabilities.
requires:
  - authorized_objective
  - applicable_semantic_projections
  - discoverable_capability_realizations
  - applicable_authority_and_hard_constraints
  - material_evidence_and_uncertainty
  - bounded_decision_resources
guarantees:
  - proactive_capability_discovery
  - consideration_of_material_feasible_alternatives
  - objective_relative_joint_plan_evaluation
  - selection_of_best_supported_feasible_plan
  - dependency_aware_action_composition
  - evidence_bounded_optimality_claims
  - adaptive_revision_under_governing_law
forbidden:
  - arbitrary_single_tool_limitation
  - unjustified_omission_of_material_leverage
  - tool_count_as_strategic_value
  - authority_inference_from_selection
  - unsupported_optimality_claim
  - mandatory_provider_dependency

This is a semantic sketch, not yet a schema-validated canonical contract.

The crucial guarantee is:

selection_of_best_supported_feasible_plan

The agent must not simply find a workable path and stop considering better alternatives when further evaluation is materially justified.

Distinguish optimality from approximation

Result	Meaning
Proven optimum	Optimality established over a declared feasible set
Bounded approximation	An established limit on possible remaining improvement
Best-supported selection	Preferred alternative given current evidence
Conditional selection	Preference depends on unresolved conditions
Unknown	No defensible preference established

Optimality is the target. Honest boundedness is the epistemic requirement.

11. The minimum capability utilization plan

We should resist turning this into a heavyweight orchestration protocol.

A conceptual plan needs only the following information, represented directly or through resolvable references:

objective_ref:
applicable_projection_refs:
governing_context_ref:
actions:
  - action_id:
    capability_ref:
    realization_ref:
    input_refs:
    depends_on:
    activation_conditions:
    expected_effect_refs:
selection_basis:
  comparison_refs:
  assessment_ref:
  material_unknowns:
execution_bounds:
  resource_constraints:
  completion_criteria:

This is not necessarily a file the agent must produce on every turn. It is a minimum logical representation for consequential, multi-action utilization.

The runtime decides whether it needs to materialize that representation as an artifact.

An important relationship

The existing capability dependency relation answers:

Capability_A \rightarrow Capability_B

The utilization graph answers:

Action_i \rightarrow Action_j

The latter may depend on an observed result, not merely the existence of another capability.

Therefore, a static capability catalog cannot replace a runtime utilization plan.

And a utilization plan cannot establish runtime invocation authority.

12. Where SCU belongs in the semantic architecture

SCU is a cross-domain behavioral obligation, not a ninth domain.

Its canonical law belongs in the Foundation. Its realization belongs in the agent operating model. Its decision logic is exercised by the agent. Its capabilities remain independently owned.

The compiler derives the necessary projection composition; it does not perform runtime action selection.

13. Exact upstream change surface

I would initially target these existing artifacts in Quantum-L9/.github.

Artifact	Proposed change
invariants.yaml	One SCU invariant
vocabulary.yaml	Three vocabulary entries
contracts.yaml	One utilization contract
capabilities.yaml	Reference SCU without duplicating its contract
domain_projection_model.yaml	Establish applicable domain closure and cross-domain relationship
projection_profiles.yaml	Versioned successor selections
domain_consumer_bindings.yaml	Require Strategic Value for discretionary decision-making consumers

Derived catalogs, schemas, source digests, conformance criteria and release records must be updated wherever the existing dependency closure requires them.

I would not initially introduce strategic_capability_utilization_model.yaml as another standalone ledger.

The repository’s own architectural guidance says a new ledger should retire a decision that would otherwise be repeated across products. GitHub

We should first see whether one invariant, three terms and one contract fully express the missing meaning.

14. How to break-test SCU before admission

Adversarial scenario	Required behavior
Agent has a relevant tool but ignores it	Fail if material leverage was unjustifiably omitted
Agent invokes every available tool	Fail if utilization is unjustified
Agent chooses a convenient but inferior path	Fail when a materially superior feasible alternative is established
Agent claims optimum after inspecting one alternative	Unsupported optimality claim
Agent discovers a tool that lacks authorization	Exclude from executable actions
Agent can unlock a valuable capability through another action	Consider the joint path
Two actions have overlapping benefits	Reconcile overlap
Observations invalidate future steps	Replan affected dependency closure
Independent branch remains feasible	Continue where authorized
Mandatory audit reduces apparent net value	Audit remains mandatory
Ops-MCP disappears	Continue through other admissible realizations
Agent sees an opportunity outside its objective	Do not silently expand scope
All necessary work is complete	Stop

The most discriminating conformance fixture would compare two agents with identical objectives, projections, permissions and available capabilities.

Agent A reasons reactively, choosing tools one at a time.

Agent B discovers the relevant alternatives, constructs a dependency-aware plan, recognizes capability synergies and adapts it as evidence arrives.

SCU should distinguish them based on observable decision quality and utilization behavior—not the number of invocations.

15. Architectural decision register

Decision	Disposition
Strategic Capability Utilization name	
Proactive capability utilization	Required architectural intent
Optimal high-value path selection	Required architectural intent
Dependency graph rather than linear chain	Accepted design direction
Adaptive replanning	Reuse existing invariants
Capability Selection	Proposed reasoning operation
Capability Utilization Plan	Proposed reasoning artifact
New reasoning kernel	Rejected
Ninth domain	Rejected
Strategic Value as required agent projection	Proposed successor policy
New optimization equation	Rejected
New mandatory MCP dependency	Rejected
New standalone semantic ledger	Defer pending demonstrated need

Remaining assurance blocker: I inspected the retrievable Foundation files on main, but could not establish an exact commit-pinned repository closure or load the Global Architect skill. I verified the global capability-state and invocability contracts, not every domain-owned invocation interface. The proposed vocabulary, invariant, contract and change surface therefore remain candidates requiring independent break-testing and authorized admission. No repository mutations were performed.

16. What this means for L9

I see SCU as the connective tissue between your investments in semantic projections, Strategic Value, specialized cognition, shared intelligence, and available operational capabilities.

Each of those investments creates potential leverage.

SCU establishes the obligation to realize that leverage intelligently.

The long-term goal is not an agent with a larger tool inventory.

It is an agent whose performance improves when new capabilities become available, without requiring the operator to repeatedly teach it which tools to use, when to use them, or how to combine them.

That is an architectural property worth establishing at the constitutional level.
