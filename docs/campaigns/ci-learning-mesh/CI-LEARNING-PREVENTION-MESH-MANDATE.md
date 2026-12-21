# Quantum-L9 | CI Learning and Prevention Leverage Mesh
## Consolidated CTO execution mandate — 2026-12-21

**Directive:** Complete, connect, deploy and put into actual use the existing CI learning and prevention machinery, from its upstream evidence producers through verified remediation and Intelligence to LSP delivery and agent-level feedback. This is an activation campaign, not a new product, architectural discovery exercise, or request for further strategic prioritization.

**Business objective:** Prevent repeat mistakes, shorten diagnosis and repair, reduce avoidable CI runs and rework, and give every authorized coding agent timely actionable guidance without CTO intervention.

**Campaign continuity:** Adopt the existing CI prevention / CI-FR01 and LSP obligations in the current campaign/ledger topology. Register this mandate as the consolidated scope of that work, using existing lanes and claims; do not create a second competing campaign, migrate stable identifiers without need, or reopen completed qualified work. Reconcile CI-SELECTIVE-REUSE-01 and other active owner lanes rather than appropriating their claims. The founder sets objective, scope and strategic priority; CTO owns integration, dispatch, authorized sequencing, acceptance and completion. The CTO must not ask the founder to choose this architecture again. Formal admissions, grants, production/merge/release authority and actual external blockers remain governed by their existing owners.

**Completion:** Real CI evidence is retained and consumed; Resolver and PR Repair operate as one bounded repair loop; Intelligence learns from attributable verified evidence and publishes trustworthy eligible prevention rules; the same LSP engine delivers them to agents across qualified surfaces; actual prevention outcomes feed back into Intelligence; independent evidence proves runtime operation, applicability, safety and efficiency. A green build or a release alone does not qualify any edge.

## 1. Fixed architecture and authority

```mermaid
flowchart TD
  A["CI Core / CI SDK: evidence + canonical findings"] --> B["Resolver: diagnosis, execution, verified outcome"]
  A --> C["Intelligence: canonical Corpus"]
  P["PR Repair: bounded proposal"] --> B
  B --> C
  V["Harness / Assurance / Conformance: independent verification"] --> B
  V --> C
  C --> D["Existing analysis, candidates, regression rules"]
  D --> E["Verified signed Defense Pack + existing channel"]
  E --> F["LSP: canonical SDK evaluator and trusted pack"]
  F --> G["Cursor / local Claude Code / hosted fallback"]
  G --> H["Real authorized diagnostic and correction outcomes"]
  H --> C
  C -. "reviewed shared diagnosis" .-> P
  S["State + Ledger: execution ownership, evidence refs"] -.-> B
  S -.-> D
  O["Existing Observability / Command Center: derived read model"] -.-> S
```

Arrows denote logical seams, not new direct producers or services. The actual canonical contract, source receipt and owner-approved routes determine realization. In particular, Assurance/Harness/Conformance evidence must be connected through existing receipt/SDK paths; do not invent direct event writers for every producer.

| Authoritative owner | Responsibility |
|---|---|
| l9-ci-core | Existing CI orchestration, selection, receipts, artifact handoff, automated binding convergence and managed release enrollment. |
| l9-ci-sdk | Canonical finding identity, source evaluation and executable rule behavior; preserve applicability and limitations. |
| l9-ci-debt-resolver | Diagnosis, bounded repair orchestration, authorization, execution, outcome verification and terminal feedback. |
| l9-pr-repair | Bounded proposals; no competing executor, independent push, verifier or auto-merge authority. |
| l9-ci-debt-intelligence | Hosted canonical Corpus, ingestion, learning, reviewed shared diagnosis, candidate scoring, compilation, signing and channel authority. |
| l9-ci-debt-lsp | Verified pack lifecycle, local incremental SDK evaluation, stable diagnostics, supported actions, consented effectiveness telemetry. |
| Cursor-Governance | Existing bootstrap, IDE/plugin reconciler, agent-facing delivery via native host or mutually exclusive existing observer, campaign control and readiness. |
| Harness / Assurance / Conformance | Independent evidence, verification and existing receipt reuse; no new enforcement path or circular self-certification. |
| Observability / existing OCC | Measure, surface and reconcile existing evidence/health; no duplicate intelligence store. |
| State + Ledger | Campaign, lane, claim, authorization, current decisions, dependencies, disposition and evidence pointers. No corpus or artifact duplication. |
| Graphiti Memory | Independently useful contextual knowledge under its own policy. Do not copy machine-readable CI incidents, rules, feedback, corpus or work state into it. |

Use the existing State/Ledger contract in the approved Claude Code scope; follow the Campaign State Convergence and State–Memory Integration mandates. Preserve current Cursor State authorization boundary. LSP is qualified on Cursor independently of State activation there. If State is required for consequential campaign actions and unavailable, stop those effects and reconcile via existing mechanisms, not a Git or Memory fallback. LSP advisory diagnostics and feedback follow their own availability and consent rules; do not make editing depend on State or online telemetry.

Never equate every component being in use with every component becoming a hosted service. Deploy Intelligence using its intended C1 machinery; publish versioned SDK/LSP and defense artifacts through their existing channels; execute Core/Harness/Assurance/Conformance through current CI and verification machinery; run Resolver/PR Repair through their bounded authorized runtime; provision agents through CG. Use current owner deployment/release receipts; never stand up extra infrastructure merely to connect packages.

## 2. Inspection baseline — evidence as of Dec 21, revalidate before changes

The earlier read-only inspection established the following. These are evidence anchors, not live deployment authorization or canonical authority resolution.

