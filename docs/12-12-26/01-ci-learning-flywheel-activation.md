## **Bottom Line**

Three separate activation tasks. **The CI learning loop needs real SDK findings connected to verified remediation evidence; Harness and Assurance need producer-consumer contract reconciliation; and Odoo should become the first real commercial dogfooding environment for CEG, EIE and Gate.**

One important correction: **Gate v1.2.1 did not deploy through its original release workflow.** That does not necessarily mean an earlier Gate version isn't already serving production.

## **1. CI learning flywheel: exactly what to activate**

I found something more valuable than the previous briefing indicated: **the SDK is already emitting genuine finding bundles, and the Intelligence repository already contains a prepared production corpus-enrichment procedure.**

We do not need to build either capability.

### **What already exists**

1. **CI Core + SDK** — scans, normalizes, validates and uploads canonical finding bundles.

   Implemented and demonstrated
2. **Debt Intelligence** — ingests SDK bundles, redacts identities and attributes verified historical repairs to canonical rules.

   Implemented
3. **Existing production corpus** — receives learning evidence.

   Actual ingestion and readback require verification
4. **Candidate compiler** — produces executable references to existing SDK rules.

   Locally demonstrated
5. **Signed defense pack → LSP → agent** — delivers preventive diagnostics during editing.

   Local witness exists; production publication unverified

The [December 9 corpus-enrichment campaign](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/docs/campaigns/ci-fr01/lanes/CORPUS-ENRICHMENT.md?utm_source=chatgpt.com) already collected:

Genuine SDK bundles

# **85**

All artifact digests verified

Static findings

# **1,506**

Distinct repository revisions

# **52**

Findings selected for ingestion

# **1,114**

After revision-level deduplication

These are historical verified collection results, not proof that the records subsequently entered the production corpus.

### **Exact activation sequence**

| Step | Owner                   | Required action                                                                                                             |
| ---- | ----------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| 1    | Intelligence / C1       | Inspect the actual production corpus and reconcile previous ingestion receipts. Do not re-ingest already recorded evidence. |
| 2    | CI Core                 | Supply existing nightly `finding-bundle.json` artifacts, including artifact digest, scanned revision and SDK revision.      |
| 3    | Intelligence            | Use the existing `ingest-sdk-finding-bundle` command and production pseudonym keys.                                         |
| 4    | Intelligence            | Use the historical bundle-pair attribution mechanism to associate actual repairs with canonical rule IDs.                   |
| 5    | Resolver / Intelligence | Capture real remediation outcomes and actual effort measurements where available.                                           |
| 6    | Intelligence            | Build and verify the existing snapshot, analytics and candidate compilation.                                                |
| 7    | Intelligence / LSP      | Publish an eligible experimental signed defense pack and activate it through existing LSP mechanisms.                       |
| 8    | CG / CI                 | Demonstrate that an agent encounters and corrects a known defect before publishing a PR.                                    |

The precise existing ingestion surfaces are:

