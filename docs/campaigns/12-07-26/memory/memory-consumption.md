# **CTO implementation campaign — Continuous Intelligence**

## **Part II: Memory consumption 💣**

The writing plane gives L9 institutional memory.

The consumption plane is what turns that memory into **institutional capability**.

And I want to go considerably further than adding a rule telling agents to search Memory before they start working. That would leave the realization of our entire strategy dependent on agents remembering to remember.

The target is a CTO workflow in which applicable intelligence is automatically brought into the next meaningful engineering decision, with agents invoking deeper discovery only when genuine uncertainty remains.

**Cog v1 and v2 remain completely outside this iteration.** This campaign uses Memory's own retrieval, ranking, hydration and graph-intelligence capabilities, composed through existing Cursor-Governance workflow boundaries.

# **1. Source inspection — what is actually missing**

I've inspected the current public Cursor-Governance read-path implementation and the Memory source snapshot you supplied.

Several concrete findings change how we should approach this campaign.

## **1.1 The hosted Memory read path is not equivalent to the write path**

This is the first problem to resolve.

The existing `ops/memory/hosted_hook_transport.py` maps just three operations to hosted MCP tools:

| Hook operation     | Hosted tool                        |
| ------------------ | ---------------------------------- |
| `write`            | `memory.ingest`                    |
| `ingest_candidate` | `memory.ingest_governed_candidate` |
| `close`            | `memory.close`                     |

There is no hosted search or hydration mapping in the inspected carrier.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



Meanwhile, both `MemoryControlPlaneClient.hydrate()` and `MemoryControlPlaneClient.search()` construct CLI arguments and invoke the bound local executable.

The underlying `_invoke()` even contains SQLite store compatibility preparation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2



That does not establish which backend every actual installation uses. But it does establish a serious **consumer binding asymmetry**.

We must prove that the intelligence being written to C1 is the intelligence being consumed by CTOs.

Potential current split — requires live consumer verification

Required production binding

A successful read against a local empty store is not evidence that no relevant organizational knowledge exists.

## **1.2 Claude's SessionStart hydration was deliberately retired**

The newer inspected version of:

```
environment/agents/adapters/claude-code/hooks/
    memory_prefetch.py
```

is explicitly health-only.

It does not search, hydrate, retrieve conflicts or inject continuation context. Its receipt is a lifecycle observation, not proof of successful hydration. The corresponding hook envelope permits only resolve, health and capabilities.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+1



An older public snapshot still describes automatic SessionStart hydration. That is historical behavior, not the current design to blindly restore.

This supports our earlier architectural conclusion.

**The right hydration boundary is assignment or material decision, not merely the birth of a session.**

## **1.3 You already have a substantial native hydration implementation**

`ops/memory/hydration.py` contains:

- `CanonicalHydration`
- `canonical_hydrate()`
- `ContinuationEvidence`
- `select_continuation()`
- Task-scoped continuation selection.
- Explicit repository fallback.
- Repository-state digest comparison.
- Integration receipts and failure classification.
- A 24-hour agent-memory retrieval window.

The current implementation also defaults to 1,200 hydration tokens, 40 records and a continuation search limit of 10.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



We should evolve this existing consumer composition, not build another context engine.

There is a specific scalability issue to address: with continuous checkpoint production, a bounded repository-wide search followed by task filtering may fail to return the applicable checkpoint. Raising the limit indefinitely is not a solution.

## **1.4 A real truthfulness defect exists in read-result classification**

In the inspected `MemoryControlPlaneClient`, both search and hydration reduce the canonical receipt to three broad outcomes:

- Failed → unavailable.
- Has hits → OK.
- Otherwise → no hits.

That mapping can lose the distinction between partial, deferred, truncated and complete results.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



Memory itself has richer retrieval and completeness semantics.

The consumer must retain them.

Otherwise, we risk recreating the same false-zero reporting defect we discovered in the end-session briefs, this time in the intelligence consumption path.

## **1.5 The Program Execution reader still needs hosted binding proof**

The existing `GraphitiContextReader` in:

```
environment/program-execution/integrations/graphiti/
    context_reader.py
```

invokes the Memory-owned CLI directly with `search`, `--limit` and `--include-workspace`. It parses the returned JSON object and exposes a read-only interface.

It correctly stays out of the hook lane, but the implementation itself does not establish hosted C1 identity or validate a typed search receipt.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



This is another real consumer seam, not a reason to introduce a new client framework.

## **1.6 Correction to our writing-plane plan: the 3.4.5 binding already exists**

I located the newer `ops/config/memory-binding.json` and the corresponding Canonical Law correction.

| Coordinate               | Existing binding                           |
| ------------------------ | ------------------------------------------ |
| Package version          | `3.4.5`                                    |
| Control-plane contract   | `memory-control-plane/v1`                  |
| Release commit           | `e2784039bdd65c998af249dea46c3f91cd7ee08f` |
| Publication workflow run | `47229926519`                              |
| Recorded proof date      | December 4, 2026                           |

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2

This supersedes the uncertainty in W0 of our writing plan concerning the older 2.6.0 manifest.

The task is **consumer activation and runtime verification, not another package upgrade**.

## **1.7 The Auth0 constraint is real — not speculative**

I found the December 1 Canonical Law amendment explaining why hosted Memory operations were batched.

The machine-to-machine Auth0 token quota was actually exhausted. The existing policy deliberately introduced process-local token reuse, lazy issuance and bounded batching to control that problem.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



This matters for both our writing and consumption plans.

We cannot simply turn every hook into a remote Memory invocation without addressing that operational constraint. Doing so would make Memory less reliable and potentially recreate the friction we are trying to remove.

The successor design must preserve:

- No token issuance on irrelevant workflow events.
- In-process token reuse.
- No persisted bearer tokens or credential-sharing daemon.
- A bounded number of requests per meaningful decision.
- Measured combined read/write token consumption.

**Amendment to W2:** Changing the existing batching policy requires the applicable successor decision under Canonical Law §8.15. It is not merely a transport optimization that a builder can silently change.

The Governance CTO and Memory CTO should resolve that once, for both campaigns.

## **1.8 Memory already provides nearly everything we need for consumption**

The existing native capabilities are unusually well aligned with this use case.

| Native operation                     | CTO application                                                                            |
| ------------------------------------ | ------------------------------------------------------------------------------------------ |
| `memory.get`                         | Retrieve a known record by exact identity                                                  |
| `memory.search`                      | Discover relevant previous intelligence                                                    |
| `memory.hydrate`                     | Prepare bounded decision context                                                           |
| `memory.list`                        | Enumerate matching records without relevance ranking, where supported by the bound release |
| `memory.graph.neighborhood`          | Discover related knowledge                                                                 |
| `memory.graph.path`                  | Investigate relationships between findings                                                 |
| `memory.graph.structural_similarity` | Identify structurally similar problems                                                     |
| `memory.graph.community`             | Investigate clusters of recurring mechanisms                                               |
| `memory.record_reuse`                | Record the outcome of applying previous intelligence                                       |

The Memory implementation includes exact tag selectors, author selectors, recorded-time boundaries, idempotency-key selection, bounded hydration, temporal applicability and explicit retrieval status.

