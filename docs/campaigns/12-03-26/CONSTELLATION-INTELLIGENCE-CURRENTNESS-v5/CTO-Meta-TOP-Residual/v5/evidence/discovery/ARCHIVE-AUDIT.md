# V4 campaign pack: archive audit

The pack passes every structural check, and its counts are confirmed: 22 tasks (20 active, 2 parked), 45 V2 work units, 98 acceptance cases (11 parked), and all 98 cases NOT_RUN. No V2 to V3 to V4 obligation was lost by identifier. The plan itself still needs fixing: 4 dependency defects, 3 hidden cross-repo coupling issues and 6 acceptance-discrimination gaps are listed in section 5. Three of them are High: the Meta major-tag coupling, the missing Memory release node, and the undesignated Memory runtime for replay. None of them is a structural break.

Lane: ARCHIVE AUDIT (read-only). Auditor date 2026-12-03. Scripts and outputs are in `/tmp/claude-0/s/109293099801/scratchpad/disc/arch/` (`scripts/integrity.py`, `scripts/analyze.py`, `scripts/tables.py`, `integrity.out`, `analyze.out`, `model.json`, `tables.md`). All scripts were run with `python3 -I`, with paths passed as arguments. Exit code 0 for each.

## 1. Pinned coordinates

| Item | Value | Class |
|---|---|---|
| V4 pack root | `/tmp/claude-0/s/109293099801/scratchpad/v4/CTO-Meta-TOP-Residual/` (22 files) | EXECUTED |
| V4 original zip sha `94081c83…1e94` | The zip itself is not present in the scratch dir, so it cannot be re-hashed | UNKNOWN |
| predecessor-v2.zip | `923fba661277cf8e5c0470c54a8967d08082244a09d7c83869ef3ba28772c0e8`, matches | EXECUTED (`sha256sum`) |
| predecessor-v3.zip | `0450d3e4acc189517eaee03345104254fd13c59a0a591b73813cfae6b482ccf2`, matches | EXECUTED |
| agent-handoff-2026-12-03.md | `319d7d76bb32e23dd896867fb17af9bde6932789c487f7c11121a7d176e0fa17`, matches | EXECUTED |
| Meta clone | `540e13f7d80969551b76a0e9120658d9cd09864e`, equal to pack baseline | EXECUTED (`git log -1`) |
| TOP clone | `1adca2d47572b4876c02a0d1c4efe5c7fce7848c`, equal to pack baseline | EXECUTED |
| Memory clone | `2b98bfa1790a543fe3b110f5fd0416576436d84d` (2026-12-03 17:53 -0500). The pack pins `4f3c7622…` | EXECUTED: **pack pin stale** |
| .github / Cursor-Governance | Brief: `95015fcb19fa` / `e8c1bdcdfce3`. Pack: `4bb69ca1…` / `462d648c…` | REPORTED: **pack pins stale** |

## 2. Integrity verdicts

| Check | Verdict | Evidence |
|---|---|---|
| V4 `SHA256SUMS.json` covers every file | CONFIRMED | 22 paths listed, 0 mismatches, 0 missing, 0 unlisted. The file excludes itself. |
| `provenance/predecessor-members.json` | CONFIRMED | `archive_sha256` equals the V2 zip. All 24 member hashes match the extracted V2 bytes. |
| V2 internal `SHA256SUMS` | CONFIRMED | 23 entries, 0 bad |
| V3 internal `SHA256SUMS.json` | CONFIRMED | 19 entries, 0 bad |
| "V2 zip, handoff, members unchanged" (`v4-scope-policy.json` `must_remain_unchanged`) | CONFIRMED | V3-embedded and V4 copies are byte-identical |
| "All 20 V3 paths retained" | CONFIRMED | All 20 V3 paths exist in V4. 17 changed, 3 identical (the provenance files), 2 new (`04-scope-amendment.md`, `planning/v4-scope-policy.json`). |
| Zip safety | CONFIRMED | No absolute, `..` or symlink members. Extracted to `arch/v2/` and `arch/v3/`. |
| 22 task IDs, 20 active, 2 parked | CONFIRMED | `NOT_STARTED`: 20. `PARKED_OPERATOR_DEFERRED`: H-CTRL, H-CI. |
| 45 V2 work units | CONFIRMED | Disposition set equals the V2 crosswalk set (45 = 45). Each original case list is unchanged. |
| 98 acceptance cases (73 V2 + 24 V3 + X25) | CONFIRMED | All 73 V2 cases keep phase, scenario, expected and findings unchanged. All 97 V3 cases are retained, with no field or route changes. |
| 11 activation cases parked | CONFIRMED | C01–C09, X24, Z01. Each is routed only to H-CI/H-CTRL. |
| 7 mixed cases | CONFIRMED | A03, A04, A05, L17, X22, Z02, Z03 are `MANUAL_SUBCLAIMS_ONLY`. |
| All NOT_RUN | CONFIRMED | 98/98 |
| task-graph.json vs residual-campaign.yaml | CONFIRMED | Same 22 nodes with identical owner, scope and status. Same 42 edges. The `scope_lock` is identical in graph, campaign and closeout. The policy pointers `/nodes/17` and `/nodes/21` resolve to H-CTRL and H-CI. |
| Acyclic | CONFIRMED | Topological order: A0, T1a, H-CTRL, H-MEM-AGREE, M1, T3, T6, M2, M3a, T1b, T2, T4, H-MEM, T5, M3b, Q1, H-GRAPH, H-DRIFT, R0, R1, R2, H-CI |
| No active task depends on a parked task | CONFIRMED, transitively | `v4-scope-policy.json` only asserts the absence of direct edges. The auditor checked the transitive closure and found none. |
| Task to case links are bidirectional | CONFIRMED | 0 mismatches. Every case is listed by at least one task. |
| Trace register covers O01–O10, F01–F20, U01–U10, G01–G12 | CONFIRMED for presence | Only parked routes: F18 (H-CI), U03 (H-CTRL), U08 (H-CI). Precision defects are in section 5.6. |
| Closeout template covers all tasks and G findings | CONFIRMED | Has no O, F or U outcome fields (section 5.6) |
| README "preserves all 73 V2 acceptance cases" vs PACK-VALIDATION "97 V3 … 98" | CONSISTENT | Different bases, same totals |

