# Website-Bot × Semantic Compiler — collaborative architecture

The most important change is to evolve Website-Bot from a website code generator into a website semantic authoring, design intelligence, acceptance and delivery system, with the Semantic Compiler responsible for deterministic realization.

Website-Bot decides what should be built and why. The compiler determines how to realize the approved specifications using qualified bindings.

I inspected Website-Bot’s current architecture, production workflow, learning-plane design and the newly opened PR #415 — SCE-GDR-02.

There is already a well-aligned campaign proposal. I would advance it rather than create a competing roadmap. However, it deliberately stops before integration into the production pipeline, which is where much of the commercial leverage will ultimately come from.

1. Establish the permanent ownership boundary

SEO-Bot

Content and search intelligence

Search intent, content packages, keyword strategy, organic performance

Website-Bot

Website product intelligence

Client requirements, presentation, UX, conversion, templates and acceptance

Pinned semantic specifications and realization bindings

Validated inputs · Assets · Templates · Provenance

Semantic Compiler

Generic deterministic realization

Resolve → Validate → Lower → Emit → Record evidence

Realized website

Astro project · Assets · Build manifest

Website-Bot acceptance and delivery

Visual QA · Accessibility · SEO · Forms · Preview · Authorized deployment

Observed business outcomes inform the next semantic revision.

Concern	Rightful owner
Client and business requirements	Website-Bot
Content and search strategy	SEO-Bot
Presentation semantics	Website-Bot
Website templates and design primitives	Website-Bot
Generic template and asset realization	Semantic Compiler
Deterministic compilation and provenance	Semantic Compiler
Website-specific acceptance	Website-Bot
Independent verification	Existing Assurance and Conformance mechanisms
Deployment authorization	Existing operator and delivery mechanisms

No website-specific business logic should enter the generic compiler. No competing generic compiler should be created inside Website-Bot.

This preserves the architecture that made the first two website realizations possible.

2. Complete presentation semantics — the highest-value change

Priority: P0 — proceed with SCE-GDR-02.

The first compiler-realized websites demonstrated deterministic structural realization, but they did not solve Website-Bot’s creative limitations.

The new campaign documents the problem precisely:

* The previous factory relied on 14 fixed Astro sections and two variants.
* Design intelligence largely determined colors and fonts.
* The first compiler integration still uses a uniform section-rendering template.
* QAP’s commercially delivered Concept D was manually built.

The creative ceiling has effectively moved from the original assembler into the compiler’s input templates. GitHub +1

What Website-Bot needs to express

A composable presentation specification, owned entirely by Website-Bot.

Semantic dimension	What becomes expressible
Visual hierarchy	Primary and secondary emphasis
Page composition	Arrangement and relationships between content regions
Layout	Grid, columns, alignment, overlap and spacing
Responsive behavior	How composition changes across viewport sizes
Typography	Role, scale, rhythm and contrast
Visual storytelling	Relationships between illustrations, content and narrative
Interactions	Qualified behaviors, transitions and progressive disclosure
Conversion	CTA placement, emphasis and user journeys
Design identity	Brand consistency with meaningful page-level variation
Accessibility	Presentation constraints that preserve the accessibility floor

These are not necessarily ten separate schemas. Reuse the existing design, content, blueprint and asset contracts wherever they already express the necessary meaning.

Avoid another component ceiling

The wrong solution would be to expand from 14 fixed sections to 50 fixed sections.

The better solution is to make qualified presentation primitives composable.

For example, a presentation specification could express something conceptually like this:

# Illustrative design intent — not a proposed admitted schema
presentation:
  route: /crm-transformation
  primary_objective: consultation
  composition:
    - role: hero
      layout: asymmetric_split
      emphasis: editorial
      content_ref: hero
      visual_ref: transformation_diagram
    - role: evidence
      layout: adaptive_grid
      content_ref: proof_points
    - role: explanation
      layout: progressive_narrative
      content_ref: transformation_process
    - role: conversion
      layout: focused_action
      content_ref: consultation

The compiler realizes the corresponding templates and assets. It does not need to understand CRM, consultations or conversion strategy.