| Source | Observed |
|---|---|
| [Core nightly findings run 50763718245](https://github.com/Quantum-L9/l9-ci-core/actions/runs/50763718245) | First inspected job page: 29 repository legs uploaded analysis artifact sets, including six failed legs. Overall run failed; not fleet completeness proof. |
| [Core nightly full suite 50778413742](https://github.com/Quantum-L9/l9-ci-core/actions/runs/50778413742) | First inspected job page: 28 repository legs uploaded Analyze receipts, 27 successful and one failed. Overall run failed. |
| [Core feedback 50766021686](https://github.com/Quantum-L9/l9-ci-core/actions/runs/50766021686), [50782867777](https://github.com/Quantum-L9/l9-ci-core/actions/runs/50782867777) | Both completed successfully, six plus one events delivered (HTTP 201, attempt 1); terminal evidence-ready. Ingress acceptance, not independently confirmed C1 durable readback or successful repair. Full-suite feedback had no analysis run; inspect evidence completeness. |
| [Core listener](https://github.com/Quantum-L9/l9-ci-core/blob/main/.github/workflows/core-nightly-feedback.yml) | Failed scheduled/manual nightly completion triggers read-only feedback. Existing automated resolver feedback binding advanced in Core #709 and Intelligence #184. Do not rebuild this working path or manually bump pins. |
| [Intelligence producer registry](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/.l9/producer-compatibility.json) | Historical miner, SDK finding bundle, Resolver feedback and LSP telemetry are compatible producers. Core gate and PR Repair standalone learning packet entries are planned/nonemitting. Compatibility is not actual production use. |
| [Resolver ADR-030](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/main/docs/architecture/ADRs/ADR-RESOLVER-030-pr-repair-becomes-the-bounded-proposer.md), [runtime capabilities](https://github.com/Quantum-L9/l9-ci-debt-resolver/blob/main/src/l9_debt_resolver/runtime/capabilities.py), [PR Repair ADR-002](https://github.com/Quantum-L9/l9-pr-repair/blob/main/docs/adr/ADR-002-bounded-proposer.md) | PR Repair bounded proposer implemented; Resolver delegation still false. Stage signed round trip, retire duplicate executor/verification execution under ADR, then enable capability. Do not simply flip advertised capability. |
| [Intelligence ADR-034](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/architecture/ADRs/ADR-INTEL-034-incident-candidate-and-review-contracts.md), [PR Repair ADR-003](https://github.com/Quantum-L9/l9-pr-repair/blob/main/docs/adr/ADR-003-reviewed-diagnosis-citation.md) | Shared incident observation / candidate / reviewed-diagnosis contracts exist; operational caller, shared observation identity/key epoch and governed review use not established. |
| [CORPUS-ENRICHMENT](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/campaigns/ci-fr01/lanes/CORPUS-ENRICHMENT.md), [INT-INTEL-RESOLVER](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/campaigns/ci-fr01/lanes/INT-INTEL-RESOLVER.md) | Historical/local evidence exists; live C1 population and routine ingestion unverified. OutcomeStore report feed exists, not full candidate scoring attribution; EF-2a authority routing, effort and canonical attribution gaps require targeted reconciliation. |
| [Regression mapping](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/src/l9_debt_intelligence/compilation/regression.py) | One mapped canonical learned rule at inspected head (L9-PYTHON-BROAD-EXCEPT / l9.baseline.python.broad-except). This is not the count of SDK baseline diagnostics. |
| [Defense Pack workflow](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/.github/workflows/publish-defense-pack.yml) | Existing workflow-dispatch publication verifies staged C1 snapshot, compiles, signs through protected environment, publishes immutable artifact. Current production pack availability and ongoing publication not independently verified. |
| [LSP Editor Prevention Witness](https://github.com/Quantum-L9/l9-ci-debt-lsp/actions/runs/50707834594) | Real local stdio and signed local pack witness passed; not actual agent-host production pack delivery. Published v1.1.0 pins SDK v2.3.0; inspected LSP main pins v2.4.0. Existing Core convergence and release machinery own this. |
| Harness / Assurance | Recent shadow evidence work (Harness #49, Assurance #77); verify actual enforced vs shadow role and exact-head receipts. Do not silently activate new enforcement. |

Inspected repository heads: Core fd51cdbf4845a1819ee7d7ee570b366516296e58; SDK 85b47988ba97e050cff0dbc707dad716016c2b46; Intelligence 928c13f9075b9f604c28c056f3abcda86e39a406; Resolver f31a90eefb6858c70e1c02b27340384af0eed99b; LSP a3cff0d8c6a07e009511b791f9c26cd3bb563778; PR Repair 90380a62b747727a78d822570e2e0bf878c82018; Harness e37ed72c1daa3d249f4b134c6005b57d599dece6; Assurance b5bb3104269e8c968e1f53af7f31eab4558339ac; CG e4b6e5cf0d26bd1c3d2652571b66690d15f937ba. Reconcile current revisions and deployed versions; do not treat historical blockers as current without a new check.

## 3. Dependency-ordered execution lanes

These IDs are mandate work-package labels, not invented State schema identities or instructions to create duplicate lanes. Resolve their mapping to existing campaign/lane identifiers at U0. Parallelize only non-overlapping authorized work within existing capacity/claim machinery; the CTO owns integration, not a new coordinator layer.

| Lane | Depends on | Exit condition |
|---|---|---|
| U0 — Reconcile authority and activation | Existing campaign admission | Current source, release, deployed/installed identity, active claims, actual operational coverage and exact missing obligations. |
| U1 — Authoritative evidence and C1 ingestion | U0 | Current native receipt/artifact cohort and canonical bundles, durable readback of real existing feedback, repeatable authorized corpus ingestion. |
| U2 — Single repair loop | U0; canonical evidence available for pilot | Signed PR Repair proposal through Resolver, authorized validated correction, independently verified outcome, durable attributable feedback; dormant delegation safely activated. |
| U3 — Shared cross-repository diagnosis | U0; authorized diagnosis/review configuration, trustworthy observed evidence | Real multi-repo candidate, existing review admission, local-evidence citation and reuse; no automated authority promotion. |
| U4 — Learning attribution and qualified rule coverage | U1; relevant U2 verified evidence | Canonical eligible outcome attribution, scorer inputs and existing regression mapping exercised across practical rule classes. U3 remains independently qualified; not a prerequisite for all learned rules. |
| U5 — Production snapshot/Defense Pack | U4 or valid already-published eligible pack | Existing verified signed publication, channel/readback, update/retirement/rollback, approved recurring reconciliation. |
| U6 — LSP and host integration | U0 for baseline/native work; U5 for production learned-pack witnesses | All original L0–L5 obligations, actual supported agent-visible correction, same engine and diagnostic semantics. Baseline work need not wait for corpus activation. |
| U7 — Feedback and measurement | U1, U5, U6 for production pack effectiveness | Original L6 + real event readback/materialization, independent prevention comparison and truthful coverage/efficiency. |
| U8 — Convergence and completion | All applicable predecessor exits | Operational fresh-session witnesses, native CI and release/deploy evidence, every finding disposition, existing State and read-only reporting updated. |

### U0 — Establish the actual current owner and operating baseline (P0)

- Use existing resolver/projections/admissions, Ledger/State, current claims/scheduler, GitHub facts and actual deployment receipts. Classify each edge as implemented, integrated, released, deployed/installed, operationally witnessed, or specifically blocked; distinguish these levels. Record exact producer and consumer revisions, applicable contract version/digest, endpoint or channel identity (never secrets), installed artifact and evidence references.
- Reuse named CI-FR01 lanes (including CORPUS-ENRICHMENT, INT-INTEL-RESOLVER, LEARNED-RULE-E2E, LSP-EFFECTIVENESS), original L0–L6 and existing CI-SELECTIVE-REUSE-01 work; reconcile current merged/open PRs, dependencies, claims and previously qualified evidence. Avoid duplicate work or competing repair authority. Make a single dependency graph in existing machinery; no new campaign registry, planner, hook framework or dashboard.
- Inspect C1 deployed Intelligence revision, schema compatibility, authorization, canonical store, current corpus inventory and verified channel artifacts. Compare against source/release and authorized live readback. Confirm current Resolver runtime and PR Repair proposal contract, actual SDK evaluator, LSP package/extension and per-surface readiness. A service healthcheck or config is not proof of durable usable output.

### U1 — Activate evidence → Corpus continuously (P0)

- Preserve working Core → Resolver → Intelligence ingress. Reconcile the seven accepted current events using the canonical authorized source identities and production readback; prove persistence, replay behavior and downstream eligibility. Check failing and passing nightly legs, entire current expected cohort (paginate), independent receipts, exact analyzed revision, completeness and limitations. Treat no-analysis-run, unknown/partial or stale evidence explicitly; never report evidence-ready as repair-success.
- Reuse existing Core Analyze artifacts and canonical SDK finding-bundle ingestion, current historical miner and single-writer C1 ingestion procedure. Census actual consumer wiring and scheduled execution. Consume existing artifacts and eligible historical evidence rather than re-scan unchanged source or create an artifact miner service. Route upstream receipt incompleteness to existing CI-SELECTIVE-REUSE-01 lane/owner; do not patch symptom downstream.
- Verify bundle schema, provenance, head/ref, stable finding IDs, repository scope, artifact digest, actual revision, source limitations, accepted/rejected counts and replay idempotency. Retain genuine independently distinct outcomes; do not count retries or copied reports as independent observations. Use existing authorized retention/freshness and privacy policy. Negative witness: incompatible, incomplete/untrusted/non-applicable evidence must be rejected or marked partial, never self-admitted as rule evidence.
- Prove continuous ingestion on the next actual eligible scheduled cycle through the existing scheduler/runner/owner; if currently manual, activate minimum existing scheduling seam. Do not add a new event bus, second corpus, duplicated Core emitter, broad polling job or routine rescan. Planned Core/PR Repair producer entries do not authorize parallel direct emitters; use SDK bundles and the Resolver outcome authority where sufficient. Any unavoidable contract defect is fixed only at authoritative owner through existing admission.
- Output: native ingestion/run/receipt references; verified deployed C1 revision; aggregate producer coverage, freshness and last durable readback; failures with disposition. No credentials or raw content copied to State.

### U2 — Close bounded Resolver ↔ PR Repair delegation (P0)

- Follow admitted Resolver ADR-030 / PR Repair ADR-002 staged activation. Confirm proposer is side-effect bounded and independent pushes off; validate request and signed response against current contract and trusted caller. Use existing proposal mechanism, scope, exact PR/head context, reviewed diagnosis where applicable, and current SDK validation. Adhere to existing claims, merge/release boundaries and independent verification; don't create a second verifier or execute from an untrusted tool response.
- Witness an authorized isolated repair round trip on a genuine eligible finding/an authorized safe witness: Resolver invokes proposer, rejects wrong-head/wrong-scope/invalid proposals, validates chosen bounded edit, applies through existing authorized mutation and rerun/verification path. Capture actual before/after evidence, terminal Resolver status, no-progress/repeated effective edit suppression and idempotent feedback. Only use live PR mutations within standing scope and authority; no broad auto-remediation push or auto-merge expansion.
- After qualified signed round trip and successful staged retirement of redundant PR Repair executor/verifier/push paths under the existing ADR, enable advertised delegation capability where admitted. Do not set true solely because proposer module exists. Preserve independent verifying witnesses, historical unsupported cases and fail-closed mutation semantics; rollback through existing release path.
- Verify Resolver alone supplies canonical terminal repair outcome to Intelligence, including actual authoritative successful/failed/unknown verdict. Prove real current durable readback; do not treat read-only nightly diagnosis events as repair outcome receipts.

### U3 — Put shared diagnosis to use (P1)

- Connect existing Resolver observation, Intelligence candidate/review, and PR Repair reviewed-diagnosis citation contracts (Resolver ADR-031, Intelligence ADR-034, PR Repair ADR-003). Reconcile actual producers, caller, authorized shared pseudonym domain/key epoch and reviewed register; provision only established secret/identity paths. No new service, namespace, broad query permission or credential embedded in context.
- Use qualified current observations with complete trusted failure evidence and matching request identity. Group matching symptom across at least two independently evidenced repositories under existing candidate rules. A matching fingerprint is not causal diagnosis. Obtain existing required independent reviewer admission (human-confirmed where current contract requires it); do not substitute an agent or auto-promote a candidate. If this review is not authorized/available, keep that edge blocked without stopping unrelated lanes.
- Prove a subsequent eligible diagnosis consumer uses the pinned reviewed diagnosis in local context, retains local verification and rejects stale, conflicting, wrong-head/wrong-scope or unreviewed citations. No repair operations in review, no corpus admission of raw incident observations, no bypass of mutation authority. Measure repeated investigation avoided only when actual comparable evidence exists.

### U4 — Activate real learning and broaden qualified executable coverage (P1)

- Reconcile INT-INTEL-RESOLVER EF-2a/b/c and current owner contracts. Trace actual verified outcomes to canonical rule ID and source identity, current candidate scoring and effectiveness report inputs. Report-only OutcomeStore feed is not a scoring integration. Connect missing attributable data to existing scoring mechanism through admitted schema/semantics; route unresolved authority or weight changes to the actual owner rather than redefining policy.
- Preserve existing recurrence, scope, observed effort, repair success and false-positive criteria (inspected weights 30/20/15/15/20). Retain actual existing admission thresholds and separate candidate vs promoted status. Do not invent effort from CI elapsed time, assume all diagnoses are repairs, convert unknown/failed into success, count correlated evidence as independent or relax safety to force a publication.
- Rank observed high-recurrence/high-rework canonical classes against existing SDK executable rule inventory and real applicability. Qualify mappings with existing compiler/regression machinery, actual actionable examples, independent positive, fixed/negative and decoy false-positive witnesses, canonical identity and exact supported evaluator/language scope. Start with existing broad-exception mapping, then eligible existing SDK classes. Do not pursue a numerical rule quota/new taxonomy or rewrite SDK. Where detected failure is behavioral, cross-file, infra or otherwise not safely detectable by the source evaluator, route to existing verification/Resolver and disclose coverage limit.
- Verify candidate identity, lineage, score inputs, hold-out regression and applicable admission/promotion authority against current corpus snapshot. Prove new real evidence affects eligible candidate analysis as specified, and insufficient or misleading evidence cannot admit a rule. Approved shadow/experimental channel before stable admission if existing policy requires. No self-generated evidence or test pack promoted as production.

### U5 — Operationalize production Defense Pack lifecycle (P1/P2)

- Use existing snapshot/export integrity, analytics/compiler, verification, publication workflow and protected signing environment. Reuse eligible existing correctly signed production pack if current; invalidate prior claims only with fresh evidence. Reconcile deployed C1 snapshot identity, hash, eligibility, archive/member manifest, signature, compatibility and publication/channel identity. Publish only when authorized and qualified; no private keys or ingress credentials to agents.
- Drive recurring verified snapshot/publish/channel reconciliation via the existing deployment/scheduling/release path, conditional on new eligible evidence and existing authority. If manual protected release approval remains required, preserve it. Use immutable artifacts and existing update-channel contract; no new pack store, custom release runner or hand-managed pins. Use existing Core binding-converge and central enrollment where applicable.
- Prove authorized consumption from each relevant host, update only when identity changes, rejection of untrusted/retired/incompatible artifacts, safe valid last-good fallback and rollback. Reconcile installed SDK/version and native dependencies against published locks. No claim of production publication based on local signed fixtures.

### U6 — Put LSP in every supported agent's hands (P2; baseline work parallel)

- Execute the original LSP mandate in Appendix A in full (L0–L5, Q01–Q10 and applicable Q13–Q15), incorporating U0–U5 as enhanced upstream obligations. Do not duplicate corpus/publish work already qualified there. Keep Cursor native existing VS Code extension, local/terminal Claude native LSP plugin, hosted Claude existing edit-scoped observer delivery invoking canonical LSP/SDK evaluation when native unavailable. Independently qualify actual Cursor headless if used. Revalidate current host supported capabilities and preserve ordinary language servers.
- Prove agent consumption, not just an editor UI or server startup. Use existing CG bootstrap/reconcilers, verified pinned runtime and existing install/trust/recovery mechanisms. Minimum owner-side adapter only if current real LSP invocation cannot be reused; no second evaluator, scanner, hook on every message, full-tree rerun or new PR gate. Native/fallback mutually exclusive for equivalent work, current document/pack identity, explicit limitations, local bounded latency. Never change `make pr`.
- Real current fresh sessions: known applicable mistake -> real agent-visible diagnosis before PR -> autonomous corrective edit -> clean applicable diagnostic on fresh content -> independent exact-head verification. Include known-good/decoy, baseline-only, production-pack, stale cancellation, rollback and unsupported cases. Mark unsupported external surface explicitly rather than claiming parity.

### U7 — Close the feedback loop and prove avoided rework (P2)

- Execute original L6 and Q11–Q13. Use existing opt-in privacy consent, bounded spool, authorized hosted ingress, idempotent delivery, durable readback, effectiveness materialization/report. Require exact active pack/rule/source attribution where available; no fabricated telemetry, anonymous guesses or VS Code-only events invented on other surfaces. Never transmit secrets/source/transcripts or duplicate payload in State/Memory; no network call per edit.
- Track native evidence for actual before-PR diagnostic/correction observations, verified repeat occurrences by canonical rule and comparable exposure, repair outcomes, recurrence, relevant coverage, time-to-diagnosis/remediation where measured, CI re-execution count/receipt reuse, latency and unknown/incomplete events. Distinguish successful receipt upload, accepted feedback, persisted event, eligible learning, published rule, visible diagnostic and observed correction. Use existing Observability/effectiveness reports; do not create a metric backend or new OCC view unless existing owner requires a minimal compatible projection.
- Baseline comparable workloads; report actual counts, denominators, sample sizes, observation period and limitations. An emitted diagnostic is not a prevented mistake. One corrected witness proves capability, not fleet-wide productivity gains. Use known-bad/good and comparable no-prevention or prior outcome evidence where legitimate; never deliberately break live PRs for measurement. Track real report/readback and eligible scoring inputs; candidate promotion remains independently governed.
- Feedback failure never blocks advisory diagnostics. Unauthorized/non-consented/invalid telemetry refused, bounded retry/replay recovery correct; last-good pack and stale/incomplete health accurately reported.

### U8 — Integrate, release, activate and close (P2)

- Verify current Foundation/governance authority, exact candidate heads, appropriate independent CI/Harness/Assurance/Conformance and native release/deploy receipts, binding convergence and actual deployed/install readback. Do not bypass independent verification, manually advance pins, change enforcement defaults, admit new policy, touch unrelated repos or use duplicate producer paths. Maintain clean scoped owner PRs and existing integration/merge sequence in the Ledger.
- Observe a genuine scheduled producer cycle, production ingress/readback/analysis, qualified eligible pack and channel, fresh-agent prevention witness, and real consented feedback round trip. If eligible live evidence, protected authority, reviewed diagnosis or platform limitation prevents a witness, mark that lane blocked with exact owner, smallest unblocker and downstream consequence; continue independent lanes. Never downgrade acceptance to get green.
- Record meaningful lane transitions and native evidence refs in State/Ledger through existing claims and scheduler. Preserve State/Memory separation, no operational Git ledger after qualified cutover, no per-message recording. Existing OCC/briefs expose read-only health, freshness, coverage, blockers and actual effect where available; retain existing last-good semantics and raw evidence with source owners. Do not condition work completion on the OCC deployment if native independent evidence is sufficient; accurately note reporting gap.

## 4. Cross-owner contract and qualification matrix

Reuse existing schemas, signatures, actor/grant, contract versioning, digest, source and validation mechanics. These rows are obligations, not proposals for new contracts. Every witness is tied to current exact subject revision, deployed or installed version, authorization, evidence refs/digests, actual input/output and limitations. Preserve Q01–Q15 in Appendix A; X01–X12 strengthen the upstream path.

| ID | Seam and mandatory evidence |
|---|---|
| X01 | Core → SDK: expected cohort reconciled, current success/failure Analyze receipts and canonical bundles; stale/missing/partial visible, no redundant rerun for equivalent valid exact-subject receipts. |
| X02 | SDK/historical sources → C1: authorized real persisted records, freshness and source identity, repeat idempotency, source collision/invalid bundle test, next scheduled intake observed. |
| X03 | Core → Resolver → Intelligence: actual accepted events read back, correct evidence completeness and outcome semantics, no false success from HTTP 201 or diagnosis-only terminal state. |
| X04 | Resolver ↔ PR Repair: authorized real signed proposal + exact head/scope; wrong/invalid rejected; bounded edit, repeat suppression, independent exact-head validation, only Resolver terminal outcome, delegation status actually truthful. |
| X05 | Independent evidence: actual current receipt/verification subject matches exact candidate/repaired head and rule/applicability; previous unrelated or shadow receipt cannot qualify a new enforced action. |
| X06 | Shared diagnosis: two distinct repos, privacy-preserving observation identities, existing authorized review, pinned citation and appropriate local use; stale/unreviewed/contradictory/unauthorized refused. |
| X07 | Corpus → candidate: canonical attribution, existing scorer, real verified outcomes, unknown effort handled honestly, duplicates/unsupported classes not promoted; before/after eligible scoring witness and safety regression. |
| X08 | Candidate → pack: actual snapshot digest + authorized eligibility and verification, signed immutable release, production channel readback; negative trust, retirement, compatibility and rollback witnesses. |
| X09 | Pack → LSP → agent: original Q01–Q10, actual supported hosts with known-bad and good, same canonical rule and fresh revision, autonomous correction before publication, baseline vs learned distinction. |
| X10 | LSP → Intelligence → analysis: original Q11–Q12, real consented emitted event, durable readback, replay/negative auth, appropriate attribution and materialized eligible outcome; no synthetic effectiveness. |
| X11 | Efficiency: Q13 plus comparable CI/repair and learning observations, current receipt reuse, no duplicate scan/hook/request, measured overhead and observed avoided work with denominators and unknowns. |
| X12 | Integration and governance: original Q14–Q15 plus source/release/deploy and fresh runtime proof, one repair authority, one canonical corpus, no competing ledger, State scope preserved, existing CI enforcement intact. |

## 5. CTO operating instructions

- This mandate provides approved strategic direction, not a new grant, GAR/Conformance receipt or canonical contract admission. Read current owner authority, actual code, target contract and release/deploy controls before executing. Use exact verified commands/tools; do not guess APIs, flags or paths. Keep existing safe active work progressing within claims.
- No new framework, scheduler, scanner, service, telemetry store, producer topology, rule taxonomy, governance role, agent protocol, message hook, global cache or PR gate. Justify any necessary minimal versioned owner contract fix by a demonstrated deficit and current obligation. No new credential, signing key, broad access or standing privilege by convenience.
- Release through existing centralized release and deployment machinery. Dependency convergence through Core automatic binding machinery, not hand-edited pins. Actual deployment/runtime qualification is required where appropriate; don't deploy every library as a service. Preserve branch/merge authority and independent control.
- Use existing read-only visibility and campaign check-ins. Report qualified, implemented, integrated, released, deployed, operational, blocked as distinct facts. Status must be evidence-derived. For every blocker provide exact owner, reason, minimum unblocker and affected lane; don't silently abandon a finding or force completion. Owner routing is not closure until evidence establishes disposition.
- No changes to `make pr`, no copy of CI technical corpus into Memory, no new operational Git ledger. No indiscriminate per-edit remote access; no per-message writes. Existing advisory LSP local operation and independent CI remain independent. Do not wake/request the founder merely to choose design already authorized; ask only for a genuinely missing protected approval or an unavoidable external owner action.

## 6. CTO completion report

Return one concise decision-ready report through the existing campaign and native evidence references. Include:

1. Campaign and actual lane identities, dependency/claim disposition, exact PR/head, release, deployed runtime and admitted binding for each owner.
2. Producer-by-producer expected/observed coverage, durable corpus scope/freshness/readback, duplicate/rejection/completeness evidence.
3. Resolver–PR Repair delegation and actual independently verified outcomes; shared diagnosis review and cross-repo usage.
4. Canonical rule inventory vs eligible executable prevention coverage, scorer attribution and genuine current pack/channel/identity. Distinguish existing SDK baseline from learned rules and undetectable failure classes.
5. Actual agent-surface runtime/pack/bootstrap/delivery and autonomous correction evidence, native vs fallback scope, observed latency.
6. Real feedback delivery and readback, effectiveness materialization, current denominators and what cannot yet be inferred.
7. All X01–X12 and original Q01–Q15 dispositions (PASS with evidence, proven not applicable, FAIL, blocked/not run). All in-scope findings resolved, shown invalid/already satisfied, or explicitly blocked. Do not label an incomplete mesh fully operational.
8. Existing OCC/brief reporting status and current owner for any remaining gap. Final statement of verified operational scope and exact residual risk.

**Definition of done:** A real known mistake can be detected by existing CI, independently verified and repaired through the single bounded Resolver/PR Repair path, learned by Intelligence from eligible evidence, distributed as a trusted prevention rule, detected in a supported coding-agent session before PR, autonomously corrected and independently verified, with genuine attributable feedback returned to the existing corpus under admitted privacy and authority rules. An isolated safe witness plus actual deployed operational route is valid where appropriate; no fabricated errors in production branches. All supported paths and current obligations have native evidence; genuine external blockers are explicitly reported, not masked.

**Final instruction:** Finish and activate the mesh we already built. Use existing machinery at every seam. Reduce recurrence and rework, not just backlog count. No parallel campaign, no new framework, no loose ends.

---

# Appendix A — Original LSP activation mandate (retained in full)

The original mandate below is incorporated as the downstream qualification contract. Its L0–L1 are covered/enhanced by U0–U5; L2–L5 by U6; L6 by U7. All Q01–Q15 survive. The consolidated upstream sequence and owner scopes above control scheduling; no duplicate lanes or already-qualified work. Earlier source observations are dated baseline evidence, not current authorization. Where the original LSP scope refers to other owners only for demonstrated blocking obligations, the identified upstream U1–U5 activation obligations provide the bounded scope, subject to current authority.

# Quantum-L9 | LSP Prevention Activation
## CTO execution mandate — 2026-12-21

### Executive directive

Fully operationalize the existing CI learning and prevention loop so coding agents automatically receive actionable, applicable diagnostics during implementation, correct detectable mistakes before publishing PRs, and return attributable effectiveness evidence through the existing Intelligence pipeline.

This is an execution and integration mandate, not a request to design a new product or decide new priorities. Use existing campaign ownership and reopen only unfinished relevant lanes. The CTO owns sequencing, integration, evidence and completion; the founder retains strategic priority and authority admission. Do not create a competing campaign ledger, Memory pipeline, prevention engine, scanner, rule taxonomy, gate, or framework.

**Outcome:** one canonical prevention engine, multiple native delivery surfaces, one independently verified feedback loop.

## 1. Binding architectural decisions

| Owner | Exclusive responsibility |
| --- | --- |
| CI Debt Intelligence | Corpus, historical learning, recurrence/effectiveness analysis, candidate compilation, signed publication and channel authority. |
| L9 CI SDK | Canonical finding semantics, public source evaluator and executable rule behavior. |
| CI Debt LSP | Trusted pack consumption, bounded incremental evaluation, diagnostic identity and presentation, optional bounded code actions, privacy-safe outcomes. |
| Cursor-Governance | Existing runtime installation, host-specific provisioning, bootstrap/readiness, and existing observer delivery where native LSP is unavailable. It does not compile rules, implement a second evaluator, or own pack authority. |
| CI Core / Harness / Assurance / Conformance | Existing independent controls, evidence, receipt and verification roles. No new enforcement plane. |
| State / Ledger | Operational campaign, lane, claim, status and evidence-reference continuity. |
| Graphiti Memory | Reusable cognitive knowledge not already represented in canonical CI intelligence. No CI event, incident, diagnosis, corpus, candidate or pack replication. |

### Three delivery paths

1. **Cursor Desktop:** use the existing LSP VS Code language-client extension through the existing CG IDE adapter and managed settings. Prove diagnostics reach the agent, not just the Problems pane.
2. **Claude Code terminal/local:** native LSP plugin declaration referencing the pinned installed `l9-debt-lsp` executable, via CG's existing plugin reconciliation. Enable native diagnostic context delivery. Preserve independent type/navigation servers and verify coexistence.
3. **Hosted Claude Code:** native plugin language servers are not started in Claude cloud sessions according to the official platform documentation. Use CG's existing edit-time CI-parity observer to deliver results of the same canonical LSP evaluation. If there is no supported headless entry point, first establish whether a thin reusable client using the real stdio server is sufficient; only if necessary expose the minimum owner-side public invocation of the existing evaluator within LSP. No alternative scanner, rule engine, persistent service or framework. Cursor cloud/headless, if actually used and supported, must be independently investigated and qualified via its existing host capabilities; desktop installation is not cloud proof. Do not manufacture parity on an unsupported surface.

The same source, language, workspace inputs, pinned SDK, pack state, policy and document revision must yield semantically equivalent diagnostic identities and limitations on all qualified paths. Transport-specific representations may differ. Native delivery is primary; fallback is exclusive when native is unavailable. Enable no duplicate scans for the same document and applicability context.

## 2. Evidence and current baseline (revalidate before mutation)

Read-only inspection on 2026-12-21:

- LSP main inspected at [a3cff0d8c6a07e009511b791f9c26cd3bb563778](https://github.com/Quantum-L9/l9-ci-debt-lsp/tree/a3cff0d8c6a07e009511b791f9c26cd3bb563778). The repository declares 1.1.0; tag [v1.1.0](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/v1.1.0/pyproject.toml) resolves and pins SDK v2.3.0, whereas inspected main's actual dependency declaration pins SDK v2.4.0. Comments/changelog are not binding authority. Verify actual published artifacts and resolved lock; use existing Core binding convergence/release machinery, not manual pin changes.
- Current source [Editor Prevention Witness run 50707834594](https://github.com/Quantum-L9/l9-ci-debt-lsp/actions/runs/50707834594) passed (editor-witness job, witness and record steps successful). [Witness](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/a3cff0d8c6a07e009511b791f9c26cd3bb563778/tests/witness/test_editor_prevention_witness.py) uses installed wheel, real SDK, Semgrep, local signed pack and real stdio diagnostic publication. It is not proof of production publication, host activation, agent consumption or real prevention effectiveness.
- [Existing LSP architecture and CLI](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/a3cff0d8c6a07e009511b791f9c26cd3bb563778/README.md), [CLI implementation](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/a3cff0d8c6a07e009511b791f9c26cd3bb563778/src/l9_debt_lsp/cli.py), [server](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/a3cff0d8c6a07e009511b791f9c26cd3bb563778/src/l9_debt_lsp/server.py), [extension](https://github.com/Quantum-L9/l9-ci-debt-lsp/tree/a3cff0d8c6a07e009511b791f9c26cd3bb563778/vscode) already exist. The actual extension selector covers Python, YAML and TOML; selector coverage is not equivalent to complete evaluator coverage. The SDK uses a single-source evaluator, with limitations including unsupported languages/rule kinds and lack of cross-file analysis. Inspect actual capabilities; never market broader coverage than witnessed.
- [SDK-to-LSP qualification](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/main/docs/qualification/lane-c-sdk-lsp/README.md) demonstrated real stdio sessions, baseline diagnostics, stale suppression, trusted pack refusal and extension compilation. It did not package a VSIX or qualify an actual agent host. Python >=3.12 and Semgrep on PATH are required for real SDK evaluation; older Python can install LSP while leaving the evaluator unavailable. Respect toolchain isolation and pinned dependencies.
- CG inspected at [e4b6e5cf0d26bd1c3d2652571b66690d15f937ba](https://github.com/Quantum-L9/Cursor-Governance/tree/e4b6e5cf0d26bd1c3d2652571b66690d15f937ba). [IDE desired extension list](https://github.com/Quantum-L9/Cursor-Governance/blob/main/environment/ide/extensions.core.json) does not list L9 CI Debt; [Cursor adapter](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/scripts/adapters/cursor.sh) already reconciles machine extensions and managed settings. The current installer expects extension IDs/CLI install targets; use the existing reconciler, with bounded artifact support only if an immutable private VSIX cannot be handled as-is. Do not publish proprietary assets publicly to make installation easier.
- [Claude plugin desired state](https://github.com/Quantum-L9/Cursor-Governance/blob/main/environment/agents/adapters/claude-code/plugins.desired.json), [projection](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/scripts/claude_projection.py) and [setup](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/scripts/setup_claude_code_plugins.sh) already exist. Desired state has no L9 LSP registration. Hosted marketplace skip is intentional; do not disable that boundary. [Claude native plugin manifest specification](https://code.claude.com/docs/en/plugins/manifest-reference) supports LSP server configuration; [code intelligence documentation](https://code.claude.com/docs/en/plugins/code-intelligence) states cloud sessions do not start plugin language servers.
- [Existing CI-parity observer](https://github.com/Quantum-L9/Cursor-Governance/blob/main/environment/agents/adapters/claude-code/hooks/ci_parity_posttool.py) is registered as a nonblocking PostToolUse observer for edits/writes, runs the fast-file runner and returns additionalContext; the source has a 12-second file timeout and registered setting a 20-second timeout at inspected revision. [CI parity README](https://github.com/Quantum-L9/Cursor-Governance/blob/main/ops/ci_parity/README.md) documents ADR-0057 retirement of the PR path/whole-tree lanes, and that Cursor does not use this observer. Keep that scope retired. The Bash hook currently refreshes Sonar after push, not arbitrary shell edit diagnostics; cover other mutation transports through existing supported changed-file/readiness/validation paths without inventing post-every-message scans. Prove actual path coverage and disclose any external limitation.
- Intelligence inspected at [928c13f9075b9f604c28c056f3abcda86e39a406](https://github.com/Quantum-L9/l9-ci-debt-intelligence/tree/928c13f9075b9f604c28c056f3abcda86e39a406). Its [canonical corpus ADR](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/architecture/ADRs/ADR-INTEL-001-canonical-corpus.md), [producer registry](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/.l9/producer-compatibility.json), [CORPUS-ENRICHMENT](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/campaigns/ci-fr01/lanes/CORPUS-ENRICHMENT.md), [LEARNED-RULE-E2E](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/main/docs/campaigns/ci-fr01/lanes/LEARNED-RULE-E2E.md) and [LSP-EFFECTIVENESS](https://github.com/Quantum-L9/l9-ci-debt-lsp/blob/main/docs/campaigns/ci-fr01/lanes/LSP-EFFECTIVENESS.md) establish existing activation lanes. Previous local rehearsal demonstrated signed pack → diagnostic → consented telemetry → TLS loopback ingestion → durable readback → materialized outcome → verified report. Earlier real production run was blocked by missing published pack and credential/readback access. Recheck; historical blocker is not a present diagnosis. No live host or production corpus was inspected in this handoff.

## 3. Execution work packages (use existing lanes and claims)

### L0 — Reconcile existing work and live evidence

- Resolve current default heads, open PRs, deployment revisions, releases and artifact hashes, active claims and scheduler dependencies. Record the result using existing campaign State/Ledger contracts; avoid parallel changes to already-owned lanes. Reuse CORPUS-ENRICHMENT, LEARNED-RULE-E2E and LSP-EFFECTIVENESS milestones rather than duplicate them.
- Query the production corpus via the authorized C1 operational path, existing channel indices and publication receipts; prove actual pack availability, trust, compatible runtime and installation per target surface. Presence of an old test fixture, green CI, published source tag or package pin alone does not prove activation.
- Inventory local and hosted Cursor/Claude environments, including native plugin/extension availability, runtime bootstrap, appropriate toolchains and network/secret authority. Classify each: supported native, supported fallback, externally blocked. No speculative installs or claim of unverified surface parity.
- Distinguish already-satisfied, missing, failed, not applicable and independently blocked. Reuse evidence when still valid; do not rerun unrelated work.

### L1 — Close real corpus-to-defense-pack delivery (Intelligence owner)

- If a current eligible, signed, verified, compatible published pack exists, reuse it. Otherwise complete the existing corpus-enrichment and learned-rule lanes: ingest only real admitted evidence; retain native pseudonym/lineage/limitations, single-writer discipline and evidence identity. Deduplicate repeated nightly scans of unchanged revisions; do not revive retired producers or duplicate historical mining.
- Use current admitted ingestion, snapshot, analytics, existing candidate compilation and verification. Reconcile verified repair outcomes to canonical IDs where supported; distinguish occurrence from causal or effectiveness evidence. Route missing producer evidence to its owner. Never invent timestamps, cost/effort, repair success, or false-positive outcomes.
- Use the existing eligible signed publication mechanism, channel, trusted key and protected workflow. Respect candidate-only semantics, promotion thresholds, actual authority, signing and retirement checks. Begin on the authorized experimental/shadow channel as appropriate; do not change stable/global policy merely to make the witness pass. Do not generate or give agents a production signing key.
- Verify publication manifest, archive hash, signature, target compatibility and rule/member identity; publish through existing release machinery, not an ad hoc pack store. Prove current published pack is obtainable from each authorized installation surface.
- If there is insufficient real evidence for an eligible publication, report this blocker with evidence and continue independent baseline/native transport work. No test-only pack, synthetic outcome or relaxed threshold may be passed off as production learning.

### L2 — Activate one locked LSP runtime (LSP / CG integration)

- Resolve supported release artifact, exact dependency lock, SDK evaluator and Semgrep compatible with host; acquire via existing authorized release and bootstrap paths. Keep Semgrep isolated if dependency conflicts require it. Existing Core convergence owns SDK pin advancement; use existing automated binding/release machinery.
- Reuse the existing LSP install, trust, verification, activation, active-pack, recovery and rollback commands. Confirm current command syntax and schema against target runtime; do not invent CLI operations.
- Configure explicit installation identity, state root and trust via existing LSP storage/lifecycle. Startup checks prove runtime executable, real source evaluator, scanner, pack identity, capabilities/limitations and approved source. Install/refresh only on missing or changed verified artifact identity, using existing convergence/idempotent mechanisms. No network call per edit; local diagnostics should work offline after installation. Avoid per-session reinstall or per-agent duplicate packages where existing installation is shareable safely.
- On invalid, unavailable, retired or incompatible new pack, retain previous known-good valid compatible pack if policy permits; otherwise explicitly degrade to proven baseline/unsupported. Never use a retired pack, report unsupported coverage as PASS, or overwrite the last usable state on failed installation.
- Extend existing readiness evidence only where necessary; make readiness distinguish baseline-only, pack-backed, incomplete/unavailable and externally blocked. No new generic registry, receipt subsystem or authority.

### L3 — Cursor Desktop

- Package the existing extension as a versioned trusted artifact using existing release mechanisms and approved delivery access. Reuse the CG IDE profile and managed extension adapter. Ensure immutable artifact/version/digest identity drives reconcile so stale cached install is not falsely current. Existing managed-key merge respects user/repository-owned settings; preserve other language servers and formatters. Do not require founder to run Cursor manually; route any truly unavailable desktop qualification to an authorized operator/agent and report the exact blocker.
- Resolve `l9CiDebt.server.pythonPath` to the verified locked LSP/SDK environment; verify module startup, stdio/session init, pack state and exact supported document selector. Validate that the configured pack setting reflects actual installed/activated pack; the extension setting alone is not authority.
- Prove diagnostics from the real LSP reach an actual Cursor coding agent and affect behavior (not merely shown to human in Problems). Use Cursor's native lint/diagnostic consumption where supported. If only editor presentation is proven, identify existing delivery mechanism or mark agent consumption blocked; do not invent host API. Native LSP and fallback must not both run for the same diagnostic work.

### L4 — Claude terminal / local

- Reuse CG's canonical plugin desired-state reconciliation, existing marketplace/install paths and bootstrap. Add the minimal native language-server plugin manifest/configuration, resolving the installed executable rather than floating PATH or per-project handwritten scripts. Reuse existing governance plugin/release distribution if capable; otherwise smallest compatible declarative plugin artifact, no additional service. Respect approved private distribution.
- Derived file-extension routing must reflect proven LSP language support. Configure native diagnostic delivery, appropriate bounded startup/shutdown/restart semantics and verified state-root/environment. Never claim code navigation if the CI-focused server does not implement it. Check coexistence with Pyright and other LSPs; do not displace them or duplicate checks they already own.
- Observe a fresh real terminal session opening/editing the known-bad witness, agent-visible diagnostic tied to LSP canonical rule, corrective edit, new-document result and independent verification. Plugin installed/listed or process launched alone is not success.

### L5 — Claude cloud / hosted fallback, and any applicable Cursor headless surface

- Cloud native LSP plugin launch is not supported. Preserve the existing hosted marketplace skip. Reuse CG's registered edit-scoped CI-parity observer and existing `additionalContext` delivery. Use the real LSP engine through a supported existing invocation; inspect current production entry points before adding any. No CLI analysis command was established at inspection. If necessary, add only a minimal LSP-owner headless adapter (or reuse a qualified standard stdio client) that invokes the same verified pack selection, SDK evaluation, canonical diagnostic projection and limitation behavior. CG is transport only.
- Preserve existing bounded timeout, fail-open observer semantics and ADR-0057 retirement of PR/commit/whole-tree parity. No additional global hook; do not resurrect retired Semgrep whole-tree lanes or introduce a new PR gate. Reuse existing observer routing and toolchain installation. If current timeout cannot support evaluation, optimize/select and provide explicit incomplete status; justify any budget change by measured performance (no blanket increase).
- Evaluate only relevant changed content/files and admitted supported languages/rules. Reuse existing scope/freshness selection and cache mechanisms when present. Avoid duplicate invocation for unchanged exact document bytes and same pack/rule/tool configuration. Preserve document revision and diagnostic lineage. Dedupe shared rules from native and fast-file scanner paths, but retain distinct required checks; never remove coverage merely for speed.
- Return concise actionable canonical findings, explicit incompleteness and applicable existing rule IDs to the agent; clear stale results or mark them stale. Do not copy raw source/logs into Memory, State, cloud telemetry or the corpus. Cover existing write/edit tools and inventory shell/other mutation bypasses, routing through existing scoped validation when available. Do not add message hooks, broad file watchers or new commit-gate layers.
- Test actual fresh hosted Claude Code session; for Cursor cloud/headless prove supported native or existing fallback delivery independently, or explicitly name the platform limitation and authorized owner. Never claim desktop evidence establishes cloud activation.

### L6 — Activate the existing feedback leg (LSP / Intelligence)

- Reuse native consent policy and telemetry spool/delivery code, existing approved endpoint and protected auth path. Existing policy is opt-in per installation, client telemetry default is off. The user authorizes this prevention activation, not exposing secrets or bypassing explicit privacy/consent controls. Enable only through admitted policy/consent and secure host identity/secret injection; never put the ingress bearer or signing secret in agent context, repository, debug logs or public package. If hosted secret access unavailable, continue diagnostics, mark feedback blocked and route to owner.
- Deliver attributable real diagnostic/quick-fix/disposition outcomes where actually supported. Claude's native or hosted fallback path may not emit VS Code-specific quick-fix events; identify actual events per surface, do not fabricate them or alter schemas solely to pretend parity. Use existing `telemetry-health`, delivery, ingress, readback, materialization and report mechanism; schedule/drain via existing lifecycle or authorized maintenance mechanism, not network calls for every edit.
- Prove real event has active published pack/rule/version attribution and accepted durable corpus readback. Replay deduplicates, unauthorized/invalid payload does not get accepted, transient faults retry within existing bounded control, telemetry failure never blocks diagnostics. Materialize through existing effectiveness owner; report actual available sample sizes and unknowns, no assumed causal savings.
- Reconcile actual producer compatibility, attribution and report inputs if demonstrably broken at their owning repositories. No new event bus, queue, shadow corpus or Memory integration.

## 4. Cross-surface integration contracts

These are acceptance invariants for the existing contracts, not new schema/authority names.

| Seam | Required behavior |
| --- | --- |
| Intelligence → LSP | Existing signed immutable publication + compatible pack; verify before activation, honor retirement, preserve rollback. No untrusted pack or candidate self-promotion. |
| SDK → LSP | Existing public evaluator, canonical rule/finding, exact analyzed content, applicable coverage, explicit limitations; don't fork semantics or infer coverage. |
| LSP → host | Same canonical diagnosis and lineage; supported native or exclusive fallback transport; bounded latency, stale/cancelled result refused, advisory only. |
| Host → agent | Findings actually enter agent context before publication and lead to independent correction when appropriate; no assumption that the UI display or install equals consumption. |
| Observer → runtime | Existing file-scoped observer; no scanner reimplementation, duplicate native evaluation, full-tree scan, per-message hook or mandatory hosted call. No changes to make pr. |
| LSP → Intelligence | Existing consented privacy-safe delivery, pack/rule attribution, existing bounded spool, durable readback and materialization. |
| Campaign → State/Ledger | Existing campaign/lane evidence refs, owner/claims, dependency scheduler, disposition; no raw corpus, diagnostics ledger duplication or session-level authority. |
| State/Memory | Preserve ownership; no new CI-to-Memory replication, synchronized ledgers or automatic lesson promotion. |

## 5. Qualification matrix (existing machinery, exact subject evidence)

Each applicable witness must record host/surface, target repo and revision, runtime/release/SDK/scanner version, pack id/version/digest and relevant inputs, actual diagnostics with rule identity and limitations, before/after content identity, timing and native verification evidence. Use existing receipt/verification machinery and refer to evidence through campaign State/Ledger. Test fixture results, historical receipts and live current outcomes remain separate.

| ID | Required discriminating witness |
| --- | --- |
| Q01 | Actual production corpus/channel readback and verified eligible published pack; fixture or local-only publication is not a PASS. |
| Q02 | Fresh install of exact verified release / SDK / scanner; dependency mismatch or missing evaluator/scanner reports incomplete, not clean. |
| Q03 | Trusted pack install + activation; corrupted/unsigned/untrusted/retired/incompatible pack rejected; previous known-good retained when valid; rollback/recovery proven. |
| Q04 | Current known-bad applicable fixture triggers canonical pack-backed finding, known-good or repaired equivalent clears it; exact rule/member identity retained. Include baseline-only case separately (no pack must not assert pack-backed prevention). |
| Q05 | Rapid successive edits, duplicate delivery, cancellation and unsupported coverage cannot create stale/false clean results; no repeated native+fallback scan for identical covered content. |
| Q06 | Cursor actual agent session: extension active, agent gets real diagnostic and corrects it before creating PR, then independent verifier sees the corrected revision. |
| Q07 | Claude terminal real session: native LSP starts, diagnostic reaches model, correction independently verified; normal language servers remain operational. |
| Q08 | Hosted Claude actual session: existing observer supplies the equivalent supported diagnostic and agent corrects it; explicit incomplete/timeout; marketplace skip persists; no resurrected PR scan. |
| Q09 | Any applicable Cursor cloud/headless session proven with its supported mechanism, or explicit external blocker/owner. No inferred parity. |
| Q10 | New/fresh sessions converge automatically without manual per-session setup; repeat bootstrap does not reinstall unchanged runtime/pack or duplicate hook; isolation/no cross-worktree contamination. |
| Q11 | Real authorized telemetry event tied to actual published pack/rule, accepted and durably read back; duplicate replay idempotent; invalid auth/non-consent refused; privacy boundary; outage does not block diagnostics. |
| Q12 | Existing materialization/report verifies actual effect observation with correct denominator/limitations. Thresholds not weakened; insufficient evidence stays insufficient. |
| Q13 | Performance regression measured on comparable edited-file workloads with/without prevention, including latency and work avoided only where independently established. No whole-tree or duplicate executions, repeated network hydration, or extra work in make pr. Retain all distinct required checks. |
| Q14 | Existing CI, Harness/Assurance/conformance where applicable independently verify exact current revisions and affected interfaces; exercise supported negative controls. No self-verification closure based solely on a green builder test or config existence. |
| Q15 | No unintended mutations or regression in State, Memory, governance law, PR path, existing CI binding, plugin/IDE ownership, signing and consent boundaries. |

For each relevant in-scope supported host: demonstrate an agent makes a known mistake in an isolated fixture branch, **receives the diagnostic before PR**, corrects it without CTO instructions, re-evaluates fresh content, and independently proves the correction; do not fabricate a production incident. Use real production pack for production activation witness; distinguish baseline and fixture evidence. If pack lacks a genuinely applicable rule, use another eligible published rule, or mark the pack-specific witness blocked. Do not alter candidate admission to force a demonstration.

## 6. Execution/change control

- Read and obey current Foundation/admitted governance, applicable owner rules and claim/merge/release authorization. Begin with reconciliation; CTO executes and integrates, not invents policy, expands strategic scope or self-authorizes protected changes.
- Primary writable owners as authorized: l9-ci-debt-lsp, Cursor-Governance, l9-ci-debt-intelligence. SDK/Core and other constellation owners only for a demonstrated blocking obligation through existing bindings and owner routing; no sweeping refactor. Use automated pin convergence, existing release workflows and existing deployment receipts. Do not hand-advance consumer pins or bypass verification.
- Reuse prior qualified components, existing deployment/security procedures, merge authorization and independent verification. No changes to `make pr`, no new enforcement policy, no new campaigns unless founder explicitly authorizes a separate need. No new signers, secrets or authority without governing authorization.
- No mandatory hosted calls per message or edit, global scans, fake feedback or parallel learning systems. Feedback is optional by consent and availability; diagnostics remain local/advisory, independent CI remains authoritative. Prefer existing low-latency code paths and existing toolchain. Minimal owner-side adapter only if the observed functionality cannot be delivered through existing machinery.
- Admit each actual finding as fixed, proven already satisfied, invalid with evidence, or explicitly blocked with owner, smallest unblocker and consequence. Keep tested versus operational distinct. Do not stop after a build or merge. Release and deploy only through existing authorized machinery and demonstrate fresh-session end-to-end behavior on each feasible surface.
- Report at existing campaign check-ins. Use State/Ledger for current work and links; original artifacts remain with their evidence owners. Do not turn State or Graphiti into CI telemetry storage.

## 7. CTO completion report

Return a single decision-ready matrix of every work package and qualification ID:

- status, exact source/release/deployment identity and native evidence link;
- delivered prevention path for each actual surface, observed agent-visible behavior;
- production pack/active channel, verified installation, qualified coverage/limitations;
- feedback delivery/readback/materialization status, consent/authorization and attribution;
- measured runtime overhead, failures corrected before PR, actual missing/effective coverage, and what cannot yet be causally measured;
- any externally blocked item, owner, minimal unblocker, and effect on production claim;
- existing claims, PRs/merges/releases and State campaign/lane dispositions.

**Completion:** one verified canonical prevention engine, supported target surfaces provisioned automatically, autonomous agent correction witnessed before publication, and real authorized feedback read back and evaluated. Where a platform/production pack/authorization externally blocks qualification, report blocked rather than fabricate closure. No duplicate CI or Memory pipeline. No new framework. No loose ends.

**Final instruction to CTO:** Finish and use the prevention system we already built. Do not rebuild it.