Redundant (transitively implied) edges: M2→A0, T2→M2, M3b→M3a, T5→T2, T5→T3, T6→A0, H-MEM→H-MEM-AGREE, Q1→T4, H-GRAPH→T5, R0→{M3b, T5, Q1, H-GRAPH}, H-CI→T6. They are harmless, but they hide which dependencies are load-bearing.

## 3. Entrypoints and source facts cross-checked (read-only)

| Claim in pack | Verdict | Evidence |
|---|---|---|
| G05: TOP plan is 1.1.0 and Memory supports only 1.0.0 | CONFIRMED at the current Memory HEAD | TOP `src/l9_constellation_topology/publication/contracts.py:28`@1adca2d sets `PUBLICATION_PLAN_VERSION = "1.1.0"` (the pack cites L24, a locator drift). Memory `src/l9_graphite_memory/ingestion/topology_publication.py:77`@2b98bfa sets `SUPPORTED_PLAN_VERSIONS = ("1.0.0",)`, `:115` sets `extra="forbid"`, and `:339` holds the version gate. The pack cites L76/L115/L326 at 4f3c762. |
| G05 scope: candidate only, not a live break | CONFIRMED | Tag `v3.0.0` is an annotated tag object `99cc05e…`, which resolves to commit `b444ec6…`. That commit's `contracts.py:23` emits `"1.0.0"`, so released TOP is still Memory-compatible. Only unreleased main is incompatible. |
| G04: TOP compile builds with Node 20 | CONFIRMED | `.github/workflows/compile.yml:109` sets `node-version: "20"`. `l9-pr-validate.yml:157` pins `meta_ref: c53ef3aa…`. |
| Meta release mechanics (R1) | **New fact the pack omits** | `.github/workflows/release.yml:9-10,162-163` advances the **maintained major tag** (`refs/tags/v4` currently = `66aeecf`). The TOP `compile.yml:28-29,101-102` input `meta_ref` defaults to "the maintained major line". |
| Meta "installed artifact" | **New fact** | `docs/package-publication-decision.json` has status `blocked_pending_history_check`, and npm has never published this package. The only consumer, TOP, consumes Meta by git ref plus a source build, not by an installed package. |
| ADR-099/100 exist | CONFIRMED | `docs/decisions/099-expose-tracked-modes-in-the-action.md` and `100-repository-model-scope-coverage-and-tree-binding.md` |
| Both repos already declare inherited org CI | CONFIRMED | Each has `.l9/ci.json` with schema `l9.ci-consumer/v1` and owner `Quantum-L9/platform`. O10 is therefore "no new participation". |

Commands run: `sha256sum` (exit 0), `unzip -l`, the integrity, analyze and tables scripts (exit 0), `git log`/`cat-file`/`rev-parse`/`show v3.0.0:…`/`ls-remote --tags origin` in the TOP and Meta clones (read-only, exit 0), and `grep`.

## 4. Contradictions and corrections to the pack

1. Memory, .github and Cursor-Governance pins in `02-baseline-and-findings.md` are stale. The Memory line numbers moved (76→77, 326→339). The G05 claim still holds.
2. TOP `contracts.py` locator: L24 should read L28.
3. **Q1's objective says "S0-S6"**, while `manual-qualification.md` defines S0–S7 and R1/R02 replay S0–S7. S7 (graph query and drift) is owned implicitly by H-GRAPH, but no task names it.
4. **WS-C02** has status `PARKED_OPERATOR_DEFERRED`, yet its residual tasks include active M1 and T6, and its cases M02/M04/M05/M06 are ACTIVE_MANUAL. It should be `MIXED_MANUAL_AND_PARKED` like WS-M01/M03/T09.
5. **A03 and A04 manual subclaims contradict other text.** A03 ("Locate durable Model B … owner") is routed to active A0/T6, but `CTO-KICKOFF.md` §3 says "no Model B … discovery assignment". A04 ("Registry-bound eligible fleet") is routed to A0/T6, but M1 step 2 says "Full fleet census remains parked".
6. Mapping defects in the trace register. Each of these cases appears under a G finding whose tasks do not carry that finding:
   - X14 under G01: T3 and T4 do not carry G01.
   - X07 under G03: M2 and T2 do not carry G03.
   - X13 under G06: T3 does not carry G06.
   - M09 under G12: M1 does not carry G12.
