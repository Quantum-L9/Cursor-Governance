# SCU — Semantic refinement

Your correction is architecturally significant. I conflated the entity being utilized with the behavior being adapted.

Capabilities are utilized. Agent behavior is adapted. Strategic Value is optimized.

These are three distinct semantic relationships, and preserving that distinction prevents SCU from acquiring responsibilities that belong to capability owners.

I also want to challenge my own introduction of the word optimizer before we promote it into the architecture.

1. What actually makes something an optimizer?

Optimization is a well-established mathematical and computational discipline. It is foundational to operations research, control theory, artificial intelligence, resource allocation, automated planning and machine learning.

An optimization problem requires:

Element	Fundamental question	SCU application
Objective function	What are we maximizing?	Strategic Value
Decision variables	What can we choose?	Agent actions and capability utilization
Feasible set	What choices are valid?	Admissible courses of action
Constraints	What must remain satisfied?	Authority, contracts, resources and dependencies
Solution method	How do we identify better alternatives?	Applicable reasoning and search methods
Solution	What should be selected?	Best-supported feasible course of action

This is established mathematical terminology, not something I invented specifically for L9. scipbook.readthedocs.io +1

However, calling the proposed SCU Node an optimizer was my architectural interpretation of your intent. It is not yet an established L9 primitive, nor does the term itself justify creating a new Node.

The important distinction

Function	Responsibility
Discovery	Identify what is possible
Planning	Construct a viable course of action
Evaluation	Determine the value of an alternative
Optimization	Seek the best feasible alternative
Execution	Perform the selected actions
Adaptation	Revise behavior as conditions change

A planner can find a solution without establishing whether a better one exists. Optimization introduces the additional concern of comparing and improving solutions against an objective. This distinction is also recognized in automated planning research. IJCAI

Your vision goes beyond planning because you explicitly want agents to pursue the optimal utilization of their available capabilities, rather than simply find a workable combination.

That is why I used the term optimizer.

But SCU encompasses more than optimization alone.

2. Should Optimizer become an L9 primitive?

Not yet. I would challenge and reject that admission on current evidence.

I found something important in the existing strategic_value_model.yaml.

It already recognizes:

* Robust optimization.
* Bounded scenario analysis.
* Q/V belief-state lookahead.
* Question-appropriate mathematical methods.
* Finite computational bounds.
* Marginal value of additional learning and computation.

It explicitly excludes numerical solver implementation and agent orchestration from Strategic Value’s semantic ownership. GitHub +2

Therefore, optimization is already an established operation within the broader architecture.

SCU should consume existing optimization semantics and reasoning capabilities rather than establish another mathematical foundation.

Candidate	Architectural disposition
Optimization	Established mathematical operation
Optimizer	Implementation role, not necessarily a semantic primitive
Strategic Value	Existing valuation semantics
Strategic Capability Utilization	New governed reasoning concern
SCU Node	Candidate independently consumable realization

I would describe SCU as a strategic capability utilization service with optimization as its fundamental decision objective, rather than reduce its entire identity to being an optimizer.

3. Correct the invariant

Your observation exposes a semantic ownership problem.

Incorrect relationship

Agent

Adapts

Capabilities

Correct relationship

Agent

Adapts

Own behavior

Utilizes

Capabilities

Capabilities have independent semantic owners. Their definitions, implementations and availability may change, but SCU does not own those changes.

The agent adapts its selection, sequencing, composition and utilization of capabilities.

L9-SCU-001 — Revised candidate

An agent exercising discretion in pursuit of an authorized objective must proactively discover and evaluate available capabilities, and select and compose its course of action to maximize Strategic Value within applicable constraints and justified evaluation bounds. Materially superior feasible capability utilization must not be omitted without justification.

I deliberately removed the adaptation clause entirely from the new invariant.

Why?

Because the Foundation already governs agent replanning through L9-AUTONOMY-003, including evidence-backed triggers, preservation of authority boundaries and verification of revised execution work. GitHub

SCU should establish the missing positive obligation to optimize utilization. Existing autonomy law should govern adaptation.

That makes the invariant more irreducible.

The semantic relationships