The supplied source also contains native list pagination and section-specific hydration with deadlines. We must resolve which of these additive capabilities are present in the actual deployed 3.4.5 release before relying on them.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



**There is no justification for building another retrieval engine.**

# **2. Campaign definition**

## **CTO-CI-READ-01**

Continuous Intelligence — Consumption Plane Activation

Accountable owner

**Governance CTO**

Supporting owner

**Memory CTO**

Companion campaign

**CTO-CI-WRITE-01**

Canonical source

**Memory 3.4.5 · C1**

Cog dependency

**None**

New infrastructure

**None**

**Mission**

Make qualified organizational intelligence automatically available at meaningful CTO decisions, assignments, verification and recovery boundaries, without human relay, session-oriented reporting or repeated reconstruction.

The consumption plane has four distinct responsibilities:

| Responsibility | Question answered                                                    |
| -------------- | -------------------------------------------------------------------- |
| Continuation   | What were we doing, and what remains unresolved?                     |
| Preparation    | What previously acquired knowledge is relevant to this decision?     |
| Awareness      | What material new intelligence affects work already underway?        |
| Discovery      | What related experience might resolve a genuinely uncertain problem? |

Do not implement these as four independent products.

They are four consumption patterns over the existing Memory interface and CTO workflow.

# **3. Target architecture — decision-bound intelligence**

Logical composition, not a new runtime or context compiler. The three retrieval patterns are alternatives selected according to need.

Notice that there is no new cognition layer between the workflow and Memory.

The CTO already knows the assignment, repository, outstanding obligation and applicable scope. Memory already knows how to retrieve and rank stored experience.

For this iteration, that is sufficient.

# **4. Implementation workstreams**

| ID | Workstream                          | Existing owner           | Prerequisite               |
| -- | ----------------------------------- | ------------------------ | -------------------------- |
| R0 | Qualify current read binding        | Governance / Memory CTO  | W0 shared baseline         |
| R1 | Hosted read transport parity        | Shared transport builder | R0                         |
| R2 | Retrieval and context integrity     | Consumer builder         | R1 contract                |
| R3 | Deterministic continuation recovery | Lifecycle builder        | W4 checkpoint contract, R2 |
| R4 | Decision-boundary hydration         | CTO workflow builder     | R1, R2                     |
| R5 | Concurrent intelligence delivery    | Governance CTO           | W3 capture, R2, R4         |
| R6 | Native graph-assisted discovery     | Memory consumer lane     | R1 and qualified graph     |
| R7 | Reuse and outcome feedback          | Agent workflow builder   | R2, W1                     |
| R8 | Integrated production qualification | Independent auditors     | Applicable preceding lanes |

**Important coordination instruction:** Do not run independent writing and reading builders against the same transport files, envelope manifest or receipt models.

W1/W2 and R1 share the same implementation seam. One claim owner should realize that combined delta. Similarly, W4 and R3 must agree on checkpoint identity and selection before either is enabled in production.

# **5. R0 — Qualify the existing hosted consumption path**

**Start immediately.**

Reuse the W0 authority, deployment and package census. Do not perform the same investigation twice.

## **R0.1 Source inventory**

From the existing authorized Cursor-Governance checkout:

```
git rev-parse HEAD
git status --short

git grep -n -E \
  'canonical_hydrate|select_continuation|ContinuationEvidence'

git grep -n -E \
  'MemoryControlPlaneClient|GraphitiContextReader'

git grep -n -E \
  'recorded_after|candidate_window_truncated|search_identity'

git grep -n -E \
  'memory_prefetch|compile_session_packet|memory.hydrate'

git grep -n -E \
  'campaign_notices|child-prompt|record_reuse'

git grep -n -E \
  'FLUSH_AGE_S|FLUSH_RECORDS|L9_MEMORY_HOOK_CARRIER'
```

Resolve each applicable consumer path, its current activation condition, its credential surface and its effective backend.

## **R0.2 Prove the actual C1 read route**

Use an authorized record produced during W0, or a preexisting qualified test record.

| Consumer surface      | Required proof                                                        |
| --------------------- | --------------------------------------------------------------------- |
| Native agent MCP      | Retrieves the exact C1 record                                         |
| Existing hook carrier | Retrieves the record through its applicable authorized read operation |
| CTO preparation       | Supplies the record to the intended task context                      |
| PEC context reader    | Reads the same record through its separate supported consumer lane    |
| Independent verifier  | Confirms record identity, namespace, content and provenance           |

The tests must distinguish a genuinely shared store from two installations that happen to return similar text.

Record identity and canonical provenance should agree.

Do not use direct PostgreSQL connections from agent hosts as a shortcut. The existing Canonical Law specifies hosted Memory access through the protected native MCP resource, not a published database port or launcher DSN.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+1



## **R0.3 Native operation census**

Through the existing authenticated MCP binding, resolve `tools/list`, `memory.capabilities` and the exact request and response models.

Record whether each required operation supports:

- Namespaces and server-side principal authorization.
- Exact tags, author and idempotency selectors.
- Temporal selectors and their canonicalization version.
- Typed search and hydration receipts.
- Pagination, where available.
- Section-specific hydration, where available.
- Graph operations and their separately qualified capabilities.
- Reuse events.

Do not infer a capability from the presence of a source file in the December 6 development snapshot.

**Exit criterion:** The CTO has an exact operation-by-operation live binding census and a successful readback of the W0 canonical record.

# **6. R1 — Realize hosted read transport parity**

This is the foundational implementation PR, coordinated with W1/W2.

## **R1.1 Existing files to modify**

```
ops/memory/hosted_hook_transport.py
ops/memory/control_plane_client.py
ops/memory/hook_envelope.py
ops/config/memory-hook-envelopes.json
ops/memory/canonical_validation.py
ops/memory/receipts.py
ops/memory/runtime_binding.py
```

Exact writable claims must be registered against the actual checkout.

The Memory-side `M1_CONSUMER_REQUIREMENTS.md` already specifies binding `search` and `hydrate` into the appropriate hook envelopes and granting READ over eligible namespaces. This is a declared consumer integration requirement, not a new Memory feature.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



The existing hosted carrier should realize the applicable native reads through the same sanctioned MCP transport.

### **Required operation behavior**

| Operation                       | Behavior                                                       |
| ------------------------------- | -------------------------------------------------------------- |
| Hook `search`                   | Native hosted `memory.search`, when authorized                 |
| Hook `hydrate`                  | Native hosted `memory.hydrate`, when authorized                |
| Native agent reads              | Preserve the existing native OAuth MCP path                    |
| Exact `get` or `list`           | Use the authorized existing surface that supports it           |
| Hosted unavailable              | Return explicit unavailability                                 |
| Authorization refused           | Preserve refusal                                               |
| Optional projection unavailable | Preserve canonical results and partial status where applicable |

Do not assume that a server-supported operation is automatically legal for a hook principal.

If exact retrieval or enumeration requires an operation not permitted by the hook envelope, use the authorized native agent lane. Only propose a scoped hook extension if the live consumer proof demonstrates a genuine need.

