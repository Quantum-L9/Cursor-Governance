# Revision 2 hardening audit and convergence limits

**Predecessor:** `CTO-CI-Constellation-Operational-Convergence.zip`, SHA-256 `8411187df2d8e80268346014d2748e50e46d8d6a8252231dbe75c9a76be0056d`. Exact original archive extracted; reviewed each of its 23 members (including data/manifest). This is a single-session evidence review, not independent cognition or admitted GAR acceptance. Source reconnaissance extended using immutable paths in F21-F26; no product tests or live writes. No missing original archive paths or test IDs in successor.

## Material findings and disposition
| ID | Finding | Evidence / reason | Revision / gate | Tests | Disposition |
|---|---|---|---|---|---|
| AR01 | Broad stabilization dependencies | planning/campaign.json /edges; planning/01-execution.md: V1 requires I/R/H/Q to depend on S, while prose says only applicable baseline and independent lanes. Coarse machine dependency can hold unrelated work. | Split exact G trust gate, make S disposition only; S07 full Intelligence release gate in Q. | G01 G02 G03 S08 S07 Q01 Z02 Z04 | Fixed in V2 plan; actual qualification NOT_RUN. |
| AR02 | Offline validation can self-confirm | Resolver JSONSDKValidationGateway, F21: graph_delta step returns passed; expected package/contract/dependency fields copied from remediation plan; supplied validation_result_id accepted. No independent graph change proof in this adapter. | V plus SD-08/RE-08; prohibit fixture authority and require actual before/after evidence before remote R. | V01 V02 V03 V04 R01 R08 | Source gap remains open; addressed by mandatory plan tests. |
| AR03 | Historical event matching is not source prevention | Intelligence compilation/emitters.py, regression.py, publication/assembler.py, F22: Placeholder regex and event-based SDK candidate selector; fixture compares event keys; assembler admits promotion_eligible based on event regressions. | T early source-evaluator feasibility; K actual source witnesses and signed executable member gate; prefer existing rule. | T01 T02 T03 K03 K04 K06 L09 | Source gap remains open; mandatory T/K/L evidence. |
| AR04 | Pack activation is not real evaluator binding | LSP runtime/analysis_service.py, analysis/models.py, F23: Default runtime UnavailableAnalysisSession; PackContext carries metadata. Actual startup/pack-member evaluator path remains unproved. | B real installed runtime startup; L present/absent/retired/rollback differential, not mere pack presence. | B06 L02 L09 | Source gap remains open; mandatory B/L evidence. |
| AR05 | Corpus ingress is not effectiveness admission | Intelligence ingestion/http_ingress.py, lsp_telemetry.py, effectiveness-outcome.schema.json, CLI, F24: Native LSP input projected to corpus; P6 is separate store/CLI and pack/rule mandatory for outcome, not all native events. | M independent actual bridge/catalog/replay proof before L; preserve corpus-only Unknown, no fabrication. | M01 M02 M03 M04 L06 L07 L10 | Source gap remains open; mandatory M/L evidence. |
| AR06 | Per-rule attribution may mix unmatched data or identities | Intelligence compilation/candidates.py, publication/assembler.py, F25: Fallback to unattributed effectiveness; candidate identity contains analysis/snapshot, published rule ID derives from candidate. | K07 version-aware and eligible evidence; M exact catalog, distinguish pooled context from observed rule efficacy. | K07 M02 L08 L10 | Source behavior verified, actual attribution proof open. |
| AR07 | Ephemeral workflow outbox durability unproven | Resolver pinned workflow, F26: Failure artifact upload is not re-drive proof after runner exit/expiry/lost response. | I07/R06/R07/C02 actual existing re-drive owner and idempotency. | I07 M03 R06 R07 C02 | Source gap remains open; required durability proof. |
| AR08 | Selected-green repair could omit original failure | V1 R03 and CO-03; Core #423/#424/#419, F02/F04: V1 requires actual required checks but selected PR coverage can omit original failing deep/profile witness. | G/V/R require exact originally failed workflow/profile or approved equivalent plus required checks. | G02 V03 R03 R08 Q02 | Fixed plan ambiguity; product proof NOT_RUN. |
| AR09 | Release sequencing needs explicit prerequisite separation | V1 AS-06, A04/H01, release rollout: Repeat integrated SDK/Assurance/Harness as applicable near Assurance release can be read as waiting for its own dependent consumer. | A producer tuple before H, package vs operational claim; reader-first if necessary, installed replay separately. | A05 A04 H01 H05 Q01 | Fixed ordering ambiguity; actual trust/release blocked pending evidence. |
| AR10 | No explicit all-nine actual CI closeout row set | V1 S/Z and F01/F19: Inherited org ruleset is not actual CI verification or deployed consumer readiness; V1 census but not clearly explicit per-repo end disposition. | CO-09/S08/Z04 per-repo coverage/stamp/nightly/owner/release, separate from primary loop. | S08 Z02 Z04 | Fixed plan reporting; actual checks pending. |
| AR11 | Case applicability and phase ownership ambiguous | V1 acceptance matrix note, S includes PR Repair but P independent: No per-case gate class; optional quick fix may appear mandatory, unrelated independent success may look required. | Gate classes PRIMARY_REQUIRED, INDEPENDENT_LANE, APPLICABILITY_CONDITIONAL L04; S07 release gate Q; PR Repair P. | L04 PR01 S07 Q01 Z02 Z04 | Fixed active DAG/matrix/prose; approval-dependent cases remain NOT_RUN. |
| AR12 | Privacy and efficacy terms too broad | V1 design/01; native LSP telemetry schema, F24: Saying no identity can obscure valid opaque installation/session IDs; diagnostic exposure or dismissal not causal prevention or confirmed false positive. | Native scoped opaque IDs only, nested unknown-field privacy, explicit event disposition/actual controlled correction. | M04 L05 L07 L10 | Fixed plan distinction; real native behavior NOT_RUN. |