7. F-routes in the trace register undercount execution. For example, F08's cases also execute in A0, H-MEM-AGREE, T2, T4, M3b, H-GRAPH, R0, R1 and R2. F18 is marked parked-only, but A04 executes its manual subclaim in A0/T6. The trace register is `ADVISORY`, so this is low severity.
8. Thirty-three work-unit to case pairs are routed outside the work unit's own residual tasks (for example, WS-T01→T05/T06 run in T2/T3/T4). No obligation is lost, but per-work-unit closure cannot be read from the disposition file alone. See the table column "cases routed outside WU tasks".
9. V2→V3→V4 loss check:
   - Nothing was dropped by identifier.
   - **Semantic downgrade, not loss:** O03 ("metadata without developers invoking … tooling") cannot be met by manual invocation. O08 (reuse C1 runners) and V2's continuous drift ask (G5 roadmap) are deferred.
   - V2's `planning/02-evolution-roadmap.md` survives only inside the V2 zip, and no V4 file references it.

## 5. Plan audit: issues, severity, fixes

### 5.1 Dependencies

| # | Issue | Severity | Fix |
|---|---|---|---|
| D1 | **T1b→M3a over-serializes G04.** T1b must wait for Meta M1→M2→M3a before proving the private checkout, auth and Node toolchain. T2 depends on T1b, so all TOP coverage wiring waits on Meta packaging. | Medium | Split T1b. **T1b-α**, which depends on T1a only, compiles and accepts against the existing pinned Meta `540e13f`/v4.4.0. **T1b-β**, which depends on T1b-α and M3a, uses the new candidate (X11 "not old pinned v4.3" stays on β). Let T2 depend on M2 plus T1b-α, and take M2's emitted artifacts. |
| D2 | **H-MEM-AGREE↔T4 is circular in substance.** The owner is asked to review a "typed consumer/producer seam" (exit), but `03-downstream-handoffs.md` delivers the candidate 1.1.0 plan from T4 "once available". | Medium | Split H-MEM-AGREE. **H-MEM-AGREE-1**, which depends on A0, resolves semantics and legacy policy from the G05 diff. **H-MEM-AGREE-2**, which depends on T4, has the owner review the actual candidate plan and fixtures. H-MEM depends on AGREE-2. |
| D3 | **T3 depends only on A0.** This is sound for the pure `reconcile_scope` hardening. T3's exit, however, demands proof "at actual authoritative input seam", and that seam is only exercised in T4's plan path. | Low | Keep T3→A0. Limit T3's exit to the pure function plus the current caller. Move the authoritative-seam negatives (X14/X15) to T4's exit. |
| D4 | **Q1→T5 is unnecessary.** P3 lifecycle (S0–S6) never needed the view. V2 P3 depended only on P1/P2. | Low | Drop the Q1→T5 edge. Keep H-GRAPH→T5. This lets P3 run as soon as H-MEM settles. |
| D5 | **The H-DRIFT deferral is trapped behind H-GRAPH.** The operator's P5 deferral decision, which R0 can accept, cannot be recorded until Q1 and H-GRAPH finish, because H-DRIFT→H-GRAPH. | Medium | Split H-DRIFT. **H-DRIFT-DECIDE**, an operator decision that depends on A0, chooses prove or defer. **H-DRIFT-PROVE**, which depends on H-GRAPH, runs only when DECIDE says prove. R0 depends on DECIDE plus PROVE when applicable. Add a `P5_DEFERRED` execution scope to D01–D07 and a `p5_decision` field to the closeout. |
| D6 | **T6 is typed `producer_candidate` but is read-only verification.** Under O10, this invites workflow edits. | Medium | Set T6's scope to `read_only`. Capture the X25 "before" snapshot explicitly in A0, before any write. |
| D7 | **No Memory release node.** G05 shows a consumer change is required before any v1.1 plan is admitted. R1 says "publish compatible reader first if needed", but no task owns the Memory release, deploy or served-runtime proof. H-MEM's exit is a "candidate runtime". | High | Add **H-MEM-REL** (external_owner_execution), which depends on H-MEM and R0. Its exit is a released Memory version, served identity and readback in the replay environment. R1 depends on H-MEM-REL. |

### 5.2 Hidden cross-repo compatibility requirements

| # | Issue | Severity | Fix |
|---|---|---|---|
| H1 | **The Meta release advances `refs/tags/v4`** (`release.yml:162`), which TOP `compile.yml` consumes by default (`meta_ref`, "maintained major line"). Releasing Meta first, as R1 step 2 orders, immediately changes what every TOP direct compile observes. If TOP main is then compiled, it emits a plan-1.1.0 bundle that the released Memory rejects. Rollback means moving the major tag back, which is a forced tag update forbidden without explicit authority. | High | R0/R1 must order the steps: (a) Memory reader released and served (H-MEM-REL); (b) TOP `compile.yml` callers pinned to an exact Meta SHA or tag for the replay; (c) Meta release; (d) TOP release. Rollback is a new forward patch release, or a pin revert, never a tag force-move unless explicitly authorized. Add negative case "X26 major-tag advance with old/new TOP and old Memory". |
| H2 | **The pack assumes an "installed released package" for Meta.** npm publication is `blocked_pending_history_check`, and the only consumer uses git ref plus source build. "Installed-artifact replay" (R02, X23) is undefined for Meta. | Medium | A0 defines the Meta release artifact: tag plus GitHub release assets plus `dist/` at the tag. The replay consumes it exactly as TOP does (git ref and digest). npm publication stays out of scope unless separately approved. |
| H3 | **T1a reuses org secret `L9_GITHUB_READ_TOKEN` for TOP.** Granting it to TOP is an org secret-visibility change, which "What not to do" lists as requiring explicit authorization. It is also an org-level surface, near O10. | Medium | Make the grant an explicit A0 permission decision. The alternative is a manual local direct compile (an operator-run, read-only checkout), which meets the manual qualification without touching CI secrets. Fixing the non-required `direct-compile-smoke` is optional, not on the critical path. |
| H4 | **Old-reader compatibility after release.** Released TOP v3.0.0 still emits plan 1.0.0. After the TOP release, existing Memory ingestion of 1.0.0 must keep working, and v1.1 must not reach a 1.0-only reader. | Medium | Put the X18 old/new matrix into R1 as a gating artifact. "Reader-first" is mandatory, not "if needed". |