## **R1.2 Keep machine and agent authorization separate**

ADR-108 already gives us a strong boundary.

The hook envelope defines allowed operations, record classes and eligible namespaces. The server independently authorizes the effective request.

For the M1 workflow, repository and campaign namespace grants — including the applicable ADR-107 derived `@l9-repositories` grant — are available mechanisms.

However, the recipient's authorization must also be respected. A machine principal with broad organizational read access must not become a confused deputy that injects restricted knowledge into an unauthorized agent's context.

The effective scope of a prepared read is:

\\[ S\_{\text{effective}} = S\_{\text{server}} \cap S\_{\text{envelope}} \cap S\_{\text{recipient}} \cap S\_{\text{task}} \\]

This is a required consumer property, not a proposed replacement namespace-authorization contract.

The M1 specification explicitly prohibits broad wildcard/default namespaces and granting `record_reuse` to hook principals. Preserve these restrictions.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



## **R1.3 Resolve the shared OAuth budget**

The transport owner must measure:

\\[ Q\_{\text{total}} = Q\_{\text{write}}+ Q\_{\text{read}}+ Q\_{\text{health}}+ Q\_{\text{other}} \\]

Where each term represents actual token issuance, not merely the number of MCP operations.

A single authenticated transport instance may support multiple eligible calls within its existing process lifetime.

For normal decision preparation, prefer one bounded native hydration request rather than a chain of separate exploratory requests.

An unchanged campaign tick, duplicate assignment preparation or irrelevant tool event must not issue a fresh token merely because Memory is enabled.

Do not queue a read for future delivery and present it as successful hydration. Reads and writes have different recovery semantics.

**R1 exit criterion:** An authorized hook can obtain a typed canonical C1 retrieval receipt, without opening a local canonical store or widening the existing credential boundary.

# **7. R2 — Preserve retrieval truth and context fidelity**

This is the most important assurance workstream.

A sophisticated knowledge system becomes dangerous if its consumers discard evidence semantics.

## **R2.1 Preserve native retrieval outcomes**

Extend the existing consumer receipt mapping rather than invent a competing Memory receipt schema.

| Native outcome                      | Required consumer interpretation                                |
| ----------------------------------- | --------------------------------------------------------------- |
| Complete, with records              | Qualified results available                                     |
| Complete, without records           | No matches within the established request coverage              |
| Partial, with records               | Useful but incomplete results                                   |
| Partial, without records            | Absence not established                                         |
| Deferred                            | Deadline reached; preserve served results and unresolved demand |
| Failed                              | Retrieval unavailable or refused                                |
| Truncated candidate window          | Result coverage limited                                         |
| Invalid request or receipt mismatch | No qualified retrieval established                              |

Use the statuses and fields actually supported by the bound release.

Do not let an older consumer silently discard material new receipt semantics through tolerant response parsing.

The Memory source includes native selector identity validation, and newer retrieval contracts carry additional section, deadline, attribution and dropped-record information.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



## **R2.2 Correct a context-attribution defect**

I found a particularly interesting implementation issue in the existing session-packet compiler.

Its `fact_previews` construction pairs:

```
zip(    hydration.record_ids,    hydration.context_sections,    strict=False,)
```

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub

But a hydration section can represent multiple records.

Consider:

**Canonical result**

Section A — Records A1, A2

Section B — Record B1

**Flattened pairing**

A1 → Section A

A2 → Section B

B1 → omitted

This can attribute intelligence to the wrong canonical record.

The consumer must retain the original section-to-record mapping, including individual attribution when provided by the deployed contract.

The appropriate fix belongs in the existing hydration and packet-rendering implementation, not a separate context framework.

### **Primary files**

```
ops/memory/hydration.py
ops/memory/search_identity.py
ops/memory/receipts.py
ops/graphiti/hydration/compile_session_packet.py
```

Confirm the exact packet-compiler location against the current checkout.

## **R2.3 Separate retrieval from applicability**

A record can be successfully retrieved and still be unsuitable for the current decision.

The consumer must distinguish:

| Property      | Interpretation                                                       |
| ------------- | -------------------------------------------------------------------- |
| Admission     | Memory accepted the record                                           |
| Relevance     | The record concerns the question                                     |
| Applicability | Its declared conditions match this situation                         |
| Currentness   | Required source and temporal conditions still hold                   |
| Authority     | The applicable governing owner established the meaning or permission |

These dimensions must not collapse into a single confidence score.

For example, a historical memory describing how a previous Governance CTO resolved a protected publication failure is valuable experience. It does not establish permission to repeat the same operation under a different role, revision or grant.

Respect source invalidation and lifecycle semantics. Where the current producer revision has materially changed, verify applicability before presenting the record as current fact.

## **R2.4 Prevent retrieved content from becoming instructions**

Render Memory results as attributed knowledge, not as new system or developer instructions.

A retrieved record must never acquire:

- Tool authorization.
- Mode activation authority.
- Permission to alter its recipient's task.
- Permission to merge or deploy.
- Authority to suppress independent verification.

Preserve output boundaries and escape content according to the existing host renderer.

Regression tests should include malicious memory content attempting to close its context delimiter, impersonate governing instructions or expand execution scope.

**R2 exit criterion:** Every delivered context item can be traced to the correct canonical record or record set, with its actual retrieval status, applicability and authority limitations intact.

# **8. R3 — Deterministic continuation recovery**

This workstream completes W4.

The writing plane continuously records continuation checkpoints. The consumption plane must select the correct checkpoint without needing the previous agent's transcript.

## **R3.1 Existing implementation**

The current code already provides:

```
ops/memory/session_contracts.py
ops/memory/session_state.py
ops/memory/hydration.py
```

Relevant symbols include `ContinuationCapsuleV2`, `task_signature_for()`, `ContinuationEvidence` and `select_continuation()`.

The existing task signature is derived from repository and objective information. The selector searches continuation-tagged records, matches repository and task signature and compares repository-state digests.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2



That's a strong starting point.

But continuous writing changes the population of records we need to select from.

## **R3.2 Eliminate ranked-search starvation**

Imagine a repository containing these records:

Illustrative continuation population, newest first

Campaign B · checkpoint 14

Unrelated

Campaign B · checkpoint 13

Unrelated

Campaign C · checkpoint 09

Unrelated

Seven additional checkpoints

Unrelated

Campaign A · checkpoint 04

Required

The required checkpoint can fall outside the existing ten-result continuation search before task filtering even runs.

The solution is not `limit=1000`.

Use exact reference retrieval whenever the existing campaign or handoff state provides the committed checkpoint identity.

Otherwise, use the existing native selector capabilities to narrow the candidate set before applying a result limit.

The supplied Memory implementation includes tag-based continuation retrieval independent of textual relevance, along with newer exact author and idempotency selectors and unranked list pagination.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



## **R3.3 Coordinate identity with the writer**

W4 and R3 must agree on the semantic identity of a continuation.

A generic objective such as “Continue implementing the compiler” may recur across multiple campaigns.

Therefore, an identical task description is not necessarily an identical authorized obligation.

