# Foundation (.github) — campaign scu-2026-12 lane brief

Repository(ies): Quantum-L9/.github (write); Quantum-L9/l9-semantic-compiler-engine and Quantum-L9/Cursor-Governance (read-only for this lane) | Lane CTO: session_01FYrDGWbkprVzGm95NW8jvC | Master: session_01FYrDGY19Xaq4HRy7MFRg3g | As of: 2026-12-06 17:54 EST | Coordinates: Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39

Lane id prefix: **FND**. Sources:
- `msgs-foundation.txt`, the master↔session message extract. It ends 2026-12-06 17:46 EST.
- `operator-input.txt`, the verbatim operator messages.
- `decisions.json` D1–D15.
- The launch prompts F-github, FA (auditor), F-ADMIT, F-ACTIVATE, FOUNDATION-CTO and F-BIRTH, plus `F-queue.md`.
- `pack/G0/census-foundation.receipt.yaml` and `pack/G0/operator-direction-2026-12-06.yaml` (sha256 07d810ab…).
- The roadmap docs from .github #308 at 271e7d84.
- A late Foundation CTO status the coordinator relayed at 17:48 EST.
- Live REST reads (`gh api --method GET`) at 2026-12-06 17:54 EST.

Times are EST (UTC−5). "M@hh:mm" means a master message at that EST time on the date given. "O@hh:mm" means an operator message.

---

## 1. Mission and scope

**Mission.** Mechanically realize and use semantic meaning that is already admitted in the Semantic Foundation (Quantum-L9/.github). Admit successors only where a witness proves them necessary. Optimize for "independently verified production throughput, not the number of admitted patterns, schemas, profiles or semantic releases" (O@2026-12-06 12:25).

The Foundation lane began as the campaign's P/A/V upstream leg; the roadmap is .github PR #308. It now carries four workstreams in one repository.