The actual representation should be derived from Concept D’s meaningful presentation decisions and existing Website-Bot contracts, rather than inventing an expansive design language in advance.

3. Make AI author semantics instead of application code

Priority: P1 — after presentation expressiveness is established.

This is potentially the biggest change to Website-Bot’s intelligence layer.

Today, much of the design intelligence must ultimately fit into a predetermined rendering structure.

The target architecture should allow the model to explore a much richer design space while keeping realization deterministic.

Traditional AI website generator

Client requirements

LLM generates Astro, CSS and JavaScript

Debug and repair generated code

Website

High recurring token cost and variable implementation quality

Compiler-driven Website-Bot

Client requirements

LLM authors typed presentation semantics

Compiler realizes qualified implementation

Website

Reusable realization and controlled creative variation

The LLM should concentrate on decisions that genuinely benefit from intelligence:

* Understanding the customer’s market.
* Choosing a compelling narrative.
* Determining information hierarchy.
* Designing conversion journeys.
* Evaluating visual alternatives.
* Proposing targeted improvements.

It should not repeatedly generate boilerplate Astro components, accessibility infrastructure, navigation, forms, CSS resets or deployment configuration.

Those are mechanically realizable capabilities.

This is also the right resolution for Creative PR 2, which proposed direct LLM-to-Astro generation.

I recommend selecting D-02 option A in #415: pause the competing generation mechanism while SCE-GDR-02 establishes whether the presentation language is sufficient. If a gap remains, diagnose whether it belongs to presentation semantics, templates or generic compiler realization before choosing any alternative. GitHub

4. Integrate the compiler into the actual Website-Bot pipeline

Priority: P1 — essential for commercial leverage.

I inspected FactoryExecutionPlan.ts.

The current production plan still invokes the original SiteAssemblerStage, followed by build, validation, visual QA and publication stages. The compiler experiment has not yet replaced that production realization path. GitHub

This is an important distinction.

You have demonstrated compiler-realized websites, but Website-Bot is not yet a compiler-driven production factory.

The following is my recommended migration.

DomainSpec loading and unknown resolution

Preserve existing behavior

SEO, market, design and content intelligence

Preserve and strengthen

Presentation specification authoring

Extend existing design intelligence

Compiler realization adapter

Replace the applicable legacy assembly responsibilities

Trusted shell and isolated build

Reuse existing Website-Bot security boundary

Rendered-site validation and acceptance

Preserve existing gates

Preview, authorized deployment and SEO handoff

Preserve existing delivery architecture

The adapter is a conceptual integration responsibility, not a mandate to create another pipeline framework or specific new class.

Responsibilities of the integration seam

Responsibility	Required behavior
Input validation	Validate all applicable semantic artifacts
Dependency resolution	Resolve exact template, asset and compiler versions
Invocation	Use the compiler’s existing public interface
Output handling	Consume the compiler’s realization result
Failure handling	Preserve typed compiler errors and unresolved gaps
Provenance	Bind realized artifacts to exact inputs
Acceptance	Feed the existing Website-Bot verification pipeline

Initially, keep an explicitly selected legacy realization path for migration and rollback.

Do not silently fall back to the legacy assembler when compilation fails. That would conceal generic realization gaps and undermine the evidence.

Once functional parity and production acceptance are established, retire the replaced realization code.

5. Preserve one trusted website shell

Priority: P0 — security and production correctness.

Website-Bot has already made an important architectural decision in ADR-0023.

The trusted shell controls critical functionality, including metadata, navigation, forms, structured data, accessibility and security policy. Generated presentation cannot override these controls. GitHub

The compiler integration should strengthen this boundary, not create a second independent implementation of it.

Trusted shell	Creative presentation
Canonical URLs	Layout
Robots and sitemap	Composition
Structured data	Visual hierarchy
Lead endpoints	CTA positioning
Analytics integration	Visual treatment
Compliance primitives	Illustrations
Security policy	Qualified interactions
Accessibility guarantees	Responsive presentation

I would complete the existing #406 sandbox and trusted-shell work and #407 production fundamentals concurrently with presentation semantics.

The shell may itself be mechanically realized through qualified bindings, but Website-Bot must retain ownership of its behavior and acceptance requirements.

