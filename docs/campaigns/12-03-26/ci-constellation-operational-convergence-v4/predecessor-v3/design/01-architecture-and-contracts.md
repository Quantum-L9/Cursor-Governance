# Existing authority, architecture and integration seams

## Decision: close the existing loop, not a new platform

Three concerns must remain separate: control (Core and Assurance), observation/analysis (SDK and Observability event contracts), and learning/prevention (Resolver, Intelligence, LSP). Harness is a trusted executor/replayer when a plan requires it. PR Repair is currently standalone. The diagram is a proposed operating flow, not proof every edge works today.

```
GitHub PR/merge-group -> Core required workflow -> SDK canonical findings
                            |                     |             |
                            |                     |             +-> Intelligence ingestion
                            |                     +-> Assurance admission / decision -> Core publication
                            |                                  ^
                            |                      optional trusted Harness witnesses
                            v
                   actual failed run/jobs + exact SDK bundle
                            -> Resolver evidence / correlation / bounded repair
                            -> governed publication + exact CI rerun
                            -> privacy-safe feedback -> Intelligence corpus
                                                       -> snapshot / analytics
                                                       -> candidate / independent fixture proof
                                                       -> signed advisory defense pack
                                                       -> trusted LSP + public SDK session in Cursor
                                                       -> explicit telemetry / outcome handoff
                                                       -> Intelligence corpus / attributable effectiveness
```
Observability Core supplies applicable canonical event semantics; actual runtimes own emission and next owners own persistence. Memory may receive selected qualified intelligence via existing governed interfaces later, never replace the corpus or control plane. Keep the sibling Meta/TOP graph views a separate concern. No new graph, schema registry, generalized event bus, runner service or application framework as a default response.

## Ownership and source binding
| Surface | Semantic/implementation owner | Consumer and constraint |
|---|---|---|
| org ruleset, required check, profile mapping, verification, nightly orchestration, release engine | Core, subject to actual organization/Foundation authority | All nine; Core main is live for next governed PR. Do not stamp a copy of the required workflow or authorize writes from read-only push lane. |
| Canonical `l9.finding-bundle/v1`, rules/provider IDs, coverage and analysis result | SDK | Resolver, Intelligence, Assurance, LSP; public contract only, no private imports or scanner duplication. |
| `l9.sdk-knowledge-document/v1` | Resolver | Local-only projection from exact SDK artifact plus optional real local context. Preserve limitations; never invent symbols/tests or public SDK IDs. |
| Actual CI evidence, classified cause, remediation/validation attempt and terminal outcome | Resolver | Logs higher authority than historical patterns; exact rerun success required for clean; no competing executor. |
| `l9.intelligence-feedback-event/v1` | Resolver | Native producer privacy validation, durable outbox and bounded transport; Intelligence compatibility subset adapter. |
| `l9.corpus-event/v1`, corpus identities and records, snapshots and analytics | Intelligence | Append-only authoritative corpus; DuckDB rebuildable projection, Parquet snapshot immutable. |
| `l9.debt-defense/v1`, candidate rules/fixtures, signed publication and channels | Intelligence | LSP verifies compatibility and trusted Ed25519 signer; candidates non-blocking. Core retains enforcement authority; LSP owns explicit local pack activation under approved trust/policy. |
| public incremental analysis capability | SDK public API; LSP owns editor orchestration | Existing LSP `AnalysisSession` shape is a consumer protocol, not an SDK release guarantee. Resolve compatible minimal public adapter; no separate analyzer. |
| `l9.telemetry-event/v1` | LSP | Native NDJSON batch ingress existing in Intelligence registry; policy-gated; only allowed opaque installation/session IDs, no raw person/device/repo identity or paths. Distinct from rule-attributable effectiveness outcome. |
| exact-subject plan, evidence admission, controls and decision | Assurance | SDK produces observations, Harness produces authorized witnesses, Core verifies and publishes decisions. No policy authority in SDK, Harness or Intelligence. |
| authorized plan execution and replay artifacts | Harness | Pin immutable plan/schema/vectors and trusted producer/check tuple; not another mandatory PR hop. |
| event families and schema validation | Observability Core | Producer emits from actual call graph, consumer durably accepts; no collector or queue inside kernel. |
| standalone PR assistant | PR Repair | Existing v0.1 boundary; no Resolver delegation counterparty yet. Maintain standalone; never two owners for one repair. |

All names above are observed source contracts or descriptive responsibilities; no new canonical protocol is declared. Verify actual applicable admitted revision, status, compatibility, source location and precedence during P0, including `.github` canonical_sources/authority_model/projection_profiles/conformance_model and relevant repository-local decisions. Do not treat candidate file status or README as admission.

