# Independent reconstruction and negative-proof audit

## Required passes

1. Original-donor recovery: establish an independently enumerable beginning/end and original message count, verify referenced material attachments or record missing scope, then identify explicit user decisions, changes in direction, acceptance/rejection, architectural rationale, conditional futures, and material unknowns. Preserve chronology and evidence type.
2. Semantic owner resolution: use a current or explicitly historical immutable `.github` revision, scoped domain owners and existing artifact vocabulary. Verify candidate/derived/canonical distinction. Do not infer ProductKind from conversational words.
3. Concern closure: architecture intent, domain definitions, invariants, interfaces, flow, failure, state, evaluation, data, providers, operations, non-goals, deployment and future options when the donor materially established them. A universal checklist is a search aid, not a demand for new fields.
4. Bidirectional trace: every material message -> linked claim IDs with evidence quoted **from that message** -> output/Unknown/supersession, and every material claim -> material donor message -> expression artifact/pointer (if active), and artifact meaning -> supporting claim. Preserve separate observations within a single turn. Dissent/Unknown must not disappear.
5. Contradiction and supersession: a later explicit correction defeats a conflicting earlier proposal. A user's enthusiastic acknowledgement does not automatically admit every suggested subcomponent.
6. Independent omission audit: another agent without seeing either initial pack reviews the exact independently bounded original donor, writes ordered per-message materiality and semantic-key observations with verbatim evidence, and reconstructs material architectural decisions separately. Supply its review outside either candidate pack; compare both pack inventories against it and source, including repeated semantic keys and content within the same message. Reconcile divergent language/meaning against donor and canonical law, not by majority vote. Keep reviewer-independence evidence outside the mechanical validator.

## Adversarial challenges

- Truncate a donor or omit an early/late message, change `full_declared` and `reviewed_full_source` to true, and require externally supplied full donor reference to reject certification.
- Mark a material message without linked claims or link it to a claim quoted only from another message; fail.
- Hide a material accepted decision and check that the independent reviewer flags coverage loss.
- Insert an assistant-only proposed design into the final architecture as user-accepted; fail.
- Provide earlier design superseded by user and try retaining it as current; fail.
- Introduce a Node despite no resolved independent runtime/remote consumption; fail semantic review (mechanical validator only checks explicitly recorded kind evidence).
- Insert made-up global schema ID, unverified authority revision or provider compatibility; fail canonical resolution.
- Replace material Unknown with `false`, `none`, empty collection or an invented default; fail.
- Change original donor source byte or generated semantic artifact without updating its hash; fail mechanically.
- Reassign a decision to a neighboring product owner; fail owner evidence review.
- Let two independent agents produce matching but incomplete ledgers; fail blind omission-audit reconciliation against original full donor when the reviewer detects a missing observation. Shared omissions not detected by the reviewer remain a residual risk, never proof of completeness.
- Change a material claim's statement or active YAML scalar without changing its semantic key; comparator must flag divergence even if both packs individually validate.
- Attempt to report structured YAML parse success as semantic conformance or implementation proof; fail qualification.

## Qualification labels

- `CANDIDATE`: architectural material extracted and packaged, not yet mechanically validated.
- `MECHANICALLY_CHECKED`: hashes, quotes, pointers, source accounting, material-message closure and operator-supplied donor reference match; this proves **only consistency relative to the provided original reference**, not the reference's authenticity or completeness.
- `QUALIFIED_FOR_COMPILATION`: the selected compiler's own input checks accept these exact pack bytes at a named compiler and authority revision, every value the compiler reads traces to an accepted claim or a checked exclusion, and no material unknown is open. It proves nothing about compilation output, conformance, admission or the architecture's merit, and it cannot tell whether a claim's words really mean the value it is traced to. See [compiler-input-qualification.md](compiler-input-qualification.md).
- `SEMANTICALLY_REVIEWED`: applicable canonical and domain owners, vocabulary and architecture fidelity reviewed with specific evidence.
- `COVERAGE_REVIEWED`: separately verified original donor boundaries plus independent per-message materiality audit and source-based adjudication of omissions; a `reviewed_full_source: true` declaration or script output alone does not earn this label.
- `INDEPENDENT_RECONSTRUCTION_PROVEN`: second independent full capture, genuinely blind to first, compared and adjudicated against the independently bounded original donor and its scope, with reviewer-process and source evidence. Mechanical compare alone always returns a structural or divergence finding, never independence proof.
- `BLOCKED` or `UNPROVEN`: missing donor/authority/independent audit/semantic verification. Never upgrade by assertion.

## Relationship to GAR

GAR owns the architectural question and convergence judgment; this sibling owns *faithful expression of the declared converged architecture*. When no accepted architecture exists, preserve candidates and request GAR resolution. Do not emit forged GAR receipts or insert new fields into GAR contracts. Return bounded expression evidence to GAR or Work State by reference when the consumer accepts it.
