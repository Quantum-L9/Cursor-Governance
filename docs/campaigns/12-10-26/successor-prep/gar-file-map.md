# GAR narrowed CTO-commissioned profile — file map (read-only prep, 2026-12-10)

**Status:** preparation only. This lane implements nothing. It is a derived, non-authoritative document (L9-DERIVED-001): it records what exists and what the scope documents ask for, and decides nothing.

Repository state: Cursor-Governance `ee89e084`; authority `Quantum-L9/.github` `55eb7aad` (deep, equal to its `origin/main`). Governed by `l9.projection/coding-agent-execution@1`, admitted and current at bundle `acbd296b0714`.

Scope sources and their citation prefixes:

| Prefix | Document |
|---|---|
| `CNV:` | [Convergence Day §5](../../convergence-qualification-activation/01-december-10-convergence-day.md) (:213-266). The GAR row is :223 |
| `CTO2:` | [doc 02](../cto-protocol/02-cto-protocol-specialist-integration.md), §3 :103-137, §4 :139-202, §5 :204-230, §8 :319-349, §9 :351-438, §13 :611-683 |
| `CTO1:` | [doc 01](../cto-protocol/01-cto-protocol-vnext-technical-control-plane.md), GAR rows only |

## 0. Gates (from the brief, confirmed in the tree)

| Id | Gate | Evidence | Owner |
|---|---|---|---|
| **B-DISP** | `l9.domain-consumer-binding/gar@1` has an unresolved coordinate `predecessor_migration_dispositions` that blocks `consumer_migration` | `.github` `semantics/domain_consumer_bindings.yaml:101-132`, with the unresolved coordinate at :129-132. Predecessors at :110-112: `gar-architecture-observer@1`, `architecture-intelligence@1`. Last change to the file: `319334d5` (2026-11-21) | Foundation |
| **B-INVOKE** | A CTO cannot commission GAR: the skill is model-invocation-disabled, and a seeded leading-slash invoke is refused by `create_session` | [`skills/l9-global-architect/SKILL.md:4`](../../../../skills/l9-global-architect/SKILL.md) `disable-model-invocation: true`; tier `explicit_only` at [`skills/AUTONOMY_MANIFEST.yaml:80`](../../../../skills/AUTONOMY_MANIFEST.yaml), entry :138-139. The `create_session` refusal is taken from the brief and not reproduced here | Operator (pending) |

## 1. File map

Disposition values:
- **reuse**: consumed as-is.
- **narrow-by-instruction**: the narrowing is stated by the commission, not by changing the runtime.
- **no change**: in scope for reading only.

The last column names the gate a step waits on: B-DISP, B-INVOKE or none.

### 1.1 GAR runtime and skill (`skills/l9-global-architect/`, v0.8.4)

