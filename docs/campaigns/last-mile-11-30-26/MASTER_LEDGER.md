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