Do not maintain competing shell implementations for the legacy and compiler paths indefinitely.

6. Make SEO-Bot integration fully semantic

The compiler’s ability to render content is not enough if the upstream content is missing, contradictory or unsupported.

Website-Bot already has separate redesign-content authority and structured-content projection stages. Preserve that direction. GitHub

The next step is to make the accepted content package a directly pinned compiler input through the existing interoperation contracts.

A website realization should have independently identifiable inputs:

01

DomainSpec

Business facts and requirements

02

SEO-Bot content package

Search intent and accepted route content

03

Presentation specification

Design and composition

04

Asset references

Approved images, logos, fonts and media

05

Realization profile

Qualified templates and applicable bindings

These should remain independently versioned so that updating one does not require regenerating the others.

For example, Website-Bot’s upstream-gap census identifies multiple FAQ authority and rendering paths, including cases where visible content and structured data were generated separately. GitHub

The compiler-driven path provides an opportunity to eliminate that divergence.

One accepted FAQ source should govern both the rendered FAQ and its corresponding structured data wherever applicable.

Fix the producer-side contract and required-content coverage at the rightful owner. Do not ask the compiler to invent missing answers.

7. Transform the existing learning plane into semantic experimentation

Priority: P1 — exceptionally high long-term value.

Website-Bot already has an unusually valuable architecture in its learning-plane design.

It defines baselines, champions, challengers, mutation plans, controlled differences, human review, failure fingerprints and digest-based artifact reuse. GitHub +1

The compiler makes these ideas substantially more practical.

Instead of asking an LLM to redesign an entire website repeatedly, Website-Bot can change only the semantic decision being tested.

Example: controlled conversion experiment

Champion A

Centered hero with standard proof cards

Challenger B

Asymmetric hero with earlier evidence

Controlled intervention

DomainSpec

Identical

Content package

Identical

Compiler and templates

Identical

Presentation semantics

Changed

Compare visual quality, accessibility, conversion indicators and performance before deciding whether the challenger is better.

This allows Website-Bot to learn something more meaningful than whether a randomly regenerated website received a higher score.

It can identify which controlled intervention produced an improvement, under which circumstances, and with what side effects.

Over time, that becomes reusable website-design intelligence.

Do not create a second learning engine. Extend the existing campaign mechanism so its mutations operate on semantic inputs and its evaluations reference exact compiler-realized outputs.

8. Establish a continuous cross-repository improvement loop

Website-Bot should become one of the compiler’s primary real-world witnesses.

Failure discovered	Route it to
Client requirement cannot be expressed	Website-Bot domain semantics
Desired layout cannot be represented	Website-Bot presentation semantics
Presentation can be expressed but not rendered	Website-Bot template or binding
Generic selection or composition fails	Semantic Compiler
Required content missing	Applicable content owner
Realized form behaves incorrectly	Website-Bot trusted shell
Accessibility or SEO gate fails	Actual semantic or realization owner
Website-specific need is genuinely reusable across domains	Assess generic compiler capability

The last distinction is important.

If Website-Bot needs a conditional collection transformation that the generic compiler cannot express, that may justify an upstream compiler capability.

If Website-Bot needs a better hero composition, that belongs in Website-Bot.

The new campaign already identifies an open question about whether the compiler’s $select mechanism can express route-specific selection over nested collections. This is exactly the sort of generic realization gap the collaboration should expose. GitHub

The compiler becomes more capable by serving real products, not by accumulating speculative features.

9. Build a reliable compiler dependency and incremental build path

Priority: P1 — direct cost savings.

Website-Bot should consume a qualified compiler artifact through a stable public interface, not repeatedly install arbitrary repository snapshots.

Bind the applicable compiler version and digest alongside the semantic inputs, template revision, assets and build dependencies.

Reuse Website-Bot’s existing semantic_input_digest architecture, extending its material input coverage where necessary.

Change	Intended recomputation
Only presentation changes	Recompile affected presentation outputs
One content page changes	Recompile affected routes and dependent metadata
Logo changes	Recompile affected asset consumers
Shared template changes	Recompile all affected template consumers
Compiler changes	Requalify affected realization
No material change	Reuse qualified results
Evaluation policy changes	Reevaluate applicable acceptance evidence