### 5.3 Unrealistic assumptions and feasibility

| # | Issue | Severity | Fix |
|---|---|---|---|
| U1 | **Replay environment unspecified.** S0–S7 needs a Memory runtime with writes into an isolated namespace and graph readback. C1 is protected (rule 93), and the pack says "C1 or staging" without designating one. The E13 C1 log shows the graphiti-mcp image absent. | High | A0 must name the environment, namespace, authorization class and readback route, or block Q1/R1 explicitly. |
| U2 | **External owners are on the critical path with no SLA or escalation.** H-MEM-AGREE, H-MEM, H-GRAPH and H-DRIFT gate R0. With D7 added, the critical path has 5 external nodes. | Medium | Define a `PRODUCER_OWNER_HANDOFF_READY_BLOCKED` checkpoint after M3b/T5. The README defines it, but no DAG node marks it. Add a checkpoint node after M3b and T5 so the session can close in a bounded state. |
| U3 | **X25 needs before/after evidence on org rulesets and secret visibility**, which REST from this surface may not read (rulesets need admin, and other repos return 403). | Medium | X25 must list each surface as OBSERVED or UNKNOWN. An unread surface cannot be PASS. Narrow the claim to the repo-readable surfaces: workflows, repo variables, `.l9/ci.json`. |
| U4 | **Rollback (R1 step 4) says "disable new path".** Neither producer has a feature flag for scope-aware retirement. The only switch is plan version or reader support. | Medium | Name the rollback lever in R0: the Memory reader rejects v1.1, or TOP pins the plan to 1.0. Rehearse it as part of R01. |

### 5.4 Acceptance-test discrimination (cases that could pass falsely)

| # | Issue | Severity | Fix |
|---|---|---|---|
| A1 | The 7 `MANUAL_SUBCLAIMS_ONLY` cases (A03, A04, A05, L17, X22, Z02, Z03) carry a generic scope note. No subclaim is enumerated, so any manual evidence could be called PASS for "the applicable part". | High | Split each into explicit subclaim IDs (for example A03-m1 "existing authorized view composition located", A04-m1 "approved sample census only") with their own expected results. Mark the remainder PARKED. |
| A2 | D01–D07 can only be executed or deferred, but there is no `DEFERRED_P5` state. A deferral risks being booked as "not blocking", indistinguishable from pass. | Medium | Add an execution scope or status for the P5 deferral, plus a closeout field. (See D5.) |
| A3 | X25 is self-referential ("reject all new activation work") and has no measurable baseline. | Medium | Define the baseline artifact at A0: hashes of `.github/workflows/*`, the repo variable list, `.l9/ci.json`, ruleset IDs and secret visibility where readable. Compare it at R0 and R2. |
| A4 | X11, R01 and X23 say "actual immutable OCI acceptance if used" or "rollback pair" but never include the v4 major-tag move. | Medium | Add X26 (see H1). |
| A5 | Several expected results name no independent oracle (for example L01, "exact lineage and dispositions"). `manual-qualification.md` requires one, but the ledger does not record which. | Low | Add an `oracle` field per case: TOP structural oracle, hand-authored fixture, or owner receipt. |
| A6 | "S0-S6" vs "S0-S7" (section 4.3) | Low | Align Q1 to S0–S6 and assign S7 to H-GRAPH explicitly. |

### 5.5 Scope creep, premature automation, semantic ownership

| # | Issue | Severity | Fix |
|---|---|---|---|
| S1 | A03 routed to active tasks reopens Model B owner discovery (parked). | Medium | Covered by A1. Its manual subclaim covers only the disabled-ingress seam and existing view composition. |
| S2 | A04 "eligible fleet" routed to active tasks reopens the fleet census (parked). | Medium | Covered by A1. |
| S3 | M1 step 3 "deterministic metadata maintenance" is fine as a manual capability. Keep any "governed automatic maintenance" (WS-M03) wording out of M1's exit. | Low | Say in the M1 exit: "manual invocation only; no Action trigger changes". |
| S4 | T1a/G04 modifies TOP `compile.yml`, an existing native workflow. This is allowed by O10, but the pack lists no writable-surface boundary for workflows. | Low | Name the exact files T1a may change. No `on:` trigger additions, and no new secrets beyond the A0 grant. |
| S5 | No active task touches Core, SDK, rulesets, ingress enablement or Model B. | CONFIRMED | `L9_CONTROL_PLANE_ENABLED` is checked only read-only, by T6. |
| S6 | Semantic ownership | CONFIRMED | Coverage semantics belong to Meta (ADR-100), retirement and identity to TOP (ADR-0041/0025), and lifecycle and graph to Memory. TOP is barred from Memory writes. Drift normative authority goes to Foundation and Assurance. No duplication of merged PRs was found. |

