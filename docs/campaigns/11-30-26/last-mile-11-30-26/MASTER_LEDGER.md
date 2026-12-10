# Master campaign ledger — LAST-MILE-MATCHING-2026-11-30

Source: master CTO session_017xwbxvaCHZNqUUPmnzzuNf. State as of 2026-12-01T00:50Z.
Operator words are quoted. Everything else is the master's record. UNKNOWN is marked.

## 1. Definition of done
EIE, CEG and Gate all work with Odoo and are ready to be deployed or redeployed to C1 Hetzner with new release tags where needed. Starting point: cryptoxdog/IB-Odoo_19 PR #683.
Next campaign (not this one): RevOps action graph / orchestrator. Deferred: full node-registration fix (design approved, Constellation.Gate #60).

## 2. Hierarchy (operator: "We need a clear heirarchy with boundaries")
operator -> master CTO -> repo CTO -> builders + one auditor.
- Master: objectives, cross-repo contracts, operator decisions, merges only through `stack_safe_merge.py`. Never codes, never audits PRs, never pushes PRs.
- Repo CTO: designs lanes, launches builders (pool <= 10) and one auditor, proves the combined revision, reports ready lines. Never codes, never merges.
- Builder: one bounded change, publishes via `make pr`. May not weaken an auditor test.
- Auditor: audits each lane PR at its exact head with `l9-pr-audit` against the lane spec, contracts, the repository's own invariants and recorded operator decisions. Findings land as failing tests in test paths; the builder fixes code. Never builds, merges or audits its own work.
Models: master is the only Fable session; CTOs and agents are claude-opus-5-5, medium effort.

## 3. Standing constraints
- "stack_safe_merge!!! Only merge path like make pr is only push path. Ever."
- No production writes, imports or backfills. No C1 / deploy / Docker-file changes without explicit approval. No SSH keys or secrets in cloud sessions; the operator generates keys.
- No force-push, no rebase of published branches, never skip or weaken a test.
- Do not dispatch the Odoo nightly by hand.
- Odoo: PRs merge into Staging after the in-pool auditor passes the exact head; `nightly-enterprise-runtime` (07:47Z, Staging only) is the post-merge runtime proof. Production promotion is a separate operator act.
- Audit: one engine (`l9-pr-audit`), repository law as data (invariants, contracts, ADRs, CI checks). No per-repo review kernels; the Odoo kernel is being retired.
- EIE never sends `observed` for PlasticOS, facility fields and lines alike. The graph is not a mirror of the CRM; the list Odoo publishes is Odoo's `observed` contribution only.

## 4. Sessions
| Role | Session | Repo |
|---|---|---|
| CEG CTO | session_017xwbxvkGGiQCojdcojc334 | Quantum-L9/Cognitive.Engine.Graphs |
| Governance CTO | session_017xwbxuqMLiEnwggNWd3yu5 | Quantum-L9/Cursor-Governance |
| EIE CTO | session_017xwbxxkx1LzX997zwHp12i | Quantum-L9/Enrichment.Inference.Engine |
| Gate CTO | session_017xwbxvPmjRAgXEkioJJ7E7 | Quantum-L9/Constellation.Gate (+ Gate_SDK for the deferred fix) |
| Odoo CTO | session_017xwbxuhwbeBqMBEvoEdzwR | cryptoxdog/IB-Odoo_19 |
| .github CTO | session_017xwbxwwt3vXzKi2TLeyo2b | Quantum-L9/.github |

## 5. Cross-repo contracts (owner: master; consumers: CEG, EIE, Odoo, Gate)
### 5.1 Frozen two-writer contract v1 + A1.1
- Row property `line_provenance`: `observed` (Odoo) or `enriched` (EIE). One `sync_version` per row; CEG stores per-writer versions.
- `X_provenance` companions. LineItem `line_id` = bare decimal string of Odoo `plasticos.material.profile.id`; item `provenance` equals the row's.
- Line list semantics: omitted/null = no change; `[]`; `[items]`. Writer-scoped delete: a writer never removes the other's lines. `observed` beats `enriched`.
- CEG flag `sync_writer_scoped_line_delete_enabled` (requires provenance precedence, declared projection, buyer line identity).
- Ack: `ack_schema: "l9.ceg.sync-ack/v1"`, `rows[]{id,outcome: refused|stale,reason,stored_version,incoming_version}`, `rows_truncated`, `lines{upserted,removed_stale,retained_foreign,retained_legacy,unkeyed_skipped}`.
- Reasons: line_provenance_absent, line_provenance_invalid, line_provenance_mismatch, item_provenance_absent, line_id_absent, node_provenance_not_observed, line_provenance_not_permitted_for_node, writer_node_unmapped, stale_sync_version.
- A1.1 (2026-11-30): engine default writer map is `{}`; the deployment sets `SYNC_WRITER_NODE_PROVENANCE` (PlasticOS: `odoo-plasticos-sync` -> observed, `enrichment-engine` -> enriched); an `enriched` row carrying any `X_provenance: "observed"` is refused whole (`line_provenance_mismatch`); `sync_version_observed` is seeded from the legacy shared version, `sync_version_enriched` starts absent.
### 5.2 Gate `sync` envelope (facts from Gate main 2908157, CEG main 7c4ce3c)
- One TransportPacket to `POST /v1/execute`; `header.action="sync"`; `address.source_node="odoo-plasticos-sync"`; `tenant.org_id="plasticos"`; key id `odoo-plasticos-sync-v1` (ed25519); `provenance.origin_kind="node"`, `destination_node` = Gate's local node. Payload opaque to Gate.
- Payload: `entity_type`, `batch` (non-empty list of flat rows). Gate max packet 262144 bytes; no row limit in CEG.
- UNKNOWN until CEG #604: the pack's Facility `entity_type`, id property name, childsync field name.
- Gate config (operator adds): caller policy consumer / tenants [plasticos] / actions [sync]; public key; algorithm ed25519. Never in the node registry.
### 5.3 Match viability, `query.viability` schema `plasticos.viability/v2`
- Ordered tiers `{load_lbs, max_miles, full_score_miles?}`; linear interpolation between tiers; pack defaults when absent; a refused key never refuses the match; outcome reported under `parameter_groups.viability`.
- Operator tiers: 12,000 lbs -> 200 mi; 20,000 lbs -> 300 mi; 40,000 lbs -> full score to 300 mi, hard limit 500 mi. Weight only ("Let's just assume We only use 53' Trailers"). Tunable inside the PlasticOS tile, System Admin only ("PlasticOs is for admin only").
- Later (design note only): net-back per lb ranking: "the perfect buyer pays .05/lb higher than everyone else and is .03/lb freight further still netting .02/lb more".

## 6. Operator decisions by lane
### Odoo (objective odoo-last-mile-01) — GO given
- Q1 outbox model + one cron in `plasticos_matching`, off by default: approved. Q2 pallets form = existing parts form. Q3 = viability tiers (5.3). Q4 Sky Recycling is a supplier; Stanley is its site/city. Q5 `pillow-heif` rebuild local only. Q6 settings carrier Option A, gated on an Odoo.sh probe. Q7 lead location = intake coordinates, else postal code + country; no Odoo geocoding. Q8 free-text notes in the match request only. Q9–Q11 as recommended (leave no_metal on the two rows in this lane; 171 PALLETS rows + template + VanillaSoft rows get the parts form; no backfill).
- Lanes: ADR (#687), L-G (#688), L-P, L1 (#689), L3, L-V, L2; chain L1 -> L3 -> L-V -> L2. L-K retires `plasticos-pr-review-kernel`.
- Proof: PR CI + auditor pass pre-merge; nightly-enterprise-runtime post-merge.
### CEG (ceg-known-gaps-01, L-L5, viability, L10)
- D1=A weights candidate_only; D2=A RBAC close on Gate#37 items 1–3; D4=A trace flag on; D5=A serialized closure PRs; D6=A eval in nightly; D7=A; D8=A init_schema at boot behind a flag; D10=A; D11=A; L-L5 build approved. A1.1 items 1–3 = A.
- Merged: #594, #598, #599, #595, #596, #602, #597. Open: #600, #603, #604 (+ #606, #607 stacked).
- HOLD: viability rule lane (decisions 1–12 pending compact list); L10 `beyond-crm-fields-01` (CEG proposes capture of undeclared enriched keys as `xenr_<name>`); L-GATE-CFG (protected deploy files).
### EIE
- Q1=(c) shaper `line_id` = material profile id; omit instead of `[]`; `line_provenance` is a row property; `syncobserved: false` on every governed Facility property; lanes A, A2, A3, B, D, C (PlasticOS 0.6.3).
- Merged: #428, #432, #435, #436. Pending: #434 (contains #433) by squash, then close #433. Lane C waits `GATE eie-l5-C <ceg main sha>` after CEG #604.
- HOLD: L10 EIE side (EIE recommends declared-only; D10-1..4 open); infra/signing lane (protected `infra/k8s/**`).
### Gate
- DG2=C (second Odoo key, sync only); DG3=Y; DG4b=Y; DG4a=I (static registry; `/v1/admin/register` refused in staging/prod; EIE/CEG run `GATE_REGISTRATION_ENABLED=false`); DG-P12=Y; DGF approved then DEFERRED by the operator.
- Merged: #38, #56, #58, #57, #59, #61, #62. Order remaining: 3a, 4a, #45, #60, 3d.
- OPEN: release tag (one `v1.2.0` recommended).
### Governance (CG-GOV-FRICTION-2026-12-01-v1, pack #1209) — GO given for decision-free lanes
- D1=(a) plus the auditor; D6 adopted; eight master-suggested items approved (per-repo merge policy gate, enforced HOLD, durable decision ledger, cross-repo contract home, running-CTO protocol refresh, merge-tool stacked-child case, skill-router false hint, master-role vs rules 42/99).
- Merge tool: "Merge tool should be safe merge Py script. Same used by all. Pr remediation calls it. Wire that as the merge tool remove whatever's there now."
- Auditor: "a proper audit agent under each cto that impartially audits pr using /l9-pr-audit and validates that agent completed the work against the spec / contract so agents don't leave unfinished and or incorrect work. This is to catch what ci misses or won't catch." "Auditor findings should result in not simple patches but assertions and tests that fail -> agent fixes code so tests pass. Tests become part of the code."
- One audit engine, repo law as data; three `l9-pr-audit` gaps (findings as failing tests; mandatory spec; head-bound merge verdict).
- Merged: #1165, #1194, #1203, #1199, #1204, #1206, #1205, #1152, #1191, #1207, #1193, #1208.
- OPEN: D2, D3, D4, D5, D7, D8, D9. Design-first (not released): single-merge-path lane, auditor/hierarchy lanes, CANONICAL_LAW amendment.
### .github (auditor-profile-01) — GO given
- D1–D5 = A: law L9-AUDIT-001, `l9.contract/independent-audit@1`, `l9.projection/auditor-execution@1`, release v3.46.0, ADR-043, one lane sourced from `.github` (recorded exception to the 2026-11-20 source ruling). Admission step returns to the operator.
- Related: Quantum-L9/.github issue #283 (seeder regression), deferred.

## 7. Open with the operator
1. Fields beyond the CRM (L10): capture vs declared-only; per-field confidence to CEG.
2. CEG and EIE production signing-config lanes (protected files).
3. Gate release tag(s); release tags for every engine (none exist yet).
4. Governance D2, D3, D4, D5, D7, D8, D9.
5. CEG viability decisions 1–12.
6. Operator-only acts: generate key `odoo-plasticos-sync-v1`; Odoo.sh settings-carrier probe; Production promotion; C1 deploy.

## 8. Known unknowns
- Integrated EIE <-> CEG <-> Gate run on current heads: NOT RUN since the fixes.
- Memory service (L9-Memory) unreachable all session: no durable memory writes were made.
- SonarCloud red/cancelled on every repo (not a required check); Core Semgrep false positives on CEG tests (owner: l9-ci-core).

## Amendment 2026-12-01 (LEDGER AMEND 1, master CTO)
### Operator rulings 2026-12-01
- Capture approved for fields beyond the CRM, with the explicit `graphonly: true` marker.
- Say "domain", never "cartridge".
- EIE<->CEG interoperability on by default.
- Graph-only enrichment is a per-request user toggle (`graph_only_targets`, absent = OFF), with a System Admin switch inside the PlasticOS tile; it also governs the enrichment sweep.
- "CTO's must publish their campaign pack … Nothing remains only in the scratch pad".
- Release tags are cut last.
- One audit engine with repository invariants as its authority; Odoo review kernel retired.
- Auditor profile decisions D1–D6 = A in `.github` (successor `contracts-conformance@2`).
- Two-writer addendum A2 frozen by CEG (CEG PR #609).
- Viability tiers 12k/200, 20k/300, 40k/300→500, weight only.
### Merged since the ledger
- Governance #1211, #1214.
- EIE #434 (squash fcfdfd36; #433 closed as superseded).
- Gate #63, #45, #60.
- CEG #597, #602.

## Amendment 2026-12-01 (LEDGER AMEND 2, master CTO)
### Sessions added
| Role | Session | Repo |
|---|---|---|
| l9-ci-core CTO | session_017xwbxvDwsnH14WuudDBcCy | Quantum-L9/l9-ci-core (fix Core's Analyze judge for `.github`) |
- The `.github` auditor-profile PR is Quantum-L9/.github#286: its required check is red only for that Core defect; the composer-cache dispatch is done.
### Operator grant (Odoo, cloud pushes only)
- "Authorise the repo's own smoke switch for this campaign's cloud pushes only. Make pr no smoke." Smoke is recorded NOT_RUN; the nightly is the proof.
### Merged since Amendment 1
- CEG #608, #609, #604.
- Gate #65, #66.
- Governance #1210, #1212, #1213, #1221, #1209.

## Amendment 2026-12-01 (LEDGER AMEND 3, master CTO)
### Correction to Amendment 1
- `graph_only_targets` is carried on each converge request and set by one System Admin switch in PlasticOS that applies to every request; there is no per-user or per-request control in the Odoo UI. (Amendment 1's "per-request user toggle" wording is superseded by this line.)
### Merged since Amendment 2
- Odoo #687 and #690 merged to Staging (first audited Odoo merges; Staging c77920c6).
- Governance #1227, #1225, #1224.

## Amendment 2026-12-01 (LEDGER AMEND 4, master CTO)
### Contracts
- 5.3 match viability: response shape frozen by CEG 2026-12-01; recorded verbatim in `contracts/MATCH_VIABILITY_v2.md` ("Response (frozen by CEG 2026-12-01)"). The CEG rule itself is NOT built (lane on hold with the operator).
### Merged since Amendment 3
- Odoo to Staging: #688, #692, #689 (squashed, although declared `method=merge`), #693 (review kernel retired).
- Governance #1226, #1228, #1230, #1232, #1231, #1233.
- EIE #437, #438, #439, #440.
- Gate #64, #67, #69, #70.
- l9-ci-core #379.
### Open with the operator
- Who may start a match in Odoo (today only System Admin; no intake button exists).

## Amendment 2026-12-01 (LEDGER AMEND 5, master CTO)
### Contracts
- Two-writer contract: A2 (frozen by CEG, CEG main 3388c68e) and A3 recorded in `contracts/TWO_WRITER_CONTRACT_v1_A1.1.md`, with the consumer rule for `ack_schema` / `ack_extensions` and the all-rejected edge case.
### Rules and findings
- `graph_only_targets` rollout rule: Odoo omits the key when OFF, sends `true` only when ON, never `false`/`null`; EIE with its PR #443 must be deployed before the switch is turned on.
- Enrichment-trigger defect found by Gate's live seam rail: EIE read `entities[i].entity_id`; CEG has returned it at `entities[i].entity_health.entity_id` since 2026-09-04; the fix is EIE's, PR #445.
- Operator grant for the Odoo smoke switch (as recorded in Amendment 2).
- Core D2/D3: budget ceiling 120 s; STRICT on git network operations; known limitation: network reads inside test code are not detected.
- l9-ci-core #381 (test budget, STRICT on git network) merged at 626a7440; post-merge watch shows no verdict change on Cursor-Governance and Cognitive.Engine.Graphs; the pin advance (L2) is evidence-only and awaits the operator.
### Merged since Amendment 4
- Governance (merge shas from `git log origin/main`):
  - #1238 `240d733bb60eac06c920cd044e299e6ad8988630`
  - #1240 `8e3edb42f0982c00295090370f114b448aa598a3`
  - #1239 `f7730370604dd43dedb1868bea8d2b12176a81c8`
  - #1235 `1f63212af967c5a916176393c1dd9987043d8bef`
  - #1234 `6c29569d629f7da96eaababf7b299acf57f5f08f`
  - #1236 `577620ea717006ce2fd50af15e70d1c4a813de66`
  - #1241 `8f1f8f1f8b9b0fe1dbb142f86cf0d9f98e4194dd`
  - #1246 `d2188b58fd80c456a6e7912b9f33570a462f975c`
- Other repositories: to be recorded from the master's list in the next amendment (not yet relayed).

## Amendment 2026-12-01 (LEDGER AMEND 6, master CTO)
### Merged since Amendment 5 (all via stack_safe_merge, 2026-12-01)
- Governance: #1247 ff3936401fc99402fe0143562daaea64caad6d99; #1249 9319362ba81d3390a7c59e86bbae4ef0597fcff9; #1250 54fc8a766cc7b41da2ca64999580ebf20fa57478; #1252 82ab2def2b556b1ccc01756a14fb73a45e042b60; #1248 0bcad36fd1fc4de3ec83a58a04c130b307b9694c (main = 0bcad36f).
- CEG: #607, #600, #612, #611 -> main 296082d69f7cda1f633a9f1d11b6366bbc976be4
- EIE: #446, #445, #450, #449, #448, #447, #451 -> main 3e5022941af375434326f893c78970b475301c86
- Gate: #75 -> main 8d788e4b5bd00ddde840538b3cbe0c55456f924e; seam rail 24/24 on combined revision 5b47d9f
- Odoo: #698 (merge commit), #704 -> Staging 7fdff47c2b9311299e6cd9610c58a789e2b73bff
### Correction
- CEG #597 and #602 are counted twice: once in §6 CEG "Merged" (line 63) and again in Amendment 1 "Merged since the ledger" (line 113). They merged once, before the ledger. Strike the Amendment 1 entry.
### Rulings
- A3-CLASSIFY=(a). DGR6: the rail uses CEG tests/fixtures/test_only_packs (the design pack declares no grants). GATE eie-l5-C released at CEG 296082d6.
- G29 (Governance): the admission resolver must resolve authority_ref to a recorded operator decision, option (c): the full rule for new admissions, and the 8 existing records on a pinned shrink-only list. Option (a) (.github publishes accepted ADRs) is with the operator. (b) is not built.
### Findings
- Odoo nightly full Python suite is RED on 7fdff47c: auditor tests read docs/campaigns against the #552 guard, and the scoped PR lane never ran it. A fix-forward is in progress. Nightly Enterprise Runtime is UNKNOWN (in progress).
- Auditor gap: CEG and Gate have no auditor session yet; EIE uses the L9 Audit Review check.
- Deploy items for the operator: the production PlasticOS pack grants sync:write + match:read; L9_GATE_SIGNING_KEY_IDS goes in the EIE and CEG deploy configs.

## Amendment 2026-12-01 (LEDGER AMEND 7, master CTO)
### Merged since Amendment 6
- Governance: #1255 (Amendment 6) and #1258 (G29 spec) -> main 77d2dca46d23a2110cbac38cf2996d1f316b2f8f; #1260 (G29 admission resolver, option (c)) squash -> 2bf696fe58d8745752871134692cf942c494d056.
  - Per-PR merge commits from `git log --first-parent origin/main`: #1255 3ec1b1be7e38b2b309b63721883e9ca687d0d2a9; #1258 77d2dca46d23a2110cbac38cf2996d1f316b2f8f; #1260 2bf696fe58d8745752871134692cf942c494d056.
- CEG: #613 -> 0fcbad8e7f36ac55b9864edbffc7bcf72fd8a72b; #615 -> 0643b0f16540432ad47510da9251528385a26cb9.
- EIE: #452 -> b5a0f93766f4772de8282f12e16349f010ce48f6; #457 -> eebf2f29bbedd3252d7b28176f9e278cd34dd800; #456 (auditor red test) into lane branch l10/a2-graph-only-v2.
- Gate: #76 -> 7ee61c74d9d55d3d316616283a36e809be15ae74; #76 and #77 -> 3e92fec0026b285155135a35b559a32eda8b04c3; #79 -> f3a57bcb0560b4ad231fa97a5425d2dd5e526089.
- Odoo: #705, #706 -> Staging b9f4c991103fddd9aee54c817d5b8c4443c1cfdc (guard PASS on that sha); #708, #707, #709 -> Staging ebe23fa579fb383e525b25e31c39dbdde6754223.
- l9-ci-core: #385 -> f08b4ba43972a0d9b6210fe5b474fa13026c3752.
### Auditors
- Sessions launched: CEG session_017xwbxuksCoYpgXyGa9UFhR, EIE session_017xwbxxZDpEKKa4p9v1442i, Gate session_017xwbxvtCGkX4Hza926xmHF; Governance uses the Lane G pool agent.
- Standing rule: a runtime-only condition is NOT_RUN until a runtime run proves it.
- Verdicts: EIE #453 FAIL then PASS; Gate #73 FAIL (A73-1); Governance #1260 FAIL (F1: tests/test_coding_projection.py fixture regression, which no CI job ran) then PASS at d13a7533.
### Findings
- Odoo Nightly Enterprise Runtime RED on Staging 7fdff47c, 4 of 2914:
  - two from #698: System Admin does not hold group_graph_sync_operator in a real registry; a coordinates move also enqueues partner 318, cause UNKNOWN;
  - two stale pallets-form assertions from #690.
  - Fix-forward FF-L2 / FF-LP. Odoo #703 held.
- Odoo nightly full Python suite RED on 7fdff47c: auditor tests read docs/campaigns against the campaign-file guard, which was first committed in 6da4712 (2026-10-29). The scoped PR lane never ran that suite.
- Odoo: plasticos_transaction data/res.groups.csv replaces base.group_system implied_ids. It has been loaded since commit 1b78b70 (2026-03-06), and five base groups were lost since then. Fix #707.
  - Deploy note D1 (final): on code with #707, upgrade plasticos_transaction, plasticos_automation and plasticos_matching, or base on that code.
- Governance: no CI job collects tests/test_coding_projection.py. Approved lane G30 CI-COVERAGE: red-first guard from the auditor, wiring by Lane F.
- Governance: `verify (architecture_intelligence)` STALE since 2026-11-21 is the gate-sdk id collision (.github G-AMB spec #288; fix = rename to gate-sdk-transport in v3.47.0, not approved). No lane.
### Rulings
- CEG PropertySpec.graphonly: bool = False confirmed.
- EIE N-1 cross-engine failures resolved (3860 passed, 0 failed).
- CG-CUTOVER item 7 (#1187) unmet on main; adopted by Lane C, audit PASS, pending merge.
