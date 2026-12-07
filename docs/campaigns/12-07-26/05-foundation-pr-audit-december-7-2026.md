# Foundation PR audit — December 7, 2026

Do not merge the entire semantic release train as a batch. You were right to hold it.

I found a concrete cross-PR correctness failure that changes the recommended merge order:

The integrated rehearsal #331 passes central Core CI but fails verification of the v3.48.0 admission because #324 modifies the approved identity-assurance schemas in place.

The independent auditor reproduced four admission-verification gaps at the integrated head c70ee89 and traced all four to #324. Verification passes on the earlier #317 and #320 branches. GitHub +1

That is precisely why individual PR PASS verdicts are insufficient for this repository.

The earlier PR inventory is also stale. GitHub’s public listing reports 11 open PRs, while newer individual PR pages report 21 and include the subsequent semantic successors. I am reconstructing the inventory from those newer records rather than relying on the listing alone.

Immediate decisions

PR	Recommended disposition
#308	Merge as historical campaign documentation, subject to exact-head check
#319	Eligible for controlled merge at 99e293a, subject to current-base verification
#324	Do not merge as written. Violates approved-subject immutability
#330	Merge as a candidate document only; do not admit
#318	Superseded by #325; keep closed
#331	Rehearsal only; keep closed

The remaining admission and semantic PRs require dependency-aware treatment. In particular, #322 is the enabling verifier repair, but its generic behavior must be checked across successive admissions, not just against the one v3.48.0 example.

1. Complete merge disposition

I reconstructed the following 21-PR inventory from the available GitHub records. Because the public listing is inconsistent, verify this inventory against the authenticated repository listing before executing the merge sequence.

Legend: Eligible means I found no material architectural blocker in the inspected change. It still requires current exact-head evidence, required CI and applicable merge authorization.

PR	Subject	Disposition
#282	GitHub Actions dependency updates	Eligible, verify overlap
#287	Validation and tamper-resistant fixtures	Blocked by Core judge
#293	Distribution tests	Supersede
#294	Governance distribution activation	Supersede
#295	Vulnerability-alert enforcement	Supersede
#296	Vulnerability-alert tests	Supersede
#308	Historical campaign documentation	Eligible
#316	Dependency binding and ImplementationIR	Dependency-gated
#317	Harness data-file semantics	Dependency-gated
#319	Governance distribution planning	Eligible
#320	RepositorySpec grammar	Evidence correction required
#321	Auditor projection schema	Inherited #324 defect
#322	Exact-subject admission verifier	Additional regression required
#323	Gate SDK identity assessment	Eligible as candidate
#324	Identity-assurance schema correction	Versioning correction required
#325	v3.48.0 admission	Requires qualified #322
#326	Strategic Planner projection	Inherited #324 defect
#327	WorkflowSpec and Workflow Calculus	Dependency and authority gated
#328	Product-reference identity	Versioning and dependency gated
#329	Realization result semantics	Dependency-gated
#330	Requirement-model successor	Eligible as candidate only

5

Eligible for controlled merge

#282, #308, #319, #323, #330

2

Critical verifier or semantic corrections

#322, #324

14

Dependency-gated, blocked or superseded

Do not independently merge around the dependency chain.

These are my architectural dispositions, not a certification that all five eligible PRs remain at their inspected heads.

2. Critical finding: #322 may repair the first admission but compromise subsequent admissions

Finding F-AUD-01 — P0, newly identified

PR #322 is architecturally necessary. I agree with its fundamental purpose.

Its existing implementation correctly distinguishes:

* The exact semantic subject approved by an operator.
* The physical Git commit containing the subsequent admission decision.
* Later, unadmitted successor changes already present on main.

The independent audit at 45e6489 establishes the intended v3.48.0 repair. GitHub +1

However, I inspected the actual admission-verification implementation and identified a potential second-generation failure.

The _predecessor_state path still resolves a physical predecessor admission commit. The subsequent decision_scope comparison appears to use that commit’s tree rather than the predecessor’s exact approved semantic subject. GitHub +1