### 5.6 Release and closeout record

| # | Issue | Severity | Fix |
|---|---|---|---|
| C1 | The closeout template lacks `operator_intent_outcomes` (O01–O10), `original_finding_outcomes` (F01–F20), `unknown_outcomes` (U01–U10), `p5_decision` and an `environment` field. Z03 requires an O/F/U register. | Medium | Add those fields. Pre-mark O03 and the CI leg of O02 as `DEFERRED_O10`. |
| C2 | The trace-register G and F mapping defects (section 4, items 6–7) | Low | Regenerate the register from task and case data, not by hand. |
| C3 | The WS-C02 status (section 4.4) | Low | Change it to `MIXED_MANUAL_AND_PARKED` with `parked_routes: [H-CI]`. |

## 6. Recommended contract details for the plan-repair work unit

- Writable surfaces, if the pack is revised: `planning/residual-campaign.yaml`, `planning/task-graph.json` (regenerated together), `planning/trace-register.yaml`, `planning/predecessor-disposition.yaml` (WS-C02 only), `verification/acceptance-ledger.yaml` (new subclaim IDs, X26, P5 state, oracle field), `planning/closeout-template.yaml`, `02-baseline-and-findings.md` (re-pin), `SHA256SUMS.json`.
- Read-only surfaces: `provenance/*` (V2 zip, V3 zip, handoff, members).
- Reuse: the three audit scripts in `arch/scripts/` as regression checks. Extend `analyze.py` with a transitive active→parked check, an exact G-trace↔task-findings check, and a WU-case↔WU-task routing check.
- Adversarial checks:
  - A case marked `MANUAL_SUBCLAIMS_ONLY` without subclaim IDs must fail.
  - A WU with status PARKED and active residual tasks must fail.
  - R1 without an H-MEM-REL predecessor must fail.
  - A Q1 step range that differs from manual-qualification must fail.
- Exit criteria: all section 2 checks still pass; the defects in sections 4.3–4.6 and 5.1–5.6 are fixed or explicitly waived by the owner; the counts are reported again (expected task count is 22 + H-MEM-REL + the splits).
- Rollback: keep V4 as the predecessor-v4.zip, byte-identical, exactly as V3 was embedded.

## 7. Full disposition tables

Legend: "active route" means the route tasks that are not parked. A case is not lost when it has at least one active route, or when it is explicitly PARKED_OPERATOR_DEFERRED. Every V2 case appears in at least one work unit. No V2 or V3 case or work unit is missing from V4.

### Acceptance-case disposition (98)