Prefer binding the existing capsule to the already-resolved campaign, lane and assignment coordinates through supported existing references or selectors. Do not invent unsupported `campaign_id` fields inside the current capsule schema.

If existing identity mechanisms cannot distinguish independently authorized obligations, document the precise contract deficiency and route it to the existing owner.

Do not quietly change task-signature semantics and orphan legacy continuation records.

## **R3.4 Selection relation**

The following specifies the required behavior for the consumer. It is a proposed deterministic relation to realize through existing contracts or the Semantic Compiler, not an already-admitted schema.

| Evidence                                                                     | Required result                                          |
| ---------------------------------------------------------------------------- | -------------------------------------------------------- |
| Exact checkpoint reference, matching current obligation and applicable state | Eligible continuation                                    |
| Several checkpoints with established progression                             | Select latest applicable progression                     |
| Newer record belongs to another task                                         | Exclude                                                  |
| Older checkpoint delivered late                                              | Do not treat later commit time as later work progression |
| Missing or incompatible repository-state evidence                            | Reconcile before automatic adoption                      |
| Multiple equally eligible but conflicting checkpoints                        | Explicit ambiguity                                       |
| Incomplete retrieval                                                         | Do not assert no continuation exists                     |
| Current campaign closed or halted                                            | Do not resume execution                                  |

The repository's current operational state remains with Git, CTO claims, campaign records and PEC.

Memory supplies recoverable context, not the authoritative determination of what work is permitted now.

## **R3.5 Cold-resume proof**

Terminate a participant before its final hook.

Using a fresh, independently authorized participant:

1. Resolve the existing campaign and obligation.
2. Retrieve the applicable committed continuation.
3. Verify repository, scope, lineage and currentness.
4. Reconcile outstanding work with authoritative operational state.
5. Recover the next eligible action.
6. Demonstrate that previously completed effects are not repeated.

There must be no dependency on the previous participant publishing a report.

**R3 exit criterion:** A qualified successor can recover the correct outstanding obligation context, even in the presence of unrelated newer checkpoints, late deliveries and missing final-session hooks.

# **9. R4 — Automatically prepare meaningful CTO decisions**

This is the central leverage workstream.

We want the CTO to receive the benefit of organizational experience without asking it to remember to manually perform a broad search.

## **R4.1 Do not restore blanket SessionStart hydration**

The newer implementation deliberately made SessionStart health-only.

Preserve that distinction.

A session can begin before its objective is known. Hydrating a repository merely because a runtime started can be expensive, irrelevant and misleading.

Instead, prepare context when an actual assignment or material decision is established.

| Boundary                              | Automatic preparation                                                  |
| ------------------------------------- | ---------------------------------------------------------------------- |
| CTO campaign adoption                 | Applicable continuation and unresolved knowledge                       |
| New bounded worker assignment         | Relevant discoveries, previous approaches and known failure mechanisms |
| New architecture question             | Prior decisions and rejected alternatives                              |
| Material CI failure                   | Similar verified failure mechanisms and interventions                  |
| Audit assignment                      | Applicable regression witnesses and assurance failures                 |
| Remediation assignment                | Known repairs and applicability constraints                            |
| Compiler realization request          | Previous reusable gaps and supported realization experience            |
| Material dependency change            | Refresh affected knowledge                                             |
| Ordinary tick with no material change | No new retrieval                                                       |
| Runtime startup without a mission     | Health/capability behavior only                                        |

These are integration boundaries, not nine mandatory new hooks.

## **R4.2 Bind the existing CTO assignment machinery**

The current `commands/lcto.md` workflow already specifies the canonical child prompt, fixed worker pool, assignment scope and independent verification.

The existing `cto_mode.py` child-prompt and launch-spec paths are the appropriate starting point for locating the actual assignment-preparation boundary.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+1



Do not create a second launch or prompt authority.

Compose relevant Memory context with the existing assignment through its sanctioned delivery mechanism.

The resulting worker should receive:

**Illustrative prepared assignment**

Existing assignment

Implement revision-bound audit obligation reconciliation within the declared scope.

Applicable institutional intelligence

Previous audits discovered that a stale verdict can appear valid when its subject revision is not checked.

Canonical record reference · historical source revision · applicable invariant reference

Known rejected approach

Do not use receipt presence alone to infer satisfaction of the current audit obligation.

Evidence condition

Independently verify the current applicability rule and the exact revision before implementation.

Retrieval receipt and unresolved context conditions remain attached. Memory does not expand the assigned scope.

The existing authoritative assignment remains unchanged.

Memory augments the participant's knowledge.

## **R4.3 Use native hydration first**

The inspected Memory `HydrationRequest` already supports task text, namespaces, topics, entities, memory classes, token budgets and record limits. The current source also adds optional sections and deadlines.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



A representative native request is:

```

{
  "task": "Verify revision-bound audit obligation reconciliation",
  "namespaces": [
    "cursor-governance"
  ],
  "memory_classes": [
    "decision",
    "semantic",
    "constraint",
    "observation"
  ],
  "token_budget": 1200,
  "max_records": 40
}

```

The class names and request fields are grounded in the supplied source. The namespace, task and budget are illustrative selections. Actual values must come from the resolved assignment and authorization.

The existing 1,200-token and 40-record defaults are reasonable starting values to measure, not universal requirements.

For routine preparation, a single native hydration operation should suffice wherever possible.

Use targeted native search only when that preparation leaves a specific unresolved knowledge question.

## **R4.4 Role-specific preparation**

| Role           | Priority experience                                                              |
| -------------- | -------------------------------------------------------------------------------- |
| Master CTO     | Cross-campaign discoveries, systemic bottlenecks and unresolved dependencies     |
| Domain CTO     | Applicable decisions, integration findings and prior campaign experience         |
| Builder        | Existing implementation surfaces, rejected approaches and verified interventions |
| Auditor        | Known false-green mechanisms and discriminating regression witnesses             |
| Compiler CTO   | Realization gaps, minimal consumer specimens and verified bindings               |
| Governance CTO | Repeated enforcement friction and successful mechanical corrections              |

The role informs the retrieval task. It does not grant a namespace or change Memory's stored authority.

For auditors, preserve independence. Prior verified failure mechanisms are valuable; a builder's claimed verdict is not an independent expected result.

## **R4.5 Program Execution integration**

Repair or qualify the existing:

```
environment/program-execution/integrations/graphiti/
    context_reader.py
```

The present `GraphitiContextReader` invokes the CLI directly. Verify the actual effective binding and preserve the existing non-hook consumer lane.

Do not route PEC through a privileged hook principal merely because that transport now supports reads.

Do not make root autonomy or ordinary CTO coordination depend on PEC.

If the supported native remote client can realize the existing reader interface, bind it there. If no compatible authorized credential mechanism exists for that consumer, report that specific integration blocker.

**R4 exit criterion:** An existing CTO assignment automatically receives relevant, bounded C1 intelligence before the worker makes its first material decision, without involving Cog.

# **10. R5 — Concurrent intelligence awareness**

💣 This is where the factory starts to operate differently.

The first four workstreams give agents institutional experience when they receive work.