| Artifact (path:line) | What it is | Disposition | Waits on |
|---|---|---|---|
| [`SKILL.md:1-14`](../../../../skills/l9-global-architect/SKILL.md) | Front matter: `disable-model-invocation: true` (:4), `status: experimental` (:11), `version: 0.8.4` (:12) | **no change** in this campaign. Whether :4 changes is the operator decision | B-INVOKE |
| `SKILL.md:24` (step 7) | "Observe current host capability and authority from actual session evidence … bind … correction scope, exclusions" | **narrow-by-instruction**: the commission's scope and exclusions become the session evidence this step reads (§2.3) | B-INVOKE |
| `SKILL.md:25` (step 8) | Architecture intelligence loads only through `ARCHITECTURE_INTELLIGENCE_BINDING.yaml` | **reuse** | B-DISP (see the next row) |
| `SKILL.md:26` (step 9) | Integration mode is selected only through `L9_RUNTIME_BINDING.yaml` | **reuse** (gap G-3) | none |
| [`runtime/MANIFEST.yaml:1-22`](../../../../skills/l9-global-architect/runtime/MANIFEST.yaml) | Identity; twin relation with `l9-coding-agent` ("GAR changes the design; Coding Agent changes the code", :14) | **reuse** | none |
| `runtime/MANIFEST.yaml:26-81`, `:82-96` | Semantic owners and the required `load_order` | **reuse**, unchanged | none |
| `runtime/MANIFEST.yaml:73-81` | `coding_delegation_policy` owner, upstream owner `l9-coding-agent` execution contract, `live_at_issuance_never_pinned` | **reuse** | none |
| [`runtime/STATE_MACHINE.yaml:159-257`](../../../../skills/l9-global-architect/runtime/STATE_MACHINE.yaml) | States INTAKE (:160) … PLAN (:204), PLAN_ATTACK (:211), EXECUTE (:217), VERIFY (:226), CONVERGENCE_CHECK (:234), CONVERGED (:240), BLOCKED (:246), ABORTED_BY_HIGHER_AUTHORITY (:252) | **reuse**. In the swarm, EXECUTE is reachable only for an ARTIFACT realization limited to architecture artifacts (§2.2) | B-INVOKE |
| `runtime/STATE_MACHINE.yaml:217-225` | EXECUTE "Realize objective-required mutation or artifact through actual host capabilities"; exit `coding_delegation_result_refs_recorded_or_not_delegated` | **narrow-by-instruction** (§2.2) | B-INVOKE |
| [`runtime/RUN_STATE.yaml`](../../../../skills/l9-global-architect/runtime/RUN_STATE.yaml) (682 lines), `$.authority`, `$.integration`, `$.delegation` | Run state that holds the narrowed authority facts | **reuse** | none |
| [`runtime/EVALUATOR_REGISTRY.yaml`](../../../../skills/l9-global-architect/runtime/EVALUATOR_REGISTRY.yaml) | Evaluators, including `EVAL-HYBRID` and `EVAL-DETERMINISTIC-PREDICATE`, which OUTCOME_OWNERSHIP uses (:94-95) | **reuse** | none |
| [`contracts/OUTCOME_OWNERSHIP.yaml:24-43`](../../../../skills/l9-global-architect/contracts/OUTCOME_OWNERSHIP.yaml) | Scope: operations `realization, execution, delivery, coding_delegation` (:27-33); environments `standalone, l9_integrated` (:39-41) | **narrow-by-instruction** (§2) | B-INVOKE |
| `contracts/OUTCOME_OWNERSHIP.yaml:44-83` | Clauses OO-ACCOUNTABILITY, OO-EXECUTION, OO-BLOCK, OO-DELIVERY, OO-DELEGATION-PAYLOAD, OO-DELEGATION-ACCEPTANCE | **reuse**. The narrowing acts through their inputs, not their text (§2.2) | B-INVOKE |
| `contracts/OUTCOME_OWNERSHIP.yaml:150-185` (`policy_inputs`) | `mutation_permission` is produced by `boot_sequence#RESOLVE_AUTHORITY` (:161-165); `higher_authority_stop` likewise (:181-185) | **reuse**. This is the existing narrowing channel | B-INVOKE |
| `contracts/OUTCOME_OWNERSHIP.yaml:186-268` (rules OO-P001 … OO-P007) | OO-P003 `MUTATION-DENIED` → `AUTHORITY_BLOCK` (:208-218); OO-P006 `EXECUTION-ACTIVE` (:242-256) | **reuse** | none |
| `contracts/OUTCOME_OWNERSHIP.yaml:269-279` (`outcome_accountability`) | Ends only at CONVERGED, BLOCKED or ABORTED_BY_HIGHER_AUTHORITY | **reuse** (CTO2:135: narrow, not contradict) | none |
| `contracts/OUTCOME_OWNERSHIP.yaml:377-` (`coding_delegation_policy`) | GAR freezes and issues one Coding Agent execution contract and accepts after independent verification; executor `scripts/verify_coding_delegation.py` (:385) | **reuse** for issuing the contract as a deliverable. Carriage is narrowed (§2.2, G-4) | B-INVOKE |
| [`contracts/OBJECTIVE_DERIVATION.yaml:55`](../../../../skills/l9-global-architect/contracts/OBJECTIVE_DERIVATION.yaml) | `realization_mode` derivation (MUTATION, ARTIFACT, ANALYSIS, DECISION, UNKNOWN) | **reuse** | none |
| [`contracts/CONVERGENCE.yaml:157-163`](../../../../skills/l9-global-architect/contracts/CONVERGENCE.yaml) | Terminal states | **reuse**. Swarm completion means "architecture handoff accepted" (CTO2:133), which is an acceptance event outside GAR (G-5) | none |
| `contracts/{EPISTEMIC_DISCIPLINE,ARCHITECTURAL_INTEGRITY,L9_ARCHITECTURE_PROFILE}.yaml`, [`kernels/ARCHITECT_KERNEL.yaml`](../../../../skills/l9-global-architect/kernels/ARCHITECT_KERNEL.yaml), `catalogs/*` | Architectural judgment, integrity and smells | **reuse** (investigation, synthesis and adversarial evaluation are kept, CTO2:125-128) | none |
| [`integrations/L9_RUNTIME_BINDING.yaml:40-70`](../../../../skills/l9-global-architect/integrations/L9_RUNTIME_BINDING.yaml) | STANDALONE / L9_INTEGRATED activation; orchestration authority transfer and its hysteresis | **no change** (G-3) | none |
| `integrations/L9_RUNTIME_BINDING.yaml:176-189` | Delegation payload owned by `l9-coding-agent`; GAR keeps acceptance | **reuse** | none |
| `integrations/L9_RUNTIME_BINDING.yaml:294-320` | What GAR contributes to the execution contract, execution graph and validation contract | **reuse**. This is the deliverable content CTO2:187-196 asks for | none |
| `integrations/L9_RUNTIME_BINDING.yaml:321-345` | Delegation transport: STANDALONE carrier `l9-global-architect` via `GAR_HANDOFF.yaml` (:325-331) | **narrow-by-instruction**: in the swarm the CTO routes the frozen contract (CTO2:323) (G-4) | B-INVOKE |
| `integrations/L9_RUNTIME_BINDING.yaml:390-413` | `standalone_mode` (execution by host tools under `user_authority`, :397-402) and `forbidden_duplication` | **reuse** | none |
| [`integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml:24`, `:113`](../../../../skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml) | Binds `l9.projection/architecture-intelligence@1`, which is a gar@1 **predecessor** | **no change until B-DISP**. Migration to the domain projections is the blocked `consumer_migration` | B-DISP |
| [`integrations/REASONING_FOURSOME_BINDING.yaml`](../../../../skills/l9-global-architect/integrations/REASONING_FOURSOME_BINDING.yaml) | External semantic owners First-Order, Second-Order, Leverage, Signal Leverage | **reuse** | none |
| [`scripts/verify_architecture_intelligence.py`](../../../../skills/l9-global-architect/scripts/verify_architecture_intelligence.py) | Binding verifier (ADMITTED_AND_CURRENT gate) | **reuse** | B-DISP for any rebind |
| [`scripts/verify_coding_delegation.py`](../../../../skills/l9-global-architect/scripts/verify_coding_delegation.py) | Executor for issue, accept and carriage | **reuse** | none |
| [`schemas/product-architecture-decision.schema.json:3-4`](../../../../skills/l9-global-architect/schemas/product-architecture-decision.schema.json), [`scripts/validate_product_architecture_decision.py`](../../../../skills/l9-global-architect/scripts/validate_product_architecture_decision.py) | `l9.gar.product-architecture-decision/v3`, the existing architecture-artifact form | **reuse** as the "architecture artifact reference and digest" deliverable (CTO2:189) | none |
| [`scripts/write_plan_run.py:1-7`](../../../../skills/l9-global-architect/scripts/write_plan_run.py) | Run-file writer for plan pipelines ("does not start orchestration") | **reuse** | none |
| `decisions/ADR-L9-GAR-001…007.yaml`, `evals/BEHAVIOR_CONFORMANCE.yaml` | Adoption decisions and behaviour cases | **no change**. Conformance cases for the swarm profile come in step S6 | none |