| case | origin | phase | findings | V4 route tasks | active route | execution_scope | audit flag |
|---|---|---|---|---|---|---|---|
| A01 | V2 | P0 | F20 | A0 | A0 | ACTIVE_MANUAL |  |
| A02 | V2 | P0 | F08 F13 F15 | A0 H-MEM-AGREE | A0 H-MEM-AGREE | ACTIVE_MANUAL |  |
| A03 | V2 | P0 | F16 | A0 T6 H-CTRL | A0 T6 | MANUAL_SUBCLAIMS_ONLY | Subclaim set undefined; A0/T6 routing risks Model B owner discovery that kickoff forbids |
| A04 | V2 | P0 | F01 F03 F18 | A0 T6 | A0 T6 | MANUAL_SUBCLAIMS_ONLY | Subclaim set undefined; "eligible fleet" census is parked per M1 - restrict to approved sample |
| A05 | V2 | P0 | F04 F09 F12 F16 | A0 H-MEM-AGREE T6 | A0 H-MEM-AGREE T6 | MANUAL_SUBCLAIMS_ONLY | Subclaim set undefined |
| C01 | V2 | P6 | F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C02 | V2 | P6 | F01 F02 F03 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C03 | V2 | P6 | F02 F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C04 | V2 | P6 | F08 F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C05 | V2 | P6 | F10 F16 F18 | H-CTRL H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C06 | V2 | P6 | F13 F16 | H-CTRL H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C07 | V2 | P6 | F17 F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C08 | V2 | P6 | F03 F09 F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| C09 | V2 | P6 | F19 F20 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| D01 | V2 | P5 | F19 F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D02 | V2 | P5 | F07 F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D03 | V2 | P5 | F19 F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D04 | V2 | P5 | F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D05 | V2 | P5 | F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D06 | V2 | P5 | F19 F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| D07 | V2 | P5 | F20 | H-DRIFT | H-DRIFT | ACTIVE_MANUAL | Only route is H-DRIFT; no P5-deferred disposition state in ledger/closeout |
| L01 | V2 | P3 | F08 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L02 | V2 | P3 | F08 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L03 | V2 | P3 | F08 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L04 | V2 | P3 | F09 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L05 | V2 | P3 | F04 F09 F12 | Q1 | Q1 | ACTIVE_MANUAL |  |
| L06 | V2 | P3 | F06 F09 | Q1 | Q1 | ACTIVE_MANUAL |  |
| L07 | V2 | P3 | F04 | Q1 | Q1 | ACTIVE_MANUAL |  |
| L08 | V2 | P3 | F10 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L09 | V2 | P3 | F10 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L10 | V2 | P3 | F09 F10 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L11 | V2 | P3 | F11 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L12 | V2 | P3 | F12 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L13 | V2 | P3 | F08 F13 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L14 | V2 | P3 | F09 F13 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L15 | V2 | P3 | F09 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L16 | V2 | P3 | F09 F11 F12 | H-MEM Q1 | H-MEM Q1 | ACTIVE_MANUAL |  |
| L17 | V2 | P3 | F10 F16 | H-MEM Q1 H-CTRL | H-MEM Q1 | MANUAL_SUBCLAIMS_ONLY | Subclaim set undefined; lost-callback part needs controller (parked) |
| M01 | V2 | P1 | F01 | M1 | M1 | ACTIVE_MANUAL |  |
| M02 | V2 | P1 | F01 F03 | M1 | M1 | ACTIVE_MANUAL |  |
| M03 | V2 | P1 | F01 | M1 | M1 | ACTIVE_MANUAL |  |
| M04 | V2 | P1 | F01 F03 | M1 | M1 | ACTIVE_MANUAL |  |
| M05 | V2 | P1 | F01 F03 | M1 | M1 | ACTIVE_MANUAL |  |
| M06 | V2 | P1 | F03 | M1 | M1 | ACTIVE_MANUAL |  |
| M07 | V2 | P1 | F01 F04 | M2 | M2 | ACTIVE_MANUAL |  |
| M08 | V2 | P1 | F04 | M2 | M2 | ACTIVE_MANUAL |  |
| M09 | V2 | P1 | F19 | M1 | M1 | ACTIVE_MANUAL | Trace lists under G12; M1 does not carry G12 |
| M10 | V2 | P1 | F02 F17 | M3a M3b | M3a M3b | ACTIVE_MANUAL |  |
| R01 | V2 | R1 | F02 F08 F17 | R0 R1 | R0 R1 | ACTIVE_MANUAL | Meta release advances maintained major tag v4 consumed by TOP compile default meta_ref |
| R02 | V2 | R1 | F04 F08 F11 F13 F14 | R1 | R1 | ACTIVE_MANUAL | Needs a named Memory runtime/environment for installed replay; none designated |
| T01 | V2 | P2 | F05 F16 | T2 | T2 | ACTIVE_MANUAL |  |
| T02 | V2 | P2 | F04 F16 | T2 | T2 | ACTIVE_MANUAL |  |
| T03 | V2 | P2 | F06 | T2 | T2 | ACTIVE_MANUAL |  |
| T04 | V2 | P2 | F07 F19 | T2 | T2 | ACTIVE_MANUAL |  |
| T05 | V2 | P2 | F05 | T2 T3 | T2 T3 | ACTIVE_MANUAL |  |
| T06 | V2 | P2 | F04 | T3 T4 | T3 T4 | ACTIVE_MANUAL |  |
| T07 | V2 | P2 | F06 | T2 T3 | T2 T3 | ACTIVE_MANUAL |  |
| T08 | V2 | P2 | F16 F17 | T1b M3b | T1b M3b | ACTIVE_MANUAL |  |
| T09 | V2 | P2 | F07 | T5 | T5 | ACTIVE_MANUAL |  |
| T10 | V2 | P2 | F08 | T2 T4 M3b | T2 T4 M3b | ACTIVE_MANUAL |  |
| V01 | V2 | P4 | F15 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V02 | V2 | P4 | F13 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V03 | V2 | P4 | F14 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V04 | V2 | P4 | F07 F13 | T5 H-GRAPH | T5 H-GRAPH | ACTIVE_MANUAL |  |
| V05 | V2 | P4 | F07 | T5 H-GRAPH | T5 H-GRAPH | ACTIVE_MANUAL |  |
| V06 | V2 | P4 | F13 F14 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V07 | V2 | P4 | F11 F12 F13 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V08 | V2 | P4 | F14 F15 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V09 | V2 | P4 | F04 F13 F15 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| V10 | V2 | P4 | F07 F08 F13 F14 F15 | H-GRAPH | H-GRAPH | ACTIVE_MANUAL |  |
| Z01 | V2 | P7 | F01 F16 F18 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| Z02 | V2 | P7 | F08 F17 F18 | R2 H-CI | R2 | MANUAL_SUBCLAIMS_ONLY | Expected text includes deployment; R2 has no deploy authority - define manual subclaim |
| Z03 | V2 | P7 | F01 F20 | R2 H-CI | R2 | MANUAL_SUBCLAIMS_ONLY | Requires O/F/U closure register; closeout template has no O/F/U fields |
| X01 | V3 | residual | G11 | M1 | M1 | ACTIVE_MANUAL |  |
| X02 | V3 | residual | G11 | M1 | M1 | ACTIVE_MANUAL |  |
| X03 | V3 | residual | G11 | M1 | M1 | ACTIVE_MANUAL |  |
| X04 | V3 | residual | G01 G06 | M2 T2 | M2 T2 | ACTIVE_MANUAL |  |
| X05 | V3 | residual | G01 G02 | M2 T2 T4 | M2 T2 T4 | ACTIVE_MANUAL |  |
| X06 | V3 | residual | G01 | M2 | M2 | ACTIVE_MANUAL |  |
| X07 | V3 | residual | G01 G03 | M2 T2 | M2 T2 | ACTIVE_MANUAL | Trace lists under G03; M2/T2 do not carry G03 |
| X08 | V3 | residual | G01 G02 G06 | M2 T2 | M2 T2 | ACTIVE_MANUAL |  |
| X09 | V3 | residual | G04 | M3a T1a M3b | M3a T1a M3b | ACTIVE_MANUAL | Requires TOP access to org secret L9_GITHUB_READ_TOKEN - secret-visibility change needs explicit grant |
| X10 | V3 | residual | G04 G10 | M3a T1a M3b | M3a T1a M3b | ACTIVE_MANUAL |  |
| X11 | V3 | residual | G04 | T1b M3b | T1b M3b | ACTIVE_MANUAL |  |
| X12 | V3 | residual | G03 G06 | T2 T3 | T2 T3 | ACTIVE_MANUAL |  |
| X13 | V3 | residual | G03 G06 | T3 | T3 | ACTIVE_MANUAL | Trace lists under G06; T3 does not carry G06 |
| X14 | V3 | residual | G01 G03 | T3 T4 | T3 T4 | ACTIVE_MANUAL | Trace register lists X14 under G01 but T3/T4 do not carry G01 |
| X15 | V3 | residual | G02 G05 G07 | T3 T4 | T3 T4 | ACTIVE_MANUAL |  |
| X16 | V3 | residual | G07 | T3 T4 | T3 T4 | ACTIVE_MANUAL |  |
| X17 | V3 | residual | G07 | T3 T4 | T3 T4 | ACTIVE_MANUAL |  |
| X18 | V3 | residual | G05 | H-MEM-AGREE T4 M3b H-MEM | H-MEM-AGREE T4 M3b H-MEM | ACTIVE_MANUAL |  |
| X19 | V3 | residual | G08 | T5 H-GRAPH | T5 H-GRAPH | ACTIVE_MANUAL |  |
| X20 | V3 | residual | G08 | T5 H-GRAPH | T5 H-GRAPH | ACTIVE_MANUAL |  |
| X21 | V3 | residual | G08 | T5 H-GRAPH | T5 H-GRAPH | ACTIVE_MANUAL |  |
| X22 | V3 | residual | G09 G11 | T6 H-CTRL | T6 | MANUAL_SUBCLAIMS_ONLY | Routed to parked H-CTRL as well; manual subclaim must be enumerated |
| X23 | V3 | residual | G10 G05 | R1 | R1 | ACTIVE_MANUAL | Rollback of v4 major-tag advance needs tag force-move authority |
| X24 | V3 | residual | G11 G09 | H-CI | NONE (parked) | PARKED_OPERATOR_DEFERRED |  |
| X25 | V4 | residual | G09 G11 | A0 T6 R0 R2 | A0 T6 R0 R2 | ACTIVE_MANUAL | Before/after evidence needs org ruleset/secret-visibility reads that may be access-blocked (UNKNOWN) |

