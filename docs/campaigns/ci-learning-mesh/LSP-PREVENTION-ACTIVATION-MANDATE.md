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