Discriminating counterexample

Admitted v3.47.0

Semantic record X does not exist.

Approved v3.48.0 subject

Semantic record X still does not exist.

v3.49.0 candidate lands on main

Introduces semantic record X. X is not admitted.

v3.48.0 admission decision merges

The physical commit contains X, but its approved subject excludes X.

Attempt v3.49.0 admission

Comparing against the physical v3.48.0 admission commit may incorrectly classify X as previously existing.

If the subsequent decision-scope calculation treats X as already present, it could fail to require explicit admission of X.

That would undermine the very authority boundary #322 is designed to protect.

This is a static code finding. I have not executed the counterexample, and other verifier checks may still reject it. The auditor must reproduce it or demonstrate exactly why it cannot occur.

Exact correction

Use the predecessor’s verified, approved semantic subject consistently for semantic introduction and change calculations.

Use physical admission commits only for applicable decision metadata, ancestry and provenance.

Do not mix these two coordinate systems.

The corrected implementation should also examine _successor_accounted, which currently identifies later successors through release status and changed-file accounting. Ensure malformed or ambiguous successor records cannot establish valid accounting simply by containing matching hashes. GitHub +1

Mandatory regression witnesses

Witness	Expected result
A newer candidate exists before predecessor admission	Valid predecessor admission succeeds
Later admission omits a record introduced by that candidate	Reject
Later admission explicitly authorizes the newly introduced record	Accept when all applicable conditions hold
Predecessor approved subject cannot be resolved	Refuse
Successor accounting contains malformed or ambiguous release metadata	Refuse or explicit unresolved result
Existing v3.47.0 and v3.48.0 verification	Preserve legitimate behavior

Do not merge #322 until the multi-admission counterexample is independently resolved.

This is a small correction to the existing verifier, not a request for a new admission architecture.

3. Critical finding: #324 mutates the semantic subject already approved for v3.48.0

Finding F-AUD-02 — P0, independently reproduced

PR #324 changes two identity-assurance schemas so their status properties support multiple lifecycle values rather than only current.

The underlying semantic need is legitimate.

The selected implementation is not.

It changes the existing schema bytes that belong to the exact v3.48.0 subject you previously approved. The integrated #331 rehearsal reproduced the resulting admission-verification failures. GitHub +1

Correct resolution

Current PR approach

Identity schema @1

Approved immutable subject

Identity schema @1

Changed status semantics

Invalidates the earlier approved subject.

Correct approach

Identity schema @1

Preserved exactly

Identity schema successor

Explicit lifecycle representation

Existing consumers retain their meaning.

Before creating another successor, inspect the already-existing identity-assurance @2 candidate schemas. Reuse them if they discharge the obligation; otherwise prepare the smallest justified versioned successor. GitHub +1

Required corrections:

* Restore the exact approved predecessor bytes.
* Express the lifecycle correction under the appropriate successor identity.
* Bind affected consumers explicitly to the applicable successor.
* Preserve requiredness and existing identity-assurance constraints.
* Do not interpret lifecycle status as authority, credential access or invocation permission.
* Preserve the original admission verifier’s subject-immutability protection.

Do not weaken subject_untouched to make #324 pass. The verifier is correctly identifying a material conflict.

The downstream #321, #326, #327, #328 and #329 branches must then be reconciled against the corrected base without carrying the defective in-place mutation forward.

Do not force-push or flatten away audit history to accomplish that.

4. Review of the five eligible PRs

#282 — Dependency updates

Disposition: eligible after overlap and current-head verification.

The newer audit at 5ef4d6b reports PASS following correction of a stale version reference. The actual changes concern pinned GitHub Actions dependencies. GitHub +1

Check that the final integration with the D19/D20 successor workflows preserves the intended pins, permissions and environment bindings.

There is no architectural reason to keep an independently qualified dependency update permanently blocked merely because another workflow correction remains outstanding.

Do not infer that merging #282 authorizes dormant governance workflows to activate.

#308 — Campaign documentation