### V2 work-unit disposition (45)

| work unit | V4 status | execution_scope | residual tasks | active tasks | parked tasks | original cases | cases routed outside WU tasks | audit flag |
|---|---|---|---|---|---|---|---|---|
| WS-M01 | PARTIAL | MIXED_MANUAL_AND_PARKED | M1 H-CI | M1 | H-CI | A04 M01 M02 M03 | A04 | A04 routed to A0/T6 not M1 |
| WS-M02 | IMPLEMENTED_QUALIFICATION_PENDING |  | M1 M3a M3b | M1 M3a M3b |  | M01 M02 M03 M09 |  |  |
| WS-M03 | PARTIAL | MIXED_MANUAL_AND_PARKED | M1 T6 H-CI | M1 T6 | H-CI | M02 M03 M04 M06 C02 C08 |  | O03 automatic maintenance portion parked: O03 not satisfiable in V4; closeout must record DEFERRED |
| WS-M04 | IMPLEMENTED_QUALIFICATION_PENDING |  | M1 M3a | M1 M3a |  | M04 M05 L16 | L16 |  |
| WS-M05 | PARTIAL |  | M2 T2 T3 | M2 T2 T3 |  | M07 M08 T06 L05 L07 | L05 L07 |  |
| WS-M06 | PARTIAL |  | M2 T2 T4 | M2 T2 T4 |  | M06 M07 M08 T01 T02 T03 T10 | M06 |  |
| WS-M07 | PARTIAL |  | M3a M3b T1b R1 | M3a M3b T1b R1 |  | M10 T08 R01 R02 |  |  |
| WS-M08 | IMPLEMENTED_QUALIFICATION_PENDING |  | M2 M3b H-DRIFT | M2 M3b H-DRIFT |  | M09 D01 D03 D06 | M09 |  |
| WS-T01 | PARTIAL |  | A0 T6 | A0 T6 |  | A05 T05 T06 C02 | T05 T06 C02 | Mapped to A0/T6 only, but its cases T05/T06 are executed by T2/T3/T4 |
| WS-T02 | IMPLEMENTED_QUALIFICATION_PENDING |  | T2 T1b | T2 T1b |  | T01 T02 T08 T10 |  |  |
| WS-T03 | PARTIAL |  | T2 T3 | T2 T3 |  | T03 T04 T07 V02 V03 V06 | V02 V03 V06 |  |
| WS-T04 | PARTIAL |  | T3 T4 Q1 | T3 T4 Q1 |  | T06 T07 L05 L06 L07 L09 L15 |  |  |
| WS-T05 | IMPLEMENTED_QUALIFICATION_PENDING |  | T3 H-MEM Q1 | T3 H-MEM Q1 |  | T05 L10 L11 L16 |  |  |
| WS-T06 | PARTIAL |  | T2 T4 H-MEM | T2 T4 H-MEM |  | T04 T10 L01 L02 L04 |  |  |
| WS-T07 | IMPLEMENTED_QUALIFICATION_PENDING |  | T5 H-GRAPH | T5 H-GRAPH |  | T09 V04 V05 V06 V07 |  |  |
| WS-T08 | BLOCKED_QUALIFICATION |  | T1a T1b M3b R1 | T1a T1b M3b R1 |  | M10 T01 T08 R01 R02 | T01 |  |
| WS-T09 | CENSUS_COMPLETE_EXTERNAL_BLOCKED | MIXED_MANUAL_AND_PARKED | H-CTRL T6 | T6 | H-CTRL | A03 L17 C05 C06 |  |  |
| WS-L01 | EXTERNAL_OWNER_REQUIRED |  | H-MEM-AGREE H-MEM Q1 | H-MEM-AGREE H-MEM Q1 |  | A02 L01 V01 R02 | V01 R02 | Consumer release needed (G05 proves necessity) but no Memory release task node exists |
| WS-L02 | EXTERNAL_OWNER_REQUIRED |  | T4 H-MEM Q1 | T4 H-MEM Q1 |  | L01 L02 L03 L04 T10 V10 | V10 |  |
| WS-L03 | EXTERNAL_OWNER_REQUIRED |  | H-MEM-AGREE H-MEM | H-MEM-AGREE H-MEM |  | L04 L05 L06 L15 L16 | L05 L06 |  |
| WS-L04 | EXTERNAL_OWNER_REQUIRED |  | T3 H-MEM Q1 | T3 H-MEM Q1 |  | L04 L05 L06 L08 L09 L10 L17 |  |  |
| WS-L05 | EXTERNAL_OWNER_REQUIRED |  | T3 H-MEM Q1 | T3 H-MEM Q1 |  | L10 L11 L12 L16 V07 | V07 |  |
| WS-L06 | EXTERNAL_OWNER_REQUIRED |  | H-MEM Q1 | H-MEM Q1 |  | L05 L07 L12 L14 L15 |  |  |
| WS-L07 | EXTERNAL_OWNER_REQUIRED |  | H-MEM Q1 | H-MEM Q1 |  | L09 L13 L14 L17 V09 | V09 |  |
| WS-L08 | EXTERNAL_OWNER_REQUIRED |  | H-GRAPH T5 | H-GRAPH T5 |  | V01 V02 V03 V06 V08 V10 |  |  |
| WS-L09 | EXTERNAL_OWNER_REQUIRED |  | H-MEM Q1 | H-MEM Q1 |  | L16 L12 C08 | C08 |  |
| V-A | EXTERNAL_OWNER_REQUIRED |  | H-GRAPH | H-GRAPH |  | A03 V01 V08 | A03 |  |
| V-B | EXTERNAL_OWNER_REQUIRED |  | T5 H-GRAPH | T5 H-GRAPH |  | V02 V03 V04 V06 |  |  |
| V-C | EXTERNAL_OWNER_REQUIRED |  | T5 H-GRAPH | T5 H-GRAPH |  | T09 V04 V05 V06 V09 |  |  |
| V-D | EXTERNAL_OWNER_REQUIRED |  | H-GRAPH | H-GRAPH |  | V08 V09 V10 |  |  |
| V-E | EXTERNAL_OWNER_REQUIRED |  | H-GRAPH | H-GRAPH |  | V07 V09 |  |  |
| WS-D01 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | A01 D01 D05 | A01 |  |
| WS-D02 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D01 D03 D06 |  |  |
| WS-D03 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D05 D07 |  |  |
| WS-D04 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D01 D05 D07 |  |  |
| WS-D05 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D02 D03 D04 D05 D06 |  |  |
| WS-D06 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D02 D03 D04 D05 D06 C09 | C09 |  |
| WS-D07 | EXTERNAL_OWNER_REQUIRED |  | H-DRIFT | H-DRIFT |  | D07 C05 C09 | C05 C09 |  |
| WS-C01 | PARKED_OPERATOR_DEFERRED |  | H-CI |  | H-CI | A04 C01 C07 | A04 |  |
| WS-C02 | PARKED_OPERATOR_DEFERRED |  | H-CI M1 T6 | M1 T6 | H-CI | M02 M04 M05 M06 C02 C04 C08 |  | Status PARKED but residual tasks include active M1/T6 and active cases M02/M04/M05/M06; should be MIXED_MANUAL_AND_PARKED |
| WS-C03 | PARKED_OPERATOR_DEFERRED |  | H-CI |  | H-CI | M10 C03 C04 C09 | M10 |  |
| WS-C04 | PARKED_OPERATOR_DEFERRED |  | H-CI H-CTRL |  | H-CI H-CTRL | L09 L17 C04 C05 | L09 |  |
| WS-C05 | PARKED_OPERATOR_DEFERRED |  | H-CI H-CTRL |  | H-CI H-CTRL | C05 C06 C07 V09 | V09 |  |
| WS-C06 | PARKED_OPERATOR_DEFERRED |  | H-CI |  | H-CI | C01 C02 C04 C06 C07 Z01 |  |  |
| WS-C07 | PARKED_OPERATOR_DEFERRED |  | H-CI |  | H-CI | R01 R02 C08 Z02 Z03 | R01 R02 |  |