## Full member coverage and alignment
| Original member | Review outcome |
|---|---|
| `01-intent-and-decisions.md` | Preserved O01-O07 and D01-D11, clarified pack activation and added D12-D17 as proposals. |
| `02-source-baseline.md` | Retained pinned F01-F20/U01-U12 and added six source findings and four proof unknowns; no unsupported live claims. |
| `PACK-VALIDATION.md` | Replaced structural-only report with actual predecessor/successor and test limitations. |
| `README.md` | Updated entrypoint and exact gates; primary user goal and sibling preserved. |
| `SHA256SUMS.json` | Regenerated final full manifest, verify exact archive bytes. |
| `design/01-architecture-and-contracts.md` | Preserved owner boundaries; corrected local activation vs enforcement, opaque IDs and validation/pack/outcome proof seams. |
| `design/02-learning-and-effectiveness.md` | Preserved corpus/metrics privacy and native mechanisms; corrected deferred candidate and efficacy semantics. |
| `planning/01-execution.md` | Regenerated table from exact DAG; explicit exit prerequisites, scoped shared authority. |
| `planning/02-placement-and-priority.md` | Updated qualitative alternative/parallel sequence; no quantified SV. |
| `planning/03-traceability.md` | Regenerated from authoritative local acceptance matrix. |
| `planning/campaign.json` | 19 acyclic phases, exact joins, explicit disposition-only edges, predecessor digest. |
| `verification/01-vertical-slice.md` | Strengthened real independent witnesses and false-green controls; all original operational steps retained. |
| `verification/02-release-rollout.md` | Reader/producer ordering, independent lanes and actual released artifact replay. |
| `verification/acceptance-matrix.yaml` | All original case IDs preserved; 25 new falsifiers, explicit gate classes, S07 moved to before-release Q gate. |
| `workstreams/01-core.md` | Exact canary trust + all-nine actual CI disposition, protect shared surfaces. |
| `workstreams/02-sdk.md` | Actual public rule/validation capabilities; no duplicate scanner, private imports or fabricated identities. |
| `workstreams/03-intelligence.md` | Source executable candidate proof, attribution bridge, score/identity limits, early deep fix/full release gate. |
| `workstreams/04-resolver.md` | Independent graph/validation, actual original failed profile and outbox re-drive. |
| `workstreams/05-lsp.md` | Real runtime factory and active verified rule member differential. |
| `workstreams/06-assurance.md` | Producer release before H; actual evidence and authority preserved. |
| `workstreams/07-harness.md` | Local prep early; independent hosted trust gate, no extra mandatory CI hop. |
| `workstreams/08-observability.md` | Applicable event family, package and runtime-adoption separate; no collector. |
| `workstreams/09-pr-repair.md` | Independent P stabilization, preserve standalone owner. |

## Adversarial sequence tests
- Unrelated PR Repair/Harness/observability or global backlog red: R can proceed only if exact G/E/I/T/V proof passes. Z must still disposition independent lane.
- Intelligence unrelated deep red: already-qualified isolated receiver proof may proceed; no new Intelligence release before S07; if candidate health affected, I blocks.
- Source event fingerprint has no executable rule, or SDK binding not available: T fails early; K cannot sign executable prevention, L cannot fake complete.
- Same file adds unplanned dependency; expected graph copied: V fails, no remote R. Old-head or selected green omits original failed profile: R fails.
- Pack installed with no rule execution: B/L fail. Baseline same diagnostic does not establish incremental pack effect.
- Corpus accepted native event with unknown pack/rule or failed outcome write: M/L fail or remain corpus-only with explicit Unknown. No duplicate replay or guessed attribution.
- Assurance release required by Harness: A producer proof and publication before H, no reverse edge; hosted claims still blocked.
- Shared Core/SDK changed during campaign: exact applicable G/consumer receipts selectively revalidated, ownership reservation and rollback; sibling remains protected.

## What survived and what is still blocked
Original primary closed loop, all nine repositories, native ownership boundaries, advisory learning, existing CI and governed publication, explicit telemetry consent, independent trust/adoption lanes and release/rollout remain. All original case IDs and members retained. Plan-level corrections do not fix code. Actual full failure logs, current canonical authority/compiled GAR/PEC, real receiver, SDK validator and evaluator, rule eligibility, installed Cursor, outcome mapping, trust and release proof remain P0 and runtime obligations. No independent reviewer or isolated agent run; no architecture-perfect guarantee. See validated observational predecessor receipt in `review/evidence-assessment-v1.yaml`.