Disposition: eligible.

The inspected head 271e7d8 changes four documentation files and has independent PASS evidence and green Core CI. GitHub

Preserve it as historical campaign evidence.

Later decisions must supersede earlier execution directions explicitly. The merged documentation must not become another competing source of current execution authority.

#319 — Governance distribution planning

Disposition: eligible at the inspected 99e293a head.

The corrected implementation has independent audit evidence covering seed plans, ownership precedence and live-marker compatibility. The auditor records 36 executable seed-plan cases, supplemented by nonauthor evidence for the live repository markers. GitHub +1

This is useful groundwork for D19/D20.

Preserve the distinction between:

* Determining the applicable distribution plan.
* Authorizing a distribution operation.
* Executing organization-wide mutation.

The first does not grant the latter two.

#323 — Gate SDK identity assessment

Disposition: eligible as assessment and candidate evidence.

The inspected dfa79a0 head has independent PASS evidence. Its scope is appropriately bounded: it establishes the identity and authority issue without prematurely selecting a new binding. GitHub +1

Merge the assessment without treating it as resolution of the outstanding Gate SDK semantic identity collision.

The relevant owner decision remains a prerequisite for the affected #327 authority binding.

#330 — Requirement-model successor

Disposition: eligible as a candidate document, not for admission.

This is consistent with our U-05 and U-06 architectural decisions.

The actual audited eeafd91 delta preserves the existing canonical semantic files and supplies candidate analysis and witnesses. The reported tests include conservative UNKNOWN outcomes rather than manufacturing satisfaction where evidence is missing. GitHub +1

That is the correct direction.

Before admission, require actual native realization against Cog and at least one materially different non-Cog consumer.

Specifically preserve:

* Owner-defined satisfaction criteria.
* Exact evidence and subject binding.
* Proven equivalence rather than structural similarity alone.
* Hard and soft requirement distinctions.
* Independent witness cardinality.
* Requirement closure versus actual fulfillment.
* Explicit unknown applicability and satisfaction.

Do not interpret the candidate’s hundreds of checks as proof that all executable requirement semantics have been qualified.

5. Admission PR #325 — preserve your existing approval

PR #325 correctly supersedes #318.

Its approved subject is:

release: v3.48.0
subject_commit: 62055483679ba84c9dc94a375a351f70e01a5939
tree: 13fc1cf1ac2d386bf567c9322fe45efa6f9c9db3
digest: sha256:5cc91e42d6ac396a3457e7305d40f357386edc3504623ec9a87710f1c7c35901

The reported independent rehearsal merges #322 and #325 against the recorded base and establishes verification of that exact subject. GitHub +1

No new semantic decision from you should be necessary if the original authenticated operator approval remains valid for these exact bytes.

However, there are three necessary conditions:

* Resolve F-AUD-01 in #322.
* Preserve the original authenticated approval record and exact subject.
* Rerun integration and overlap verification against actual current main.

The PR history references an overlap-waiver path during preparation. Because #318 is now closed, there should be no need to rely on that waiver for the final publication and integration. Verify the applicable authorization history and use the normal gate. GitHub

The admission grants only the approved identity vocabulary and schema semantics. It grants no credentials, Memory permissions or execution rights.

6. Corrections to the remaining semantic successors

#316 — Dependency binding and ImplementationIR v2

Candidate merge after #322/#325 convergence. Admission requires separate qualification.

The inspected bd0ed44 audit records positive progress on product-kind resolution, including refusal where an applicable binding cannot be established. GitHub

Preserve these corrections.

Before admitting the new semantic contract, demonstrate:

* A real installable Dependency artifact.
* Preservation of declared public programmatic surfaces.
* Correct product-kind-aware binding selection.
* Rejection of incompatible or unresolved target bindings.
* No implicit Node or Gate realization.

Cog does not have to be fully born before a generic Dependency binding can be qualified. Use an appropriate independent witness and avoid a circular prerequisite.

#317 — Harness data-file contract

Candidate merge after #316 and fresh integrated verification.

