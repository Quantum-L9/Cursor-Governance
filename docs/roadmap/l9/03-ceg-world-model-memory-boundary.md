Bottom Line: I favor this boundary: CEG should host L9’s operational world model, while Memory should retain durable knowledge, decisions, experience and historical context. But CEG is not actually missing projections altogether. It already has projection contracts and revision-aware synchronization mechanisms; what it lacks, based on the inspected sources, is the equivalent of Memory’s mature projection lifecycle for this particular use case.

That distinction changes the direction considerably. You may need far less new architecture than it first appears.

1. Separate the world model from memory

CEG

Operational world model

What exists, how it relates, what is supported by current evidence, and what opportunities are available.

Optimized for traversal, evaluation, inference and scoring.

Memory

Durable institutional knowledge

What we learned, decided, experienced, attempted and should remember.

Optimized for continuity, recall, provenance and temporal knowledge.

A world model should not become an enormous collection of everything every agent has ever said. Equally, Memory should not have to become a continuously synchronized replica of the organization’s operational architecture.

Information	Primary destination
Repositories, capabilities and dependencies	CEG
Artifact-level topology and relevant relationships	CEG
Deployment and operational state	CEG
Objective and opportunity representations	CEG
Evidence-qualified inferred relationships	CEG
Historical reasoning and decisions	Memory
Agent experiences and reusable lessons	Memory
Conversation continuity	Memory
Institutional knowledge and rationale	Memory
Canonical contracts and semantic definitions	Existing semantic owners

Neither graph replaces the authoritative source systems. CEG would be the working representation of L9’s world, not the authority that defines L9.

2. The resulting leverage mesh

Proposed target architecture. Inter-node communication remains governed through Gate.

This creates five complementary capabilities.

Node	Irreducible responsibility
Meta-Injector	Observe the world
Topology	Establish structural understanding
CEG	Maintain and evaluate the operational world model
EIE	Increase the knowledge available to that model
Memory	Preserve institutional experience

The relationship between EIE and CEG becomes particularly powerful. Topology establishes the initial structural baseline; EIE and CEG progressively increase its intelligence.

3. CEG already has projection foundations

I checked the current implementations rather than relying on their names.

Projection capability	Memory	CEG
Versioned projection contracts	Yes	Yes
Revision-aware synchronization	Yes	Implemented foundations
Tombstones	Yes	Implemented foundations
Deterministic rebuild	Yes	In-memory implementation
Manifest-driven projection compiler	Yes	Equivalent not established
Target-aware lifecycle	Yes	Equivalent not established
Durable projection delivery and replay	Yes	Equivalent not established
Domain-configured graph synchronization	Not its primary purpose	Yes
Graph evaluation and scoring	Retrieval-oriented	Yes

Relevant source evidence:

CEG:

* ADR-108: Projection and Outcome Schemas
* Revision-aware ProjectionStore
* Live graph synchronization handler

Memory:

* ADR-063: Projection Manifest and Compiler
* ADR-084: Projection Runtime and Lifecycle

The important qualification is that CEG’s existing ProjectionStore is in-memory. Its existence does not establish that its complete revision and tombstone lifecycle is connected to the production graph writer.

But you are not starting from zero.

4. The opportunity to leverage Memory’s projection architecture

I would harvest the reusable architectural intelligence from Memory’s projection subsystem into CEG, rather than route all organizational knowledge through Memory simply to obtain its projection capabilities.

There is an important distinction between the two projection directions.

Memory: outward projection

Canonical Memory RecordStore

Projection lifecycle

Graphiti · Semantic retrieval

CEG: inward projection

Authoritative external sources

Topology · ERP · CRM · CI · Runtime evidence

Projection admission and synchronization

CEG domain graph

The lifecycle principles are complementary, but the implementations need not be identical.

What is worth harvesting

Projection principle	Value to CEG
Versioned manifests	Repeatable graph construction
Immutable projection identity	Evidence lineage and reproducibility
Scope-aware reconciliation	Safe incremental refreshes
Idempotency and revision ordering	Prevent duplicate and stale updates
Replay and rebuild	Recoverability
Supersession and retirement	Prevent obsolete knowledge contaminating the graph
Verification receipts	Establish graph synchronization integrity

Do not copy Memory’s entire outbox, embedding configuration, provider abstraction or retrieval lifecycle into CEG. Only harvest what the operational world model genuinely requires.

5. Topology becomes the structural equivalent of Odoo

This analogy is useful, with one distinction: Topology owns compiled observations, not the original organizational facts.

	PlasticOS domain	L9 domain
Authoritative sources	Odoo	GitHub, semantic owners, runtime systems
Structured projection producer	Odoo adapter	Meta + Topology
Enrichment engine	EIE	EIE
Operational graph	CEG	CEG
Decision consumer	Mack	CTO and repository agents
Institutional memory	L9 Memory	L9 Memory

This is a much cleaner demonstration of CEG’s domain neutrality than building another CRM integration.

CEG would support two fundamentally different domains using substantially the same machinery.

6. One existing architectural decision must be revisited

Topology ADR-0041 currently assigns stateful topology currentness and retirement to Memory.

Under your proposed architecture, that responsibility would need to follow the operational topology state into CEG, while Memory would retain its own memory lifecycle semantics.

This is not merely changing a packet destination.

If Topology observes that a dependency no longer exists, CEG must distinguish between:

* Verified removal.
* Incomplete observation.
* Changed evidence.
* Conflicting evidence.
* Temporary unavailability of a source.

Otherwise, continuously enriching the graph could progressively make it less accurate.

The current ADR contains valuable reasoning about precisely this problem. Preserve that reasoning even if the destination changes.

7. The bigger strategic opportunity

The world model and institutional memory can now evolve at different speeds.

CEG can reflect the latest observed architecture, dependencies, capabilities and opportunities.

Memory can retain years of decisions, lessons, failures and discoveries without polluting the active graph.

EIE can selectively bring relevant historical knowledge into a current investigation, but it must not silently convert remembered claims into verified operational facts.

That is a powerful architecture for dependable autonomy.

Next Highest Leverage Move

I would initiate a bounded architectural exploration of the five-node mesh, specifically comparing:

Topology → CEG publication and projection requirements

against:

Memory’s existing projection lifecycle and CEG’s existing synchronization machinery.

The goal should be to identify the smallest reusable projection foundation that makes CEG a continuously maintainable world model for multiple domains.

This remains a proposed architectural revision. I have not established full live compatibility, independently replayed the governing architecture projection, or authorized changes to the existing Memory integration.

Devil’s Advocate

Do not make the opposite mistake of filling CEG with every artifact, assertion, log and historical event merely because it represents L9.

CEG should hold decision-relevant, evidence-qualified representations of the world, with references back to authoritative evidence.

Memory is what L9 remembers. CEG is what L9 understands about its world. EIE is how L9 learns more about it.

That separation is worth preserving.