R5 enables intelligence discovered during execution to improve other active work.

## **R5.1 Two complementary delivery modes**

### **Directed awareness**

Known beneficiary. Existing coordination carries the reference.

### **Demand-driven discovery**

Unknown prior discoveries. Native retrieval finds useful experience.

Both matter.

A discovery with a known affected consumer should not wait for that consumer to happen to search for it.

And a participant should not depend entirely on another participant knowing that a historical lesson is relevant.

## **R5.2 Reuse current CTO notice and reconciliation paths**

Existing implementation:

```
ops/autonomy/cto_campaign.py
ops/autonomy/cto_claims.py
commands/lcto.md
```

The inspected code already has campaign notices, targeted coordination messages, notice identities, adoption and reconciliation ticks.

These are advisory coordination surfaces. They do not grant permission. The current notice registry is also campaign- and repository-scoped; it is not an established organization-wide event bus.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2



Use those existing mechanisms where they are applicable.

The directed delivery should carry the exact admitted memory reference and the affected obligation through the sanctioned CTO message path.

Where a cross-repository recipient is involved, use the existing Master CTO or authorized cross-CTO delivery boundary.

Do not let a coding agent bypass its existing communication restrictions by treating Memory as an instruction inbox.

## **R5.3 Reconcile material new knowledge**

The existing CTO tick should not perform a full graph search every time it runs.

It should reconcile applicable changes in the current campaign and the intelligence references delivered to that campaign.

| New information                              | CTO disposition                           |
| -------------------------------------------- | ----------------------------------------- |
| Already processed memory reference           | No duplicate action                       |
| Relevant new verified finding                | Evaluate affected existing obligation     |
| Finding contradicts current approach         | Reconcile applicability and evidence      |
| Candidate insight without sufficient support | Investigate where materially valuable     |
| New reusable realization gap                 | Route to existing Compiler CTO obligation |
| Protected decision required                  | Present the actual owner decision         |
| No material change                           | Continue without additional work          |

These dispositions belong to the CTO coordination owner.

Memory should not maintain their authoritative work status.

## **R5.4 Do not fake a reliable event stream using ranked search**

This is an important architectural distinction.

A search with `recorded_after` and a bounded result limit is not necessarily a complete change feed.

A consumer could miss a record because:

- Other results ranked higher.
- The candidate window was truncated.
- Several records share a timestamp.
- A previously delayed write committed after a cursor advanced.
- The result was partial.

The supplied Memory implementation contains an unranked `MemoryListRequest` with filter-bound pagination and exact selector semantics. Where that capability is present in the live release, use it for bounded enumeration rather than relevance search.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



Do not assume that pagination provides snapshot isolation or an infallible subscription watermark.

If a consumer uses incremental enumeration, retain progress through its existing consumer-owned state, reconcile overlaps and deduplicate exact record identities. Prove concurrent-write behavior independently.

For the first production slice, **directed reference delivery plus decision-boundary hydration is sufficient**. Reliable general enumeration can be qualified separately if actual usage requires it.

## **R5.5 Preserve the actual host availability boundary**

If the recipient CTO is active, its existing workflow can consume material intelligence at the next appropriate boundary.

If it is inactive, no memory record magically wakes it or activates CTO mode.

Use the existing authorized continuation and delivery mechanisms where available. If unattended delivery is unqualified, persist the intelligence and leave the coordination obligation explicitly unresolved.

This is not a reason to add a scheduler.

It is a concrete qualification target for the controller work we previously discussed.

**R5 exit criterion:** Two concurrent authorized CTO participants exchange applicable institutional intelligence through canonical Memory references and existing coordination without either session ending or the founder relaying the discovery.

# **11. R6 — Activate native graph-assisted discovery**

This is the advanced leverage lane. It must not delay ordinary canonical retrieval, hydration or continuation.

Your Memory repository already contains the M5 graph discovery recipes and executable service-boundary tests.

The implemented graph service binds results to canonical supporting records and explicitly separates unsupported provider observations.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



## **Initial CTO discovery recipes**

| Investigation                                                  | Native operation                     |
| -------------------------------------------------------------- | ------------------------------------ |
| What knowledge is associated with this failure mechanism?      | `memory.graph.neighborhood`          |
| How are two previously observed problems related?              | `memory.graph.path`                  |
| Which other findings exhibit similar structural relationships? | `memory.graph.structural_similarity` |
| Which groups of findings suggest a systemic problem?           | `memory.graph.community`             |

The final two depend on their actually qualified graph analytics capabilities. They are not assumed available merely because Neo4j is running.

### **Example investigation**

Example investigation objective, not an assertion that these relationships already exist in C1's graph.

The graph may help a CTO discover that defects in separate repositories share a generalized mechanism.

The CTO must then inspect the canonical supporting records and independently establish whether that relationship is meaningful and applicable.

Graph similarity is not causal proof.

## **R6 acceptance**

Use an actual finding from W5 or W3 as the anchor.

Demonstrate that an existing graph operation reveals useful related evidence that was not already obvious from exact lookup.

Verify the supporting canonical records independently.

Repeat with an unavailable optional graph capability and prove that ordinary canonical Memory consumption continues with an honest degraded result.

Do not activate alpha link prediction or change the projection manifest merely to make this demonstration more impressive.

**R6 exit criterion:** One qualified graph-assisted investigation demonstrably improves a real CTO decision, with evidence and applicability preserved.

# **12. R7 — Consume the knowledge and measure its effects**

The M6 implementation baseline is especially important.

Your repository already implements persistence of reuse events, but its December 6 analysis explicitly identifies the absence of a downstream reuse-aware ranking implementation.

The signal is produced and retained; its effect is not yet established.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



That means our first consumption campaign should establish actual reuse rather than immediately build a reinforcement-ranking system.

## **R7.1 Use existing reuse events**

The native `MemoryReuseEvent` model contains:

```
{
  "event_id": "<stable-reuse-event-identity>",
  "record_id": "<canonical-record-uuid>",
  "outcome": "verified_use",
  "body": {
    "consumer_obligation_ref": "<existing-obligation>",
    "decision_ref": "<existing-decision>",
    "evidence_ref": "<independent-outcome-evidence>"
  }
}
```

This is an illustrative event body based on the existing model, not a claim that `verified_use` is an admitted outcome vocabulary. Resolve the actual service and consumer contract before selecting outcome values.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



Use the existing authenticated agent operation `memory.record_reuse`.

No new telemetry service is needed.

## **R7.2 There is a cross-repository authorization constraint**

The existing `GeneratedDataService.record_reuse()` implementation re-reads the referenced record, then creates the reuse memory in **that record's namespace**.

It writes a `meta` record and derives its idempotency key from the event identity.&#x20;

quantum-l9-l9-graphiti-memory-8a5edab282632443 (4).txt



That has an important consequence:

An agent may be authorized to read a useful record from another repository but lack permission to write a reuse event in that repository's namespace.

Do not fix this by granting every agent cross-repository WRITE.

For the initial canary, select a consumer with the necessary existing scoped permissions.