### 1.2 Architect mode

| Artifact (path:line) | What it is | Disposition | Waits on |
|---|---|---|---|
| [`governance/architect-mode/MODE.yaml:23-30`](../../../../governance/architect-mode/MODE.yaml) | `replaces` invoking `/l9-global-architect` for context; "the GAR skill pack … is not required for context" (:29) | **reuse**. CTO2 §9 (:365-367) needs mode **and** skill, so mode alone is not GAR execution (CTO2:434) | B-INVOKE |
| `MODE.yaml:31-43` | Activation: opt-in, session-bound, `skill_presence_alone_activates: false` (:42) | **reuse** | none |
| `MODE.yaml:51-85` | Selection basis gar@1 + strategic-planner@1; seven required projections | **reuse** (gap G-1 on `contracts-conformance@2`) | B-DISP for any rebasing on a gar successor |
| `MODE.yaml:95-108` | `behavioral_scope.may` / `must_not` | **narrow-by-instruction: candidate location** (§2.3) | B-INVOKE |
| `MODE.yaml:109-114` | "Activation changes what this session reads, never what it may do" | **reuse**. A `must_not` added here would be conduct text, not enforcement | none |
| `MODE.yaml:124-195` (`pattern_first_consumption`) | Obligations → patterns → residual delta, in `architecture_synthesis` output fields | **reuse**: this is CTO2 §5 (:204-230) already realized | none |
| `MODE.yaml:207-241` (`alternative_evaluation`), `:251-267` (`strategic_value_appraisal`) | Hard constraints first, then qualitative SV among survivors | **reuse** | none |
| [`ops/autonomy/architect_mode.py:447`](../../../../ops/autonomy/architect_mode.py) `ArchitectMode`, `:91` `check_pattern_first`, `:181` `check_alternative_evaluation`, `:339` `check_sv_appraisal`, `:537` `main` | Mode control | **no change** | none |
| [`commands/architect.md:7-12`, `:47-48`](../../../../commands/architect.md) | `/architect` entrypoint: "Use it instead of `/l9-global-architect`" (:11) | **no change**. Its wording conflicts with CTO2 §9's mode-plus-skill model (G-2) | B-INVOKE |

