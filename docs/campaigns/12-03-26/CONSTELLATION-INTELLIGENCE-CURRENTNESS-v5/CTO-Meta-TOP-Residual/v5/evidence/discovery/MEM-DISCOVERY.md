# MEM-DISCOVERY — Memory downstream lane (Quantum-L9/l9-graphiti-memory, read-only)

Campaign CONSTELLATION-INTELLIGENCE-CURRENTNESS, V4 successor planning. Discovery only: no edit, commit, push, PR, dispatch, or deploy was made. Prepared 2026-12-03.

## 1. Pinned coordinates

| Item | Value | Class |
|---|---|---|
| Memory `main` | `2b98bfa1790a543fe3b110f5fd0416576436d84d` (merge of PR #265, 2026-12-03T22:53:22Z). Local clone fetched to depth 300, FETCH_HEAD = that SHA | EXECUTED (`gh api repos/.../commits/main`, `git fetch --depth=300`) |
| Pack baseline | `4f3c7622c21b282c0fdb224335c8d73e038e899e` = merge of PR #260 (release 3.4.1), 30 commits behind main | EXECUTED (`git log 4f3c7622..origin/main`) |
| `PACKAGE_VERSION` at HEAD | `3.4.4`; `MEMORY_SCHEMA_VERSION` `2.2.0` (`src/l9_graphite_memory/version.py:13,17`) | OBSERVED_SOURCE |
| TOP producer | `/home/user/l9-constellation-topology` @ `1adca2d47572b4876c02a0d1c4efe5c7fce7848c` | OBSERVED_SOURCE |

Releases and tags (from REST `releases` and `tags`):

| Tag | Target SHA | GitHub Release | Notes |
|---|---|---|---|
| v3.4.4 | `a22418a38c956f6cbdf1cfe3f088b676d3a67a55` | published 2026-12-03T23:03:29Z | latest |
| v3.4.3 | `98536f3055aa8801671b41d37ce990124517685d` | **none** (GET `releases/tags/v3.4.3` → 404); its Release run 47210963265 was still `in_progress` and its Publish run 47211002354 was `waiting` when listed | tag only |
| v3.4.2 | `5261444cba0ece290af3c4fcec2c2988cb782694` | published 2026-12-03T20:07:49Z | the tag points at commit "release(3.4.2): withdraw the receipt for re-admission at main's workflows"; PR #263 re-admitted it |
| v3.4.1 | `87480b103d0250eec583d3f4e258ea9027e4a4ca` | published 2026-12-03T16:50:47Z | an ancestor of 4f3c7622 |
| v3.0.0 | — | draft | |

PRs:
- Open: #266 "release 3.4.5: readiness probes off the event loop" (head `12725fe529`, CI/Core/CodeQL green); #262 an automation corpus projection (head `4654d9554b`).
- #261, which the pack listed as in flight, was **merged** 2026-12-03T19:16Z (`9138ec0f0f`, "release 3.4.2: working tag-fetch auth, drop SonarQube Cloud, C1 build fixes"). #263, #264 and #265 have merged since.
- No merged PR since 4f3c7622 touches topology publication. `git diff 4f3c7622 origin/main` changes 0 lines under `src/l9_graphite_memory/ingestion/`, `services/memory_service.py`, `graph/`, `adapters/graphiti_projection.py` and `contracts/`. The 32 files that changed are CI, C1 ops, the carrier, `postgres_store.py`, `outbox_worker.py` and version files. So every lifecycle and admission citation below holds identically at 4f3c7622 and at 2b98bfa. (EXECUTED)

## 2. Verdict table

| Finding | Verdict | Evidence |
|---|---|---|
| **G05** plan version incompatibility | **CONFIRMED at HEAD (unchanged since 4f3c7622)** | `topology_publication.py@2b98bfa:77` `SUPPORTED_PLAN_VERSIONS = ("1.0.0",)`; `:114-115` `_FrozenModel` `extra="forbid"`; `:182-195` the plan model has **no** `scope_observations` field. TOP `contracts.py@1adca2d:28` `PUBLICATION_PLAN_VERSION = "1.1.0"`; `:407` `scope_observations: tuple[ScopeObservation, ...] = ()`. **EXECUTED probe:** a real TOP@1adca2d plan (compile-packet → plan-publication over TOP's 3 fixture repository-model packets: 58 eligible / 3 held / 42 skipped, `scope_observations=[]`) fed to `load_publication_plan` was REFUSED: `publication plan is invalid … scope_observations Extra inputs are not permitted`. The refusal comes from the model's extra-field check (`:334`), **before** the version check (`:339`). Even an empty `scope_observations` is refused. |
| G05 corollary: a false fix is undetectable | **NEW, EXECUTED** | In memory only, the probe dropped `scope_observations` and relabelled the plan `1.0.0`. The result passed model validation, topology binding, identity recomputation (lowering/v2 is supported, `publication_identity.py:81`) and Gate conformance, with 61 candidates. Memory never recomputes `plan.semantic_hash` or `plan_id`: it only checks that the manifest equals the plan (`topology_publication.py:344-354`). TOP's plan semantic hash does cover `scope_observations` (`plan.py@1adca2d:87-99,410-420`), so an editor who strips the scope and rewrites both files leaves Memory nothing to notice. The owner must recompute the plan semantic hash, or require a signature. |
| **G07** occurrence semantics are producer-only | **CONFIRMED (consumer side)** | Idempotency lookup ignores record state. `sqlite_store.py:872-886` `find_by_idempotency` filters on tenant/namespace/key only, and `memory_service.py:578-598` returns a DUPLICATE receipt for an existing record. Identical bytes that return after an archive are therefore answered with a DUPLICATE of the **archived** record (L11 risk). ARCHIVED→ACTIVE requires ADMIN (`memory_service.py:163`). `transition_lifecycle` (`:871`) is called only by `maintenance/service.py:301,399`; there is no CLI or MCP door to it. No occurrence model exists. |
| **G08** Memory graph is not a typed blast-radius view | **CONFIRMED** | Projection writes episode text only: `graphiti_projection.py:227-247` (JSON) and `:249-284` (rendered) via `transport.write` with no typed edges. Graphiti's LLM then extracts entities and edges. The structural templates traverse only `RELATES_TO` (`neo4j_graph_templates.py:13-16,33-40`). The edge filter tests `type(r) IN $relationship_types` (`:47`), and the allowlist is `RELATES_TO`/`MENTIONS`/`HAS_EPISODE` (`graph/ports.py:70-73`), so DEPENDS_ON cannot be selected by type. `r.name` is not filtered. The graph authority class is `advisory_projection` (`graph/contracts.py:43`). `profile_ref` is refused with `profile_not_supported` (`graph/service.py:704-707`). On the positive side, the service gives PARTIAL/FAILED instead of an empty COMPLETE (`service.py:29-31,266-309`), applies truncation caps (`:761-764`), and checks tenant/namespace READ and that anchors are ACTIVE (`:716-730`). |
| **G10** live C1 provisioning unknown | **PARTIAL — E13 superseded; deployed Memory version still UNKNOWN** | C1 graph-ops sequence: 47155182318 `provision-graphiti-mcp` logged `l9-graphiti-mcp:0.30.2-l9.1 is not on this host` (E13). Then 47158020516 build (`tools/graphiti-mcp-server/build.sh`, success); 47158564355 provision, success with `image=l9-graphiti-mcp:0.30.2-l9.1 image_id=sha256:9d3dedbe… health=healthy`; 47159527922 `verify-graphiti-mcp` `verify: PASS`, serverInfo "Graphiti Agent Memory" 1.27.2; 47173287128 and 47174054413 `g34d-live` 7 passed. 47171522954 also passed 7 but was marked failure by a skip-check bug, fixed at 0e0c39a. All of these were `workflow_dispatch` runs from the `claude/happy-goodall-mgc7zg` branch heads, not from a release tag. **Release container** failed for v3.4.2 (47191010233), v3.4.3 (47211078778) and v3.4.4 (47222223778): "Carrier smoke" `/readyz never answered 200 … memory-graph-neo4j:7687 name resolution`. "Publish immutable image and request deployment" was **skipped** each time. No successful Release container run appears in the last 100 runs. Conclusion: provider image provisioning is proven; **which l9-memory server build runs on C1 is UNKNOWN**, and no v3.4.2+ image was published or deployment-requested. PR #266 targets the readiness defect. |
| **G12** drift/assurance | **CONFIRMED absent in Memory** | `src/` has no normative-obligation or drift evaluator. `tools/assurance/` holds repo self-checks (`check_config_drift.py`, `memory_five_actor_proof.py`, …), not D01-D07 capability. Memory can serve only as the evidence and readback substrate. |
| **E13** | **CORRECTED_AT_HEAD (operationally)** for the provider image, as above. The pack's "live status now Unknown" holds for the Memory server build. | REST runs/jobs logs |

## 3. Executable entrypoints traced

- **Manual admission entrypoint (the only one):** `l9-memory ingest-topology-plan <plan> --topology-bundle <dir> [--apply] [--group-id]`. Defined at `cli.py:1925-1941` and dispatched at `:1993` to `cmd_ingest_topology_plan` (`:1227-1260`). It runs preflight by default. Call chain: `load_verified_bundle` → `load_publication_plan` → `execute_topology_publication` (`topology_publication.py:523-623`) → `MemoryService.write` once per eligible candidate. There is **no MCP or HTTP door** for topology plans: `mcp_tools.py` registers no topology tool, and the only lifecycle tool there is `memory.invalidate_source` (`mcp_tools.py:623,681,1484-1488`).
- **Authorization:** the principal comes from runtime settings (`cli.py:180-192` → `runtime.py:450-490` `local_principal_for_resolution`). If `local_*_namespaces` is configured, those claims are the only ACL; otherwise write is granted only to the cwd/`--group-id`-resolved repository namespace, and readonly resolutions get no write. The plan payload never influences the principal (`topology_publication.py:50-51`). `MemoryService` then applies authorization and admission per write. The C1/staging grant needed for a manual run is UNKNOWN.
- **Atomicity:** per operation, never per plan (`topology_publication.py:533-538`). Preflight is `dry_run=True` per request (`:572-573`) and reports no record id (`:600-603`). An identical-bytes replay turns committed writes into DUPLICATE receipts.
- **Lifecycle door:** `GeneratedDataService.invalidate_by_source` (`services/generated_data.py:296`) → `MemoryService.invalidate_by_source` (`memory_service.py:1048-1196`) → `RecordStore.commit_source_invalidation` (`ports/record_store.py:343`; `sqlite_store.py:1149`, `postgres_store.py:1445`, `in_memory_store.py:210`).

## 4. Lifecycle facts (identical at 4f3c7622 and 2b98bfa)

| Capability | Status | Citation |
|---|---|---|
| Structured source invalidation (ACTIVE→ARCHIVED, lifecycle receipt per namespace, status events, retirement outbox, revalidation requirements, selector deactivation, one transaction) | exists | `memory_service.py:1048-1196` |
| Applies to TOP records? | **No** | `contracts/generated_data.py:529-575`: `source_selectors_for_record` returns `()` unless `provenance.source == "cursor-governance-generated-data"` (`:305`) and `generated_data_kind == "MemoryCandidate"`. TOP-admitted records carry no selectors, so invalidation matches 0 of them. Spoofing that provenance is forbidden. |
| Revision fence | **absent** | Matching is tenant/repository/selector type/value plus `active=1` plus `r.state=ACTIVE` (`sqlite_store.py:~1090-1095`). `from_sha`/`to_sha` are written only into evidence text (`memory_service.py:1114-1118`) and the event record. There is no monotonic predecessor or compare-and-set (L09, L17 unmet). |
| Idempotent replay of invalidation | exists | `request.operation_id()`; same body returns the stored result, a different body is rejected (`memory_service.py:1069-1072,1213-1225`); concurrent-commit `IdempotencyConflict` → winner (`:1186-1192`) |
| Zero-match replay | partial | A replayed operation returns its stored result and cannot later archive a newer occurrence, because the stored event lists its record_ids. A **new** operation id with stale selectors would archive the current ACTIVE record (no fence). |
| Restore | ADMIN-only `ARCHIVED→ACTIVE` / `SUPERSEDED→ACTIVE` | `memory_service.py:158-165`; ADR-095 l.196 |
| Re-admission of identical bytes after archive | returns DUPLICATE of the archived record | `sqlite_store.py:872-886`, `memory_service.py:578-598` |
| Bitemporal coordinates | `valid_from/valid_to/recorded_at/source_observed_at/superseded_at` | `contracts/temporal.py:69-73`; ADR-004, ADR-029 present. Archival does not set `valid_to` to a source-proven time (UNKNOWN beyond the code read; owner to confirm). |
| Scope / coverage / predecessor vector / frontier concepts | **absent** | grep for `scope_observ`, `predecessor`, `frontier` and `revision_fence` in `src/` finds nothing relevant |
| Projection stale-guard | exists | `outbox_worker.py:435-449` refuses to project a non-ACTIVE record; `:511-520` retires on a post-project race (`post-project-race-stale`, `:380`); `:570-581` withdraws superseded/archived links. This covers part of L14. |
| Projection currentness signals | partial | `pending_ingest` on a write settle (`graphiti_projection.py:222-224`); `projection_lag_events` = outbox backlog (`graph/service.py:434-454`). There is no per-scope "settled at vector X" signal. |
| Retirement in the provider | `delete_episode` (no inactive mark); canonical record kept | `graphiti_projection.py:286-311` (ADR-074) |

## 5. Commands run and results

| # | Command (summary) | Result |
|---|---|---|
| 1 | `git fetch --depth=300 origin main`; `gh api …/commits/main` | main = 2b98bfa |
| 2 | `gh api …/releases`, `…/tags`, `…/pulls?state=open|closed` | the tables above |
| 3 | `gh api …/actions/runs?per_page=25`; `…/workflows/c1-graph-ops.yml/runs`; job logs for 13 runs | the G10 row; logs in `/tmp/claude-0/s/109293099801/scratchpad/disc/mem/logs/` |
| 4 | `git archive HEAD` → `/tmp/claude-0/s/109293099801/scratchpad/disc/mem/src`; `uv sync --frozen --extra dev` | exit 0 |
| 5 | `uv run --frozen --extra dev python -m pytest -q -p no:cacheprovider tests/unit/topology_publication tests/integration/test_topology_publication_e2e.py tests/integration/test_topology_publication_e2e_v2.py` | **98 passed in 1.04s, exit 0** (1.0.0 fixtures from TOP rev 5f2b5b5, which is 73 eligible / 3 held, `PROVENANCE.md`). This is not evidence for 1.1.0. |
| 6 | TOP export → venv (pydantic, PyYAML, jsonschema). `uv sync` refused: TOP pins uv ==0.13.8 and the host has 0.11.32 (environment defect, recorded). Then `PYTHONPATH=src python -m l9_constellation_topology.cli compile-packet …3 fixture packets… --out gen/topology` and `plan-publication --input-bundle gen/topology --out gen/plan` | both exit 0; plan 1.1.0, 58 eligible / 3 held / 0 rejected / 42 skipped, `scope_observations=[]` (the fixture packets carry no coverage records, so non-empty scope was **NOT RUN**) |
| 7 | `.venv/bin/python -I probe_v11.py gen` (`/tmp/claude-0/s/109293099801/scratchpad/disc/mem/probe_v11.py`) | RESULT1 refused (extra_forbidden `scope_observations`); RESULT2 version relabel alone refused; RESULT3 strip + relabel **accepted** with 61 candidates, passing binding, identity and gate |
| 8 | A `$O` variable in an `rm -rf` was refused by the git-guardrail hook (unresolved expansion) | worked around with literal paths |

## 6. Field-by-field plan diff (Memory model @2b98bfa vs TOP @1adca2d)

| Path | TOP 1.1.0 | Memory 1.0.0 adapter | Diff |
|---|---|---|---|
| `plan_type` | Literal | Literal | = |
| `plan_version` | str, default "1.1.0" | str + allowlist ("1.0.0",) | **version** |
| `plan_id`, `source_topology_semantic_hash`, `policy`, `policy_hash`, `semantic_hash`, `published_at` | same | same | = |
| `producer{name,version}` | `Producer` | `TopologyProducerModel` (min_length=1) | Memory is stricter |
| `source_topology_packet` | `PacketRef`; `validation_status: ValidationStatus` enum | str min_length=1 | Memory looser on enum |
| `candidates[]` | 9 fields | 9 identical names | = (`memory_intent`: TOP `MemoryIngestIntent{operation,request}` vs Memory canonical `IngestMemoryIntent`; lowering/v1+v2 identities verified by golden vectors) |
| `candidates[].lowering` | 13 fields, typed `EvidenceKindName`/`ConfidenceMethodName` | same 13 names, `str` | Memory looser on enums |
| `skipped_candidates[]` | `source_kind: CandidateKind` literal, `source_id: str` | `str` min_length=1 for both | minor |
| `diagnostics[]` | code, detail, count | same | = |
| **`scope_observations[]`** | `{operation:"l9.scope-observation", scope_id, coverage: complete|partial, coverage_policy, tree_hash, exclusions[], truncations[], observed[{candidate_id, idempotency_key, disposition: retained|revised|added|no-longer-supported|held|insufficient-evidence|…}], operation_key}` | **absent; extra=forbid** | **blocking** |
| plan semantic-hash recomputation | producer hashes a view that includes scope | consumer does not recompute it | **integrity gap** |

## 7. Contradictions and corrections to the V4 pack

1. The pack says "v3.4.2 PR in flight" and cites PR #261. #261 is merged, and v3.4.2 and v3.4.4 are released. v3.4.3 is tagged without a GitHub Release. #266 (3.4.5) is open.
2. E13's "image not on this host" was resolved by later dispatched runs: build, provision (image id recorded), verify PASS, and G34-D live 7/7. Those runs came from branch heads, not release tags, so they do not identify the deployed Memory server.
3. Not in the pack: three consecutive Release-container carrier-smoke failures, so publish and deployment were skipped for v3.4.2, v3.4.3 and v3.4.4.
4. G05 needs a sharper statement. The refusal happens at extra-field validation even when `scope_observations` is empty. A version string plus field-drop passes every other check, because the plan semantic hash is not recomputed.
5. The F08-F15 lifecycle evidence the pack calls historical is still exact at HEAD: none of those files changed since 4f3c7622.

## 8. Recommended work-unit contract (H-MEM; external owner implements; this lane does not)

- **Writable (owner only):** `src/l9_graphite_memory/ingestion/topology_publication.py`, `ingestion/publication_identity.py`, a new typed topology selector/occurrence mapping beside `contracts/generated_data.py:529` (owner-approved, not the generated-data source), the `invalidate_by_source` fence in `services/memory_service.py:1048+` plus the `commit_source_invalidation` store adapters (sqlite/postgres/in-memory), `cli.py` ingest-topology-plan, tests under `tests/unit/topology_publication/` and `tests/integration/`, fixtures regenerated from TOP 1.1.0 with PROVENANCE, and a new ADR superseding or amending ADR-078/095.
- **Protected read-only:** `_LIFECYCLE_TRANSITIONS` authority levels (no blanket ADMIN reactivation), ADR-004/029 temporal semantics, `graphiti_projection.py` retire semantics (ADR-074), outbox stale-guards, golden vectors (regenerate from the producer only), and all C1 runtime/deploy workflows.
- **Reuse:** `execute_topology_publication` preflight/apply; `verify_publication_identity`; `invalidate_by_source` operation identity, replay and conflict handling; lifecycle receipts; the revalidation-requirement table; outbox `_retain_stale_link` and the post-project race guard; graph receipts PARTIAL/FAILED and caps.
- **Adversarial tests (red first):** (a) a v1.1.0 plan with a non-empty complete scope is refused before any effect while unsupported, then accepted with zero preflight mutation, checked by before/after counts on records, outbox and selectors; (b) strip-scope + relabel + manifest rewrite must be refused, which requires recomputing the plan semantic hash; (c) a v1.0.0 legacy plan is still accepted but authorizes no retirement; (d) a partial-coverage scope with an absent fact causes no retirement (L07); (e) a stale predecessor or non-ancestral vector is rejected at the durable commit (L09/L17); (f) archive → identical-bytes return produces exactly one ACTIVE occurrence, keeps the prior record, and is not a DUPLICATE of the archived record (L11); (g) renamed path with alternate support → support revised, not retired (L06/L08); (h) a stale projector cannot resurrect a retired episode (L14); (i) cross-namespace invalidation refused atomically (L04).
- **Native verification:** `uv sync --frozen --extra dev`; `uv run pytest tests/unit/topology_publication tests/integration/test_topology_publication_e2e*.py` (98 pass at HEAD for 1.0.0); the owner's full gate (`make` targets in `Repo.mk`/`Makefile`, not resolved here: UNKNOWN); C1 `c1-graph-ops.yml` `verify-graphiti-mcp` and `g34d-live` for the provider; Release container carrier smoke must pass before any deployment claim.
- **Exit:** owner-signed contract diff; old/new consumer matrix (1.0.0 accept, 1.1.0 accept with scope honoured, tampered refused); L01-L17 receipts on a supported backend (sqlite plus postgres); deployed build identity readback on C1/staging.
- **Rollback:** the consumer keeps accepting 1.0.0; no producer emits 1.1.0 to production until the reader is released; feature-flag scope-driven retirement off by default; no destructive deletion. Canonical records are kept and projections are rebuildable (ADR-074).

## 9. H-MEM-AGREE question set (for the Memory owner)

Owner: no CODEOWNERS file exists (`.github/CODEOWNERS` absent). The L9_META owner tag is `memory-control-plane`. Recent commit authors are "Claude" (41), Igor Beylin (35), cryptoxdog (17) and Manus (7). The accountable human owner is UNKNOWN; confirm with the operator.

1. **Version:** will Memory support `l9.topology-publication-plan` 1.1.0 alongside 1.0.0 in one adapter, and which package release would carry it (current 3.4.4; #266 pending as 3.4.5)?
2. **Field:** will Memory model `scope_observations` exactly as TOP@1adca2d `contracts.py:288-309`, including the `ScopeCoverage`/`ScopeDisposition` literals, or will it require a different shape? Will the adapter recompute the plan `semantic_hash`/`plan_id` from the producer canonical view (golden vectors) to close the strip-and-relabel gap, or require bundle signing?
3. **Legacy policy:** may a 1.0.0 plan, or a 1.1.0 plan with empty or partial scope, ever authorize retirement? Proposed answer: never. How are pre-existing TOP-admitted records, which have no selectors, migrated: lossless backfill only, with ambiguous records marked not-verified-current?
4. **Selector / admission mapping:** what typed provenance and selector will TOP records carry so that `invalidate_by_source`, or a sibling, can target them without masquerading as `cursor-governance-generated-data`?
5. **Predecessor vector:** where does the accepted source vector live (per tenant/namespace/repo scope), and who supplies the previous accepted vector: Memory durable state or the plan? Does compare-and-set happen at `commit_source_invalidation`? How are a non-ancestral vector, force-push and rebaseline handled?
6. **Occurrence semantics:** after archive, how is a returning identical fact represented: a new occurrence record, lawful reactivation by a non-ADMIN governed path, or something else? Must `find_by_idempotency` stay state-agnostic? How is "exactly one ACTIVE occurrence, prior interval preserved" guaranteed?
7. **Temporal:** on scope retirement, is `valid_to` set from source evidence (`source_observed_at`/tree time) or is only `state=ARCHIVED` at processing time recorded? What historical query is supported?
8. **Atomicity / fence:** confirm per-operation atomicity, interrupted-prefix replay, and that the frontier advances only after the reconciliation effects commit. What is the transaction boundary for scope retirement versus candidate writes?
9. **Projection currentness:** what readback proves canonical-vs-graph frontier separation (pending_ingest, outbox backlog, per-record link state)? Will any typed DEPENDS_ON projection or typed canonical query be offered, given that native graph traversal is RELATES_TO-only and advisory?
10. **Test environment and access:** which backend (sqlite, postgres 16 carrier) and which isolated namespace, tenant and grant would a manual S0-S7 run use? Which C1 or staging identity, and who authorizes it? What is the deployed l9-memory build on C1 now, and how can it be read back? Given the Release-container carrier-smoke failures for v3.4.2-v3.4.4, what is the status of image publish and deployment?
11. **Access needed:** for this lane, REST read on the repo plus the ability to run the CLI against a non-production store; for C1 readback, an owner-run dispatch, since no agent credentials are requested.