Where an eligible cross-repository use cannot record native reuse, preserve the refusal and route the capability gap to the Memory CTO. If appropriate, an authorized producer can persist the verified reuse observation through the existing M1 learning-candidate mechanism in its own eligible namespace.

That does not mean the original native reuse event succeeded.

## **R7.3 Measure actual use, not retrieval popularity**

| Evidence stage | What has actually happened                                |
| -------------- | --------------------------------------------------------- |
| Retrieved      | Memory served the record                                  |
| Delivered      | The intended participant received it                      |
| Applicable     | Its conditions matched the decision                       |
| Applied        | It materially informed a decision or action               |
| Verified       | Independent evidence established the outcome              |
| Disconfirmed   | Subsequent evidence challenged its validity or usefulness |

These are evaluation distinctions. Do not create new global Memory classes or status enums for them.

A retrieval receipt does not establish that an LLM understood or applied the information.

For an applied lesson, require a reference to the actual decision or implementation behavior.

For a verified beneficial lesson, require supporting independent outcome evidence.

The stable reuse identity should prevent retries of the same outcome from being counted as additional benefits.

Hooks remain prohibited from calling `record_reuse`; retain the existing native agent boundary.

## **R7.4 Feed shortcomings back to existing owners**

| Observed shortcoming                            | Owner                                         |
| ----------------------------------------------- | --------------------------------------------- |
| Relevant record not retrieved                   | Memory CTO                                    |
| Correct record retrieved but poorly rendered    | Governance CTO                                |
| Incomplete or stale continuation                | Writer/consumer lifecycle owner               |
| Relevant knowledge not delivered to active task | Coordination owner                            |
| Repeated compiler realization gap               | Compiler CTO                                  |
| Incorrect historical lesson                     | Applicable semantic or evidence owner         |
| Reuse cannot be recorded under existing scope   | Memory CTO and applicable authorization owner |

The feedback should include the original specimen, exact capability revision, expected result and independently observed outcome.

Do not treat a feedback record as an automatic change request or permission.

**R7 exit criterion:** An agent applies a prior admitted lesson to an actual engineering decision, records the reuse through an authorized path, and independent evidence establishes whether the result was beneficial.

# **13. R8 — Production qualification**

This is the joint acceptance campaign for writing and consuming Memory.

## **13.1 Existing tests to build on**

From the supplied Memory repository inventory:

```
uv run --frozen pytest -q \
  tests/unit/test_remote_client.py \
  tests/unit/test_search_request_identity.py \
  tests/unit/test_hydrate_deadline.py \
  tests/unit/test_list_parity.py \
  tests/unit/test_reader_attribution.py \
  tests/unit/test_learning_loop_capture.py \
  tests/unit/test_graph_discovery_recipes.py \
  tests/unit/test_reuse_status_mapping.py
```

And the existing isolation tests:

```
uv run --frozen pytest -q \
  tests/security/test_search_selector_isolation.py \
  tests/security/test_list_isolation.py \
  tests/security/test_graph_tenant_isolation.py
```

Run the relevant tests present in the exact qualified checkout. Some belong to later development evidence and may not exist in the released tag.

On Cursor-Governance, start from the existing cross-repository lifecycle, hook-envelope and agent-lane boundary tests.

Retain the existing boundary validator:

```
python ops/scripts/validate_memory_egress_boundary.py --lanes
```

Verify its current invocation and applicability before execution.

These are implementation test targets, not tests I have executed here.

## **13.2 Mandatory acceptance matrix**

### **Consumption acceptance checklist**

0/30 marked

**C01 — Shared canonical binding**

Hook and agent consumers retrieve the exact C1 record produced by W0.

**C02 — No local fallback**

Hosted outage does not create a local canonical ledger or false empty result.

**C03 — Identity fidelity**

Read results match the exact request and selector semantics.

**C04 — Partial results**

Incomplete retrieval with records remains partial.

**C05 — False absence**

Incomplete retrieval without records never proves absence.

**C06 — Deferred hydration**

Deadline expiry preserves served evidence and unresolved context.

**C07 — Namespace isolation**

Unauthorized cross-namespace retrieval is refused.

**C08 — Recipient isolation**

A broader hook principal cannot disclose restricted records to a narrower agent.

**C09 — Attribution integrity**

Multiple records in a section remain correctly attributed.

**C10 — Injection resistance**

Retrieved content cannot become governing instructions or enlarge authority.

**C11 — Exact continuation**

Known checkpoint references resolve to the intended obligation.

**C12 — Continuation starvation**

Unrelated newer checkpoints cannot displace the correct continuation.

**C13 — Late delivery**

An older checkpoint committed later cannot supersede newer work progression.

**C14 — Ambiguous continuation**

Conflicting eligible checkpoints prevent unjustified automatic adoption.

**C15 — Cold recovery**

A fresh authorized participant recovers after termination before endSession.

**C16 — Automatic preparation**

A real CTO assignment receives useful context before its first applicable decision.

**C17 — No-work efficiency**

Unchanged ticks do not issue unnecessary reads or tokens.

**C18 — Live awareness**

An active recipient consumes intelligence from another still-active session.

**C19 — Duplicate notice**

Repeated reference delivery cannot duplicate work or effects.

**C20 — Inactive recipient**

Memory does not implicitly activate a halted or inactive CTO.

**C21 — Stale evidence**

Historical knowledge cannot override current source and governing authority.

**C22 — Graph evidence**

Graph discovery results remain bound to authorized canonical support.

**C23 — Graph degradation**

Optional graph failure does not prevent qualified canonical recovery.

**C24 — Native reuse**

An authorized agent records an evidence-bound reuse event.

**C25 — Reuse scope**

READ permission alone cannot authorize a reuse write in another namespace.

**C26 — Verified improvement**

A later decision demonstrably benefits from a previously captured lesson.

**C27 — Cog independence**

All required consumption paths operate without Cog v1 or v2.

**C28 — OAuth sustainability**

Measured read/write traffic complies with the applicable token budget.

**C29 — No reporting dependency**

Both cycles complete without end-session brief PRs or founder relay.

**C30 — Audit independence**

Builder-provided memories cannot substitute for independent acceptance evidence.

Copy acceptance matrixTracking aid only. Every acceptance claim requires the actual independent receipt.

# **14. The decisive production experiment: two verified cycles**

Your Repo-as-Agent strategy explicitly distinguishes a factory that produces useful outcomes from an organism whose outcomes improve its subsequent decisions.&#x20;

blue_sky_strategy__repo_as_agent__2026-12-07(1).md



Therefore, I would require one combined writing-and-consumption experiment using real work already in the CTO queue.

### **Cycle A — Produce institutional intelligence**

1. Existing authorized campaign encounters a real engineering failure.
2. Specialist identifies the failure mechanism and an applicable intervention.
3. Independent auditor verifies the mechanism and resulting correction.
4. Writing plane admits the relevant learning to C1 while the original participant remains active.

### **Cycle B — Realize institutional leverage**

5. A different existing participant receives a related, authorized assignment.
6. Consumption plane automatically supplies the applicable lesson.
7. The participant avoids repeated investigation or prevents recurrence of the failure.
8. Independent verification establishes the resulting correct behavior.
9. Native reuse evidence links the second outcome to the first lesson.