### 1.3 Handoff, dev-pack, architecture-artifact and execution-contract mechanisms (CTO2:198, :639)

| Mechanism | Artifact (path:line) | Disposition | Waits on |
|---|---|---|---|
| GAR handoff | [`skills/l9-coding-agent/integrations/GAR_HANDOFF.yaml:5-18`](../../../../skills/l9-coding-agent/integrations/GAR_HANDOFF.yaml) (ownership split), `:19-28` (handoff_in accepts `locked_architecture`, `dev_pack`, `execution_contract`, …; "preserved not rewritten"), `:29-42` (handoff_out to GAR: exact blocker, revision, smallest question), `:43-46` (independence) | **reuse**, unchanged. CTO2 §8 (:341-349) restates :29-42 | none |
| Execution contract | [`skills/l9-coding-agent/contracts/EXECUTION_CONTRACT.yaml:1-63`](../../../../skills/l9-coding-agent/contracts/EXECUTION_CONTRACT.yaml) (normalizes user, GAR or dev-pack instructions, :4; `authority_refs` :24; schema :63); owner [`runtime/MANIFEST.yaml:29-30`](../../../../skills/l9-coding-agent/runtime/MANIFEST.yaml) | **reuse** | none |
| Dev-pack | No schema, validator or tool. "dev_pack" exists only as an accepted input class (`GAR_HANDOFF.yaml:22`, `EXECUTION_CONTRACT.yaml:4`, `:24`) and as profile provenance (`L9_ARCHITECTURE_PROFILE.yaml:579`, `:585`) | **reuse** the class. Defining a format would be a new primitive (§3, C5-G3) | none |
| Architecture artifact | `schemas/product-architecture-decision.schema.json` + `validate_product_architecture_decision.py` (§1.1); architect-mode `architecture_synthesis` delta fields (`MODE.yaml:183-195`) | **reuse**. Two forms exist; which one is the swarm deliverable is open (G-6) | none |
| Delegation executor | `skills/l9-global-architect/scripts/verify_coding_delegation.py` | **reuse** | none |