The inspected 8cb6606 correction addresses canonical path handling and related data-file validation. GitHub +1

The semantic direction is correct.

Before admitting the behavior, demonstrate the exact data files reaching the actual independent runner.

Require negative cases for path traversal, symlink escapes, aliases, missing declared inputs and byte-integrity mismatch.

The earlier State conformance setup failure must be exercised through the actual producer-consumer-runner path, rather than closed merely because its declaration validates.

#320 — RepositorySpec

Correction: evidence closure and normative grammar, not another broad schema rewrite.

The earlier version inferred requiredness and optionality from two sample RepositorySpecs. That was not sufficient semantic authority.

The latest e789a06 candidate moves toward owner-declared grammar and includes a State witness. However, independent access to that witness was not established in the inspected record, and the earlier audit does not automatically cover the corrected head. GitHub +1

Required next action:

* Give the independent auditor appropriately scoped read access to the exact State witness, or use an independently qualified authorized witness.
* Verify the complete declared field constraints against governing meaning.
* Keep seed-presence validation distinct from full typed schema validation.
* Obtain actual compiler-native resolution of the candidate.

Do not reopen already corrected fields merely because their previous implementation was defective.

#321 — Auditor projection

Blocked by #324; preserve the actual native compiler correction.

The earlier auditor correctly withdrew a PASS when the compiler rejected the registered schema.

The subsequent corrective work addresses typed fields and schema dispatch. GitHub +1

After reconciling #324:

* Execute the native compiler against the corrected exact subject.
* Establish the expected 23-invariant projection.
* Preserve the @1 predecessor.
* Reject unsupported or incorrectly typed descriptors.
* Verify that the derived payload schema and projection semantics agree.

Do not loosen the compiler’s schema dispatcher to accommodate unsupported metadata.

#326 — Strategic Planner projection

Blocked by #324; preserve the settled D22W semantics.

The audited changes correctly avoid imposing a universal enumeration on contract-local outcome names. They also establish the additional applicable invariant for the successor projection. GitHub +1

After stack reconciliation, establish native compilation of the exact 13-invariant successor and preservation of the 12-invariant predecessor.

No further architectural decision is needed on the six field types unless an actual governing contradiction is demonstrated.

#327 — WorkflowSpec and Workflow Calculus

Candidate direction approved; authority and realization remain outstanding.

The candidate brings previously assumed compiler-owned declarations into the appropriate Foundation review process. The existing audit includes negative validation witnesses and native compiler evidence. GitHub +1

Required closure:

* Resolve the Gate SDK identity issue identified by #323.
* Bind WorkflowSpec and Workflow Calculus to their rightful authority.
* Preserve unknown realization obligations explicitly.
* Prove applicable workflow behavior through State and Cog witnesses.

Registration of the calculus does not prove implementation of every workflow operation.

#328 — Product-reference identity

Finding F-AUD-03 — potential second versioning conflict.

The semantic decision is sound: where RepositorySpec carries a product reference, its identity must agree with the applicable bound ProductTopology product identity.

However, #328 modifies the RepositorySpec grammar introduced by #320. GitHub +1

This creates an important admission-sequencing question.

If #320’s grammar has already been admitted, #328 must not change that same admitted identity in place.

Two legitimate approaches exist:

* Incorporate the #328 correction into the still-unadmitted RepositorySpec candidate and regenerate its exact candidate-release subject before admission.
* If #320 is admitted independently first, express #328 as an explicitly versioned successor.

I prefer the first approach where both changes are already available and belong to the same unresolved semantic subject.

It avoids prematurely admitting a grammar that the next queued PR immediately changes.

Preserve version history and exact release accounting through the existing mechanisms.

#329 — Realization result semantics

Dependency-gated, no additional global primitive demonstrated necessary.

The correction appropriately binds unresolved realization results to the existing canonical result domain rather than introducing another result vocabulary. GitHub +1

Verify the corrected integrated head and actual compiler package.