- [Core's canonical finding emitter and artifact uploader](https://github.com/Quantum-L9/l9-ci-core/blob/574fe984f5151c639ffe63aa375b347d5230b446/.github/workflows/analyze-semgrep.yml?utm_source=chatgpt.com#L298-L438)
- [Intelligence's SDK ingestion adapter](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/src/l9_debt_intelligence/ingestion/sdk_finding_bundle.py?utm_source=chatgpt.com)
- [Existing C1 corpus-enrichment procedure](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/docs/campaigns/ci-fr01/lanes/CORPUS-ENRICHMENT.c1-write.sh?utm_source=chatgpt.com)
- [Canonical historical repair attribution implementation](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/src/l9_debt_intelligence/historical/bundle_attribution.py?utm_source=chatgpt.com)

The existing C1 procedure requires protected-host authorization and single-writer discipline. The agent must verify the currently deployed version before invoking it.

### **What constitutes sufficient corrective evidence?**

The historical attribution implementation already answers this precisely.

For each repaired PR, obtain:

1. The SDK finding bundle for the merge commit's first parent.
2. The SDK finding bundle for the merge commit.
3. The canonical rule ID reported by the SDK.
4. The change in actual finding counts, rather than merely a disappeared line-based fingerprint.
5. The PR head's validation outcome.
6. Actual remediation effort, where reliably measured.

This prevents the system from mistaking a moved line of code, a deleted file or an unrelated green check for a verified repair.

### **Start with broad exception handling**

`L9-PYTHON-BROAD-EXCEPT`

This is currently the only canonical rule explicitly supported by Intelligence's existing executable-reference mapping.

[Current SDK rule reference mapping](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/src/l9_debt_intelligence/compilation/regression.py?utm_source=chatgpt.com#L155)

Today's [CG #2066](https://github.com/Quantum-L9/Cursor-Governance/pull/2066?utm_source=chatgpt.com) is a natural corrective-evidence candidate once independently accepted.

The existing [learned-rule end-to-end witness](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/docs/campaigns/ci-fr01/lanes/LEARNED-RULE-E2E.md?utm_source=chatgpt.com) already demonstrated an executable candidate, local experimental pack signing, LSP installation and actual diagnostic publication over the editor protocol.

**The machinery works locally. The missing milestone is real production evidence flowing through it.**

### **Why the candidate score matters**

The compiler already uses five components.

Recurrence

**30%**

False-positive safety

**20%**

Scope breadth

**20%**

Repair success

**15%**

Observed effort

**15%**

Compilation threshold

**3.0 / 5**

Promotion eligibility threshold

**4.0 / 5**

[Actual scoring implementation](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/src/l9_debt_intelligence/compilation/scoring.py?utm_source=chatgpt.com)

Do not lower thresholds to force a successful demonstration.

There is an additional structural gap: the December 9 [effectiveness investigation](https://github.com/Quantum-L9/l9-ci-debt-intelligence/blob/1c71bb33aecd859f7237ec3017f4d73c2ebbadaf/docs/evidence/INT-OUTCOME-BE-2026-12-09.md?utm_source=chatgpt.com) found that Resolver feedback lacked canonical rule attribution, and that the OutcomeStore was not consumed by the candidate scorer. Historical bundle-pair attribution now exists, so use that path first. Recheck those other gaps before commissioning any further integration.

**My CTO directive would be: finish the existing&#x20;**`CORPUS-ENRICHMENT`**&#x20;and&#x20;**`LEARNED-RULE-E2E`**&#x20;lanes against production evidence. No new compiler, taxonomy, scoring model, registry or defense-pack format.**

One qualification: the three test-failure families from this morning's briefing do not automatically become executable SDK rules simply because more findings are ingested. Their failure mechanisms must actually correspond to a supported canonical rule. Do not manufacture that relationship.

## **2. Odoo × Gate × CEG × EIE: time to dogfood**

Absolutely. This is where the infrastructure should start earning its keep.

### **Did Gate actually deploy?**

| Component                          | Verified state             |
| ---------------------------------- | -------------------------- |
| Gate v1.2.1 release                | Published                  |
| Release security analysis          | Failed                     |
| Immutable container publication    | Skipped                    |
| Deployment request                 | Skipped                    |
| Earlier Gate version serving on C1 | Not independently verified |
| CEG and EIE currently serving      | Not independently verified |

I inspected the [actual Gate release execution](https://github.com/Quantum-L9/Constellation.Gate/actions/runs/48889878705?utm_source=chatgpt.com), its three jobs, and the four successful historical deployment-dispatch jobs in `l9-deploy`. Those four deployments were Memory deployments, not Gate deployments.

That does not exclude an earlier manual deployment.

### **The exact Gate unblocker**

This is particularly irritating because **the underlying scanner defect was already fixed. Gate was using obsolete CI machinery.**

Gate release dependency chain

**Gate v1.2.1**

Release workflow

**Core&#x20;**`89c9bc4e`

Obsolete workflow binding

**SDK&#x20;**`bc678190`

Predates routing-rule precision corrections

False-positive rejection

Gate's own inbound /v1/execute declaration

**Corrected upstream dependency available**

Core current main uses SDK v2.1.1 at 0ce94d7d.

Verified source:

- [Gate's current stale release workflow binding](https://github.com/Quantum-L9/Constellation.Gate/blob/1f96144df8fc7ead9bd758b1116f623c6b0a2574/.github/workflows/l9-release.yml?utm_source=chatgpt.com#L62-L105)
- [The pinned historical Core workflow](https://github.com/Quantum-L9/l9-ci-core/blob/89c9bc4e5ceafab932c92a2fdca2d3739fccf95f/.github/workflows/analyze-semgrep.yml?utm_source=chatgpt.com#L233-L238)
- [SDK #185: regression proof](https://github.com/Quantum-L9/l9-ci-sdk/pull/185?utm_source=chatgpt.com)
- [Core #560: SDK 2.1.1 default advancement](https://github.com/Quantum-L9/l9-ci-core/pull/560?utm_source=chatgpt.com)

**The fix is dependency convergence, not Gate application development.**

Use the existing Core binding automation to advance Gate's release workflow to the qualified successor. Check CEG and EIE for the same stale release dependency. Produce a governed successor release where required rather than moving an existing immutable tag.

Do not simply rerun the identical historical release and expect a different result.

### **Odoo readiness**

I inspected the current Odoo `Staging` revision `4491d0c0`.

The following already exists:

| Capability                              | Source state    |
| --------------------------------------- | --------------- |
| Gate SDK transport                      | Implemented     |
| Signed consumer admission               | Implemented     |
| EIE enrichment                          | Implemented     |
| CEG matching                            | Implemented     |
| Separate graph synchronization identity | Implemented     |
| Enrichment review interface             | Implemented     |
| Explicit Odoo cohort-scoring interface  | Not established |

[Odoo Gate client](https://github.com/cryptoxdog/IB-Odoo_19/blob/4491d0c0987ee2c32a3d74eeb83c888e64eee48f/plasticos_gate/services/gate_client.py?utm_source=chatgpt.com)

More importantly, a historical Odoo Docker integration witness already passed **19/19 Odoo checks and 21/21 three-node Gate checks**.

[Existing Odoo integration evidence](https://github.com/Quantum-L9/Cognitive.Engine.Graphs/blob/bd6c2b379c5f40a0a6d0d88e0555bebfbca6d740/tests/e2e/constellation_odoo/FINAL_ODOO_E2E_REPORT.md?utm_source=chatgpt.com)

We are not starting from scratch.

### **The first commercial witness**

Proposed operational witness using existing capability seams, not a verified live deployment diagram.

I would start with ten real, manually selected Odoo counterparties.

| Stage               | Acceptance evidence                                                                      |
| ------------------- | ---------------------------------------------------------------------------------------- |
| Infrastructure      | Exact serving image digests for Gate, EIE and CEG; healthy routes                        |
| Admission           | Odoo consumer identity receives signed authorization for the intended tenant and actions |
| Enrichment          | One Odoo-originated request returns valid EIE evidence and provenance                    |
| Graph               | Approved synchronization produces identifiable CEG evidence                              |
| Scoring             | CEG scores the bounded cohort through Gate                                               |
| Business validation | You inspect the ranked results and determine whether the evidence is commercially useful |

**Important:** Gate's production registry already includes `score`, but the CEG scoring contract explicitly defaults to disabled.

[Scoring route contract](https://github.com/Quantum-L9/Constellation.Gate/blob/1f96144df8fc7ead9bd758b1116f623c6b0a2574/docs/contracts/score-operator-route.md?utm_source=chatgpt.com)

The existing prerequisites include:

- `REMOTE_SCORE_ENABLED`
- `EVIDENCE_IDENTITY_PER_TYPE_ENABLED`
- An authorized consumer key with the `score` action and correct tenant.
- The tenant's explicit `score:read` grant.
- Approved relevance specification and declared evidence type.

Gate readiness alone does not establish these conditions.

Use the existing Odoo enrichment interface and an authorized scoring invocation through Gate. Do not build a new Odoo scoring dashboard before establishing that the underlying results have value.

Also preserve your earlier production-only Odoo wiring decision unless you explicitly revise it. The historical runbook intentionally excluded Staging from the shared production graph.

**This can be the first real-world commercial witness of the reusable scoring architecture without coupling Quantum Match itself to PlasticOS.**

## **3. Harness and Assurance: exact fixes**

There are four distinct problems. They must not be collapsed into one generic integration repair.

### **Fix A: Core and Assurance disagree on mandatory findings**

The actual mismatch:

|                | Core                               | Assurance                        |
| -------------- | ---------------------------------- | -------------------------------- |
| Findings       | Two high-severity Semgrep findings | Same findings                    |
| Classification | Advisory                           | Open                             |
| Policy         | Advisory findings don't block      | Open high/critical findings fail |
| Result         | PASS                               | FAIL                             |

The two findings concern `dangerous-subprocess-use-tainted-env-args` in:

- [`run-repository-verification/run.py`](https://github.com/Quantum-L9/l9-ci-core/blob/574fe984f5151c639ffe63aa375b347d5230b446/.github/actions/run-repository-verification/run.py?utm_source=chatgpt.com)
- [`validate-bundle/validate.py`](https://github.com/Quantum-L9/l9-ci-core/blob/574fe984f5151c639ffe63aa375b347d5230b446/.github/actions/validate-bundle/validate.py?utm_source=chatgpt.com)

I verified both policy implementations.

[Core policy, lines 18–21](https://github.com/Quantum-L9/l9-ci-core/blob/574fe984f5151c639ffe63aa375b347d5230b446/.github/actions/resolve-governance/semgrep-policy.yaml?utm_source=chatgpt.com#L18-L21) explicitly declares the rule advisory.

[Assurance control, lines 35–41](https://github.com/Quantum-L9/l9-assurance/blob/cc475c4a81ee1bf4461296c625512c7b4e3339c4/controls/ci/mandatory-findings.yaml?utm_source=chatgpt.com#L35-L41) explicitly fails open high and critical findings.

The [SDK observation projector](https://github.com/Quantum-L9/l9-ci-sdk/blob/0ce94d7dff969cc0dc2c5474875ed33774ef796a/l9_ci/integration/observation.py?utm_source=chatgpt.com#L272-L343) intentionally preserves all findings and delegates mandatory-policy judgment to Assurance.

**My verdict: do not change Assurance merely to make it agree with Core.**

The earlier qualification investigation reports that neither call site is actually tainted. Independently confirm that conclusion against the exact current call sites.

Then:

- If genuinely unsafe, correct the code in Core.
- If demonstrably false positives, resolve the two findings through the existing narrow provider-rule precision or authorized finding-disposition mechanism. Verify that this disposition survives the SDK-to-Assurance projection, which currently emits findings as `open`.
- Preserve detection of a genuinely tainted subprocess invocation.

Do not introduce a blanket exemption or make all advisory findings equivalent to false positives.

Assurance is behaving according to its own contract. The contradiction is between policy interpretations, not evidence corruption.

### **Fix B: SDK build identity missing from observations**

This is a concrete implementation gap.

| Owner                     | Actual behavior                                                       |
| ------------------------- | --------------------------------------------------------------------- |
| SDK                       | `producer.buildDigest` is optional in the general observation builder |
| SDK observation projector | Does not supply the build digest                                      |
| Harness                   | Explicitly requires `producer.buildDigest`                            |
| Result                    | Genuine SDK observations rejected by Harness                          |

[SDK observation builder](https://github.com/Quantum-L9/l9-ci-sdk/blob/0ce94d7dff969cc0dc2c5474875ed33774ef796a/l9_ci/integration/observation.py?utm_source=chatgpt.com#L217-L225) · [Harness validator](https://github.com/Quantum-L9/l9-harness/blob/c0d16f4312df646f10a95c915574401e5f776af3/src/l9_harness/observations/validate.py?utm_source=chatgpt.com)

**Preferred fix:** connect the actual provisioned SDK build identity to the existing observation builder's `producer_build_digest` input.

SDK and Core own that seam. Harness should retain its stricter production trust requirement unless the governing contract explicitly establishes otherwise.

Do not substitute a fabricated digest, hash of the version string, or digest of an unrelated finding bundle.

### **Fix C: Six stale Harness development fixtures**

All six valid-development fixtures violate the current SDK schema in two ways.

| Existing invalid value                   | Correction                           |
| ---------------------------------------- | ------------------------------------ |
| Extension namespace `quantum-l9.fixture` | Schema-compliant namespace           |
| `subject.revision.treeDigest: null`      | Valid producer-derived digest object |

**Owner:** Harness.

Regenerate the fixtures through the real SDK producer wherever possible. Validate against the exact SDK 2.1.1 observation schema, retaining the existing negative fixtures.

Do not create another observation schema.

### **Fix D: Production SDK capability authority missing**

This is the actual production activation blocker.

Harness's existing SDK authority validator requires a capability manifest containing authorization and compatibility information that SDK does not currently publish:

- `acceptedBuildDigests`
- `producerAuthorization`
- `publicContractDigest`
- `authorizedChecks`

[Harness qualification report](https://github.com/Quantum-L9/l9-harness/blob/c0d16f4312df646f10a95c915574401e5f776af3/docs/campaigns/ci-activation-12-12/B-HARNESS.md?utm_source=chatgpt.com)

[Authority-unavailable runbook](https://github.com/Quantum-L9/l9-harness/blob/c0d16f4312df646f10a95c915574401e5f776af3/docs/runbooks/authority-unavailable.md?utm_source=chatgpt.com)

The SDK producer, not Harness, must supply authoritative capability evidence through the existing contract.

First determine whether the current SDK distribution and release machinery already contains the required authority information and can realize the existing manifest. Reuse it. If the producer genuinely lacks a required contract obligation, scope that precise missing realization separately.

Do not fabricate the manifest or use a development fixture as production authority.

### **Final integrated acceptance**

One genuine, successful SDK 2.1.1 Core execution must supply evidence for all seven controls required by the Assurance PR profile.

Revision consistency

Proven

SDK validation

Proven

Mandatory findings absent

Policy divergence

Repository metadata

Missing observation

Lint

Missing observation

Tests

Missing observation

Transport packet

Missing observation

The four missing observations must come from their actual authoritative producers. Core should collect and transport them, not manufacture successful observations from workflow conclusions.

## **Recommended commissioning**

Run three parallel lanes.

| Lane                      | Owner                                                  | Completion condition                                                        |
| ------------------------- | ------------------------------------------------------ | --------------------------------------------------------------------------- |
| P0 Commercial dogfooding  | CTO-CEG-EIE-GATE + Odoo CTO                            | Real Odoo-originated commercial witness with ranked, evidence-backed output |
| P0 CI learning activation | CI CTO                                                 | First production-evidence-backed signed defense pack consumed by LSP        |
| P1 Assurance convergence  | CI CTO, coordinating SDK/Core/Harness/Assurance owners | Genuine complete producer evidence independently evaluated                  |

All three should be **activation and defect-remediation campaigns**, not architecture expansion campaigns.

### **Verification limitations**

I inspected current repository revisions, source implementations, historical qualification records and deployment job logs. I could not access the live Gate endpoint or production corpus from this session. I therefore cannot certify current serving versions, corpus ingestion, Odoo runtime configuration or production authority-manifest availability.

The full canonical GAR projection was not independently verified, so these are source-grounded remediation recommendations, not a new canonical architecture admission. No systems were modified.

## **Devil's Advocate**

The biggest risk is commissioning another engineering sprint when most of these capabilities are already implemented.

The CI campaign needs a real preventive outcome. The Assurance campaign needs trustworthy evidence. The commercial campaign needs useful business results. None needs another architectural expansion to justify its existence.

## **Next Highest Leverage Move**

**Commission CTO-CEG-EIE-GATE to close the release-binding defect, verify all three running services, connect the existing Odoo consumer and deliver the first real commercial scoring witness.**

Let the CI CTO handle the other two lanes concurrently.

You've invested heavily in building the machinery. It's time to put some actual plastic through the intelligence factory.