### 1.4 CTO-protocol text and machinery that commissions or mentions GAR

| Artifact (path:line) | What it says | Disposition | Waits on |
|---|---|---|---|
| [`ops/autonomy/cto_mode.py:78`](../../../../ops/autonomy/cto_mode.py) `BRIEF_KINDS = ("builder", "auditor", "docs")`; `:352-371` `judge_brief`; `:345-349` `_is_documentation` | No GAR brief kind (CTO2:355). A `docs` brief accepts only `docs/` or `.md` write paths | **no change**. A GAR commission today can only be a `docs` brief, if any; see S3 and C5-G1 | B-INVOKE |
| [`ops/autonomy/projection_mode.py:423-425`](../../../../ops/autonomy/projection_mode.py) | Launch roles `coding-agent`, `cto`, `auditor`; there is no architect role | **no change** | B-INVOKE |
| [`ops/autonomy/session_role.py:63-67`](../../../../ops/autonomy/session_role.py) | Registered roles `swarm_child`, `cto`, `auditor` | **reuse**: a GAR child registers as `swarm_child` (narrowing only, CTO2:436) | B-INVOKE |
| [`governance/cto-mode/MODE.yaml:56-59`](../../../../governance/cto-mode/MODE.yaml), [`commands/lcto.md:43`](../../../../commands/lcto.md) | CTO binds `architecture@1` for "architectural integrity, ownership boundaries, integration". GAR is never named | **no change** here. Removing CTO architecture synthesis is the CTO-protocol lane (CTO2:669) | none |
| `governance/cto-pec-mode`, `commands/lcto-pec.md` | No GAR mention. CTO2:479 routes PEC architecture questions to a Master-CTO GAR | **no change** | B-INVOKE |
| CTO1:53, :84, :252, :363, :400, :510, :516 | GAR is the architecture specialist. CTO acceptance check: "Verify scope, authority, decision disposition and applicable freeze" (:252). "The GAR skill loader remains unavailable" (:516) | **reference** | — |
| CTO2:25, :31, :103-230, :319-349, :351-438, :479, :516, :631-639 | The GAR scope | **reference** | — |
| [`docs/campaigns/12-10-26/autonomy/01-…md:220`, `:364`, `:541`](../autonomy/01-l9-autonomy-activation-master-cto-and-wider-agent-ecosystem.md) | "Resolve settled architecture from canonical semantics before inventing new architecture" | **reference** | — |

## 2. Narrowing statement

### 2.1 Existing GAR responsibilities, quoted

- Role: `role: principal_architect_engineer` (`runtime/MANIFEST.yaml:8`).
- Mission: "principal architect-engineer runtime (GAR) with outcome accountability … for repository, archive, module, system-design, refactor, debugging, implementation, or review work" (`SKILL.md:3`).
- Operations in scope: `outcome_policy_evaluation, realization, execution, delivery, block_disposition, coding_delegation` (`OUTCOME_OWNERSHIP.yaml:27-33`).
- OO-EXECUTION: `execute_supported_authorized_realization` of `mutation_or_artifact` when `realization_mode in [MUTATION, ARTIFACT]`, capability is available and authority is permitted (`:50-58`).
- OO-P006 obligations: `implement_or_create_requested_outcome`, `verify_required_properties`, `complete_required_delivery` (`:242-256`).
- OO-DELEGATION-PAYLOAD / -ACCEPTANCE: issue exactly one frozen Coding Agent execution contract, and accept only after independent verification (`:71-83`).
- Delegation transport, STANDALONE: "GAR hands the frozen canonical payload to the Coding Agent directly" (`L9_RUNTIME_BINDING.yaml:325-331`).
- Standalone execution owner: `available_host_tools`, constrained by `user_authority` (`L9_RUNTIME_BINDING.yaml:397-402`).
- GAR_HANDOFF ownership: `architecture_judgment`, `architecture_revision`, `invariant_and_owner_boundary_resolution`, `architecture_level_acceptance_when_requested` (`GAR_HANDOFF.yaml:6-11`).