Ensure that unresolved, failed and unsupported outcomes remain distinguishable according to their governing contracts.

Do not treat correct result registration as proof that realization succeeded.

7. Operational workflow PRs #287 and #293–#296

These require different treatment from the semantic release train.

#287 — Core failure, not Foundation failure

The observed refusal is the existing Core cost-judge classification problem involving make test.

The audit evidence establishes local validation success but not successful required hosted execution. GitHub +1

Correct the remaining shared parser and evaluator deficiencies in Core.

Then rerun the existing Foundation PR through the real required check.

Do not insert a repository-specific workaround or increase the resource budget simply to obtain green CI.

#293–#296 — Replace through the existing D19/D20 lane

These PRs concern organization-wide mutating workflow behavior. Their blast radius is materially different from an isolated documentation candidate.

The safer sequence is:

D20 — Correct vulnerability-alert enforcement

Truthful state detection, correct read/apply semantics

D19 — Correct governance-distribution bindings

Authorized environment and principal resolution

Independent dry-run

Exact intended mutations, no unexpected permissions

Authorized limited execution

One appropriate repository, actual independent readback

Wider distribution

Only after qualification and applicable authorization

The replacement work must distinguish a genuinely disabled setting from a resource hidden or inaccessible because of authorization. An HTTP 404 response alone is insufficient unless the principal’s applicable visibility has already been established.

Preserve existing repository classes, opt-outs and permission ceilings.

Close #293–#296 once their corrected replacements preserve all material obligations and record explicit supersession lineage. GitHub +3

Do not inadvertently reactivate the scheduled mutating workflows simply by merging their implementations.

8. Recommended integration order

Lane A — Independent eligible work

#308 · #319 · #323 · #330

#282 after overlap verification

Preserve candidate and historical-document boundaries.

Lane B — Admission integrity

#322 correction → independent multi-admission witness → #325

Restore the exact-subject admission chain.

Lane C — Semantic release train

#316 → #317 → #320

Correct #324 concurrently, then reconcile:

#324 → #321 → #326 → #327 → #328 → #329

Reconfirm actual dependencies and candidate-release inventories before integration.

Lane D — Operational governance

Core judge repair → #287

D20 successor → D19 successor → authorized canary

Separate from semantic admission.

The crucial optimization is that #322 and #324 can be corrected concurrently. The rest of the candidate train does not need another architectural planning iteration.

After #324 is corrected, preserve previous audit evidence for unchanged deltas where the existing selective-invalidation rules permit it. Reverify the affected cross-PR interactions.

9. Repository-wide assurance improvement

The #331 rehearsal provides compelling evidence that the existing verification system needs one additional integration discipline.

A Foundation PR can currently receive:

* Successful central Core CI.
* A successful individual delta audit.
* Successful schema validation.

And still invalidate an earlier approved semantic subject after integration.

I would therefore require the following existing checks to be composed into the final release-train rehearsal:

Verification	Purpose
All previously admitted subjects remain verifiable	Protect historical authority
Every newly introduced record has applicable owner authority	Prevent accidental admission
Every predecessor identity retains its meaning	Prevent silent version replacement
Candidate versus admitted classification is correct	Prevent unauthorized consumption
Native compiler resolves affected schemas	Prevent registration-only false greens
Actual consumers retain compatible behavior	Protect downstream products
Exact integrated subject receives independent verification	Detect cross-PR defects

Use the existing admission verifier, Foundation validation and Conformance mechanisms.

Do not create another independent governance engine to implement these checks.

10. Send this to the Foundation CTO

Foundation — Integrated PR Remediation Direction

Independent architectural review identifies two immediate critical corrections and one additional versioning risk.

Do not merge the entire release train together.

Eligible PRs

Prepare #282, #308, #319, #323 and #330 for exact-head merge review.

Preserve the distinction between operational dependency updates, historical documentation, candidate evidence and semantic admission.

#330 and #323 grant no new semantic authority.

F-AUD-01 — #322: multi-admission predecessor correctness

