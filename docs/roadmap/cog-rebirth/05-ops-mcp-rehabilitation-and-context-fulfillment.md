Bottom Line: Don’t retire Ops-MCP yet. Retire the responsibilities inside it that newer L9 components have superseded, and evaluate what remains as the agent-facing context fulfillment host for Cog.

Your intuition about Ops being a predecessor was correct in an architectural sense. Reading its actual implementation, I can see the earlier attempt to solve much of the problem we’re discussing. But Cog and a rehabilitated Ops-MCP could have distinctly complementary responsibilities.

1. What Ops-MCP actually contains today

I inspected its current main at e372d303, rather than relying on the README alone.

Existing capability	Actual implementation
MCP interface	Five memory and kernel-resolution tools
Context hydration	Graphiti search using task type and permitted scopes
Context budgeting	Token-based selection across three tiers
Memory admission	Direct Graphiti episode writes
Kernel resolution	Deterministic dependency closure, currently BUILD profile only
Transport	Local TransportPacket implementation
Knowledge library	Historical kernels, skills, playbooks and evaluation assets

Relevant source: server, hydrator, budget allocator, kernel resolver.

Ops is not just an MCP server. It represents an earlier architecture in which several responsibilities were bundled together that now have more specialized owners throughout the constellation.

2. The architecture has outgrown several Ops responsibilities

This is where I would perform substantial contraction.

Current Ops responsibility	Proposed disposition	Target owner
Graphiti database connectivity	Replace	Memory
Memory admission and invalidation	Retire local implementation	Memory
Trust-ladder authorization	Replace	Governed identity and authorization
Historical kernel registry	Reconcile and retire superseded semantics	Semantic Foundation
Metadata injection	Delegate	Meta-Injector
Topology and graph export	Reconcile	Topology / CEG
TransportPacket implementation	Replace	Gate SDK
Context requirement determination	Delegate	Cog
Context acquisition	Retain and modernize	Ops
Agent-facing MCP interface	Retain and modernize	Ops
Context delivery and budgets	Retain delivery mechanics; delegate semantic selection	Ops + Cog

These are proposed dispositions, not permission to delete existing code. Live consumers must be identified before retirement.

One particularly important finding: Ops currently accepts caller-supplied trust levels, permits wildcard scopes at L5 and communicates directly with Graphiti. Its memory invalidation tool directly executes a graph mutation.

Those paths should not become the foundation of the new connector. Memory’s newer authorization and admission boundaries should govern access.

3. Cog and Ops are complementary, not competitors

Cog

Cognitive alignment

What does the agent need to know?

* Determine demand
* Evaluate applicability
* Identify missing intelligence
* Compile contextual requirements
* Re-evaluate coverage

Ops

Context fulfillment

How do we obtain and deliver it?

* Authenticate requests
* Resolve available sources
* Acquire authorized context
* Manage fulfillment budgets
* Deliver compiled context

Cog is a semantic Dependency. Ops is a candidate operational host.

Their relationship should be asymmetric: Ops consumes Cog, but Cog has no dependency on Ops. Cursor-Governance and other hosts can consume the same Cog package independently.

4. The combined architecture

Proposed composition. Gate retains remote Node routing; local sources use their existing governed interfaces.

The architecture satisfies the separation described in the existing Context Planning Bridge and Gate architecture.

5. There is already something worth salvaging

Ops has an older precision context injection plan that describes progressive disclosure:

* Load a small activation description first.
* Retrieve task-specific content only when relevant.
* Defer deeper governance material until needed.

It also has a hydrator integration design describing graph-based artifact discovery followed by retrieval of canonical source bodies.

That’s remarkably close to today’s vision.

The difference is that the old implementation primarily retrieves and ranks information. Reborn Cog would determine why the information is needed and whether the requirements have actually been fulfilled.

I would harvest these ideas, but not blindly migrate their implementations.

6. How they compound each other’s value

Consider the evolution:

Component improved	Benefit propagated
Cog gets better at determining demand	Every Ops-connected agent receives more relevant context
Ops connects another governed source	Cog can satisfy more requirements
Memory learns from previous failures	Agents receive better experience
CEG gains a richer world model	Context becomes more relationship-aware
CI Intelligence learns another failure pattern	Coding agents become more reliable
Governance admits a new projection	Applicable agents receive updated obligations

No individual agent needs to be reconfigured for each improvement.

That is the organizational leverage you’re looking for.

7. Develop both, but in the right order

01

Cog rebirth

Generic demand, applicability, coverage and decision-context semantics.

02

Ops responsibility reconciliation

Identify live consumers, preserve the connector, replace superseded ownership.

03

Shared integration proof

Ops consumes the compiled Cog package and fulfills demand through authorized sources.

04

Dogfood

Local coding-agent hooks and one remote MCP consumer use identical Cog semantics.

05

Compound

Add qualified intelligence sources without modifying Cog’s generic core.

Steps 1 and 2 can proceed concurrently once their interface boundary is agreed. Ops modernization should not delay Cog’s compiler birth test.

Next Highest Leverage Move

I would establish a joint Cog Rebirth and Ops-MCP Renaissance initiative, with two independently owned implementation lanes and a shared integration acceptance test.

Keep the three-root Cog specification focused on its generic Dependency semantics. Give Ops a separate, sharply contracted successor architecture.

I inspected the current Ops implementation and reopened the supplied Cog specification. The proposed ownership split is not yet admitted. Existing Ops deployments, active consumers, alternative hosting capabilities and live integration readiness still need verification. No repositories or artifacts were changed.

Devil’s Advocate: Ops must earn its continued existence. If Gate or another existing host can fulfill the same responsibilities with less complexity, retire Ops after migration. An MCP wrapper alone is not sufficient justification for a separate product.

But the opportunity here is substantial: Cog makes context intelligent. Ops makes that intelligence accessible.