These are target behaviors, not claims that the compiler already supports route-level incremental compilation.

Until selective dependency closure is proven, use a complete deterministic recompilation rather than risk stale output.

Why this matters financially

You should not need to purchase SEO research, regenerate content, generate images or make fresh design-model calls every time a developer adjusts a website layout.

The target is to purchase intelligence only when a genuinely unresolved decision requires it.

For all mechanically determined changes, use deterministic compilation and the appropriate verification.

Measure:

* Model calls and tokens per accepted website.
* Paid research and image-generation expenditure.
* CI minutes per accepted website.
* Percentage of previously accepted artifacts reused.
* Time from specification change to verified preview.
* Manual implementation and post-build patches required.

This directly complements the CI constellation’s economic-efficiency campaign.

10. Prioritized implementation roadmap

Order	Achievement	Strategic leverage
1	Approve and complete SCE-GDR-02, #415	Removes the fixed-layout creative ceiling
2	Complete #406 and #407	Establishes trustworthy production fundamentals
3	Qualify published compiler consumption	Creates a stable integration dependency
4	Integrate compiler realization into FactoryExecutionPlan	Converts experiments into a real factory
5	Extend design intelligence to author typed presentation semantics	Reduces free-form code generation
6	Extend champion/challenger learning to semantic mutations	Enables systematic design improvement
7	Prove incremental realization and artifact reuse	Reduces tokens and CI expenditure
8	Deliver a new client website through the entire path	Establishes commercial acceptance
9	Retire superseded assembly responsibilities	Eliminates duplicate implementations

The first three can progress substantially in parallel.

The next important milestone is a commercially acceptable website produced through the regular Website-Bot pipeline, using the compiler, without manual post-build code patches.

A third isolated compiler demonstration would be less valuable than this operational milestone.

11. Send this to the Website-Bot and Compiler CTOs

Website-Bot × Semantic Compiler — Collaborative Realization Direction

The first compiler-realized websites establish a valuable foundation. We now need to convert that demonstration into the normal Website-Bot production architecture.

Architectural direction

Website-Bot owns website-specific semantics, product intelligence, design, content integration, templates, acceptance and delivery.

The Semantic Compiler owns generic deterministic realization.

SEO-Bot retains its existing content and search-intelligence ownership.

Do not introduce website-specific logic into the compiler core. Do not create a competing generic compiler inside Website-Bot.

Immediate decision — SCE-GDR-02

Proceed with the existing #415 campaign.

D-02: select option A. Pause Creative PR 2’s direct LLM-to-Astro implementation while semantic presentation expressiveness is established.

Preserve its legitimate creative objectives, security constraints and acceptance requirements.

If the campaign exposes an expressiveness gap, establish whether it belongs to domain semantics, template realization or generic compiler capability before proposing another generation mechanism.

Do not automatically resume free-form code generation merely because a first presentation schema is insufficient.

1. Complete presentation semantics

Use Concept D as a semantic-closure witness, not as a client-specific template to reproduce.

Recover its meaningful presentation decisions.

Reuse existing design, blueprint, content, asset and interaction semantics.

Express the minimum additional presentation meaning needed for materially different, high-quality websites.

Favor composable primitives over another expanding registry of fixed sections.

Prove that materially different presentation specifications produce materially different websites using identical compiler and template versions.

Preserve the existing W1–W8 campaign witnesses.

Use QAP and a dissimilar, content-complete client.

Difference alone is not visual excellence. Preserve independent comparative judgment.

2. Preserve production fundamentals

Continue #406 and #407 through their existing owners.

Reuse ADR-0023’s trusted-shell boundary, sandbox, functional primitives, discoverability, accessibility, security and acceptance obligations.

Do not create separate compiler-specific implementations of the shell or verification machinery.

No production deployment, paid model execution or permission expansion is authorized by this direction.

3. Prepare the production realization integration

Following the applicable SCE-GDR-02 qualification, integrate compiler realization into the existing FactoryExecutionPlan.

Reuse the compiler’s public interface, realization requests, bindings and result contracts.

Bind exact compiler, semantic input, template, asset and applicable authority coordinates.