The admission verifier separates approved semantic subjects from physical admission commits, but the predecessor decision-scope calculation appears to retain physical-tree semantics.

Reproduce the following counterexample:

* v3.48 approved subject excludes X.
* v3.49 candidate introduces X before v3.48 admission.
* The physical v3.48 admission commit therefore contains X.
* A subsequent v3.49 admission omits explicit authorization of X.

Prove that the verifier rejects this.

If it does not, use the verified predecessor approved subject for semantic introduction and change calculations.

Preserve physical admission commits for their applicable decision metadata and provenance.

Also qualify successor-accounting refusal for malformed, ambiguous or unsupported release metadata.

Obtain independent regression evidence across at least two sequential admissions with an intervening candidate.

No new admission architecture.

F-AUD-02 — #324: preserve approved subject immutability

The integrated #331 rehearsal reproduces admission failures caused by changing the two v3.48 identity-assurance schemas in place.

Restore their exact approved bytes.

Reuse the existing identity-assurance successor if sufficient; otherwise prepare the smallest justified versioned successor.

Do not weaken admission verification or request approval of changed predecessor bytes.

Explicitly bind applicable consumers to the successor.

Reconcile #321, #326, #327, #328 and #329 against the corrected base.

Preserve independently verified deltas and history. No force-push or blanket audit invalidation.

F-AUD-03 — #320/#328: candidate convergence

Avoid admitting the initial RepositorySpec grammar and then modifying that same admitted identity through #328.

Prefer convergence of the still-unadmitted candidate before first admission, with corrected exact release inventory and digest.

If separately admitted, require an explicitly versioned successor.

Complete independent access to the State witness and qualify source-owned grammar rather than normative inference from example documents.

Admission #325

Preserve the operator’s already approved exact v3.48.0 subject.

After #322 qualification, rerun the normal overlap and integrated verification against actual main.

#318 remains superseded.

No renewed architectural decision is required for unchanged approved bytes.

Remaining semantic train

Proceed through the existing dependency graph.

Qualify actual compiler consumption for #316, #317, #320, #321, #326, #327, #328 and #329.

Preserve candidate status wherever executable realization or governing authority remains outstanding.

Resolve the Gate SDK identity issue before relying on the affected #327 binding.

Do not manufacture a successful Cog build or treat registration as realized behavior.

Operational PRs

#287: resolve the shared Core parser/evaluator failure and obtain actual required-check execution. No Foundation-specific bypass.

#293–#296: continue authorized D19/D20 replacements. Correct enforcement semantics before activating organization-wide mutation. Preserve dormant state until independent qualification and applicable authorization.

Integrated acceptance

Repeat the existing rehearsal with:

* Historical admitted-subject verification.
* Explicit candidate isolation.
* Sequential admission negative witnesses.
* Native compiler compatibility.
* Exact consumer-version preservation.
* Required CI.
* Independent exact-head review.

A green Core result alone is insufficient.

Continue unaffected authorized work.

Do not return another broad architectural plan. Return exact corrective heads, executable regression evidence, remaining UNKNOWNs and a verified merge/admission sequence.

LFG.

Final recommendation

The most important PR is #322. The most important correction is #324.

Together they determine whether the Foundation can evolve rapidly while preserving the integrity of its already approved semantic authority.

The remaining release train is substantially closer to convergence than its PR count suggests. Much of the individual corrective work is sound. The primary problem is composition across successive semantic subjects, not wholesale architectural incorrectness.

I would authorize one bounded remediation pass, then resume the admission train incrementally.

Audit limitations: I inspected the available public PR histories, actual admission-verifier source, candidate changes, independent audit records and the integrated #331 rehearsal. The public inventory and individual pages were inconsistent, so the 21-PR census requires authenticated confirmation. I could not obtain a complete local Git checkout, execute the newly proposed #322 counterexample, or independently run the compiler against every candidate. The specialized PR-audit skill was unavailable. Consequently, the eligible dispositions are conditional architectural recommendations, not formally validated exact-head audit receipts. No repository changes, merges or admissions were performed.