**Neither cycle requires a reporting PR or founder-mediated intelligence transfer.**

The recovery experiment should then replace the original participant and recover its remaining work from committed checkpoint context.

The resulting evidence establishes three different properties:

| Property                 | Proof                                                                        |
| ------------------------ | ---------------------------------------------------------------------------- |
| Collective memory        | Knowledge survives its original author                                       |
| Distributed intelligence | Another participant benefits from that knowledge                             |
| Bounded autonomy         | Existing authorized work progresses without unnecessary founder intervention |

All three together are a practical Repo-as-Agent milestone.

# **15. Compiler-first realization**

We should use this consumption campaign as another native component-compilation consumer.

But again, do not make the unfinished compiler a blocker for existing integration.

| Implementation obligation          | Realization path                                |
| ---------------------------------- | ----------------------------------------------- |
| Native Memory calls                | Reuse existing implementation                   |
| Hosted read binding                | Existing transport adapter composition          |
| Native ranking and hydration       | Reuse Memory                                    |
| Receipt outcome interpretation     | Semantic expression and native compiler attempt |
| Continuation eligibility relation  | Semantic expression and native compiler attempt |
| Material-context refresh decision  | Semantic expression and native compiler attempt |
| Duplicate-notice disposition       | Semantic expression and native compiler attempt |
| Host-specific integration residual | Existing consumer owner                         |

The Compiler CTO should receive bounded behavioral specimens representing the genuinely new deterministic relations.

Every unsupported lowering must produce exact compilation evidence and return through the compiler improvement loop.

Do not build a new context-selection engine simply because the compiler is not yet able to realize every consumer rule.

# **16. Rollout and cutover**

The writing and consumption planes should be activated together incrementally.

| Stage | Enabled behavior                                | Advancement condition                                                   |
| ----- | ----------------------------------------------- | ----------------------------------------------------------------------- |
| A     | Qualified C1 read/write binding                 | Exact record round trip                                                 |
| B     | Continuous material writes and native retrieval | Truthful canonical receipts                                             |
| C     | Assignment hydration and continuation           | Correct delivery and cold recovery                                      |
| D     | Concurrent intelligence transfer                | Verified cross-participant use                                          |
| E     | Graph discovery and reuse feedback              | Demonstrated additional decision benefit                                |
| F     | Retire mandatory brief workflow                 | Existing consumer compatibility and equivalent or superior preservation |

Stage E need not block retirement if basic writing, consumption, coordination and recovery already provide the required former brief functionality.

Do not maintain a permanent parallel system of Memory plus reporting PRs.

However, ensure every still-active consumer of the old handoff files is either migrated or has an explicitly retained operational obligation before removing the producer.

Historical briefs remain historical evidence.

Implementation, canonical semantic changes and independent assurance artifacts retain their normal publication requirements.

# **17. Measure the velocity of intelligence propagation**

We should establish a real baseline and track the entire chain.

### **Intelligence propagation latency**

**1**

**Observed**

Material discovery occurs

**2**

**Committed**

Canonical admission succeeds

**3**

**Retrieved**

Eligible consumer discovers it

**4**

**Applied**

Decision actually changes

**5**

**Verified**

Independent outcome established

Measure the intervals separately so that successful storage cannot impersonate successful consumption or realized benefit.

The consumption-side performance measures should include:

| Measure                                             | Improvement direction |
| --------------------------------------------------- | --------------------- |
| Relevant decision boundaries automatically prepared | Increase              |
| Lesson-to-application latency, p50 and p95          | Decrease              |
| Relevant context per delivered token                | Increase              |
| Repeated repository discovery effort                | Decrease              |
| Repeated failure mechanisms per eligible exposure   | Decrease              |
| Founder intelligence relay                          | Approach zero         |
| False empty retrieval or incorrect attribution      | Zero                  |
| Incorrect continuation adoption                     | Zero                  |
| Unauthorized knowledge disclosure                   | Zero                  |
| Net cost per independently accepted outcome         | Decrease              |

Retain your existing 90%+ hook-triggered Memory objective as a directional automation goal, with writing and consumption measured separately against meaningful eligible events.

Do not force a 90% figure by making every shell command perform Memory I/O.

## **Leverage calculator**

Here's an illustrative model of what removing repeated discovery could mean. It is not measured L9 performance.

Active agents

**20**

Eligible decisions per agent per day

**6**

Avoidable discovery time per successful reuse

**15 min**

Eligible decisions benefiting from Memory

**50%**

Consumption overhead per eligible decision

**2 min**

Gross avoided discovery

# **15.0 h/day**

Preparation overhead

# **4.0 h/day**

Net modeled agent capacity recovered

# **11.0 h/day**

Excludes writing costs, additional audit work and avoided remediation. Actual net benefit must be measured against comparable accepted outcomes.

The biggest long-term gain may not be the time saved by retrieval itself.

It may be the elimination of incorrect approaches before implementation, duplicate architecture work, repeated audit defects and unnecessary CTO intervention.

Those effects require actual comparative evidence.

# **18. Commissioning directive for your CTO**

Give this to the Governance CTO together with R0–R8 and the acceptance matrix above.

# CTO-CI-READ-01 — Continuous Intelligence Consumption Plane

## Operator intent

Activate the consumption side of shared institutional intelligence in the existing L9 CTO workflow.

Complement CTO-CI-WRITE-01 so that knowledge captured during an active engineering task can benefit subsequent and concurrent authorized participants without founder relay, session termination or reporting pull requests.

The strategic objective is Repo-as-Agent as the emergent manifestation of persistent distributed intelligence and bounded autonomy.

## Scope and constraints

- Accountable owner: Cursor-Governance CTO.
- Supporting owner: Memory CTO.
- Target: existing Memory 3.4.5 service on C1.
- Existing consumer binding: memory-control-plane/v1, pinned to release 3.4.5; verify actual installed and hosted identities.
- No Cog v1 or v2 dependency.
- No new repository, product, context engine, memory store, event bus, scheduler or transport.
- No dependency on Redis awareness-bus activation, State migration or the unfinished coordination reconciler.
- Preserve existing role, scope, activation, publication, semantic admission and independent assurance boundaries.

## Immediate execution

Register this as the companion consumption workstream of CTO-CI-WRITE-01 through the existing CTO campaign and claims machinery.

Reuse W0's deployment, authority and package census. Resolve exact current source revisions and reconcile existing SCU Memory activation work before mutation.

Execute R0 through R8, coordinating shared transport and lifecycle changes with W1, W2 and W4.

Do not create separate builders with overlapping ownership of the same transport, envelope, receipt or continuation contracts.

## Required implementation changes

### R0 — Qualify the actual read binding

Prove the existing native agent, hook and applicable PEC consumer paths can retrieve exact canonical records from C1.

Inspect live MCP tools, capabilities, request models, selector versions and typed receipts.

Do not infer remote consumption from local CLI success, package installation or endpoint health.

### R1 — Hosted read parity

Extend the existing authorized hosted hook carrier to realize applicable native search and hydration operations.

