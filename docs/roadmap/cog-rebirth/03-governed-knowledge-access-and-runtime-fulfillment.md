Bottom Line: Yes. Cog needs governed, read-only access to an extensible universe of knowledge sources. But I would give the Cog-powered agent runtime that access, rather than embed individual database connections or service clients inside Cog’s deterministic core.

This is the natural extension of your vision: Cog becomes the mechanism that determines what intelligence an agent needs, while the surrounding runtime obtains and delivers it automatically.

The agent should not have to know which repositories, graphs, memory namespaces or intelligence systems contain the answer. That is precisely the burden we want to remove.

1. Federated cognitive context

Cog should be able to leverage every authorized intelligence source without knowing how those sources are implemented.

Proposed architecture: automatically invoked by the host hook, with selective acquisition and iterative evaluation.

2. Each source contributes a different kind of intelligence

Source	Intelligence
Graphiti Memory	What have we learned?
CEG	What exists, how is it connected, and what could be affected?
CI Debt Intelligence	What mistakes recur?
Debt LSP	What mistakes is the agent making right now?
CI Core	What verification will apply?
Semantic Foundation	What is canonically true?
Cursor-Governance	How must the agent operate?
Repository	What is actually implemented?
Future capabilities	Whatever additional intelligence the mission requires

These are prospective integrations, not a claim that all are operational today.

3. Dynamic source discovery is essential

Cog must not contain a hardcoded list of these repositories.

Instead, the mission generates semantic demand, and the authorized host resolves available capabilities that can fulfill it.

For example:

* Cog needs relevant historical failure patterns.
* The runtime resolves an appropriate CI intelligence or Memory capability.
* The returned evidence reveals a dependency concern.
* Cog evaluates the changed demand.
* The runtime queries CEG for the relevant dependency neighborhood.
* Cog produces the updated context.

Retrieval itself can reveal the need for additional retrieval.

That is much more powerful than conventional RAG, because the search is driven by decision requirements rather than merely textual similarity.

4. The world model becomes a guide to other intelligence

CEG could provide an especially valuable connective layer.

Imagine an agent modifying a shared SDK contract. The world model could identify affected consumers, which then inform retrieval of their contracts, applicable CI obligations and relevant historical failures.

Cog doesn’t need to store all that knowledge. It needs to evaluate which pieces are necessary for the current decision.

I found a relevant CEG world-model ownership proposal that already describes your intended split:

* CEG: operational world model.
* Memory: institutional knowledge and experience.

That decision is still marked proposed. Cog should accommodate the intended split without depending on its premature implementation.

5. Give Cog access without giving it sovereignty

I would preserve the rebirth spec’s pure core and use the existing authorized agent session identity for fulfillment.

No unrestricted Memory credentials, direct Neo4j connection or separate Cog service account with organization-wide access.

Graphiti’s existing namespace authorization ADR already supports independent read and write authority. Use that boundary.

The existing Context Planning Bridge explicitly anticipated external fulfillment, with Ops-MCP integration deferred.

We should qualify that existing seam before inventing another integration component.

6. What changes in the rebirth spec

The current pack has no outbound ports, no provider dependencies and external fulfillment. I would retain those restrictions inside Cog, but strengthen its consumer contract to require:

Requirement	Purpose
Automatic hook invocation	Eliminate agent forgetfulness
Dynamic capability resolution	Support current and future sources
Iterative demand fulfillment	Discover additional knowledge needs
Scoped read-only acquisition	Preserve authority boundaries
Cross-source evidence association	Combine complementary intelligence
Budgeted context reduction	Avoid overwhelming agents
Outcome-linked feedback	Learn which context actually improves decisions

None requires Cog to become a Node.

Next Highest Leverage Move

Make hook-driven federated cognitive preparation a defining objective of candidate-0.3, and prove it first with coding agents consuming CI prevention intelligence.

The same unchanged Cog core should subsequently support architects, auditors, CTOs and eventually commercial agents.

I’ve reviewed the actual rebirth roots and relevant current repository sources. This is a proposed architectural refinement, not a verified integration or an admitted design. No files have been modified.

Devil’s Advocate: Don’t build a universal information bus prematurely. Prove two or three heterogeneous sources can satisfy dynamic demand through existing capability interfaces, then generalize only where necessary.

Memory is the experience. CEG is the world model. Governance is the law. Cog determines what matters right now.