Subject	Relationship	Object
Operator	Establishes	Objective
Agent	Discovers	Capabilities
Agent	Selects	Actions
Agent	Composes	Course of action
Agent	Utilizes	Capabilities
Agent	Adapts	Own behavior
Agent	Pursues maximization of	Strategic Value
Semantic owner	Governs	Capability meaning

These relationships remain valid across application domains.

4. Three architectural expressions of SCU

I agree with your proposed separation. I would refine the terminology slightly: these are three architectural expressions of the same concern, rather than three independent implementations of its meaning.

01 — Canonical authority

SCU Law

What every discretionary agent is obligated to do.

Semantic projection

02 — Universal consumer behavior

SCU Projection

How agents apply the obligation independently of their domain, host or available providers.

Optional capability invocation

03 — Independently consumable capability

SCU Node

Advanced strategic capability utilization, available to every compatible agent.

One concern. One semantic authority. Multiple consumers. One candidate new Node.

5. Expression 1 — SCU Law

Location: Quantum-L9/.github

I would draft the smallest canonical change around these elements:

Semantic element	Proposed meaning
Invariant	L9-SCU-001
Vocabulary	Strategic Capability Utilization
Operation	Capability Selection
Contract	Objective-relative utilization obligations
Dependencies	Existing capability, Strategic Value, governance and autonomy semantics

Definition — Strategic Capability Utilization

The governed reasoning concern of selecting and composing the use of available capabilities to maximize Strategic Value in pursuit of an authorized objective.

Definition — Capability Selection

The objective-relative reasoning operation that determines which available capability realizations to utilize, individually or in composition, subject to applicable constraints and evidence.

I would provisionally retain Capability Utilization Plan as descriptive vocabulary, but defer admitting a new artifact type until we prove that existing plan and decision representations cannot express it.

Minimal contract obligations

Obligation	Purpose
Proactive discovery	Prevent missed leverage
Alternative evaluation	Prevent first-feasible-solution bias
Joint composition	Capture capability synergies and dependencies
Strategic Value maximization	Align behavior with objectives
Bounded evaluation	Prevent endless deliberation
Provider independence	Preserve universal applicability

Everything else should be inherited from existing governing contracts.

6. Expression 2 — SCU Projection

The projection should be the portable cognitive expression of SCU, derived from canonical semantics.

It should not be another manually maintained prompt containing its own architectural law.

Universal agent operating behavior

1

Resolve objective

Immediate intent and applicable long-term objectives

2

Discover available leverage

Capabilities, realizations and their governing contracts

3

Compose candidate courses of action

Dependencies, conditional branches and parallelism

4

Select the optimal supported path

Strategic Value under applicable constraints

5

Execute authorized actions

Through the responsible capability realizations

6

Evaluate and replan

Adapt agent behavior to material observations

The projection must work even when the SCU Node is unavailable.

That is essential.

Otherwise, we create a circular dependency in which agents need SCU to know that they should use SCU.

Correct the activation model

I reconfirmed that both Cursor and GAR currently bind Strategic Value through explicit_task_requirement. GitHub +1

The successor policy should instead be based on the consumer’s responsibility:

Every agent exercising discretionary action selection requires access to the applicable Strategic Value and SCU semantics.

This should be a generic consumer rule, not a collection of special cases for Cursor, GAR, Claude or future agents.

The actual projection selections should be compiled using the existing domain composition mechanisms.

No new ninth domain is necessary.

7. Expression 3 — SCU Node

Product intent

SCU is the intelligence multiplier of an entire capability ecosystem. Its purpose is to maximize the Strategic Value agents can realize through the discovery, selection and composition of available capabilities, independently of application domain, execution host and capability provider.

That is the product intent.

The next question is what independently consumable capability realizes that intent.

Proposed primary capability

Strategic capability utilization assessment

Given an objective and decision context, determine the best-supported feasible course of action through the intelligent composition of available capabilities.

Mathematically, the object being optimized is not the capability inventory.

It is the agent’s decision policy:

\pi^* \in \underset{\pi\in\mathcal F(C)}{\arg\max}
\;SV(\pi\mid C)

Where:

* is the current decision context.
* is the feasible policy space under that context.
* is a candidate course of action, potentially conditional on future observations.
* is the existing Strategic Value model.

When conditions change, the agent reassesses or revises its policy.

