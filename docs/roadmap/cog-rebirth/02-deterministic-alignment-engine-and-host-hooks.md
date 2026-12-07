Bottom Line: Exactly. Cog should be a generic, deterministic cognitive alignment engine, automatically invoked by host hooks. The agent’s role, mission, applicable domain requirements and current decision determine its behavior dynamically.

Cog owns the mechanism. The consuming domain owns what good performance means.

The current rebirth spec preserves that separation, but it needs to make dynamic role-and-mission composition and automatic invocation explicit.

1. Mandatory hook, not discretionary tool

The agent must never be responsible for remembering to invoke Cog.

Cursor-Governance should automatically invoke it:

* At mission assignment and every agent turn.
* Before consequential tool calls or mutations.
* When the mission, scope, governing requirements or material evidence changes.
* After context compaction, to restore applicable constraints.

Every invocation evaluates whether anything material changed. Unchanged inputs take the inexpensive cached path; changed inputs trigger recomputation and targeted context fulfillment.

Always invoked does not mean always retrieving or reasoning.

2. Generic core, dynamically composed intelligence

Same Cog implementation. Different applicable requirements. Different contextual intelligence.

Agent	Mission-specific objective	Additional context demand
Coding agent	Produce correct code that passes CI	Effective checks, repository invariants, known failures, test expectations
Architect	Produce the simplest sufficient architecture	Ownership, patterns, dependencies, constraints, previous architectural decisions
Auditor	Falsify correctness claims	Independent criteria, failure scenarios, exact revision evidence
CTO	Maximize campaign velocity	Dependencies, agent assignments, conflicts, blockers, readiness
Mack	Generate profitable commercial opportunities	CRM, market knowledge, customer relationships, commercial constraints

Cog should have zero knowledge of what a PR, CI check, architecture, or customer is in its generic core.

3. Think of it as cognitive dependency injection

The coding-agent domain contributes its desired outcomes:

* First-pass CI success.
* Zero recurrence of applicable learned defects.
* Architectural compliance.
* Minimal implementation.
* Correct and independently verifiable behavior.

The architect contributes a completely different set of outcomes.

The relevant owners supply the requirements and conditions. Cog determines their applicability and remaining demand from those supplied declarations.

This is dynamic even within the same role. A coding agent modifying documentation needs different preparation than one modifying Gate authorization.

4. What needs to change in the rebirth spec

I reopened the three semantic roots. workflow-spec.yaml already contains declared activation conditions, capability declarations, requirement closure and demand identity. Those are strong foundations.

The changes should be surgical:

Existing semantic surface	Required refinement
Mission inputs	Include current role, decision scope and applicable domain declarations
Requirement closure	Compose baseline, role, domain, mission and decision-specific requirements
Demand identity	Invalidate when material role, decision or applicability coordinates change
Coverage	Distinguish verified source availability from actual context delivery
Derived report	Produce the smallest actionable context delta
Consumer requirements	Require automatic host invocation for governed agent use
Comparative conformance	Demonstrate improved behavior across different roles using the same core

No new global concept or separate profile registry is necessary unless existing requirement and projection semantics prove insufficient.

The hook belongs to Cursor-Governance, not Cog. The CI intelligence belongs to the CI constellation. Cog connects applicable requirements with context demand without absorbing either.

5. The deeper objective

Cog should not simply answer:

What information is missing?

It should enable the host to answer:

Given who this agent is, what it is trying to accomplish, and what it is about to do, what intelligence would materially improve its next decision?

That is the generic capability worth building.

Next Highest Leverage Move: Make this the defining intent of candidate-0.3. Add mandatory hook-driven consumption and dynamic role/mission/domain composition to the rebirth campaign, with coding-agent prevention as the first integration use case and architect alignment as the second.

The archive remains unchanged. Actual host hook integration and behavioral effectiveness still require proof.

Devil’s Advocate: A hook that dumps the same context into every turn would degrade performance. Cog must be continuous in evaluation, selective in intervention, and minimal in context delivery.

Maximum alignment. Minimum cognitive overhead.