## Identity, time, coverage and trust
- For every CI acquisition, bind repository identity, immutable source commit, event, workflow/run ID and attempt, complete failed job identifiers, base/head/merge-group coordinates and trusted artifact producer/build/check, schema/profile/rule/policy versions, content digest and acquisition completeness. Derive only coordinates the native contract carries; retain missing as Unknown. Use actual GitHub context and readback, never caller-supplied arbitrary repo/SHA on privileged trigger.
- Every public consumer validates native schemas and accepted versions; consumer adapters read only required fields, preserve canonical finding IDs and coverage. Exact `git-revision` subject means an artifact from another head, attempt, profile or incompatible rule policy is not evidence for current outcome. A successful run at a stale head is not a clean repair. For PR vs merge-group vs default-branch checks, establish actual subject mapping rather than substituting head SHA for evaluated merge SHA. Pin immutable SDK package and source digest for analysis; version declaration alone insufficient.
- Completeness: a job list may be truncated; pagination/attempts and each relevant failed log must be accounted for. Missing/unreadable evidence refuses automatic repair; a partial scan cannot pass, and an incomplete editor result must not clear current diagnostics as though complete. Preserve inconclusive/unsupported distinctions in every consumer. Changed-file test selection is selected coverage, not entire suite; full nightly only when all declared tests actually ran. Same run/check may contain multiple findings, failures or retries; dedup by native identity, not job name or date.
- Resolve evidence freshness relative to source subject, rule pack, SDK version, profile, contract digest and CI provenance, not a timestamp alone. Prior green is historical when coordinates change. Distinguish pass, fail, conditional, indeterminate, unavailable and not applicable according to owner rules. No fallback from missing evidence to green. Do not reinterpret Assurance's verdict enum outside its contract.
- Trust: validate signer, digest, compatibility, activation and retirement before loading a pack; signed does not mean correct or authorized to block CI. Trust configuration and secrets owned by existing control plane; no key generation/adoption in CI PRs or secret values in plan/evidence. Separate trusted event execution from untrusted code, read-only PR and fork contexts, no privileged token leakage. Producer outbox retries and receiver idempotency remain existing mechanisms, not a second queue.

## Integration decisions and alternative probes
1. SDK -> Resolver: reuse existing finding_bundle_adapter and native public artifact; try actual route before adding interface. Existing adapter intentionally does not supply a test graph; use public validation provider or approved local context if evidence exists. Do not expand SDK to emit Resolver-owned document. If artifact scope lacks correlation evidence, report limitation and block only unsupported repair.
2. SDK -> LSP: first exercise current SDK public primitives on bounded in-memory overlay + pack at exact doc version; if no sufficient public seam, design minimal additive SDK public capability with owner review, version/API contract, compatibility and cancellation. LSP adapts native output, not an alternate scanner or fake finding. Scope first supported rule family, no all-language universal incremental engine.
3. Core -> Intelligence: prefer routing existing verified SDK finding bundles plus native run metadata through trusted existing pipeline. Core `l9.core-gate-event/v1` remains planned if no actual producer; activate only if an independently justified signal cannot be carried through current owner event and both sides adopt real contract. No "planned" synthetic event ingestion. Same for PR Repair's planned packet.
4. Resolver -> governed publication: local exact-match patch / validation remains Resolver; existing P4 remote push is not publication authority. Integrate with current approved publisher/PEC if compatible, otherwise keep proposal/local validation and let authorized operator/agent publish. No raw push, protected writes, force push, merge or test weakening; only real rerun on exact repaired subject concludes clean. Do not require new service; use existing runner.
5. Intelligence -> LSP: consume signed pack generated from actual corpus snapshot/analytics and independent regression evidence. Try current published formats before any schema changes; fail closed on untrusted signer, retired/incompatible archive, stale subject. Explicit atomic activation, rollback to previous known good. No automatic Core policy promotion.
6. Assurance -> Harness -> Core: use owner release tuple and exact verification path; existing December 3 SDK seam green is integration evidence, not hosted enforcement. Qualify immutable Assurance package first, then trusted Harness inputs and Core shadow parity. Do not require Harness for every existing CI decision, only real applicable plan execution/replay need.

## Revision 2 proof boundary precedence
`design/03-proof-boundaries.md` is controlling where the earlier high-level flow is under-specified. Owner names remain unchanged. In particular, actual SDK validation/graph evidence cannot be inferred from Resolver JSON gateway; actual compiler output can be a historical candidate, not source-executable rule; actual LSP runtime/pack consumption and P6 mapping are distinct gates. G/T/V/M are evidence gates in this campaign only, not new components, authorities or schemas. Approval of pack signer or artifact cannot grant rule enforcement or remote repair.