### 2.2 Excluded inside the swarm (CTO2 §13: "Within the swarm, GAR must not perform product implementation or assume campaign coordination", :637)

| Existing responsibility | Swarm disposition | Basis |
|---|---|---|
| Investigation, synthesis, adversarial evaluation (kernel, integrity, pattern-first, alternative evaluation) | **Kept** | CTO2:125-128, :635 |
| Architecture artifact authorship (`realization_mode = ARTIFACT`, architecture artifacts only) on its own branch, published through `make pr` | **Kept**, within assignment scope | CTO2:129, :181, :448; :453 "Own contribution publication: Yes\*" |
| `realization_mode = MUTATION` of product code; OO-P006 `implement_or_create_requested_outcome` for product implementation; EXECUTE on product paths | **Excluded** ("Product implementation: Prohibited") | CTO2:130, :183, :449, :597, :637 |
| `coding_delegation` *carriage*: GAR handing the frozen contract directly to a Coding Agent (STANDALONE transport) | **Excluded** as agent orchestration ("CTO-owned"). GAR still *issues* the frozen contract as a deliverable (CTO2:195), and the CTO routes it (CTO2:323) | CTO2:131, :637 |
| OO-DELEGATION-ACCEPTANCE: GAR accepting a delegated implementation result | **Not stated by doc 02.** CTO2:228-230 gives verification to the Auditor, and CTO1:252 gives acceptance to the CTO. Open as G-4 | — |
| Campaign scheduling, decomposition, integration | **Excluded** | CTO2:131, :446, :454, :637 |
| Freezing its own candidate | **Excluded**: an applicable owner decides | CTO2:132, :173, :598 |
| Sole verification of its own architecture | **Excluded** | CTO2:230 |
| Completion = "Requested outcome delivered" | **Replaced by** "Architecture handoff accepted" | CTO2:133 (G-5) |
| Outcome accountability for its architectural contribution | **Kept**, narrowed to the assigned concern | CTO2:124, :135-137 |

### 2.3 Where the narrowing would be stated, with the smallest change once unblocked

The existing runtime already has an authority channel: `mutation_permission` and `higher_authority_stop` are inputs produced by `RESOLVE_AUTHORITY` from session evidence (`OUTCOME_OWNERSHIP.yaml:161-165`, `:181-185`; `SKILL.md:24`). A commission that denies product mutation and names the architecture-artifact paths therefore drives GAR into OO-P003 `AUTHORITY_BLOCK` (`:208-218`) for any product mutation, with no runtime change. Ordered smallest first:

1. **Zero repository files.** State the narrowing in the commission brief itself: objective = assigned architecture concern; write paths = architecture artifacts only; exclusions = product implementation, Coding Agent carriage, scheduling; completion = handoff accepted. GAR reads this at `SKILL.md:24` (step 7, "correction scope, exclusions"). This is narrowing by instruction in the exact sense of CNV:223.
2. **One durable sentence, if the CTO wants it in a governed file:** a `must_not` pair (`perform_product_implementation_when_commissioned`, `assume_campaign_coordination_when_commissioned`) in `governance/architect-mode/MODE.yaml:103-108`. This changes the mode contract digest, so active sessions go STALE, and per :110 it is conduct text, not enforcement.
3. **Not recommended for this phase:** a scope entry in `OUTCOME_OWNERSHIP.yaml:39-41` (a third environment such as `cto_commissioned`), or a GAR brief kind in `cto_mode.py:78`. Both change a contract or mechanism and are flagged in §3.

## 3. Sequencing

Steps are in dependency order. In the **Waits on** column, **none** means the step can start once the steps in its **Needs** column are done.