| Workstream | Content | Writer |
|---|---|---|
| **F-series (SCU)** | F0 census, F1 reference closure (selector-model@2), F5 port_obligation_ir, F6 pattern successors. Issues #305 (Dependency target binding), #306 (harness data files), #307 (RepositorySpec authority), #304 (State fixture context). Release train v3.48.0 → v3.52.0. | Catalog writer |
| **v3.48.0 admission** | ChatGPT actor, chatgpt-web surface, and two identity-assurance schema changes. Operator-confirmed subject; admission record PR #318. | Catalog writer |
| **CG-ARC-01 Foundation side** | G0 census done. POLICY lane on `policies/**`: org-policy 4.1.0 reconciliation, verifier closure (D6), and D19/D20 org enforcement (#293–#296, #282). | POLICY |
| **CG-ARC-01-BIRTH** | Normalize repository-birth and distribution policy into `policies/repo-classes.yml`. PR #319. | BIRTH |

**Out of scope:**
- LawIR (separately authorized campaign).
- New pattern families, ProductKinds, IR families or primitives without an insufficiency or representation-loss witness.
- Fleet-wide migrations.
- Memory hook activation.
- Docker, production-server and deployment changes.
- Blocking Website-Bot, Cog, factory, CI, CEG, EIE or Memory work on Foundation cleanup.

Sources: O@12-06 12:25, FOUNDATION-CTO.md and F-ACTIVATE.md.

## 2. Authority boundary

**The lane alone may do** (the lane CTO decides, per the M@17:19 standing directive and the operator's 17:18 friction requirement):
- Sequence and assign the three writers and route audits.
- Answer its agents' lane-local questions.
- Decide anything already settled by architecture, operator direction or a prior master answer.
- Ask the compiler CTO (session_01FYrDGWqhjEWLQJ6VRnx46H) directly for candidate-only evidence runs (M@17:19).
- Decide admission-record flips that follow a merged precedent (M@17:27).
- Coordinate directly with the Cursor-Governance CTO (session_01FYrDGW2Q8cMDHfRpVvLxCH) on transplant classification (M@17:33).
- Publish candidates through `make pr`.

**Goes to the master**, naming escalation class (1), (2) or (3) (M@17:19):
1. Crosses repositories or campaigns, freezes a contract or interface, touches a gate, widens scope, or touches a protected path.
2. Needs context only the master holds.
3. Needs an operator decision: merge or admission, Docker or protected files, credentials, security-alert dismissal, production.

Report to the master only merges, ready-for-merge lines, exact admission packets and escalations. No status-only messages (M@17:19, O@16:56, O@17:19).

**Reserved for the operator:**
- **Every .github merge.** D4: "every .github PR is yours". Neither the lane CTO nor the master merges without the operator's authorization.
- **Launching every .github session.** D6 (O@2026-12-05 15:52): "All work in .github must be done by a session I start."
- Final semantic admission (each exact subject: tree + digest).
- Final org-policy admission and signing. 4.1.0 stays unsigned.
- Trust-root provisioning.
- Material authorization-policy changes.
- Live org-control changes, including activation of D19/D20 scheduled org mutation.
- Production Memory hook activation.

Sources: D11, D12, pack/G0/operator-direction, M@17:40.

**Write sets** (the three-writer collision map; M@16:40, M@17:33, FND CTO@17:40, M@17:40):

| Writer | May write | Must not write |
|---|---|---|
| Catalog writer (session_01FYrDGWE4r8dELAavjbq181) | `semantics/**`; manifests (`generic_compiler_manifest.yaml`, `compiler_contract.yaml`); `scripts/validate-semantics.py` RC/SC checks; `docs/semantic-foundation/**` release records; `docs/adr/**` (it is the only ADR author); `docs/candidates/scu-2026-12/**` | `policies/**` (an automatic audit finding). v3.48.0 records, except the scoped admission-flip exception in FND-D45. @1 profiles and schemas (must stay byte-identical). |
| POLICY (session_01FYrDGWNMBWPxrBWFPkxGFP) | `policies/**` and its tests and CI, minus BIRTH's paths; D19/D20 PRs #293–#296 and #282 follow-up | `semantics/**`, which goes through the catalog writer. BIRTH's paths, which go through the FND CTO to BIRTH. |
| BIRTH (session_01FYrDGVy7S4MbZyiTPUSNeu) | `policies/repo-classes.yml` (plus its schema), `ops/repo-class-profile.js`, `ops/build-seed-payload.js`, `ops/test-repo-class-profile.js`, `docs/REPO_BIRTH_PROFILES.md`, `docs/DISTRIBUTION.md` | `semantics/**`, `generated/**`, `docs/adr/**` (it requests ADR numbers), `docs/semantic-foundation/**`, `docs/candidates/scu-2026-12/**`. Files held by open #282, #287, #293, #294 and #296. |
| Auditor (session_01FYrDGWRdPBPvdxrsk4Wfpj) | Auditor test files on lane PR branches (or a format-patch in the verdict when a push is refused); verdict comments | Builder files, `semantics/**`, workflows, merges |

Before each publish, re-check open-PR file overlap between the three writers over REST (M@17:40).

## 3. Pool roster

| Session | Role | Brief / lane | Status |
|---|---|---|---|
| session_01FYrDGWbkprVzGm95NW8jvC | .github Foundation CTO (`/lcto`), integration architect; writes no code | `launch/FOUNDATION-CTO.md`; adopted by the master at 17:05 | active (last message 17:46 extract; late status 17:48) |
| session_01FYrDGWE4r8dELAavjbq181 | "Coding Agent 2 - .github": **single catalog writer** (`/coding-agent`) | `launch/F-ACTIVATE.md` (supersedes F-ADMIT); operator-launched about 16:40, adopted M@16:40 | active. Queue (late status): #318 recut, then #316/#317, then F1-closure-1 and #307, then #288 spec. |
| session_01FYrDGWNMBWPxrBWFPkxGFP | "Coding Agent - .github" (Coding Agent 1) | `launch/F-github-launch-prompt.md` | active. History: F0–F6 builder (2026-12-05); G0 census author, read-only (census sha256 e1b1eef0…3d, 23,943 bytes); since 17:40, lane **POLICY**, the second writer (policies/**). Since 17:48, P0 owner of D19/D20 (#293–#296, then #282). |
| session_01FYrDGWRdPBPvdxrsk4Wfpj | Independent .github **Auditor** ("FA") | `launch/FA-github-auditor-launch-prompt.md`; scope per M@16:41; reports to the FND CTO since M@17:05 | active. Binding: Cursor-Governance main @76fcb8c7 (per its 17:48 verdicts). |
| session_01FYrDGVy7S4MbZyiTPUSNeu | **BIRTH** (Coding Agent 3), CG-ARC-01-BIRTH | `launch/F-BIRTH-launch-prompt.md`; operator-launched (D13) | active; published #319 (B1). B0 census output UNKNOWN to this brief. |
| session_01FYrDGWUmPn8vDyHbJQFe8q | Compiler **P3** (compiler-lane coding agent; consumer of F1 ids) | compiler lane, not this pool | external dependency; received provisional F1 ids M@16:50, M@17:04 |
| session_01FYrDGWqhjEWLQJ6VRnx46H | Compiler CTO (candidate-only runs) | compiler lane | external |
| session_01FYrDGW2Q8cMDHfRpVvLxCH | Cursor-Governance CTO (transplant counterpart) | CG lane | external |
| session_01FYrDGZkHcvjgANpYL5TGsc | Independent G0 assessor | CG-ARC-01 | external; assessment of the census was relayed 2026-12-06 17:17 EST; verdict pending (census receipt) |

The 2026-12-05 `campaign.json` pool lists "foundation-builder" (…NMBWPx) and "foundation-auditor" (…RdPBP). It predates the roles above.

## 4. Work items

Live REST read at 17:54 EST. Main is `aa103864`. "Core" means the required check `Analyze (central Core)`.

| Item id | Description | PR | Head (short) | State | Evidence | Next step |
|---|---|---|---|---|---|---|
| FND-W01 | F0 Foundation census (candidate doc) | .github#310 | c6627978 | merged 6956b1ca (2026-12-06 10:23) | AUDIT FAIL @4ea1fedd (12-05 17:32); AUDIT PASS @c6627978 (12-05 18:40) | none (candidate evidence only) |
| FND-W02 | F5 port_obligation_ir candidate doc | .github#311 | dc4c3755 | merged 9502e953 (10:24) | FAIL @fb7516ca (12-05 18:28); PASS @dc4c3755 (12-05 19:48) | none |
| FND-W03 | F1 reference-closure candidate doc | .github#312 | 61ad5f26 | merged 74f549fd (10:24) | FAIL @dd856305; PASS @61ad5f26 (12-05 19:19) | none |
| FND-W04 | F6 pattern successor candidate (16 successors) | .github#313 | a88ed8d6 | merged 62055483 (10:24) | FAIL @06a8e129; PASS @a88ed8d6 (12-05 19:21) | superseded by W05 review |
| FND-W05 | F6 lifecycle-phased review: 6 of 16 successors needed; F6-Q1 = (b) recorded with E1–E7 | .github#314 | cfae3df7 | merged aa103864 (17:29, squash) | FAIL @00c94601 (16:58); PASS @cfae3df7 (17:14); Core green | **Promotion BLOCKED** (SF-PR-AUDIT): replay consumer closure; no implicit "latest"; @1 meaning preserved. Compiler E1–E5, E7 run requested M@17:11. |
| FND-W06 | v3.49.0 candidate: F1 selector-model@2 + auditor-execution@2 + strategic-planner-value@2 (+ compose@2) + RC-038; F5 port_obligation_ir + RC-035 successor clause; RC-039 | .github#315 | ad53cb10 | merged **86f4581a** (17:29) | FAIL then PASS @ad53cb10 (17:18 / 17:19); Core green | **Promotion BLOCKED** until these witnesses exist: cross-source invalidation; typed refusal of a missing ref; a duplicate ref resolves once; a v1 consumer refuses v2 syntax; independent equivalence of regenerated projections; remaining output schemas resolved; a real compiler rehearsal. F5: exact source/subject/profile binding, duplicate rejection, stale-input refusal, no partial-as-complete. The "F1-closure-1" queue item is UNKNOWN beyond this. |
| FND-W07 | v3.48.0 admission record (ADR-045). Subject: tree 13fc1cf1ac2d386bf567c9322fe45efa6f9c9db3, digest sha256:5cc91e42d6ac396a3457e7305d40f357386edc3504623ec9a87710f1c7c35901 | .github#318 | a75237fc | **held** (open, base main, mergeable clean) | Core success @a75237fc; **no AUDIT verdict**. The head moved after the HOLD directive (commits 14378d59 at 17:47 and a75237fc at 17:48 flipped to "admit"); the directive verified 27cadb38. Whether the recut meets the directive is UNKNOWN. | Recut on current main. Record three coordinates (subject tree, decision revision, repo HEAD). State that v3.49+ is NOT admitted. Verify #303 min-cardinality compatibility. Replay SC-008 in merge order with #318 first. Auditor PASS, then the exact owner admission packet to the master, then the operator authorizes the merge. |
| FND-W08 | #305: v3.50.0 implementation-ir@2 public_programmatic_surfaces + l9.binding/python-dependency-package@1 | .github#316 | 6567e7a9 | **blocked** (open, retargeted to main, mergeable blocked) | PASS @6567e7a9 (17:24) **voided** by FAIL @6567e7a9 (17:48; auditor test `test_ir2_audit_dependency_binding.py` sha256 13f0b563…). Core has not run at the head. | Remediate: select the binding by resolved target (Python ecosystem via pyproject binding, distribution form, profile, hosted-Memory exception), not ProductKind alone. installable_artifact must require the exact pyproject binding. Add 5 negative witnesses. Then integrated Core CI and candidate merge. No operational claim before the Cog rehearsal. |
| FND-W09 | #306: v3.51.0 harness-surface@2 data_files | .github#317 | 58a0088e | **blocked** (open, stacked on #316's branch) | PASS @58a0088e (17:27) **voided** by FAIL (17:48). Master-confirmed defect: `scripts/fixture_conformance_ir.py@58a0088` dedupes data_files on raw strings (`paths.count(p)`), so "docs/specimen.yaml" and "docs/./specimen.yaml" both pass. | Canonical path identity through the existing containment machinery. Add a normalized-duplicate negative witness. At realization: containment, symlink-escape refusal, raw-byte digest, missing-file refusal. Then Core CI and candidate merge. Promotion waits on the State rehearsal. |
| FND-W10 | #307: v3.52.0 l9.schema/repository-spec@1 from the engine and Cog witnesses | .github#320 | a45724b2 | open, stacked on #317's branch, no Core run, no audit | published 17:50 | Queued after #316/#317 remediation (late status). Re-stack once its parents move. |
| FND-W11 | #304 State fixture-context idempotency key | none | n/a | **parked UNKNOWN** | M@17:02 | Needs the gate-sdk / l9-state answer: does the Gate invocation context carry an idempotency key? fixture-ir@2 proceeds only on a positive answer. |
| FND-W12 | Roadmap: Semantic Foundation activation analysis | .github#308 | 271e7d84 | open, conditional | Core success; `check` ×2 failed; mergeable unstable; no audit | Conditional docs merge only if it carries no executable or semantic authority (SF-PR-AUDIT). |
| FND-W13 | D20 vulnerability-alerts enforcement fix | .github#295 | 8fea09dc | held, blocked | no audit | POLICY P0: fold in #296's witnesses (fail on predecessor, pass on fix); implement D20's six outcomes; read-only org impact assessment |
| FND-W14 | D20 independent tests | .github#296 | 0b959995 | blocked | none | Fold into #295; never merge alone |
| FND-W15 | D19 governance-distribution app-token binding | .github#294 | d4186acf | held, blocked | none | POLICY: qualify D19 with #293 folded in. Scheduled mutation stays DORMANT behind an operator canary gate. |
| FND-W16 | D19 independent tests | .github#293 | 4422b6d5 | blocked | none | Fold into #294 |
| FND-W17 | Dependabot actions bump | .github#282 | 9d32219d | blocked | none | Integrate after D19 is coherent; keep SHA pins |
| FND-W18 | gate-sdk semantic identity collision spec | .github#288 | 90fab58f | blocked | none | Catalog writer, 4th in queue: revise the spec. Records differ by source class, so investigate source-class-qualified identity, namespaced composition, or a versioned profile successor. Reject a global unqualified-id rename absent a necessity witness. Update the stale v3.47 target. |
| FND-W19 | Vendored CodeRabbit schema, network-free test | .github#287 | 012288fd | blocked, conditional | none | Conditional merge after current-head offline replay, byte-integrity enforcement and CI |
| FND-W20 | BIRTH B1: one resolved distribution policy in `policies/repo-classes.yml` | .github#319 | 8f32de38 (moved from 7d88dcf1 during this read) | open, base main, mergeable clean | Core success @7d88dcf1; no audit verdict; files are all within BIRTH's write set | B0-5 classification with the CG CTO. Audit. Then ready-for-merge to the master. |
| FND-W21 | POLICY P1: verifier closure (D6) for `policies/` | none yet | n/a | not started (P0 read-only evidence first) | FND CTO@17:40 | After D19/D20 P0, per the late status |
| FND-W22 | G0 Foundation census (CG-ARC-01) | transcript CENSUS-CHUNK 1/1 | n/a | complete; assessment pending | census receipt: 23,943 bytes, sha256 e1b1eef0…3d, coordinate 62055483 | Assessor verdict (session_01FYrDGZkHcvjgANpYL5TGsc) |
| FND-W23 | CI-1: `labeler.yml` startup_failure on every PR | none | n/a | open finding, not blocking | writer @16:57; root cause UNKNOWN (Actions permissions API 403) | Owner: the .github CI/workflow plane or org Actions policy. Unassigned. |
| FND-W24 | Compiler candidate-only runs: (a) /v2 payload schemas for #315; (b) implementation-ir v2 emission for #316; (c) F6 E1–E7 qualification for #314 | compiler lane | n/a | requested (M@17:11, M@17:19); receipts go to the FND CTO | UNKNOWN whether any receipt has landed | Re-pin to new heads after #316 remediation |

Earlier PRs in the 4-day window, for lineage:
- #303 (v3.48.0 candidate, bb5bce5d) merged 7ed3ac56 on 2026-12-03 20:33.
- #302 (admit v3.47.0, ADR-044) merged 95015fcb on 2026-12-03 13:12.
- #301 (v3.47.0 candidate) merged 4bb69ca1 on 2026-12-03 12:42.
- #299 (v3.46.0 admitted, ADR-043) merged acbd296b on 2026-12-02 21:33.

None of the four has an `AUDIT PASS` comment; they predate this campaign's auditor.

## 5. Decision ledger

Column legend: **By** O = operator, M = master, L = lane (Foundation) CTO, A = auditor. **Basis**: an operator direction id, an escalation class 1/2/3, "settled" architecture, or a precedent.

| id | When (EST) | Question | Decision | By | Basis | Source | Status | Downstream impact |
|---|---|---|---|---|---|---|---|---|
| FND-D01 | 12-05 15:52 | Who runs .github work? | Only operator-started sessions; the master emits launch prompts and adopts | O | D6 | O@15:52; decisions.json D6 | active | Every .github session is operator-launched; CTOs never launch one |
| FND-D02 | 12-05 16:08 | Who audits .github PRs? | A second operator-started auditor session; the master relays CTO AUDIT | O | D7 | O@16:08; D7 | active | The Auditor exists; it never audits its own work |
| FND-D03 | 12-05 16:10–16:11 | Auditor-binding blocker | "launch just the auditor-binding fix now" → CG lane G1 (#1523) | O | — | O@16:11 | closed (G1 merged e94ed397, M@12-05 17:24) | Auditor binding restored |
| FND-D04 | 12-05 16:16 | Topology, mutation surface, merge authority, witnesses (D1–D5) | All A. Foundation lane = operator-started builder + auditor. **D3:** candidates only, one batched owner admission per phase gate. **D4:** "every .github PR is yours". D5: l9-state and l9-cognitive-runtime read-only witnesses. (D2 set the configured model for all sessions.) | O | D1–D5 | O@16:16; decisions.json | D3 mutation surface **superseded by FND-D20/D24** (semantics/ writes via the catalog writer); D4 active | Operator merges every .github PR |
| FND-D05 | 12-05 16:25 | Builder mode proof | Write CTO-STATUS coding_agent_mode before commit; not ACTIVE means CTO-BLOCKER | M | settled (mode gate) | M@16:25 | active | Applies to all writers |
| FND-D06 | 12-05 16:38 | F5 scope | ASSIGN F5; write only `docs/candidates/scu-2026-12/**`; never `semantics/**` | M | D3 | M@16:38 | superseded by FND-D24 | #311 |
| FND-D07 | 12-05 16:39 | Auditor binding before #1523 merged | REBIND to CG #1523 pre-merge e3183167; first CTO AUDIT #310 @4ea1fedd | M | class 2 | M@16:39 | superseded by FND-D10 | — |
| FND-D08 | 12-05 16:46–16:47 | Host refuses the auditor's push | Fallback: format-patch inside the AUDIT FAIL comment; the builder applies it byte-for-byte with `git am`; sha256 verified at the next head; never edit auditor files | M | settled | M@16:46, M@16:47 | active (used on #310, #314) | Standing remediation protocol |
| FND-D09 | 12-05 17:04 | F5-D1..D4 | Admission decisions; batch them to the operator at the phase gate; leave #311. ASSIGN F1 (spec F1-1..F1-7, including F114-1 roots) | M | D3 (class 3) | M@17:04 | closed by FND-D17 | — |
| FND-D10 | 12-05 17:24 | Auditor binding after #1523 merged | Bind from CG main e94ed397; audit #310 (with F114-1) and #311; "every .github merge is the operator's" | M | D4 | M@17:24 | active (binding since moved to CG main 76fcb8c7) | — |
| FND-D11 | 12-05 17:25 | F1-D1..D4; next work | F1-D1..D4 go to the operator batch with F5; ASSIGN F6 from compiler #112 evidence; never narrow rules | M | D3 | M@17:25 | closed by FND-D17 | #313 |
| FND-D12 | 12-05 17:35 | #310 AUDIT FAIL | Apply auditor patch (test sha256 bf73ecf9…); correct F0-1 (28/48/76 pins), F0-3 (two unclosed profiles; 12 explicit-root), F0-5, F0-6 | M | settled | M@17:35 | closed (PASS @c6627978) | — |
| FND-D13 | 12-05 18:31 | #311 AUDIT FAIL (F5-2) | Fix against the auditor test (sha256 f150e846…) without editing it | M | settled | M@18:31 | closed (PASS @dc4c3755) | — |
| FND-D14 | 12-05 18:32 | Compiler F117-2: can the closure pull in a non-global invariant? | Check at 7ed3ac5. None found → record an invariant plus a fail-closed L9-UNKNOWN-001 rule. Some found → add a scope bound or escalate F1-D5. | M | class 1 finding | M@18:32 | closed (PASS #312 @61ad5f26 includes the check, M@19:17) | Fail-closed on non-global invariants carried into F-ACTIVATE |
| FND-D15 | 12-05 18:53 | Work order | #310 PASS → operator; work order #311 → #312 → #313; apply patches byte-for-byte | M | settled | M@18:53 | closed | — |
| FND-D16 | 12-05 19:30–19:44 | #311 stuck on the auditor test | The Auditor must either issue a corrected patch or confirm its test stands; then a verdict at dc4c3755 (carried PASS allowed for a pure base merge) | M | settled | M@19:30, M@19:44 | closed | — |
| FND-D17 | 12-06 10:17–10:23 | F1/F5 admission batch; #310–#313 merge | "accept all"; "Accept all F1-D1–D4 and F5-D1–D4 recommendations. Authorize merging #310–#313 as candidate evidence…These merges do not themselves admit canonical semantics." One coordinated .github CTO session. F1 is the priority. F6 adoption is not a prerequisite. Do not silently admit v3.48.0. | O | D3 phase gate | O@10:17, O@10:23 | active | F1-D1 new file selector_model_v2; D2 keep non-derived roots; D3 six profiles unchanged; D4 new RC. F5-D1 own IR; D2 record + both transitions; D3 v3.49.0; D4 RC-035 successor, solver UNKNOWN |
| FND-D18 | 12-06 10:23–10:24 | Merge #310–#313 | Merged as candidate evidence (#310 6956b1ca, #311 9502e953, #312 74f549fd, #313 62055483) | O (authorized) | FND-D17 | live REST; M@10:25 | closed | Inputs to F-ACTIVATE |
| FND-D19 | 12-06 10:25 | Auditor checklist for F-ADMIT | Check: one-hop bound and fail-closed; @1 byte-identical; independent auditor-execution@2 equivalence; L9-DERIVED-001 as an explicit delta; F5 distinct from Port IR with no claimed consumer; v3.49.0 lineage from v3.47.0 with v3.48.0 untouched | M | FND-D17 | M@10:25 | lineage clause superseded by FND-D26/D34; the rest is active | — |
| FND-D20 | 12-06 12:25 | Foundation activation | OPERATOR DIRECTIVE "FOUNDATION ACTIVATION AND PRODUCTION VELOCITY". F6-D1 append-only conditional on proofs; D2 reuse successor_of; D3 selective adoption; D4 keep names; D5 reuse machinery. Review each precondition. Priorities F1/P3 > #305 > #307 > #306 > F5 > F6. "ping me when they're ready for another audit do not merge" | O | operator directive | O@12:25 | active (F-ACTIVATE supersedes F-ADMIT) | Catalog-writer lanes |
| FND-D21 | 12-06 12:26 | Rigor placement | "The danger is not excessive rigor. It is applying rigor at the wrong lifecycle boundary." Four phases; fail "proof gate too early" and "declaration as proof" | O | principle | O@12:26 | active | Every audit classifies by phase |
| FND-D22 | 12-06 16:29 | CG-ARC-01 G0 | Read-only Foundation census by Coding Agent 1 at 62055483; no writes; decline unauthorized parts | M | CG-ARC-01 G0 approval | M@16:29 | closed (census delivered, FND-D36) | — |
| FND-D23 | 12-06 16:31 | Governing architecture | Operator direction items 1–9 relayed verbatim (.github owns universal semantics and org policy; transplant only missing meaning; reuse; registration ≠ admission ≠ compilation ≠ verification ≠ acceptance; reconcile 4.1.0; single catalog writer; release by closure; Memory hooks off) | O (relayed by M) | operator direction | M@16:31 | active | All lanes |
| FND-D24 | 12-06 16:36–16:40 | Second .github writer | Operator launched "Coding Agent 2" (F-ACTIVATE). The master adopted it as the **single catalog writer**: policies/ read-only, no new sessions, the operator merges | O + M | D6 | O@16:36, O@16:40; M@16:40 | active | Collision map row 1 |
| FND-D25 | 12-06 16:41 | Auditor scope for F-ACTIVATE | In scope: semantics/**, manifests, validator, v3.49.0 records, F1/F5/F6 ADRs, tests. Automatic findings: policies/, v3.48.0 changes, unjustified workflows, @1 changes, skip/xfail, merges. Phase classification required. | M | FND-D21 | M@16:41 | active (v3.48.0 exception in FND-D45; policies/ carve-out for POLICY in FND-D52) | — |
| FND-D26 | 12-06 16:41 | R-1: release ordering with v3.48.0 open | **Option A.** v3.49.0 is the next directory after v3.48.0. MANIFEST: v3.47.0 last ADMITTED, v3.48.0 open dependency, delta vs the v3.48.0 tree. v3.48.0 untouched. One v3.49.0 PR (F1 and F5 separate commits); F6 a separate docs PR. **No folding v3.48.0 into v3.49.0.** | M | operator item 8 | M@16:41 | lineage wording superseded by FND-D34/D40; the no-fold rule is active | #315 |
| FND-D27 | 12-06 16:42 | Census return path | Send chunks to the master and the assessor session_01FYrDGZkHcvjgANpYL5TGsc | M | — | M@16:42 | superseded by FND-D36 (the agent may not message) | — |
| FND-D28 | 12-06 16:50 | Render request; F1-T1; #305/#306/#307/#304 | Publish v3.49.0 via make pr, then a candidate-only compiler render (no bundle, no hand-copy). **F1-T1:** record an owner-declared non-kind file list in the ADR (ADR-037 / v3.40.0 precedent); do not extend admission kinds. Issue fixes accepted as direction. #307 repository-spec is owner admission (candidate only). #304 stays UNKNOWN. P3 gets provisional ids. | M | ADR-043 D7; settled | M@16:50 | active | P3 provisional binding |
| FND-D29 | 12-06 16:53 | F6-Q1: how wildcard / whole-ledger consumers get "current" | Approved: (c) admit no F6 successor now, plus two phase-2 checks (ARCH-PATTERN-001 uniqueness, successor_of lineage) = RC-039. Option (b) held for the operator. Count the wildcard profiles and records. | M | class 3 for (b) | M@16:53 | (b) part superseded by FND-D32; (c) and RC-039 active | RC-039 in #315 |
| FND-D30 | 12-06 16:56 | Reporting form | Times only in EST; report merges and what blocks merges, not auditor activity | O | — | O@16:56 | active | Reporting |
| FND-D31 | 12-06 17:02 | 305-Q1 and OWN-1 | **305-Q1 = (a):** item shape from the Cog witness {id, capability_ref, contract_ref} (sce fea45a69 `docs/evidence/cog-rebirth-01/W2/run1/product/product-topology.yaml:154-157`); no surface_ref or implementation_ref; implementation-ir@2 + python-dependency-package@1; not (b). **#306 = (b)** harness-surface@2 data_files. **#307 = (a)** RepositorySpec only, authored from witnesses (no schema bytes exist; compiler `validate.py:340-384` checks only 6 keys); WorkflowSpec later. **#304** parked UNKNOWN (owner gate-sdk). | M | evidence- and direction-determined | M@17:02 | active (#305 binding-selection rule refined by FND-D54) | #316, #317, #320 |
| FND-D32 | 12-06 17:02 (master stamp "22:10Z") | F6-Q1 | **Operator: (b).** "Resolve patterns by exact versioned semantic identity…Do not introduce a global latest-version selection mechanism or force migration of the 11 whole-list profiles…Receiving multiple revisions must not implicitly select, adopt, combine or substitute them." Evidence E1–E7 required. | O (relayed) | class 3 | M@17:02 | active (the count corrected to 10 by the Auditor, FND-D35) | #314 E1–E7; compiler qualification run |
| FND-D33 | 12-06 17:02 | v3.48.0 | **Operator: ADMIT** the intended additive delta (ChatGPT actor, chatgpt-web surface, two identity-assurance schema changes). Do not reuse the obsolete chatgpt-connector digest. Present only an `ADMIT-SUBJECT` line. | O (relayed) | class 3 | M@17:02 | superseded by FND-D46 (exact-digest confirmation) | — |
| FND-D34 | 12-06 17:04 | R-1 after ADMIT | Add the v3.49.0 record to #315 now; its MANIFEST names v3.48.0 as last admitted; v3.48.0 bytes untouched | M | FND-D33 | M@17:04 | superseded by FND-D40 (evidence order) | — |
| FND-D35 | 12-06 17:05 | Auditor reporting line; FND CTO adoption | Auditor reports to the FND CTO (option a). The master restates binding decisions (F6-Q1 b with 10 profiles, v3.48 ADMIT, R-1, 305-Q1, #306, #307, #304). The FND CTO reports MERGED / MERGE QUEUE / BLOCKERS in EST. | M | FND-D30 | M@17:05 | active | Single routing line |
| FND-D36 | 12-06 17:05 | Census stranded (agent may not message) | Print the census in the transcript as CENSUS-CHUNK n/N with sha256; the master reads it via list_events; stay read-only | M | — | M@17:05 | closed (CENSUS-CHUNK 1/1, sha256 e1b1eef0…3d) | Assessor relay 17:17 |
| FND-D37 | 12-06 17:11 | v3.48.0 exact subject | Writer: `ADMIT-SUBJECT v3.48.0 13fc1cf1… sha256:5cc91e42… verify=PASS`. Subject = 4 artifacts vs v3.47.0 admission 95015fcb; chatgpt-connector subject (fd8c16d) absent; full gate NOT RUN (chat gate) | L-pool evidence | — | writer@17:11 | evidence (feeds FND-D46) | — |
| FND-D38 | 12-06 17:13 | Launch scope | "i only launch agents that need access to .github…that's your job" | O | D6 | O@17:13 | active | Non-.github agents are the master's to launch |
| FND-D39 | 12-06 17:16 | Sweep results | FND CTO decides: (1) the v3.48.0 admission record goes in a **separate PR** via the existing mechanism; #315 keeps v3.47.0 as last ADMITTED until that record is on main ("declaration as proof" otherwise); re-cut v3.49.0 once. (2) semantics/**, manifests and validator confirmed in audit scope. (3) census holding. (4) #304 UNKNOWN. | L | lane authority; FND-D21 | FND CTO@17:16 | active | #318 |
| FND-D40 | 12-06 17:16 | Did ADMIT bind this exact digest? | **Option (b):** the operator had not confirmed this digest; publish the admission PR as a candidate and audit it; no merge until the operator confirms the exact line | M | class 3 | M@17:16 | closed by FND-D46 | — |
| FND-D41 | 12-06 17:18–17:19 | Escalation friction | Operator: "the CTO must resolve the most it can without the Master CTO". Master standing directive: decide downstream; escalate only class (1)/(2)/(3); name the class; no status-only messages. Operator: "IF nothing needs me then don't bother updating me." | O + M | operator requirement | O@17:18, O@17:19; M@17:19 | active | Lane autonomy |
| FND-D42 | 12-06 17:19 | Candidate-only compiler runs (class 1) | Run now: (a) #315 /v2 schemas, (b) #316 implementation-ir v2 emission. Receipts go to the FND CTO. The FND CTO may ask the compiler CTO directly in future and copies the master only on a blocker. | M | class 1 | FND CTO@17:19; M@17:19 | active | FND-W24 |
| FND-D43 | 12-06 17:21 | Merge readiness | `ready-for-merge 314 cfae3df7`, `ready-for-merge 315 ad53cb10`. #315's FAIL at the same head was superseded by PASS (scope criterion UNKNOWN → MET). Merge #315 before #316. | L | D4 route | FND CTO@17:21 | closed by FND-D47 | — |
| FND-D44 | 12-06 17:27 | V348-ADMIT-1: does R-1 forbid the admission flip? | **Option (a), ADR-044 precedent** (v3.47.0 admitted in 222d158): edit only v3.48.0's MANIFEST, README, RELEASE_VALIDATION and HASHES (status lines, ADR count, hashes). Semantics tree byte-identical. Flip only after operator confirmation. **Auditor carve-out** scoped to those 4 files and fields. Future precedent-following flips are the lane's call. | M | class 2/3; precedent | FND CTO@17:27; M@17:27 | active; execution timing superseded by FND-D54 (HOLD/recut) | #318 |
| FND-D45 | 12-06 17:29 | #314/#315 merge; v3.48.0; D-02; continuation | Operator **DECISIONS — PROCEED**. (1) #314 @cfae3df7 and #315 @ad53cb10 "approved as candidate artifacts only…Candidate merge does not constitute semantic admission, implementation qualification or consumer adoption." (2) **v3.48.0 ADMISSION CONFIRMED**: tree 13fc1cf1…, digest sha256:5cc91e42…; "grants no credentials, Memory access, domain bindings, execution authority or deployment authority"; "Complete ADR-045…Do not return for another architectural decision on this subject." (3) D-02: no exemption for L9-ORG-007; repair realization. (4) continue autonomously. | O | D9, D10, D11, D12 | O@17:29; M@17:30; decisions.json D9–D12 | active (the v3.48.0 recording path amended by FND-D54) | #318; promotion order |
| FND-D46 | 12-06 17:29 | Merges | #315 merged → **86f4581a**; #314 squash → **aa103864**, both via `stack_safe_merge.py` at exact heads | O (authorized) | FND-D45 | FND CTO@17:30; live REST | closed | v3.49.0 candidate record on main; F1 ids final at 86f4581 |
| FND-D47 | 12-06 17:30 | Execute V348-ADMIT-1 | Flip ADR-045 and the status lines, regenerate HASHES, verify byte-identity, audit, ready-for-merge | M | FND-D45 | M@17:30 | superseded by FND-D54 | — |
| FND-D48 | 12-06 17:32–17:33 | CG-ARC-01-BIRTH | Operator extends the .github campaign with a BIRTH agent if it does not collide. The master sets the brief: B0 read-only census; B1 one PR making `policies/repo-classes.yml` the single distribution policy; collision limits. Three dimensions (ProductKind / RepositoryClass / birth profile) never merged; zero new ledgers without a witness; production rollout separately authorized. | O + M | D13 | O@17:32; M@17:33; decisions.json D13 | active | #319 |
| FND-D49 | 12-06 17:33 | Governance vs operating plane | .github "is to become the governance repo"; Cursor-Governance "must become the operating plane". Coordinate the transplant **directly** with the CG CTO; classify entries GOVERNANCE-MEANING / OPERATING-REALIZATION / DUPLICATE; hand BIRTH the list as B0-5 | O + M | settled architecture | O@17:33; M@17:33 | active | BIRTH B0-5; POLICY D7 |
| FND-D50 | 12-06 17:39–17:40 | G0 census decisions D1–D8 | Operator direction (pack sha256 07d810ab…). **D1** defer org-policy admission, do not sign 4.1.0, resolve 4.0.0 predecessor applicability (no authority vacuum). **D2** reuse the authority model; registration ≠ admission. **D3** inherit repo registry. **D5** one grammar per identity. **D6** verifier closure: reuse UniqueKeyLoader; no new trust system. **D7** normalize by owner (the 14 missing equivalents are not 14 new concepts). Audit strengthening. ≤2 successor ADRs. Reserved owner packet. | O (relayed) | operator direction G0 | O@17:39; M@17:40 | active | POLICY lane |
| FND-D51 | 12-06 17:40 | Second writer | Coding Agent 1 becomes lane **POLICY** (policies/** + tests + CI). semantics/ still via the catalog writer. P0 read-only evidence (D1, D6, D7, D3, D5); P1 verifier closure. 4.1.0 unsigned. | L | lane authority under FND-D50 | FND CTO@17:40 | active (amended by FND-D52, FND-D56) | — |
| FND-D52 | 12-06 17:40 | POLICY/BIRTH collision | Accepted, with a fix: BIRTH owns `policies/repo-classes.yml` (+ schema) and the four ops/docs files; they are excluded from POLICY. POLICY's needs there go via the FND CTO to BIRTH. Re-check three-writer overlap before each publish. | M | class 1 | M@17:40 | active | Collision map |
| FND-D53 | 12-06 17:45–17:46 | Operator independent static PR review | **Directive SF-PR-AUDIT-2026-12-06.** **#318 HOLD + recut** (keep subject 13fc1cf1/5cc91e42; R-1 forbids folding into v3.49; three coordinates; state v3.49+ NOT admitted; #303 cardinality compatibility; exact owner packet). **#316, #317 remediate** (master-confirmed #317 raw-string dedupe at 58a0088). **#314/#315 promotion BLOCKED** pending the listed witnesses. **#293–#296 D19/D20** in order; activation **DORMANT** behind an operator canary gate. **#288 revise spec.** **#287/#282/#308 conditional.** Operating-model change: commission exact admission subjects; promotion order v3.48 → v3.49 closure → v3.50 → v3.49 pattern obligations → v3.51 → F6. "The highest-priority risk is accidentally admitting a later candidate while recording admission of an earlier one." | O (relayed by M) | operator directive; D14 | O@17:45; M@17:46; decisions.json D14 | active | Supersedes FND-D44 timing and FND-D47; reorders the catalog-writer queue |
| FND-D54 | 12-06 17:48 | Dispatch of SF-PR-AUDIT | POLICY owns D19/D20 as P0: fold #296 → #295; D20 six outcomes; read-only impact assessment; qualify D19 in #294 with #293; scheduled mutation DORMANT; #282 follows D19. Catalog-writer order: (1) #318 HOLD/recut (three coordinates, #303 compatibility, SC-008 replayed in merge order with #318 first); (2) #316, #317 remediation; (3) F1-closure-1 and #307; (4) #288 spec. #287 and #308 conditional. The v3.48.0 owner packet goes to the master after AUDIT PASS on the recut. | L | FND-D53 | late FND CTO status 17:48 (coordinator relay) | active | Queue in §9 |
| FND-D55 | 12-06 17:48 | #316/#317 verdicts under SF-PR-AUDIT | Auditor **voids its PASSes** and posts AUDIT FAIL at the same heads (#316 @6567e7a9 with new test sha256 13f0b563…; #317 @58a0088e); records the #317 miss | A | FND-D53 | PR comments 17:48; late status | active | #316/#317 not mergeable until re-audit |
| FND-D56 | 12-06 17:47–17:48 | Ledger record | decisions.json records D9 (#314/#315 candidate merge), D10 (v3.48.0 admission), D11 (D-02), D12 (continue; reserved packet), D13 (BIRTH), D14 (SF-PR-AUDIT relay) | M (ledger) | — | decisions.json | active | — |

Global operator decisions that touch this lane:
- D3 and D4 → FND-D04.
- D6 → FND-D01.
- D7 → FND-D02.
- D9 and D10 → FND-D45.
- D11 → FND-D45 item 3 (CG-ARC-01).
- D12 → FND-D45 item 4, plus §8.
- D13 → FND-D48.
- D14 → FND-D53.

D1, D2, D5, D8 and D15 concern other lanes; D15 is still pending.

## 6. Cross-lane dependencies

| Counterpart | Dependency | State |
|---|---|---|
| Compiler P3 (session_01FYrDGWUmPn8vDyHbJQFe8q) | Binds to the F1 ids. On main since 86f4581a: selector-model@2 file sha256 02df0220…633f; reference_closure; opt-in selector `$.invariants[?(@.id in $sources.contracts[*].source_invariants)]`; auditor-execution@2 aae9b046…; strategic-planner-value@2 6e8d62f1…; compose@2 03720697…; generic_compiler_manifest d07ba550…a180a | Ids are provisional until #315 is "audited" (done). Promotion is blocked by SF-PR-AUDIT; the binding may proceed as candidate only. |
| Compiler CTO (session_01FYrDGWqhjEWLQJ6VRnx46H) | Candidate-only runs: /v2 render (#315), implementation-ir v2 (#316), F6 E1–E5, E7 (#314) | Receipts UNKNOWN. Re-pin after #316 remediation. |
| Cursor-Governance CTO (session_01FYrDGW2Q8cMDHfRpVvLxCH) | B0-5 transplant classification; CG-ARC-01 D4/D7; org-policy consumer path | Coordination direct (FND-D49). Status UNKNOWN. |
| G0 assessor (session_01FYrDGZkHcvjgANpYL5TGsc) | Verdict on the Foundation census e1b1eef0 | pending |
| gate-sdk / l9-state owners | #304 idempotency-key fact | UNKNOWN; routed by the master |
| Cog (l9-cognitive-runtime witness) | Rehearsal required before any #316 operational claim | not run |
| State (l9-state witness) | Rehearsal required before #317 promotion | not run |
| Cursor-Governance | Auditor binding (CG main 76fcb8c7) and coding_agent_mode | in use |
| l9-ci-core | `Analyze (central Core)` is the required check; it does not run on non-main bases (#316/#317/#320 stacks) | structural; stacked PRs need retarget plus CI |

## 7. Open blockers, risks and UNKNOWNs

1. **Accidental admission of later candidates via #318.** It is the operator's top risk. The #318 head moved to a75237fc at 17:48, after the HOLD directive. It flips v3.48.0 to admitted with Core green, mergeable clean and **no audit**. Do not merge without a recut, an AUDIT PASS and an exact owner packet. Whether a75237fc satisfies the three-coordinate recut is UNKNOWN.
2. **SC-008 merge-order coupling.** Whichever of #316 (v3.50), #317 (v3.51), #318 or #320 (v3.52) merges first changes the highest release record. SC-008 must be replayed on the integrated successor in actual merge order, with #318 first.
3. **Stacked-PR CI gap.** #317 and #320 are on non-main bases, where the required Core check does not run. #316 was retargeted to main, but Core has not run at 6567e7a9 (mergeable blocked).
4. **Promotion of v3.49.0 / F6 blocked** on the witnesses in FND-W06 and FND-W05 and on the compiler rehearsal. Merged ≠ admitted ≠ realized.
5. **v3.49.0 MANIFEST lineage.** On main it records v3.47.0 as last admitted and v3.48.0 as a dependency (FND-D39). It must be re-cut once after the v3.48.0 record lands. The ADR-045 count and hashes must go into the highest record (SC-008).
6. **#305 binding-selection semantics.** The ProductKind-only selection is refuted by the operator (FND-D53). The fix must reuse the existing pyproject binding requirement.
7. **D19/D20 activation.** It must stay DORMANT. Merge order is not activation authority.
8. **CI-1 labeler startup_failure.** Owner unassigned. Root cause UNKNOWN.
9. UNKNOWNs:
   - #304 fact (gate-sdk).
   - Compiler run receipts.
   - BIRTH B0 census content and B0-5 list.
   - The G0 assessor verdict.
   - Whether "F1-closure-1" is a distinct queued item beyond FND-W06's witnesses.
   - The current liveness of each session (last observed messages only).
   - #319's audit status at its new head 8f32de38.

## 8. Reserved for the operator owner packet

Present each as one exact, decision-complete item: coordinates, verification result, recommendation, consequences, what continues.

- **v3.48.0 admission record merge** (#318 after recut + AUDIT PASS). Subject tree 13fc1cf1ac2d386bf567c9322fe45efa6f9c9db3, digest sha256:5cc91e42d6ac396a3457e7305d40f357386edc3504623ec9a87710f1c7c35901. Admission is already confirmed (FND-D45); only the record's merge authorization at an exact head is outstanding.
- Each **.github merge**: #316, #317, #320, #319, #308, #287, #282 and the folded #295/#294. Each needs ready-for-merge at an exact head (D4).
- **Final semantic admission** of each later subject (v3.49 closure, v3.50, v3.49 pattern obligations, v3.51, v3.52, F6). Each is commissioned as an exact tree + digest, not as "the next repo version".
- **Org-policy 4.1.0 successor admission and signing**, after predecessor-4.0.0 resolution and verifier closure (CG-ARC-01 D1/D6).
- **Trust-root provisioning** (production; test keys never enter production trust).
- **Material authorization-policy changes.** D-02 / L9-ORG-007 realization repair, if it reaches policy.
- **Live org-control changes**: the D19/D20 scheduled-mutation canary gate.
- **Production Memory hook activation** (stays off).

## 9. Next actions (owner, trigger)

| # | Owner | Action | Trigger |
|---|---|---|---|
| 1 | Catalog writer | #318 recut on current main (three coordinates; v3.49+ not admitted; #303 cardinality compatibility; SC-008 replay with #318 first), then ready-for-audit | now (P0) |
| 2 | Auditor | Audit the #318 recut at its exact head; post AUDIT PASS/FAIL | ready-for-audit from the FND CTO |
| 3 | FND CTO | Send the master the exact v3.48.0 owner admission packet | AUDIT PASS on the #318 recut + Core green |
| 4 | Catalog writer | Remediate #316 (target-resolved binding selection, pyproject predicate, 5 negatives, apply the auditor patch 13f0b563… byte-for-byte), then #317 (canonical path identity, normalized-duplicate witness, apply the auditor patch) | after #1 |
| 5 | FND CTO | Re-request compiler candidate-only runs at the new #316 head; collect the /v2 and F6 E-receipts | #316 head moves |
| 6 | Catalog writer | F1-closure-1 witnesses (FND-W06 list), then re-stack #320 (#307) | after #4 |
| 7 | Catalog writer | Revise the #288 spec | after #6 |
| 8 | POLICY | D19/D20 P0: fold #296 → #295, D20 six outcomes, read-only org impact assessment, qualify #294 with #293; then #282; activation DORMANT | now (P0) |
| 9 | POLICY | P0 evidence for CG-ARC-01 D1/D6/D7/D3/D5, then P1 verifier closure | after #8, or in parallel if independent |
| 10 | FND CTO + CG CTO | B0-5 classification list → BIRTH | now |
| 11 | BIRTH | Bring #319 to audit; re-check its write set against #282/#294/#296 before every push | B0-5 in hand |
| 12 | FND CTO | ready-for-merge lines to the master (merges, blockers, escalations only) | each exact-head PASS + Core green |
| 13 | FND CTO | Assign an owner for CI-1 (labeler) or record it as a deferred finding | next sweep |

---

## 10. Roadmap alignment

Roadmap sources:
- .github #308 @271e7d84: `docs/roadmap/12-05-26/01-activating-the-semantic-foundation.md`; `docs/campaigns/01-foundation-compiler-cto-campaign.md`; `docs/campaign/12-05-2026/views-and-patterns/01-views-and-patterns-utilization.md` and `02-master-cto-execution-contract.md`.
- The operator's first message (O@2026-12-05 15:49): "a Semantic Capital Utilization campaign, rather than a Semantic Foundation expansion campaign".

| Roadmap phase / lane | Intended outcome (roadmap) | Actual state (evidence) | Gap | Next |
|---|---|---|---|---|
| Campaign lane A "Projection resilience" / workstream P; first convergence | Computed reference-driven closure; replay auditor admission without avoidable failure; remove selection/schema duplication | F0 census (#310); F1 candidate (#312) → selector-model@2 + RC-038 + @2 profiles merged as the v3.49.0 candidate (#315, 86f4581a). Not admitted. | Promotion witnesses (invalidation, typed refusal, duplicate resolve-once, v1 refuses v2, regenerated equivalence, output schemas, compiler rehearsal). The original auditor-admission replay is not demonstrated. | FND-W06 witnesses; compiler /v2 render |
| F2 schema membership de-duplication | Successors for SELECTION-MEMBERSHIP pins only | Never assigned (F-github queue). The F0 census counted 76 id-valued pins. | Not started | Re-evaluate after F1 promotion; no work without a witness |
| F3 pattern representation normalization | Normalize ACCIDENTAL representation differences | Never assigned | Not started | UNKNOWN whether still needed |
| F4 admission subject-closure presentation | One evidence-bound closure per semantic change | Not assigned as a lane. Realized de facto by the ADMIT-SUBJECT line (FND-D37) and the SF-PR-AUDIT operating-model change "commission exact admission subjects". | No reusable mechanism changes; process only | Apply to every promotion packet |
| Lane B "Pattern activation" / workstream A; second convergence | Pattern-to-port obligations (derivation_profiles:50) realized for State and Cog; pattern-first GAR | F5 port_obligation_ir registered as candidate (v3.49.0), solver an explicit UNKNOWN. F6: 6 of 16 successors needed (#314), F6-Q1 = exact versioned identity. #305 Dependency binding (#316) in remediation. | No stage consumes port obligations; F6 successors unqualified; Cog/State rehearsals not run | E1–E7 compiler run; #316 remediation; Cog rehearsal |
| Lane C "LawIR completion" | Stage 7→8→12 path | Out of scope here (separately authorized) | n/a | none in this lane |
| Lane D "CTO autonomy" (Cursor-Governance) | Bounded replanning; fewer founder escalations | Applied operationally: decide-downstream directive (FND-D41), precedent-flip rule (FND-D44), direct compiler-CTO requests (FND-D42) | Not a .github deliverable | — |
| Lane E / workstream V "Utilization economics" | Qualitative SV at decision boundaries | No .github work | none required upstream unless a witness appears | — |
| Execution contract "smallest Foundation mutation surface" | Minimize upstream mutation | 5 candidate releases in flight (v3.48–v3.52); each tied to a named witness | Release proliferation risk. The operator requires exact subjects, not version-driven admission. | Keep one subject per decision |
| CG-ARC-01 (not in #308; Cursor-Governance campaign pack) | Foundation owns universal semantics + org policy; CG becomes the operating plane | G0 census done; POLICY lane formed; BIRTH #319 published | Org-policy admission deferred; verifier closure not started | §9 rows 8–11 |
| #308 itself | Roadmap documentation | Open; conditional docs merge | Must carry no executable or semantic authority | Exact-head review → operator |

## 11. How to resume (successor CTO runbook)

1. **Re-verify state first.** Everything above may have moved. Use REST only, read-only. Never use `gh pr` or GraphQL.
   - `gh api --method GET repos/Quantum-L9/.github/commits/main --jq .sha`. It was aa103864 at the time of writing.
   - `gh api --method GET "repos/Quantum-L9/.github/pulls?state=open&per_page=100"`: heads, bases, `mergeable_state`.
   - `gh api --method GET repos/Quantum-L9/.github/issues/<n>/comments`: the latest first line `AUDIT PASS|FAIL Quantum-L9/.github#<n>@<sha>`. Only a PASS at the **live head** counts; a later FAIL at the same head voids it.
   - `gh api --method GET repos/Quantum-L9/.github/commits/<sha>/check-runs`: `Analyze (central Core)` must be success at that head.
2. **Re-adopt the pool by message** (send_message), with the same session ids as §3:
   - the catalog writer session_01FYrDGWE4r8dELAavjbq181 and the POLICY agent session_01FYrDGWNMBWPxrBWFPkxGFP (send_message);
   - the Auditor session_01FYrDGWRdPBPvdxrsk4Wfpj and BIRTH session_01FYrDGVy7S4MbZyiTPUSNeu. Both report by transcript lines (CTO-STATUS / CTO-QUESTION / CTO-BLOCKER) and never call messaging tools, so send them instructions by send_message and read their replies with `list_events`.
   - Never launch a .github session. If a .github session is lost, emit its launch prompt (`launch/*.md`) and ask the operator to launch it (D6). If this CTO seat itself is replaced, the operator launches a new Foundation CTO from `launch/FOUNDATION-CTO.md`, updated with this brief. Record the handoff with `cto_campaign.py adopt`.
3. **Tools** (all under `"$HOME/.cursor-governance/ops/autonomy/"`, run with `"$HOME/.cursor-governance/.venv/bin/python"`):
   - Launch prompts: `cto_mode.py launch-spec --brief <path>`. The brief carries `Brief-Kind:` (builder / auditor / docs). Builders also run `coding_agent_mode.py on --workspace "$PWD" --cto-session <cto>`; auditors run `auditor_mode.py on …`.
   - Ledger: `cto_campaign.py decide ask|answer|pending|show`. Delta observation: `cto_campaign.py tick`. Pool and lane state: `cto_campaign.py pool set` and `lane set`.
   - Verdicts: `audit_verdict.py`. The comment's first line is exactly `AUDIT PASS Quantum-L9/.github#<n>@<40-hex sha>` (or `AUDIT FAIL …`).
   - Publish: builders run `python3 ops/autonomy/l4_local.py authorize-release`, then, as a **separate** call, `PR_REMEDIATE=0 make pr`.
   - After `subscribe_pr_activity` on each lane PR, merge only on the operator's authorization at an exact head: `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo Quantum-L9/.github --pr <n> --head-sha <sha> --run`.
4. **Cadence.** Check in every 7 minutes (`campaign.json` checkin cadence_min 7). Report to the master only: MERGED, ready-for-merge `<pr> <sha>`, exact admission packets, and class-(1)/(2)/(3) escalations. Times in EST.
5. **Order of work on resume:** §9 rows 1 → 3, row 8 in parallel, then rows 4–7. Answer agents' lane-local questions in the same check-in.

## 12. Operator intent (verbatim extracts)

- 2026-12-05 15:49 — "I would deliberately make this a Semantic Capital Utilization campaign, rather than a Semantic Foundation expansion campaign."
- 2026-12-05 15:52 — "All work in [repo] Quantum-L9/.github must be done by a session I start don't try to launch a coding session for it yourself."
- 2026-12-06 10:23 — "These merges do not themselves admit canonical semantics." / "Do not turn it into unrestricted semantic graph traversal."
- 2026-12-06 12:25 — "Optimize for independently verified production throughput, not the number of admitted patterns, schemas, profiles or semantic releases."
- 2026-12-06 12:26 — "The danger is not excessive rigor. It is applying rigor at the wrong lifecycle boundary."
- 2026-12-06 16:56 — "i want the time ONLY reported in EST … more updates that tell me what was merged and what blocks merges".
- 2026-12-06 17:02 (relayed) — "Receiving multiple revisions must not implicitly select, adopt, combine or substitute them."
- 2026-12-06 17:18 — "the CTO must resolve the most it can without the Master CTO".
- 2026-12-06 17:29 — "Candidate merge does not constitute semantic admission, implementation qualification or consumer adoption." / "This grants no credentials, Memory access, domain bindings, execution authority or deployment authority." / "Do not return for another architectural decision on this subject."
- 2026-12-06 17:33 — "[repo] Quantum-L9/Cursor-Governance must become the operating plane and [repo] Quantum-L9/.github is to become the governance repo".
- 2026-12-06 17:39 — "An organization-specific policy can be owned by the Foundation without becoming a universal L9 semantic primitive."
- 2026-12-06 17:45 — "The highest-priority risk is accidentally admitting a later candidate while recording admission of an earlier one." / "commission exact admission subjects rather than treating the next repository version as the admission subject." / "Identity registration is not permission."

## 13. Glossary

- **F0–F6** — Foundation lanes: F0 census; F1 reference closure; F2 membership de-dup; F3 representation normalization; F4 admission subject-closure presentation; F5 port_obligation_ir; F6 architecture-pattern successors.
- **F-ADMIT / F-ACTIVATE** — Launch prompts for the .github builder. F-ACTIVATE (12-06) supersedes F-ADMIT.
- **F1-D1..D4, F5-D1..D4, F6-D1..D5** — Operator admission decisions on the F lanes (FND-D17, FND-D20).
- **F114-1 / F117-2** — Compiler audit findings: unclosed profiles under exact-id roots; non-global invariants reachable by the closure.
- **R-1** — Release-ordering question: v3.49.0 is cut after the open v3.48.0, never folded.
- **F1-T1** — Admission-skill tooling gap for non-kind files; fixed by an owner-declared ADR file list.
- **F6-Q1** — How wildcard / whole-ledger consumers get "current". Answer (b): exact versioned identity; evidence E1–E7.
- **305-Q1 / OWN-1** — Decisions on #305 (Dependency binding from the Cog witness) and on #306/#307/#304 ownership.
- **V348-ADMIT-1** — Whether the v3.48.0 admission flip is allowed. Option (a), ADR-044 precedent.
- **ADMIT-SUBJECT** — One-line exact admission subject: release, tree, digest, verify result.
- **ADR-043 D7 / ADR-044 / ADR-045** — Compiler-rendered payload schemas / v3.47.0 admission precedent / v3.48.0 admission record.
- **RC-0xx / SC-008 / SC-010** — validate-semantics checks. SC-008 judges the highest release record's ADR count and hashes. RC-038 is reference closure; RC-039 is pattern identity and lineage.
- **Phases 1–4** — Selection; lawful compilation and realization; independent verification; acceptance. Failure modes: "proof gate too early" and "declaration as proof".
- **SF-PR-AUDIT-2026-12-06** — The operator's independent static review of open .github PRs (FND-D53).
- **CG-ARC-01 / G0–G2** — Cursor-Governance architectural reconciliation campaign and its gates. G0 is the read-only census.
- **CG-ARC-01 D1–D8** — G0 census decisions: org-policy admission, registration class, repository scope, state model, schema identity, verifier closure, transplants, Memory.
- **A–E (G0)** — The operator's five adjustments to the census.
- **D19 / D20** — Org enforcement fixes: app-token environment binding; vulnerability-alerts truthfulness (#293–#296).
- **D-02** — L9-ORG-007 exemption-vs-enforcement question. Answer: neither; repair the realization.
- **B0 / B1 / B0-5** — BIRTH lanes: census; single-policy PR; CG transplant classification list.
- **POLICY / P0 / P1** — Second .github writer lane on `policies/**`; evidence and D19/D20 first; verifier closure PR.
- **P3** — Compiler lane consuming the F1 ids.
- **E1–E7** — F6-Q1 evidence items. E1, E2, E3, E4 (engine part), E5 and E7 need the compiler run.
- **CI-1** — Pre-existing labeler workflow startup_failure finding.
- **Core** — The required check `Analyze (central Core)` from l9-ci-core.
