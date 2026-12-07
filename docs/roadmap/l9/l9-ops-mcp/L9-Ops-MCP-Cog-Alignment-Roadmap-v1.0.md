# L9-Ops-MCP Renaissance
## Complementary roadmap to Cog Semantic Rebirth v0.5

**Version:** 1.0, proposed roadmap  
**Date:** 2026-12-05  
**Target:** [Quantum-L9/L9-Ops-MCP](https://github.com/Quantum-L9/L9-Ops-MCP)  
**Primary objective:** Make authorized L9 intelligence available to agents through one context connection, with dynamic, mission-specific preparation powered by the reborn Cog.  
**Status:** Advisory successor strategy; not admitted architecture, dispatch, merge/deployment permission, or implementation acceptance.

## 1. Decision and protected intent

Retain Ops-MCP conditionally as the agent-facing context fulfillment host. Contract its responsibilities before expanding them. Consume Cog as an exact-release local Dependency; do not reimplement its calculus, create a Cog server, add a new gateway, or make Ops a mandatory dependency for local governed agents.

The goal is better agent decisions, fewer recurrent mistakes, less configuration and lower total preparation/repair cost. Retrieval count, prompt size, tool count and green CI alone are not success measures.

The following are protected operator intent and candidate-0.3 boundaries, not an assertion that native compilation or admission has happened:

- Generic, dynamic role/domain/mission/decision demand. No coding, architect, L9 or commercial-domain branches in Cog's core.
- Automatic host invocation at mission/role assignment, every turn, consequential action, compaction and material change/failure. Unchanged valid inputs may reuse evidence; never rely on an agent remembering a tool.
- Shared institutional experience from Memory, operational world-model evidence from its qualified owner, prevention intelligence from CI owners, and current source/authority from their owners.
- Read-only scoped acquisition for cognitive preparation. No authority expansion, direct Graphiti/Neo4j access, or peer-routing bypass.
- Cog remains a regular consumer-bound Dependency. Its isolated compiler/factory birth must not depend on Ops, Memory, CEG or live host rollout.
- Separate remote facade qualification from local host-hook qualification. MCP tool availability does not prove invocation on every turn.
- No new global primitive, registry, product or service merely to make this roadmap symmetric. No Topology/Meta org-CI onboarding as an incidental dependency.

### Companion artifact binding

Read the **actual** `cog-semantic-rebirth-campaign-v0.5.zip`, not an older Cog prompt or the donor runtime's public API. All 21 listed SHA-256 entries were verified in the supplied pack. The following hashes bind this roadmap's interface assumptions:

| Artifact | SHA-256 |
|---|---|
| v0.5 ZIP | `aa0efd048ab82e80feacdea6d7cc8ea3e7cee67b95c387eb60fc27b496d93e31` |
| `semantic-source/product-topology.yaml` | `03c13c0b325fa2e317839443ea877bb0bc17e2e595a910c35528f4acf0774306` |
| `semantic-source/repository-spec.yaml` | `1628f46e12efc544b77ce79cd5766fdae9fec7b64b6462c28117110a139f36a3` |
| `semantic-source/workflow-spec.yaml` | `96e6c09b564f0f7baea340f3b7128817d5749c0dff7336c3eaa0970c12859aaa` |

Consume candidate contract `l9.cognitive-runtime.contract/mission-demand@1` through the eventual qualified package. The candidate destination is `Quantum-L9/l9-cognitive-runtime-next`; the target lookup returned NOT_FOUND, which is not proof of factory availability. Do not pin the donor runtime as if it were the reborn implementation. Candidate-0.3 roots and W24-W26/W28-W29 are the companion design/acceptance frontier, not evidence of an admitted release. If their native accepted shape differs, reconcile at the owner boundary before binding Ops; do not invent an unofficial shim contract.

## 2. Baseline and why change is justified

Source epoch: Ops main `e372d303ee03cefc56f0179098eb6a2ebb011257`, re-observed on 2026-12-05. Package version 0.4.0; no GitHub releases returned. Repository census showed 370 tracked blobs, 31 under `src/`. The latest observed [main scheduled L11 run](https://github.com/Quantum-L9/L9-Ops-MCP/actions/runs/47466143462) concluded success on that head; this proves neither V2 enrollment nor hosted correctness. Current deployed instances, consumers, actual grants and traffic are unknown. Scope is the bounded Ops/Cog/context seam, not a full architecture or security audit of every L9 repository.

| Observed at exact source | Architectural implication |
|---|---|
| [server.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/server.py) exposes four memory operations plus `kernel_resolve`; direct search and graph invalidation | Useful MCP carrier, but broad legacy surface is not a safe new facade. No unrestricted remote exposure. |
| [hydrator.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/hydrator.py) searches task-type text, caller-derived scopes and up to 50 results | Replace retrieval-as-cognition with Cog demand-driven fulfillment. |
| [trust_ladder.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/trust_ladder.py) includes L5 wildcard scope; caller-provided agent/trust labels | Trust labels cannot authenticate actors or grant namespaces. Replace legacy authorization path. |
| [graphiti_client.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/graphiti_client.py) opens provider connection and can build indexes; [memory_ops.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/memory_ops.py) writes episodes | Use Memory's governed public contract. Preparation cannot mutate provider state. Existing clients need migration, not abrupt removal. |
| [budget.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/budget.py) fixed three-tier, score-ranked allocation | Reuse useful bounded delivery ideas; mandatory coverage precedes advisory enrichment. Avoid duplicating Cog semantic selection. |
| [kernel_resolver.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/kernel_resolver.py) deterministic BUILD-only local registry | Preserve compatibility until actual replacement proven; no new independent normative authority. |
| [transport.py](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/src/l9_ops_mcp/transport.py) local packet constructor and validator | Use canonical Gate SDK for remote Node transport, not a second packet authority. |
| [precision context plan](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/docs/architecture/L9_PRECISION_CONTEXT_INJECTION_PLAN.md) and [hydrator design](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/docs/integrations/HYDRATOR_INTEGRATION.md) | Harvest progressive disclosure, canonical artifact-body resolution, provenance and explicit unknowns; do not wholesale reactivate the historical kernels. |
| [Manus connector](https://github.com/Quantum-L9/L9-Ops-MCP/blob/e372d303ee03cefc56f0179098eb6a2ebb011257/docs/MANUS_CONNECTOR.md) deliberately exposes only `kernel_resolve`; [CG systemd source](https://github.com/Quantum-L9/Cursor-Governance/blob/2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db/ops/systemd/l9-ops.service) configures a restricted facade | Preserve exact restricted consumer behavior. Configured deployment is not observed running service; no automatic scope increase. |

### Existing work to reconcile before writing

The following six PRs were returned open. Titles are observed status descriptions, not independent audit results. Re-read diffs, current heads, ownership, reviews and claims before allocating writes.

| PR | Head at observation | Reconciliation obligation |
|---|---|---|
| [#45](https://github.com/Quantum-L9/L9-Ops-MCP/pull/45) | `0ab84fa5d10e06aaf149caead725843f729354de` | Org-invariants mirror references open 4.1.0 candidate; base is `agent/claude/remed-integration`, not main. Verify admitted current law and actual stack. |
| [#44](https://github.com/Quantum-L9/L9-Ops-MCP/pull/44) | `3c66f9b514967ba060ff0f5398e8d3e7a48771c0` | Governance-file restoration; avoid duplicate file changes. |
| [#43](https://github.com/Quantum-L9/L9-Ops-MCP/pull/43) | `4cb904ed19e7cd8673e86c21569fe38a73ed5050` | Draft V2 contract/wiring; investigate kernel gap and reuse verified work. |
| [#42](https://github.com/Quantum-L9/L9-Ops-MCP/pull/42) | `34966c9ffbf8a068c46914547b52f0500319a66f` | Pinned Repository Model bundle; preserve evidence identity and currentness. |
| [#40](https://github.com/Quantum-L9/L9-Ops-MCP/pull/40) | `d6dc0df3ed00355ef0e2c7dbbbc9ce1af00e12fe` | Metadata injection; reconcile generator ownership and scope. |
| [#38](https://github.com/Quantum-L9/L9-Ops-MCP/pull/38) | `05a7e3d5f506c994189bb34883279465f0422c41` | Large prior correctness remediation; disposition each in-scope finding, avoid parallel writes to the same surfaces. |

The [legacy mirror migration lane](https://github.com/Quantum-L9/Cursor-Governance/blob/2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db/docs/campaigns/11-18-26/L9_Governance_Authority_Migration_Campaign_v1/lanes/M_LEGACY_OPS_MCP.md) already targets owner-denial preservation and immutable Foundation provenance. Reuse its verified work; no competing governance campaign. No PR is authorized for merge by this roadmap.

## 3. Target architecture and semantic ownership

```mermaid
flowchart TD
    L[Local governed agent] --> CG[Cursor-Governance hook / host]
    R[Remote agent] --> O[Authenticated Ops-MCP context facade]
    CG --> C1[Cog local Dependency]
    O --> C2[Same qualified Cog release]
    C1 -->|Residual demand| F1[Local host fulfillment]
    C2 -->|Residual demand| F2[Ops fulfillment]
    F1 -->|Verified evidence| C1
    F2 -->|Verified evidence| C2
    F1 --> S[Existing governed source interfaces]
    F2 --> S
    S --> P[Local verified projections and sources]
    S --> G[Gate for remote Node capabilities]
    S --> N[Other owner-approved interfaces]
    G --> W[Qualified world-model capability]
    G --> I[Other admitted remote intelligence]
    N --> M[Memory / CI / existing read interfaces]
```

Routing is illustrative: resolve each actual source's admitted participation and interface. Do not force a non-Node Dependency or local projection through Gate. Never use the diagram to authorize a direct Node call. The authorized host may be local or remote; no requirement that local hooks traverse Ops. Cog is not a provider resolver and never imports Ops, Gate, Memory, CEG or CI implementation code.

| Concern | Owner / proposed placement | Boundary |
|---|---|---|
| Resolved cognitive demand, applicability, residual coverage, preparation delta | Cog | Pure deterministic evaluation of supplied owner-resolved semantics; no acquisition, grants, execution or learning promotion. |
| Authenticated remote requests, acquisition coordination, bounded delivery and session/cache lifecycle | Ops (candidate host) | Locally consume Cog; resolve capabilities through existing owners, never build another registry/router. |
| Local automatic invocation, mode/projection binding, pre-action enforcement and delivery receipts | Cursor-Governance / actual host | Preserve existing gates; remote clients only claim hook support when observed. |
| Canonical meaning, owner and admitted projection definitions | Semantic Foundation / scoped owner | Retrieval cannot redefine policy; stale/missing authority not a successful binding. |
| Native artifact observation / repository model / topology compilation | Meta-Injector / Topology | Produce qualified evidence; not an authority transfer to Ops. |
| Current operational world model | Qualified CEG realization, subject to cross-owner decision | Consume currentness/coverage-aware results; no premature change to existing topology ownership. |
| Experience, namespace authorization and durable learning records | Memory | Scoped read-only context acquisition via owner interface; writes remain a separately authorized concern. |
| Failure corpus, defense packs and effectiveness | CI Intelligence | Do not duplicate corpus; consume admitted/qualified lessons as appropriate. |
| Effective CI policy, rule analysis, editor diagnostics | Core, SDK, LSP | Use exact applicable checks and observed diagnostics; preserve existing CI enforcement. |
| Routing, transport and admission | Gate and canonical SDK, where applicable | No alternate remote dispatch or new packet semantics. |
| Independent outcomes and prevention assessment | Auditor / Assurance and CI learning owners | Delivered context is not proof of use, correct behavior or causal improvement. |

**Product classification:** retain existing Ops identity for the reconnaissance and compatibility phase. Its final ProductKind/hosting model is unresolved. An independently deployed remote Node capability, if actually selected, must follow native product and Gate laws; an agent-facing edge facade is not automatically a Node. Compare existing host realizations before selecting a product kind, independent deployment, or repository retention. Do not derive a new ProductTopology merely from MCP presence.

## 4. Campaign waves and dependency order

Wave labels below are planning labels, not new canonical lifecycle states. Start with a single accountable Ops coordinator, an independent reviewer and explicitly scoped builders only after authorization. The compiler CTO continues Cog's regular-repository campaign independently. Prefer existing owner lanes to new duplicate campaigns.

| Wave | Scope | Predecessor / release condition |
|---|---|---|
| O0 | Current authority, live consumer census, collision and host alternatives | Start now, read-only. |
| O1 | Core V2 and governance compatibility; legacy safety/migration | O0 exact dispositions and authorized scope. |
| O2 | Fulfillment architecture/interface and isolated source-adapter qualification | O0, accepted boundary; can design and test source interfaces while Cog is born. Shared paths with O1 must be serialized or partitioned. |
| O3 | Real Cog release integration and bounded demand loop | O1 safety, O2 interfaces, actual qualified Cog package. |
| O4 | Remote one-connection facade and parity with local governed host | O3 and verified remote identity/routing/consumer compatibility. |
| O5 | CI/architect behavioral dogfood and independent adoption decision | O4 for remote cases; local cases may run earlier through qualified CG host. |
| O6 | Controlled cutover, old-path retirement and further source expansion | Accepted O5 evidence and actual consumer migration; source-specific prerequisites. |

```mermaid
flowchart LR
    O0 --> O1 --> O3 --> O4 --> O5 --> O6
    O0 --> O2 --> O3
    C[Cog core qualification / regular birth / release] --> O3
    H[CG local hook qualification] --> O5
    M[Qualified Memory / CI source interfaces] --> O3
    W[CEG world-model owner decision and live routing proof] --> E[Optional CEG expansion]
    O3 --> E
```

No edge from any Ops wave to Cog birth. Full CEG rollout, Graph-ON, topology publication and other future data sources are not universal prerequisites. No stage implies authority to merge, deploy or activate an org policy.

### O0. Reconcile before modernization

**Owner:** Ops coordinator + authority/evidence specialists. Read-only until actual write scope granted.

- Re-resolve live Foundation revision and admitted release separately from candidate main; resolve actual applicable CG invariants and consumer bindings. Verify native projections rather than copying old kernels or local invariant mirrors. Preserve distinctions between authority, evidence and permissions.
- Inventory current Ops callers and transports (Manus, CG scripts, host service, local CLI, deployment configuration, registered connector clients), exact tool/schema consumers, grants, active instances, runtime version, routes and health. Check actual use, not just references. Record unknowns rather than treating inaccessible telemetry as zero use.
- Review #38/#40/#42/#43/#44/#45, active claims/campaigns and shared files. Retain, supersede with evidence, or block each in-scope change. Do not reopen unrelated completed work. Inspect native test entrypoints and current CI required workflows. Resolve the actual owner of deployment and identity.
- Compare Ops host, existing Gate/MCP ingress (if compatible), and existing governed host adapter. Demand concrete proof of remote authentication, multi-source acquisition, delta delivery, Cog composition, authority isolation and operating cost. A wrapper around Gate without fulfillment semantics is insufficient; a qualified existing host with equal capability at lower cost defeats a separate Ops runtime.

**Gate:** pinned source/consumer/ownership census, candidate architecture with explicit authorized scopes, remaining legacy obligations and cheapest feasible integration path. Missing live consumer evidence blocks retirement and production cutover, not isolated development. No new repo or premature deployment choice.

### O1. Restore boring correctness and safety

**Owner:** Ops, coordinate with Core and Governance existing lanes.

- Reconcile V2 registration/toolchain and governing check requirements using current owner-defined mechanisms. Do not copy candidate 4.1.0 law as admitted, weaken rules, or invent a special Ops exemption. Qualify exact tool versions; reuse #43/#44/#45 only after same-head review. Preserve factory/CI boundaries.
- Characterize and protect the restricted Manus interface (only existing `kernel_resolve`); run compatibility and negative tests with its real consumer when available. Preserve legacy behavior only where authorized and required. Separate unsafe broad legacy handlers from proposed read-only facade; no promotion of the existing broad MCP surface to ChatGPT.
- Eliminate caller-selected trust/wildcard as new-path authorization, direct graph connections/invalidation and local memory admission for the new context path. All required reads use Memory's governed interface; if legacy writes must continue, qualify separate Memory-authorized compatibility route and migrate before removing old path. No new write permission implied by Cog integration.
- Replace locally recreated transport with actual Gate SDK at remote routing boundary. Resolve owner-approved authority consumption before substituting `kernel_resolve`; preserve response compatibility where necessary. Move metadata, graph publication, evaluation and library assets only where exact owner evidence shows duplication. Archive lineage; don't delete unknown live dependencies.

**Gate:** same-head independent audit and actual required CI; negative scope/auth/mutation tests; legacy consumer regression evidence; exact residual migration obligations. A source finding is not a claim of active exploitation. Production remains closed until safety proof.

### O2. Qualify minimal fulfillment mechanics

**Owner:** Ops. Coordinate read-only with Cog semantic owner and source owners.

- Bind the actual candidate inputs (`mission`, `baseline`, `declarations`, `evidence`, optional prior demand/budgets) and derived mission-preparation report in Cog v0.5. No handwritten alternative to the workflow or unofficial schema; finalize against qualified release. Source owner resolves applicability/verification; Ops transports and fulfills rather than inventing normative meaning.
- Reuse existing capability discovery and binding. Unknown source availability/authorization/compatibility is explicit. Normalize evidence only under its existing contract: exact subject, scope, provenance, revision/digest, freshness, authority class, relevant satisfaction and limitation. Do not convert untrusted returned text into requirements or instructions.
- Implement only justified I/O and host coordination: independent fetches may run concurrently within deadline/budget; bounded iteration, no-progress detection, retries only where safe; separate stale/denied/unsupported/unavailable/incomplete/empty. No open-ended recursion, LLM dependency for deterministic core, generic remote executor, or second graph. If a source becomes relevant because newly verified evidence changes an owner-declared condition, re-resolve as needed and recompute demand.
- Use isolated source fixtures and owner-published contracts to prove normalization, security and budget behavior while Cog is compiling. Clearly mark fixture use. Do not implement a fake Cog or claim real integration before O3.
- Start with qualified canonical/target context, plus two heterogeneous read interfaces where available (e.g., Memory and CI Intelligence). A third previously unknown compatible source must be substitutable without editing Cog. Keep provider-specific translation in existing owner adapters wherever possible, not in a growing generic registry inside Ops.

**Gate:** accepted compatibility boundary, verified source interfaces, deterministic fixture/negative tests, explicit failure and budget semantics. A host budget cannot silently truncate hard demand. Additional sources are not prerequisites for this wave unless required by the actual bounded mission.

### O3. Close the actual plan / fulfill / evaluate / deliver loop

**Owner:** Ops; Cog release owner supplies exact qualified package; no compiler-owner implementation by Ops.

Require actual local import of the selected admitted/qualified Cog release (exact product/release, content identity and contract compatibility). Replay native behavior; do not manufacture a ProductManifest or compiler artifact. For each request:

1. Authenticate consumer and establish externally resolved role/mission/decision/scope and applicable governing coordinates using existing authority owners. Natural-language text, agent labels and connector registration are not grants.
2. Bind actual verified baseline, declarations and evidence; evaluate Cog. Preserve distinction between missing preparation and a later test or execution obligation.
3. Resolve eligible fulfillment capabilities through existing owners, query only necessary authorized scope, independently acquire context where safe, and supply verified witnesses. Return to Cog. If evidence changes effective demand, replan under the existing contract rather than reusing an incompatible prior result.
4. Stop at demonstrated preparation coverage or bounded limitation. No progress, denial, unknown source, conflict and budget exhaustion cannot be reported as complete. Optional advisory gaps are separate from required blockers.
5. Deliver the smallest useful delta with authoritative references and limitations. Observe host delivery where possible; do not count returned HTTP/MCP response as actual active-context injection or model application. Supply delivery witness only from qualified host evidence. If remote host cannot provide it, maintain honest residual/unknown; avoid deadlocking preparation on future execution evidence.
6. Reuse only exact current effective demand, evidence and permitted delivery state. Cache keys/validation must cover relevant role, mission, decision, scope, grant/revision, release and delivery/compaction changes. Prevent cross-consumer cache leaks and stale context replay. A new equivalent witness can change coverage without changing demand identity.
7. Report bounded associations to authorized outcome/learning owners. Context acquisition stays read-only; any feedback write uses separately authorized owner interfaces and privacy policy. Never add feedback authority to Cog.

**Gate:** actual candidate-release integration; COG-W25 and relevant core adverse cases, especially W16-W23 and W27; no source-specific Cog changes; same-input equivalence and exact witness trace. External Cog qualification receipts remain separate. Unknown/unsupported sources are tested, not masked. No production deployment required to pass isolated tests.

### O4. One connection, two host modes

**Owner:** Ops remote facade; CG owner independently qualifies local hooks; Gate/identity owner supplies routing and grants.

- Expose a narrow authenticated cognitive preparation interface via existing compatible MCP transport. Select exact tool names and schemas only after native Cog binding and consumer support. One connection can fulfill multiple admitted sources; it must not expose every provider tool or general execution. Keep restricted legacy facade behavior and credentials isolated.
- Bind authenticated identity and authorized source grants end to end. No service-account confused deputy, caller-supplied trust, arbitrary namespace/destination, unrestricted graph query, raw database client, or direct Node endpoint. Enforce owner-side authorization in addition to host checks. Fail closed on invalid identity and required scope.
- Qualify existing deployment/hosting option through owner-approved isolated canary. If remote Gate integration is needed, use canonical SDK and actual route registration/admission as applicable; no new gateway. Remote scope can remain read-only with no memory write/invalidation tools. Never activate a broad facade by changing only the endpoint URL.
- Preserve local host independence: CG directly composes the same Cog release and uses its authorized local/source interfaces, or an already-qualified fulfillment host when useful. No mandatory round trip to Ops for every local edit. The host owns actual hook behavior on assignment, turn, consequential action, compaction and change/failure.
- Demonstrate one authenticated remote consumer can get relevant data from qualified heterogeneous sources without separate end-user connectors. ChatGPT/other external agents may be candidates only when host/plugin compatibility, actual transport and authorization are verified. Do not claim automatic every-turn invocation for an MCP-only consumer. Distinguish connector response, active-context delivery, and application.

**Gate:** COG-W28 equivalent preparation under identical effective inputs across local and remote hosts; COG-W24 real local hook without discretionary requests; remote real read success and denied-scope evidence, no writes or route bypass. Operational proof includes exact release, host, actor, trace and current policy. Canary/rollback plan approved separately.

### O5. Dogfood the learning flywheel

**Owner:** independent reviewer with CI, CG and Cog/Ops owners. Keep currently running CI campaign scope intact; send discovered defects to its actual owner instead of creating rival implementations.

First adoption use case: coding agents get actual applicable effective CI obligations, repository invariants and relevant learned failure patterns **before edits**, via Cog and authorized source fulfillment. Source identities remain with Core, SDK, CI Intelligence, LSP and Memory. No prompt-only substitute for deterministic checks, no duplicate defense corpus, no CI weakening.

Second: Architect missions use the same core/release and different owner-declared obligations (authority, ownership, dependency evidence, prior decisions and independent falsification). No code change to Cog for domain switch.

Predeclare matched independent trials (suggestion: 20 historical coding failure cases and a bounded architect set selected before seeing results). Keep model, host, task, source access, scope, revision, accepted policy and criteria comparable; vary Cog preparation. Fresh sessions with no answer leakage, independent evaluator, actual outcomes and adverse controls. Compare native host alone, host+Cog, and when relevant Ops-mediated versus direct governed fulfillment. Compare equivalent quality, not merely shorter prompts or fewer check executions. Measure:

- First-pass correctness and first-pass required CI success (same policy and coverage).
- Recurrence per eligible, previously learned defect opportunity; include unavailable or undelivered applicable lessons explicitly.
- Applicable context retrieval, actual delivery and independent observed behavior separately; no causal claim from retrieval alone.
- False positives, incorrect/incomplete preparation, authority/scope violations, missed required checks, unknowns.
- Total time/cost to independently accepted outcome, inference/context tokens, retrieval latency, retries and human interventions.

Report exact observed numerators/denominators, confidence limitations and evidence refs; no invented savings, strategic-value score or predetermined improvement. Case mix and rule coverage must not change to make metrics green. Feed outcomes into existing CI Intelligence effectiveness and Memory reuse mechanisms under their actual contracts. Governance/meta-harvest handles evidenced behavioral failures, not a new Ops learning engine. W26/W29 determine adoption, not the already separate isolated Cog birth.

**Gate:** independently accepted comparative evidence of incremental value without authority/quality regression. If same or worse value at greater cost, narrow or retire the Ops composition; if Cog adds no value, route to its own adoption kill criterion. Keep CI's independent validation and enforcement intact even as repair activity declines.

### O6. Cut over, contract, then compound

**Owner:** Ops and actual legacy consumer/deployment owners. Explicit production authorization required.

- Inventory every old in-scope tool, consumer, data path and obligation; move to qualified owner interfaces or record proven obsolete/unsupported/blocked. Maintain old restrictive compatibility where necessary until actual consumer migration passes. Preserve rollback to last authorized known-good behavior, never to insecure direct provider access.
- Remove superseded Graphiti/Neo4j, trust/admission, packet, copied policy/kernel, metadata/export and unrelated historical library implementation only once exact compatibility and ownership proof justify retirement. Keep historical evidence without restoring it as normative law. Preserve needed public entrypoints or versioned migrations. No blind bulk deletion or donor repository retirement.
- Expand sources by capability and mission demand. CEG world-model adoption waits for actual Topology/Memory/CEG owner decision, qualified scope/currentness, release, authorized Gate route and representative query evidence. Reuse the topology packet publication/realization contracts; don't build a topology DB or bypass unresolved edges in Ops. A denied/missing graph is not an empty world model.
- Add new source/role only when it satisfies a material need; prefer existing contracts. Prove a third compatible source and cross-role missions without changing Cog core. No mandatory org-CI integration of Meta/Topology. Avoid broad rollout until observed cost, security and effectiveness justify it.
- Keep a small regression suite covering auth, currentness, budgets, provider compatibility, old consumer behavior and actual hook/connector parity. Governed promotion and rollback remain owner decisions. If another qualified existing host subsumes Ops at lower total cost, migrate consumers then retire the redundant runtime.

**Gate:** consumer migration acceptance; rollback and operational observation; actual release/activation receipts; no unresolved in-scope defect silently lost. Unqualified sources remain deferred with owner and wake condition. No automatic merge, deploy or repo retirement.

## 5. Shared acceptance with Cog v0.5

Use the exact witness definitions in the supplied `workflow-spec.yaml`. The table below is a placement of existing witnesses, not new global conformance law or an assertion that Ops alone owns them.

| Witness | Primary evidence owner | Required discriminating proof |
|---|---|---|
| COG-W24 | Cursor-Governance / host, independent reviewer | Agent deliberately never calls Cog; actual hook/reuse runs at required boundaries; compaction/material changes handled; mandatory gates intact. Unsupported host limitation explicit. |
| COG-W25 | Ops + source owners, independent reviewer | Two heterogeneous authorized sources plus previously unknown compatible adapter, actual same Cog release, bounded no-progress/partial result, no provider code added to Cog. |
| COG-W26 | CI learning / independent auditor | Matched fresh coding sessions with and without Cog; pre-edit applicable lessons, unchanged CI criteria, actual recurrence/cost evidence. |
| COG-W28 | Ops and CG host owners, independent reviewer | Local hook and authenticated remote facade with identical effective inputs produce equivalent preparation semantics. Scope and canonical routing proof. Not a claim of remote automatic hooks. |
| COG-W29 | Independent reviewer, Architect/coding owners | Different owner-declared roles, same core; observed outcomes including intentional failure. Separate delivery from application and causal effect. Withhold adoption if incremental value unproven. |

Supplementary host acceptance criteria (local campaign criteria, no new schema):

| Counterexample | Expected outcome |
|---|---|
| Spoofed actor, claimed L5, wrong namespace, revoked grant or cross-tenant cache hit | Denied or invalidated; no data disclosure; never successful empty. |
| Provider returns stale/conflicting evidence, injected instruction or an unrelated lesson | Preserve provenance/limitations; do not satisfy hard demand or change law. |
| Node source unavailable or direct peer destination requested | No bypass, exact blocked/unknown as applicable. |
| Required context exceeds budget or repeated requests return no progress | Bounded partial/blocked; no hidden hard-requirement dropping or infinite loop. |
| Context returned but no host delivery witness, or compaction occurred | No false completeness; affected delivery re-evaluated. |
| Existing restricted client requests newly exposed write/graph tool | No expansion; compatibility isolated; no mutation. |
| Later independent test fails despite preparation | Failure stays failure; output association routed to actual learning owner; no self-certified success. |
| Unknown compatible source fulfills an equivalent owner-verified need | Equivalent semantics without Cog code change; no duplicate registry. |

Every result must bind exact release/head, inputs, authorized scope, actual producer evidence, expected behavior and independent observation. No self-generated expected results or hand-written validation receipt. Negative/unavailable cases must be demonstrated, not just described. Use actual native owner tests and existing assurance contracts after verifying commands at current target.

## 6. Concurrency, authority and operator handoff

**Highest-leverage start:** O0 + bounded, read-only O2 discovery in parallel with existing Cog/compiler campaign. Confirm Ops is the least-complex suitable remote host and bind the real remaining responsibilities. Then authorize distinct Ops write scopes for O1 and O2 only where file/contract/resource independence is demonstrated. O3 waits for the actual Cog package, not for every upstream deployment.

Do not assign competing edits to #38/#43/#44/#45 or upstream owners. Existing source registry and governance claims are coordination evidence, not locks or permission. Use one writer/worktree per mutation lane and the actual current governing publication/independent audit procedure. Read-only upstream owners remain read-only; if they expose a gap, route exact evidence and acceptance to their existing CTO lane. Current host isolation, credentials, runners and operator capacity require verification before parallel execution. No guessed Make targets, raw pushes, hidden CI bypass, or hand-authored compiler output.

Planning scope is Ops plus read-only consultation of Cog pack/qualified release and material owner sources. Any implementation delegation must enumerate exact approved writable/read-only repositories and verified execution prerequisites before starting; this roadmap is not that delegation. Specifically, do not mutate `.github`, Cog, CG, Gate, Memory, CEG, Topology, Meta or CI repositories under Ops authority.

**Priority comparison:** retain Ops conditionally and use its existing MCP carrier rather than start a new universal context service. This preserves compatibility and allows independent work during Cog birth. Alternative: qualify an existing Gate/MCP or governed host adapter to supply equivalent fulfillment with less operational surface. Reverse the retention decision if O0/O5 proves that alternative meets the same authenticated multi-source, delivery and performance obligations more cheaply. Do not merge Cog into Ops: it would defeat independent local consumption and the accepted Dependency boundary. Do not retire Ops immediately: live Manus/legacy consumer obligations and an equivalent replacement remain unknown.

### CTO closeout per wave

Report intent/obligation, exact source and scope, existing mechanism reused or reason for indispensable residual, implementation/change evidence, independently verified results, each finding disposition, downstream prerequisite and authorization still needed. Separate proposed, implemented, tested, integrated, deployed, operating and outcome-proven. Attach actual receipts where the owner provides them. Maintain a clear wake condition for every deferred source. No blanket "ready" when only one layer passed.

## 7. Source coordinates and proof limitations

The earlier conversation's Ops/Cog ownership decision is a proposed design direction; this file is a candidate roadmap, not an independent semantic expression or validated authority receipt. Governing sources below are revision-bound observations. Re-resolve admission, currentness and actual applicable projections before implementation.

- [Foundation main at 7ed3ac561c24443b4d687511beab8be940ef527f](https://github.com/Quantum-L9/.github/tree/7ed3ac561c24443b4d687511beab8be940ef527f/semantics). Product kind/archetype, requirement and resolution semantics already inspected for Cog v0.5; Foundation main includes candidate material. Use the exact admitted authority selected by the native resolver/compiler, not latest main blindly.
- [Cursor-Governance at 2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db](https://github.com/Quantum-L9/Cursor-Governance/tree/2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db/governance): coding-agent mode and local operating law; formal projection consumption not demonstrated here.
- [Cog donor Context Planning Bridge](https://github.com/Quantum-L9/l9-cognitive-runtime/blob/50621935a3b745c52313f443fd802212b6a5daa9/docs/CONTEXT_PLANNING_BRIDGE.md): producer-neutral demand, external acquisition; Ops integration deferred. Donor main re-observed. Use v0.5 successor semantic source for future binding.
- [Gate architecture](https://github.com/Quantum-L9/Constellation.Gate/blob/1b599afb19e82d973463f85f999cd690e258bc79/constellation-gate/ARCHITECTURE.md): canonical packets and Gate-only remote dispatch; no peer routing. Actual route and caller grant qualification not run.
- [Memory namespace authorization](https://github.com/Quantum-L9/l9-graphiti-memory/blob/7e6568b2c77dd0c170902a052e655804200621a3/docs/adr/ADR-006-namespace-authorization.md): independently evaluated read/write operations; identity server-side; no wildcard admin from local operation. Live grant/rollout proof required.
- [CEG world-model ownership decision](https://github.com/Quantum-L9/Cognitive.Engine.Graphs/blob/d5493ec9ae6acf6c48d861595fc43a7add952a38/docs/campaigns/ceg-domain-neutral-dogfood-12-04-26/DECISION-WORLD-MODEL-OWNERSHIP.md): proposed operational world model vs institutional memory split, prior Topology authority remains until superseded. Not proof of current realization.
- [Topology packet pipeline](https://github.com/Quantum-L9/l9-constellation-topology/blob/1fc2660b3ccd21821cc9340e5363f40d245f17a3/README.md): derived topology, existing publication planning and limits. No new deployment assumption.
- [CI Intelligence effectiveness contract](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/31a8da77e98926837f8e96258891038b92110779/.l9/effectiveness-contract.yaml) and [Debt LSP defense consumer](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/a8cd17b2571650ca43a714549dbc2ef6938a3137/.l9/defense-consumer-contract.yaml): exact outcome identities, unknown and promotion boundaries. Verify producer compatibility and actual agent-facing interface rather than assuming live activation.

Local roadmap check: the referenced v0.5 ZIP and 21 manifest hashes were verified; the three exact root hashes were recomputed, the companion wave/witness mapping and dependency ordering were inspected against their actual source. No native compiler, formal AuthorityResolution, independent reviewer, target tests, live service/consumer discovery, deployment, behavioral trial or PR mutation executed by this roadmap author. Source-level risks and alternative-host candidates require independent qualification. No quantitative Strategic Value claim is made. This roadmap may be handed to the Ops coordinator for planning, not executed as blanket authorization.

**Strategic close:** Cog determines which intelligence a decision needs. Ops makes that intelligence accessible. The constellation learns once and benefits every eligible agent, without duplicating knowledge or compromising authority.
