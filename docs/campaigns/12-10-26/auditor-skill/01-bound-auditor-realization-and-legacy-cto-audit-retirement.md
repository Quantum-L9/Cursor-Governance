# **PR scope: Bound Auditor realization and legacy CTO audit retirement**

**Repository:** [Quantum-L9/Cursor-Governance](https://github.com/Quantum-L9/Cursor-Governance?utm_source=chatgpt.com)

**Proposed title:**

`feat(auditor): realize canonical bound PR audit agent and retire legacy CTO audit workflow`

**Upstream dependency:** The Semantic Foundation convergence and Auditor adoption campaign in `Quantum-L9/.github`.

## **1. Objective and definition of DONE**

Replace the existing CTO Auditor implementation with a first-class Claude Code agent whose auditing intelligence, methodology, evidence generation and verification-contribution lifecycle are owned entirely by the canonical, projection-bound `l9-pr-audit` skill.

**DONE means a CTO can launch an Auditor using the normal agent commissioning machinery, assign implementation PRs, receive independently authored verification PRs and consume valid revision-bound verdicts—with the legacy Auditor workflow completely retired.**

Not a new optional workflow. Not an additional mode beside the old workflow. A complete replacement.

Current architecture

CTO protocol

Embedded auditing procedure

Auditor modifies builder PR

Verdict comment

Target architecture

CTO commissions agent

Standard bootstrap + /auditor

Bound PR Audit skill

Verification PR + verified verdict

CTO orchestrates. Auditor owns verification. Coding Agent owns implementation.

## **2. Confirmed current repository obstacles**

The current source confirms that this requires more than changing the launch prompt alone.

| Existing component                  | Current obstacle                                                                    |
| ----------------------------------- | ----------------------------------------------------------------------------------- |
| `commands/auditor.md`               | Binds legacy projections and explicitly does not invoke a skill                     |
| `governance/auditor-mode/MODE.yaml` | Declares no skill dependency                                                        |
| `l9-pr-audit/SKILL.md`              | Prohibits repository mutation and publication across its present execution boundary |
| `CANONICAL_AUTHORITY_BINDING.yaml`  | Selects the legacy `pr-audit@1` projection                                          |
| `cto-mode/MODE.yaml`                | Requires failing tests to be committed to the producer's PR                         |
| CTO patch route                     | Transfers Auditor commits through `format-patch` and `git am`                       |
| Auditor launch prompt               | Explicitly denies publication authority                                             |

These are active architectural constraints, not merely documentation problems.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub+5



Your intuition about the CTO is correct: **after the supporting architecture is complete, the primary CTO launch change should be delegation to the bound skill.** The remaining CTO changes should predominantly remove superseded instructions and reconcile its existing integration machinery.

## **3. Target ownership boundaries**

This PR should converge the existing components rather than create another set of agents, commands or governance layers.

| Component                      | Final responsibility                                                       |
| ------------------------------ | -------------------------------------------------------------------------- |
| Semantic Foundation            | Canonical audit law, domains, contracts, patterns and derivation semantics |
| Shared projection verifier     | Admission, provenance, compatibility and currency verification             |
| `/auditor`                     | Session-bound activation of Auditor execution semantics                    |
| `l9-pr-audit`                  | All audit intelligence and the complete Auditor execution lifecycle        |
| Standard Claude Code bootstrap | Provisioning, repository attachment and session initialization             |
| Standard publication machinery | Auditor-owned verification PR publication                                  |
| Coding Agent                   | Remediation of product implementation                                      |
| CTO                            | Commissioning, assignment, coordination and authorized integration         |

The distinction between operating mode and skill is important.

`/auditor` establishes the governing semantic environment. The PR Audit skill performs the work within that environment.

Neither activation nor skill invocation independently grants publication authority.

# **4. Workstream A — Consume the completed Semantic Foundation**

**Objective:** Bring the Auditor onto the same canonical consumption architecture as GAR and Coding Agent.

### **A1. Rebind Auditor execution**

Update the existing artifacts:

- `governance/authority-bindings/auditor-execution.yaml`
- `generated/governance/auditor_execution/`
- `governance/auditor-mode/MODE.yaml`
- `ops/autonomy/auditor_mode.py`
- `commands/auditor.md`

Bind the officially admitted successor of `l9.projection/auditor-execution@2` delivered by the upstream campaign.

Consume producer-generated artifacts, exact profile coordinates, schemas, locks, receipts and admission evidence.

The existing Auditor mode already shares the Coding Agent's consumer verifier. It even documents a previously corrected false-green condition in which the Auditor binding was incorrectly verified against the Coding Agent's profile. Preserve that regression protection.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



### **A2. Migrate PR Audit to canonical domain consumption**

Replace the active legacy `pr-audit@1` knowledge binding with the admitted PR Audit domain-consumer binding produced upstream.

Architecture

Contracts & conformance

Governance

Evidence & provenance

Capabilities & dependencies

Identity & attribution

**Shared canonical binding verifier**

Exact admitted coordinates and verified composition

**l9-pr-audit**

Canonical audit intelligence

Load Signals and Strategic Value conditionally according to the admitted binding.

The existing `verify_canonical_authority.py` deliberately delegates bundle verification to Coding Agent's shared verifier while retaining only audit-specific binding and citation behavior. Extend that architecture rather than implementing another verifier.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



**Acceptance gate:** Both standalone deep audit and CTO-commissioned audit consume verified global authority. The CTO profile additionally requires an active, correctly commissioned Auditor session.

Candidate, stale, missing, conflicting or incorrectly composed authority blocks execution. No legacy fallback.

# **5. Workstream B — Finish the PR Audit skill as a complete agent**

The existing `swarm-auditor` profile is the correct starting point.

It already performs deterministic census, closure analysis, mutation probes and five beyond-CI verification concerns. However, it currently produces an evidence bundle rather than owning the complete audit verdict and contribution lifecycle.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+2



Extend it rather than replace it.

### **B1. Semantic intelligence activation**

The skill must actively apply the newly bound domains, not simply load additional YAML into context.

| Bound intelligence                   | Required audit behavior                                              |
| ------------------------------------ | -------------------------------------------------------------------- |
| Architecture patterns                | Identify applicable patterns and attempt to falsify their guarantees |
| Contract and invariant law           | Seed and disposition material correctness obligations                |
| Law-to-fixture derivation            | Derive independent behavioral criteria                               |
| Pattern-to-port derivation           | Derive structural and boundary criteria                              |
| Semantic dependency model            | Verify affected downstream closure                                   |
| Receipt semantics                    | Verify evidence, identity and currentness                            |
| Authority model                      | Detect unauthorized scope or semantic changes                        |
| Capability and composition semantics | Verify end-to-end realization and cross-PR interactions              |

Reuse the existing deterministic obligation ledger as the organizing mechanism.

Do not create six independent audit engines merely because six domains are bound.

### **B2. Complete the skill's execution lifecycle**

1

**Bind**

Commission, exact revision, scope and canonical authority.

2

**Discover**

Deterministic census and governing repository-local law.

3

**Falsify**

Independent judgment, counterexamples and applicable probes.

4

**Realize**

Auditor-owned executable correctness criteria.

5

**Publish**

Standard PR lifecycle, targeting the producer branch.

6

**Verify**

Remediation, criterion integrity and combined behavior.

7

**Conclude**

Validated verdict and evidence returned to the CTO.

Preserve the read-only nature of the deterministic assessment machinery.

The current `swarm_audit.py` deliberately performs no GitHub mutation and confines its writes to an output directory. Keep that property. Add the authorized contribution realization and publication stages at the skill lifecycle level, not inside the census engine.

### **B3. Preserve standalone audit behavior**

The existing `deep-audit` profile remains available for ordinary read-only PR audits and remediation handoffs.

| Behavior                      | Deep audit                     | CTO Auditor                              |
| ----------------------------- | ------------------------------ | ---------------------------------------- |
| Canonical domain binding      | Required                       | Required                                 |
| Registered Auditor commission | Not required                   | Required                                 |
| Read-only assessment          | Yes                            | Yes                                      |
| Independent semantic lanes    | Existing topology              | Registered Auditor owns judgment         |
| Verification contribution PR  | No                             | When findings require one and authorized |
| Output                        | Audit and remediation contract | Evidence, verification PR and verdict    |

Preserve the operator's existing authorization for read-only evidence helpers. They can gather evidence, but cannot independently issue the commissioned Auditor's verdict or mutate repository state.

# **6. Workstream C — Normalize the Auditor's PR lifecycle**

**This is the most important operational change in the PR.**

The Auditor must bootstrap exactly as every other Claude Code agent does and use the same sanctioned publication machinery.

No bespoke bootstrap, manual patch transfer, direct commits to another agent's branch or test payloads in PR descriptions.

## **C1. Native stacked verification PR**

The Auditor's PR contains the committed correctness criteria. Its description explains the findings and their governing requirements, and links durable audit evidence.

The implementation PR is not used as storage for audit findings, test source code or patch payloads.

An audit with no confirmed findings does not need an empty verification PR.

## **C2. Standard publication**

The existing Coding Agent workflow uses the sanctioned publication path:

```
PR_REMEDIATE=0 make pr
```

or its existing `l9 pr` equivalent.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://github.com\&sz=32)

GitHub



Extend the standard publication contract to accommodate the Auditor's narrowly authorized contribution type:

| Permission                        | Auditor                      |
| --------------------------------- | ---------------------------- |
| Create own verification branch    | Authorized within assignment |
| Author correctness criteria       | Authorized                   |
| Publish own stacked PR            | Authorized within commission |
| Update own verification PR        | Authorized                   |
| Directly push to builder branch   | Denied                       |
| Change product implementation     | Denied                       |
| Change verification enforcement   | Denied                       |
| Merge or approve own contribution | Denied                       |
| Expand its own assignment         | Denied                       |

Use the existing role, commission, assignment and publication-evidence machinery.

Do not solve the publication prohibition by granting the Auditor unrestricted Coding Agent permissions. Nor should the Auditor need to activate Coding Agent mode to publish tests.

## **C3. Resolve the intentionally red PR problem**

A confirmed finding should produce a test that demonstrably fails against the defective implementation.

Therefore, the standard lifecycle must distinguish **publication of a failing correctness criterion** from **readiness for integration**.

| State                                               | Meaning                          |
| --------------------------------------------------- | -------------------------------- |
| Verification PR published, test red                 | Defect independently reproduced  |
| Builder implementation corrected                    | Remediation candidate            |
| Combined tree passes                                | Remediation evidence established |
| Verification PR integrated through authorized route | Criteria preserved               |
| Final implementation head independently verified    | Eligible for accepted verdict    |

The intentionally failing verification PR must be publishable through the normal path, but never merge-ready while red.

If the existing publication gate conflates publication with readiness, correct that distinction at its canonical owner. Permit only the evidenced verification-contribution case; unrelated validation failures remain blockers.

No skipped tests. No `xfail` workaround. No disabled CI. No raw GitHub publication bypass.

## **C4. Protect criteria through remediation**

Preserve and strengthen the existing Auditor authorship protection.

`session_role.py` already identifies Auditor-authored test paths through registered session provenance and commit trailers.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



Extend its enforcement across separate branches and PRs.

The Coding Agent must be able to execute the independent criteria against its implementation without editing or importing them into its owned branch outside the authorized integration path.

The Auditor must be able to refresh its verification branch as the implementation evolves, without losing the original failing witness or silently weakening the criteria.

Use existing sanctioned integration mechanisms to combine the contribution. Any required independent review of the Auditor's own contribution must be performed by an eligible reviewer, not by the Auditor approving itself.

# **7. Workstream D — Make verdicts a verified output of the skill**

The current architecture has two disconnected pieces:

- `swarm_audit.py` produces the deterministic audit evidence.
- `audit_verdict.py` parses the Auditor's verdict comment.

The existing swarm audit schema explicitly does not establish readiness or convergence. The verdict parser separately accepts finding declarations, test hashes, composition obligations and CI claims.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub+1



Connect these through the existing evidence and verdict mechanisms.

### **D1. Required verdict evidence**

| Evidence                  | Verification requirement                                      |
| ------------------------- | ------------------------------------------------------------- |
| Auditor commission        | Independently established session and assignment              |
| Skill execution           | Required census and verification artifacts exist and validate |
| Canonical authority       | Exact admitted binding and bundle digests                     |
| Audited subject           | Repository, PR, base, head and applicable combined revision   |
| Obligation closure        | All material required obligations dispositioned               |
| Findings                  | Governing requirement and discriminating evidence             |
| Verification contribution | Auditor PR, commit and criterion identities                   |
| Negative witness          | Criterion demonstrably failed on defective subject            |
| Positive witness          | Corrected candidate satisfies unchanged criterion             |
| Preservation              | Criteria remain present, active and unweakened                |

Use the existing L9 receipt semantics and trusted evidence surfaces. Do not build a parallel attestation platform.

**A self-reported claim that the skill ran is not proof that it ran.**

### **D2. Retain the existing verdict transport**

The existing `AUDIT PASS|FAIL` interface can remain as the CTO-facing transport.

Conceptually:

```
AUDIT FAIL Quantum-L9/repo#101@<sha>
Verification PR: Quantum-L9/repo#102
Audit evidence: <verified evidence reference>
```

The exact grammar should remain owned by `audit_verdict.py`.

This is a compact notification pointing to verified evidence, not a second location for maintaining findings.

### **D3. Reconcile integration policy**

Update `merge_policy.py` to consume the verified skill output.

It already independently verifies live CI and checks Auditor-contributed test hashes, collection paths and skip conditions. Retain those protections.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://raw.githubusercontent.com\&sz=32)

GitHub



The new requirements are:

- No accepted verdict without verified bound-skill evidence.
- No acceptance while required audit obligations remain Unknown.
- No acceptance when required correctness criteria are absent or weakened.
- No acceptance of a verdict for a different subject.
- No automatic pure-merge verdict carry-forward unless explicitly permitted by the admitted independent-audit law.

Preserve the distinction between audit correctness and integration readiness. The Auditor should start work alongside CI, not wait for CI to finish before examining the candidate.

# **8. Workstream E — Slim down the CTO and retire the legacy workflow**

This should be the last implementation stage.

Once the Auditor skill is complete, the CTO should no longer contain its auditing methodology.

### **E1. Replace the launch prompt**

Retain the existing canonical launch renderer, role registration, commission attestation, reporting transport and assignment mechanism.

Replace the embedded audit instructions with something conceptually this small:

ROLE: Independent Auditor commissioned by CTO session {cto_session}.

Complete the standard L9 Claude Code agent bootstrap, register and verify your commission, activate /auditor, and invoke l9-pr-audit using its swarm-auditor profile.

Execute every CTO audit assignment exclusively through the bound skill. The skill owns the assessment, correctness criteria, verification contribution PR lifecycle, remediation verification and verdict generation.

Own your verification PRs through the sanctioned publication lifecycle. Never modify producer-owned branches or product implementation. Never approve or merge your own contributions.

Report through the existing CTO status, question and blocker protocol. Accept further work only through authorized CTO assignments.

The skill becomes the single owner of audit execution procedure.

### **E2. Delete superseded behavior**

| Legacy behavior                              | Disposition                                       |
| -------------------------------------------- | ------------------------------------------------- |
| `one_pr_per_lane` shared-branch exception    | Remove; preserve one implementation PR per lane   |
| `auditor_patch_route`                        | Retire                                            |
| `AUD-PATCH-ROUTE` transfer protocol          | Retire                                            |
| Auditor direct pushes to producer branch     | Prohibit                                          |
| `format-patch` / `git am` Auditor handoffs   | Retire                                            |
| Auditor publication prohibition              | Replace with scoped publication authority         |
| PR-body findings and test payloads           | Retire                                            |
| Embedded CTO audit methodology               | Remove                                            |
| Duplicated verdict construction instructions | Move to skill-owned lifecycle and existing parser |
| Legacy projection fallback                   | Prohibit                                          |
| Historical evidence and prior verdicts       | Preserve as historical records                    |

Perform a repository-wide supersession census. The existing instructions are distributed across the CTO operating protocol, builder prompt, Auditor prompt, role enforcement, campaign tracking and shared coordinator rules.

Do not leave contradictory instructions active and rely on another superseding paragraph to fix them.

### **E3. Preserve legitimate CTO orchestration**

The CTO retains:

- Auditor commissioning and assignment.
- Campaign PR discovery and new-head relay.
- Coordination of Coding Agent remediation.
- Combined cross-repository evidence responsibilities.
- Integration authorization and execution.
- Liveness, blocker resolution and campaign completion.

Both `/lcto` and `/lcto-pec` must use the same new Auditor lifecycle wherever they share the coordinator.

### **E4. Cutover existing campaigns**

For any in-flight legacy audits, preserve their historical evidence and explicitly disposition outstanding findings.

At cutover, rebind and re-audit current subjects where necessary. Do not discard previously established failing criteria or silently grandfather unverified verdicts.

There must be one active Auditor workflow after cutover—not a permanent compatibility flag selecting between old and new.

# **9. Concrete PR change surface**

These are the principal existing ownership surfaces. The implementation agent should confirm their exact dependents from a fresh checkout before finalizing the file-level scope.

| Component                                       | Change                                                    |
| ----------------------------------------------- | --------------------------------------------------------- |
| `skills/l9-pr-audit/SKILL.md`                   | Complete specialist agent lifecycle                       |
| `references/swarm-auditor-profile.md`           | Canonical CTO Auditor execution profile                   |
| `integrations/CANONICAL_AUTHORITY_BINDING.yaml` | Admitted domain-consumer binding                          |
| `scripts/verify_canonical_authority.py`         | Consume shared domain verification                        |
| `scripts/swarm_audit.py`                        | Bind evidence and complete required judgment dispositions |
| `schemas/swarm-audit.schema.json`               | Version evidence contract as necessary                    |
| `governance/authority-bindings/`                | Update exact Auditor authority coordinates                |
| `generated/governance/`                         | Producer-generated projection bundles                     |
| `commands/auditor.md`                           | Mode activation and skill integration                     |
| `governance/auditor-mode/MODE.yaml`             | Active binding contract                                   |
| `ops/autonomy/auditor_mode.py`                  | Shared verification and activation                        |
| `ops/autonomy/session_role.py`                  | Scoped contribution ownership                             |
| Existing publication and binding gates          | Authorize Auditor's own PR; deny producer mutation        |
| `ops/autonomy/audit_verdict.py`                 | Verified skill verdict consumption                        |
| `ops/autonomy/merge_policy.py`                  | Currentness and criterion integrity                       |
| `governance/cto-mode/MODE.yaml`                 | Thin launch prompt; legacy retirement                     |
| CTO campaign and launch machinery               | Track verification PR relationships                       |
| Existing tests and CI workflows                 | End-to-end positive and negative controls                 |

Prefer deletion and consolidation over introducing new files. Generate derived artifacts using their existing producers.

# **10. Mandatory end-to-end acceptance campaign**

Unit tests alone are insufficient.

**DONE must be demonstrated through a real CTO-managed agent lifecycle**, using an authorized disposable repository or fixture campaign with actual GitHub publication and CI.

1

**Launch**

CTO commissions a normal Claude Code Auditor session.

2

**Bind**

Auditor activates /auditor and verifies the admitted domain binding.

3

**Detect**

Auditor independently discovers a planted implementation defect.

4

**Publish**

Auditor creates its own stacked PR through the standard publication path.

5

**Discriminate**

The committed criterion demonstrably fails against the defective implementation.

6

**Remediate**

Coding Agent repairs implementation on its own branch.

7

**Verify**

Auditor proves unchanged criteria pass against the corrected candidate.

8

**Integrate**

Authorized integration preserves verification contributions.

9

**Accept**

Current implementation revision receives a verified skill-produced verdict.

The evidence must include real revision identities, session identities, PR URLs, CI outcomes, projection verification receipts and criterion hashes.

### **Negative-control matrix**

| Attempted bypass                                     | Required result                                         |
| ---------------------------------------------------- | ------------------------------------------------------- |
| CTO launches Auditor without valid commission        | Blocked                                                 |
| Auditor uses legacy or unadmitted projection         | Blocked                                                 |
| Auditor skips skill and manually produces PASS       | Rejected                                                |
| Auditor pushes directly to builder branch            | Rejected                                                |
| Auditor changes product implementation               | Rejected                                                |
| Auditor publishes outside assigned scope             | Rejected                                                |
| Builder alters Auditor criterion                     | Rejected                                                |
| Builder disables criterion collection                | Rejected                                                |
| Auditor publishes an evidenced failing criterion     | Publication allowed; integration blocked                |
| Auditor publishes with unrelated validation failures | Blocked                                                 |
| Auditor approves or merges own contribution          | Rejected                                                |
| Stale verdict presented at new revision              | Rejected                                                |
| Required composition evidence missing                | Acceptance blocked                                      |
| Legacy patch-transfer route attempted                | Rejected                                                |
| Standalone deep-audit run                            | Remains functional and read-only                        |
| Clean implementation with no findings                | Valid acceptance without an unnecessary verification PR |

This is the discriminating proof that the new Auditor is actually replacing the old one.

# **11. Final CTO delegation prompt**

This is the bounded scope I would hand directly to the Cursor-Governance CTO.

# Cursor-Governance — Canonical Bound Auditor Cutover

Repository: Quantum-L9/Cursor-Governance

## Objective

Replace the current CTO Auditor workflow with a first-class, projection-bound l9-pr-audit agent using the completed and officially admitted Semantic Foundation domain architecture.

DONE = the CTO can commission and use the new Auditor through the standard Claude Code agent lifecycle, the Auditor owns and publishes its verification contributions as stacked PRs, and the legacy Auditor workflow is retired.

## Required execution

### 1. Canonical authority integration

Consume the officially admitted Auditor execution projection and PR Audit domain-consumer binding delivered by the complementary Quantum-L9/.github campaign.

Reuse the existing canonical compiler-produced bundles, shared verification machinery, admission resolution, schema verification and trusted replay.

Do not reconstruct upstream semantics or introduce another projection or binding mechanism. Activation is blocked until all required upstream artifacts are admitted, compatible, current and downstream-usable.

### 2. Complete the PR Audit skill

Extend the existing swarm-auditor profile to own the complete independent auditing lifecycle: authority resolution, deterministic census, semantic obligation closure, adversarial verification, correctness-criterion realization, publication, remediation verification and verdict generation.

Actively use the bound architecture, conformance, governance, evidence, dependency and identity semantics, including applicable law-to-fixture and pattern-to-port derivations.

Preserve standalone deep-audit behavior and the read-only assessment machinery. The authorized verification-contribution phase is separate from assessment.

The registered Auditor retains responsibility for independent judgment. Authorized read-only helpers supply evidence only.

### 3. Normalize Auditor agent lifecycle

Use the same Setup, SessionStart, repository provisioning, role registration, commissioning, assignment and sanctioned publication machinery used by existing Claude Code agents.

The Auditor owns an independent branch and opens its own verification PR targeting the implementation branch under audit.

Confirmed findings must produce independently justified executable criteria that fail against the defective revision. The verification PR carries the committed criteria and corresponding finding evidence.

Do not use producer PR bodies, transcript patches, format-patch, git am or direct pushes to producer-owned branches as the audit contribution mechanism.

An intentionally failing criterion may be published through the sanctioned path but cannot be integrated while red. Preserve all unrelated validation, ownership, authorization and integration protections.

The Coding Agent owns implementation remediation. It must not weaken Auditor-authored criteria. The Auditor must never modify product implementation or approve or merge its own contributions.

### 4. Close verified verdict consumption

Connect the existing swarm audit evidence, canonical binding verification, commission identity, finding and criterion evidence, and exact subject coordinates to the existing verdict and merge-policy machinery.

The CTO must consume a verified skill-produced verdict, not a self-reported PASS or prose-only audit conclusion.

Preserve independent checks of CI, criterion identity, test collection, scope, currentness and composition.

### 5. Slim CTO and retire legacy workflow

Replace the existing Auditor launch methodology with standard agent commissioning, /auditor activation and explicit l9-pr-audit swarm-auditor invocation.

Move all audit execution procedure to the bound skill.

Remove the shared-branch Auditor exception, patch-transfer route, conflicting publication prohibition, duplicated audit instructions and every active dependent of the superseded workflow.

Reconcile both /lcto and /lcto-pec coordinator consumers. Preserve CTO orchestration, liveness, assignment, campaign proof and authorized integration responsibilities.

Explicitly disposition in-flight legacy audits. Preserve historical evidence but do not retain a selectable legacy workflow.

### 6. Validate real downstream usability

Execute the existing skill validation, projection verification, regression, role-enforcement, publication and merge-policy suites.

Demonstrate a real end-to-end CTO campaign in an authorized fixture repository:

- Valid Auditor commission and canonical binding.
- Independent detection of a planted defect.
- Auditor-owned stacked verification PR.
- Executable criterion fails on the defective revision.
- Coding Agent fixes implementation without changing the criterion.
- Combined candidate passes.
- Authorized integration preserves the criterion.
- Current subject receives a verified accepted verdict.

Run negative controls for stale authority, missing skill evidence, false PASS, unauthorized publication, producer-branch mutation, criterion weakening, stale verdicts, self-approval and legacy workflow invocation.

## Constraints

- No new Auditor skill.
- No new bootstrap.
- No competing compiler, binding verifier or publication engine.
- No duplicated CTO auditing intelligence.
- No broadening of authority through role registration or mode activation.
- No verification-gate weakening.
- No merge, deployment or semantic admission outside existing authorization.
- No legacy fallback.

## Required completion evidence

Return exact repository revisions, validation results, binding receipts, live verification PR evidence, end-to-end campaign evidence, and a supersession census proving the legacy workflow is no longer reachable.

The PR is not DONE merely because the skill is updated, tests pass locally, or /auditor activates.

DONE requires the new bound Auditor to be usable by the CTO through its normal agent lifecycle, with the legacy Auditor workflow fully retired.

# **12. Definition of done**

### **Auditor cutover acceptance**

0 / 15

Upstream semantic subject admitted and downstream-usable

Auditor execution projection rebound

PR Audit domain-consumer binding verified

Complete swarm-auditor lifecycle implemented

Standard Claude Code bootstrap preserved

Auditor-owned stacked PR published through standard path

Failing criteria reproduced independently

Coding Agent remediation preserves criteria

Verified skill verdict consumed by CTO

Negative controls reject unauthorized behavior

Standalone deep audit preserved

CTO launch prompt simplified

Both CTO modes reconciled

Legacy patch and shared-branch workflow unreachable

Real end-to-end CTO campaign demonstrated

## **13. What I would explicitly leave out**

Defer differential audit caching, organizational intelligence harvesting, audit telemetry, strategic scoring and any new global receipt family unless the current lifecycle demonstrably requires one.

Those are future leverage multipliers. They are not necessary for replacing the current Auditor.

The success of this complementary PR should be measured primarily by **how much legacy machinery becomes unnecessary**, not by how much new machinery is introduced.

**Semantic Foundation**

Shared canonical intelligence

**GAR**

Architect

**Coding Agent**

Implement

**Auditor**

Verify

**CTO**

Orchestrate specialist agents

Two complementary repository campaigns. Three first-class specialist capabilities. One canonical semantic foundation.

**The CTO gets thinner, the Auditor gets substantially more intelligent, and every confirmed defect becomes an independently owned verification contribution.**

*Verification boundary:* I refreshed the accessible Cursor-Governance sources, including the current mode, skill, bindings, launch prompt, role registration and verdict enforcement. The installed GAR skill loader was unavailable, and I could not execute repository tests, resolve a revision-frozen checkout or exercise the live publication pipeline. The scoped authorization for intentionally red verification PR publication and the exact durable evidence transport require validation during implementation. No PR has been created or repository modified.