| # | Step | Files | Waits on | Needs |
|---|---|---|---|---|
| S1 | Operator decides whether and how a CTO may invoke GAR (keep `disable-model-invocation`, add a seeded-invoke path, or another route) | `SKILL.md:4`, `AUTONOMY_MANIFEST.yaml:138-139` | **B-INVOKE** | — |
| S2 | Settle the deliverable form: which existing artifact is the "architecture artifact reference and digest" (G-6), and who accepts (G-4, G-5) | none (decision only) | none (CTO decision) | — |
| S3 | Commission form: write the GAR brief using an existing brief kind (`docs` when deliverables are `.md`), stating the §2.2 narrowing by instruction (§2.3 item 1) | a lane brief under `docs/campaigns/…/lanes/` | none | S1, S2 |
| S4 | Optional durable narrowing sentence (§2.3 item 2) | `governance/architect-mode/MODE.yaml:103-108` | none | S3, CTO ruling |
| S5 | GAR consumer migration from `architecture-intelligence@1` to the gar@1 domain set | `ARCHITECTURE_INTELLIGENCE_BINDING.yaml:24`, `SKILL.md:25`, `verify_architecture_intelligence.py` | **B-DISP** | — |
| S6 | Behaviour cases for the swarm profile (negative controls CTO2:597-598 and :604), using existing `evals/BEHAVIOR_CONFORMANCE.yaml` | `evals/BEHAVIOR_CONFORMANCE.yaml` | none | S3 |
| S7 | First end-to-end use: the SCE/State campaign as the initial consumer (CNV:256-260) | — | B-INVOKE, B-DISP (for admitted-law citations) | S1-S6 |

### Steps flagged against Convergence §5 (CNV:219-230: new primitives and orchestration "Prohibited"; new telemetry and receipt families "Defer")

| Flag | Doc 02 step | What is new | Against §5 |
|---|---|---|---|
| C5-G1 | CTO2:119-121 and :365-367: a new execution profile `swarm-architect` "with an explicitly selected execution profile" | A new runtime profile selector in GAR | **Conflict** if realized as a runtime selector. CNV:223 says "reuse existing runtime; narrow commissioned responsibilities". CTO2:371 itself calls the name illustrative and says to "reuse the skill's native runtime routes" |
| C5-G2 | CTO2:373-400, the common specialist launch envelope (`commission` / `specialist` / `assignment` / `constraints`) | Envelope fields; a GAR role or brief kind in `cto_mode.py:78` / `projection_mode.py:423-425` | **Conflict** unless it is fields on the existing launch-spec (CTO2:376-377 says so). A new role is a new orchestration surface |
| C5-G3 | CTO2:198 "dev packs" | No dev-pack format exists (§1.3) | **Conflict** if a format, schema or validator is created; reuse the input class only |
| C5-G4 | CTO2:347 "versioned architectural disposition" | A versioned disposition record | Risk of a new receipt family (**deferred**). Reuse the `product-architecture-decision/v3` revision and digest |
| C5-G5 | CTO2:520 "Campaign state: specialist assignments, dependencies and accepted evidence" | Campaign-state tracking of GAR deliverables | Risk of new telemetry (**deferred**). Must reuse `cto_campaign.py` as-is |
| C5-G6 | CTO2:459-463 semantic-purpose enforcement of "GAR does not modify product code" | Mechanical enforcement beyond path scope | A new gate, so **conflict** in this phase. The instruction-level narrowing plus the Auditor (CTO2:597) is the §5-consistent form |

Consistent with §5 and not flagged: CTO2:121 (no new GAR skill), :135 (narrow, not contradict), :198-202 (reuse existing artifacts), :499-505 (no global `cto-swarm` projection), and :525.

## 4. Gaps and unknowns