The capabilities themselves need not change.

8. SCU as a domain-independent semantic function

Authorized objectives

Applicable projections

Available capabilities

Current evidence

Governing constraints

Decision resources

SCU

Strategic Capability Utilization

Resolve feasible alternatives

Compose dependency graphs

Evaluate joint Strategic Value

Select optimal supported policy

Selected course of action

Dependency graph

Conditional decisions

Selection evidence

Material Unknowns

Evaluation bounds

Responsible agent

Executes and adapts its behavior under current authority

SCU does not need to know what L9 is.

It needs to understand the applicable semantics supplied by an L9 consumer.

Likewise, SCU does not need to understand every business, scientific or legal domain intrinsically. It consumes the relevant domain meaning and capability contracts for the particular decision.

This is semantic parameterization instead of domain-specific engineering.

9. The recursive property of SCU

There is a particularly powerful architectural property here.

SCU is itself a capability.

Therefore, invoking SCU must also be subject to Strategic Capability Utilization.

An agent can ask:

Would consulting SCU improve this decision enough to justify its cost?

That means SCU must support three possible behaviors:

Context	Optimal behavior
Obvious decision	Agent resolves locally
Material composition problem	Agent invokes SCU
Complex, uncertain strategic problem	SCU composes existing reasoning, evidence and numerical capabilities

SCU must never recursively invoke itself without a justified bound or expected incremental benefit.

Its own utilization must obey the same law it helps realize.

This is another reason the law and projection must precede the Node.

10. Semantic expression before implementation

I would design the Node entirely through semantic expression first.

Expression	What must be settled
Product intent	Intelligence multiplier
ProductKind	Independent Node, subject to necessity verification
Capability identity	Strategic capability utilization assessment
Public contract	Decision context → supported decision result
Semantic dependencies	Existing reasoning and valuation contracts
ProductTopology	Boundaries and relationships
Non-ownership	Execution, authorization, domain meaning and strategic commitment
Conformance	Demonstrable improvement in utilization
Realization	Derived through Semantic Compiler Engine

The existing Foundation defines a Node by independent deployment and remote capability consumption. SCU must satisfy that definition and establish that its responsibility is not already owned by another product. GitHub

I would not yet select a solver, graph database, orchestration framework, transport protocol or programming language.

Those are realization decisions that should follow the semantic architecture, not shape it.

11. What would prove SCU is an intelligence multiplier?

The decisive experiment is to hold the agent’s available capabilities constant.

Baseline agent

Same objectiveSame capabilitiesSame authority

Existing utilization behavior

SCU-enabled agent

Same objectiveSame capabilitiesSame authority

Strategically optimized utilization

\Delta SV=SV_{\mathrm{SCU}}-SV_{\mathrm{baseline}}Include the incremental cost of SCU, preserve mandatory constraints and evaluate against comparable conditions.

If SCU enables systematically better outcomes without requiring additional domain capabilities, it has demonstrated its multiplier effect.

I would separately measure projection-only improvement and projection-plus-Node improvement. That isolates whether the remote Node adds enough value beyond the universal law and local agent behavior to justify its existence.

12. Architectural decisions

Decision	Disposition
Strategic Capability Utilization	Locked
Intelligence multiplier of an entire capability ecosystem	Product intent
Domain independence	Locked
Three architectural expressions	Accepted
Agent adapts its own behavior	Locked
Agent utilizes capabilities	Locked
Strategic Value is the optimization objective	Accepted
Optimizer as new primitive	Reject
Existing optimization mathematics	Reuse
SCU law independent of Node	Accepted direction
Universal SCU projection	Accepted direction
SCU Node	Sole permitted new Node candidate
Semantic expression before implementation	Accepted direction

The invariant and semantic expressions above are drafts. I verified relevant Foundation definitions on main, but the skill loader and commit-resolution endpoint were unavailable. Exact revision-bound dependency closure, existing-product overlap and formal schema validation remain unresolved. I have not admitted new semantics or modified any repository.

The distinction I would carry forward into the complete semantic expression is:

The operator determines what matters. The capabilities determine what is possible. The governing semantics determine what is permissible. Strategic Value determines what is preferable. SCU determines how best to bring them together.

And the agent adapts its own behavior accordingly.