Replace overlapping SiteAssemblerStage responsibilities incrementally.

Preserve existing rendered-site validation, quality checks, discoverability, visual QA, publication, deployment, rollback and SEO handoff.

Do not create a parallel production pipeline.

Allow explicitly selected migration and rollback paths, but no silent fallback when compilation fails.

4. Move cognitive authoring upstream

Extend the existing design-intelligence capability so the model authors typed presentation semantics rather than executable Astro, CSS or JavaScript.

Concentrate cognitive effort on client intent, visual storytelling, hierarchy, composition, conversion and design quality.

Keep qualified functional and security infrastructure deterministic.

Use existing model adapters and budgets.

Separate initial semantic authoring from subsequent targeted revision.

5. Activate the existing learning-plane leverage

Use the existing campaign, baseline, champion, challenger, mutation-plan, evaluation and human-review machinery.

Mutate semantic inputs rather than generated code.

Hold unrelated content, templates, assets and governing inputs constant during controlled experiments.

Reuse unchanged artifacts through the existing digest mechanism.

Record which semantic intervention produced an observed improvement and which guardrails remained satisfied.

No competing learning system or automatic institutional Memory activation.

6. Establish compiler collaboration

Website-Bot must report generic realization gaps as exact, reproducible, typed findings.

Route them to the Compiler CTO.

Keep domain-specific presentation and product behavior with Website-Bot.

Reuse existing Foundation bindings and semantics where sufficient.

No new global semantic primitives without demonstrated cross-domain necessity.

Qualify compiler releases and actual consumer installation.

7. Required next commercial witness

After the relevant qualification and authorization gates:

Produce a complete website for a materially different client through the normal Website-Bot pipeline.

Require:

* Valid client and SEO content specifications.
* Qualified presentation semantics.
* Actual compiler realization.
* Deterministic provenance.
* Independent desktop and mobile design assessment.
* Accessibility, security and performance evidence.
* Functional lead capture and applicable business integrations.
* Discoverability and structured-data correctness.
* Verified preview and rollback.
* No manual post-build code patches.

Production activation remains a separate operator decision.

8. Economic acceptance

Measure actual marginal cost per accepted website.

Track model tokens, paid research, image generation, CI minutes, elapsed delivery time, artifact reuse and residual manual implementation.

Do not repeatedly regenerate accepted intelligence when only presentation changes.

Prioritize reusable template improvements and generic compiler capabilities over bespoke client implementations.

9. Convergence

Coordinate through the existing CTO campaign machinery.

Complete SCE-GDR-02 before promoting its presentation contract into the production path.

Prepare subsequent integration work concurrently where safe.

Reuse the existing Campaign 10 work. Do not duplicate or restart it.

Retire superseded assembly mechanisms once compiler-path equivalence, acceptance and rollback are independently established.

The objective is not merely to compile more websites.

The objective is to make every subsequent website cheaper, faster, more distinctive, more reliable and increasingly autonomous to deliver.

LFG.

Strategic significance beyond Website-Bot

If this architecture succeeds, Website-Bot becomes the first strong commercial demonstration of a much broader industrialization model.

Product	Domain-specific intelligence	Shared capability
Website-Bot	Websites, UX and conversion	Semantic realization
Advertising-Bot	Campaign and creative intent	Semantic realization
Social-Media-Bot	Content and presentation strategy	Semantic realization
Future application factory	Product behavior and interactions	Semantic realization

Each product owns its domain. Each benefits from improvements in the same generic realization machinery.

The long-term asset is not a collection of generated websites. It is a continuously improving capability to express product intent and transform it into independently verified implementation.

Start by completing #415, then make the compiler the normal realization mechanism inside Website-Bot’s existing factory.

Verification boundary: I inspected Website-Bot’s public source, production execution plan, ADR-0023, learning-plane design, Campaign 10 records and the actual #415 campaign and decision artifacts. Direct access to the current Semantic Compiler repository and Website-Bot #408/#409 was unavailable, so the first realization results are grounded in your briefing and the subsequent campaign records rather than independently reproduced compiler executions. The proposed production integration and incremental realization capabilities require qualification. The specialized architect skill was unavailable.