- **G-1 (contracts-conformance version).** gar@1 `requires: contracts-conformance@1` (`.github` `domain_consumer_bindings.yaml:117`). Architect mode selects `@2` while stating that its basis is "gar@1 requires" (`MODE.yaml:70-73`; `commands/architect.md:21`). The mode comment (:44-50) does not record the successor substitution.
- **G-2 (mode versus skill).** `MODE.yaml:26-29` and `commands/architect.md:11` say architect mode *replaces* invoking `/l9-global-architect`. CTO2:365-367 and :434 require mode **and** skill invocation for a commissioned GAR. The documents never reconcile the two. Reconciling them is a conflict between doc and code, not a code defect.
- **G-3 (integration mode).** `L9_RUNTIME_BINDING.yaml` knows two orchestration modes. STANDALONE has GAR orchestrating (`:390-402`). L9_INTEGRATED requires `l9-cognitive-runtime` markers (`:15-22`, `:40-49`) that a CTO swarm does not provide. Neither mode describes "the CTO is the outer orchestrator". Whether the CTO swarm should count as orchestration-authority transfer (`:46`) is UNKNOWN. Treating it as L9_INTEGRATED would misstate the runtime's markers.
- **G-4 (delegation acceptance).** `OUTCOME_OWNERSHIP.yaml:79-83` and `L9_RUNTIME_BINDING.yaml:187-189` keep acceptance of delegated implementation with GAR. Doc 02 gives independent verification to the Auditor (CTO2:228-230) and evidence acceptance to the CTO (CTO2:667; CTO1:252). Who holds OO-DELEGATION-ACCEPTANCE in the swarm is UNKNOWN.
- **G-5 (completion).** GAR's terminal states (`CONVERGENCE.yaml:157-163`) have no "handoff accepted" condition (CTO2:133). Who signals acceptance, and how a GAR run waits for it, is UNKNOWN. Modelling it as a new terminal state would be a contract change.
- **G-6 (deliverable form).** CTO2:187-196 lists eight deliverables. Two existing forms could carry the architecture: `l9.gar.product-architecture-decision/v3` and the architect-mode `architecture_synthesis` delta. Neither carries all eight; for example, "Authority and freeze disposition" has no field in either. Which form binds is UNKNOWN.
- **G-7 (B-DISP content).** gar@1 records only that "Selections of the predecessor profiles absent from the bound domains have no recorded disposition" (`:130`). Which selections those are is UNKNOWN from this lane; it is Foundation's census.
- **G-8 (create_session refusal).** The brief's statement that `create_session` refuses a seeded leading-slash invoke was not reproduced here. CTO1:516 independently says "The GAR skill loader remains unavailable".
- **G-9 (same block on Coding Agent).** `skills/l9-coding-agent/SKILL.md:4` is also `disable-model-invocation: true`. CTO2:643 ("Require actual invocation of the bound Coding Agent skill for every commissioned builder") hits the same B-INVOKE class. That is outside this lane, and is reported for the CTO's cross-lane view.
- **G-10 (status).** GAR is `status: experimental` (`SKILL.md:11`, `MANIFEST.yaml:5`), and OUTCOME_OWNERSHIP is `status: review` (`:5`). No scope document says whether a swarm commission requires a non-experimental GAR. UNKNOWN.

## 5. Evidence provenance

Every line in this map was read in this session. No helper subagent was used.

Read in full:
- `SKILL.md`
- `OUTCOME_OWNERSHIP.yaml:1-300`
- `GAR_HANDOFF.yaml`
- `architect-mode/MODE.yaml`
- `commands/architect.md`
- CTO2 :1-235, :319-688
- CNV :205-270
- the gar@1 entry

Read by range or by search:
- `runtime/MANIFEST.yaml:1-100`
- `L9_RUNTIME_BINDING.yaml` :1-60, :130-200, :285-345, :385-415
- `STATE_MACHINE.yaml` state list and :210-232
- `ARCHITECTURE_INTELLIGENCE_BINDING.yaml` references
- `cto_mode.py:78`, `:340-372`
- the role constants
- `AUTONOMY_MANIFEST.yaml` tiers

**Not read in full:** `RUN_STATE.yaml` (682 lines), `EVALUATOR_REGISTRY.yaml` (331), most of `STATE_MACHINE.yaml` (1225), the four other GAR contracts, the kernel, and `architect_mode.py` beyond its symbols. Their dispositions are "reuse" with no line-level claim beyond what is cited.