Bind the existing M1 consumer requirements through the actual hook envelopes and server-side namespace authorization.

Preserve native agent MCP consumption as a separate lane.

Do not introduce direct database access, local canonical fallback, raw Graphiti access or an alternate credential mechanism.

Resolve the Canonical Law §8.15 token-issuance and batching constraints jointly with the writing-plane owner. Any material policy change must receive the applicable successor decision.

No irrelevant workflow event should issue a Memory token.

### R2 — Retrieval truth and context integrity

Preserve complete, partial, deferred, failed, truncated and refused results according to the actual bound contract.

Never convert unavailable or incomplete retrieval into a negative knowledge assertion.

Preserve request identity, original provenance, section-to-record attribution and applicability.

Correct the inspected flattened record-ID/context-section pairing.

Treat retrieved content as evidence-bound knowledge, not governing instructions or execution authorization.

### R3 — Continuous continuation recovery

Reuse ContinuationCapsuleV2 and the existing task-scoped selection mechanisms.

Coordinate exact checkpoint identity and progression with W4.

Prefer known canonical record references. Otherwise use supported exact selectors before applying bounded result limits.

Do not select continuation solely by newest commit timestamp.

Reject ambiguity, incompatible repository state and unjustified automatic adoption.

Reconcile current Git, campaign, claims and execution authority before resuming an obligation.

### R4 — Decision-boundary preparation

Preserve health-only startup when no mission is established.

Integrate bounded native hydration into existing assignment, adoption, material remediation, audit and architecture-decision boundaries.

Reuse the existing CTO child-prompt, launch and sanctioned assignment-delivery mechanisms.

Prepare role-appropriate relevant knowledge without expanding the recipient's authority.

Do not implement another cognitive runtime or duplicate Memory ranking.

Qualify the existing Program Execution GraphitiContextReader against the authorized hosted binding without making ordinary CTO coordination depend on PEC.

### R5 — Concurrent awareness

Use existing CTO notices, committed references and sanctioned coordination to deliver materially relevant discoveries to known affected participants.

Combine directed reference delivery with demand-driven native retrieval.

Reconcile applicability and existing obligations before action. Deduplicate delivery and preserve disposition.

Do not treat Memory as a messaging authority, scheduler, operational work ledger or mode-activation mechanism.

Do not implement reliable event delivery using a bounded ranked-search result as if it were an exhaustive change feed.

Where incremental enumeration is actually needed, qualify the native list/pagination capabilities and preserve consumer-owned recovery and deduplication.

### R6 — Graph-assisted discovery

Qualify the existing native graph operations against the actual deployed capability inventory.

Use neighborhood, path, structural similarity and community analysis only where appropriate and supported.

Every useful result must be bound to authorized canonical supporting records.

Graph discovery is advisory and optional for basic canonical continuation and hydration.

Prove one real consumer decision improved through related-knowledge discovery before expanding this lane.

### R7 — Reuse and feedback

Record actual knowledge use through the existing authorized native agent reuse operation.

Do not grant record_reuse to hook principals.

Respect that the native reuse implementation writes into the referenced record's namespace. A READ grant alone is not WRITE authority.

Distinguish retrieval, delivery, applicability, application and independently verified benefit.

Route demonstrated capture, retrieval, coordination, realization and reuse shortcomings to their existing owners.

Do not implement speculative reuse-aware ranking before establishing a truthful consumer outcome baseline.

### R8 — Independent production qualification

Execute C01–C30 where applicable to the qualified scope.

Use real C1 operations and exact independent evidence.

Run two connected cycles of actual authorized engineering work:

1. Produce and independently verify a reusable discovery.
2. Admit the discovery while the original participant remains active.
3. Deliver or retrieve it for another eligible participant.
4. Demonstrate improved behavior or reduced redundant investigation.
5. Independently verify the second outcome.
6. Record the actual reuse disposition.

Also demonstrate continuation recovery after termination before endSession.

No reporting PR or founder intelligence relay may be required for the demonstrated successful path.

## Compiler-first realization

Reuse existing implementation for already-realized capabilities.

Express genuinely new deterministic consumer behavior through the smallest applicable machine-consumable semantic artifacts.

Attempt native realization through the Semantic Compiler CTO before commissioning residual implementation.

Return exact reusable realization gaps to the Compiler CTO, with the original consumer specimen and independent behavioral witnesses.

Do not block otherwise supported consumer integration on unrelated compiler development.

## Cutover

Jointly qualify writing and consumption before retiring old reporting dependencies.

Remove mandatory end-session brief generation and publication when the applicable information-preservation, consumption and recovery requirements have verified replacements.

Do not retain permanent dual reporting.

Preserve technical runtime closure, artifact protection, canonical source publication and independent assurance.

## Required return evidence

- Exact release, source and authority coordinates.
- Live operation capability and consumer-binding census.
- Implementation subjects and independent verification receipts.
- Retrieval and continuation integrity results.
- Actual C1 write/read/use evidence.
- OAuth issuance and consumption overhead measurements.
- Comparative accepted-outcome evidence.
- Unresolved deficiencies routed to their existing owners.
- Explicit cutover or rollback disposition.

## Completion criterion

A participant in an existing authorized CTO workflow automatically benefits from qualified organizational intelligence at the next meaningful decision, independently of the original author's session lifetime.

The factory demonstrates that verified learning can improve its subsequent verified engineering outcomes without requiring the founder to carry that knowledge between participants.

Use what is built. Resolve only demonstrated consumer deficiencies. Prove the leverage.

# **19. Qualification and limitations**

The implementation plan is grounded in the inspected Cursor-Governance consumer code, the supplied Memory source, its M1/M5/M6 campaign specifications and existing contract tests.

There are still explicit boundaries to the evidence:

- The public repository retrieval returned different source snapshots. The CTO must resolve one exact current revision and refresh the findings before mutation.
- The uploaded Memory corpus includes development changes beyond the release publication. Additive capabilities must be qualified against actual 3.4.5 deployed bytes.
- I have not accessed C1 directly or executed the integration tests.
- The GAR skill could not be loaded, so this is not a formally validated architecture-freeze receipt.
- The workstream decomposition, decision triggers, continuation-selection refinements and acceptance matrix are proposed implementation decisions, not assertions that those behaviors already exist.

R0 can begin immediately through the existing authorized CTO workflow. No live deployment, credential, repository or Memory mutation has been performed here.

# **20. What happens when both campaigns operate together**

The writing plane eliminates the loss of intelligence between participants.

The consumption plane eliminates the repeated cost of reconstructing intelligence.

The existing CTO protocol coordinates its application.

The Semantic Compiler progressively eliminates avoidable handwritten realization.

Independent assurance prevents the entire system from compounding its own mistakes.

**That is the promotion to Architect.**

You no longer need to be the repository's memory, the CTO's messenger or the builder's recurring source of context. Your leverage increasingly comes from improving the architecture through which the organization itself acquires, retains and applies intelligence.

And the beautiful part is that we are commissioning this behavior from capabilities you already built.

No new platform. No new repository. No permanent army of resident agents.

Just increasingly effective composition of persistent knowledge, temporary cognition and bounded execution. 🚀
