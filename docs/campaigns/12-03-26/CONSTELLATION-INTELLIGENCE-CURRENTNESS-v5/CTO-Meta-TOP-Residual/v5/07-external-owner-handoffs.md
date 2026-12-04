# External-owner handoff contracts

These are coordination requests. The CTO has no write authority in these repositories and makes no change there. Each one names the evidence, the exact ask, the acceptance proof, and the wake trigger.

## 1. Memory — H-MEM-AGREE → H-MEM → H-MEM-REVIEW → H-MEM-REL (Quantum-L9/l9-graphiti-memory)
**Owner:** not named in the repository (no CODEOWNERS; metadata owner tag `memory-control-plane`). **OD-06:** the operator names the accountable owner and authorizes a Memory-side workstream. Prior owner answer HX3-MEMORY-REPO ("Yes": workers may change l9-graphiti-memory on a demonstrated gap against an isolated target) predates the current locked intent, which makes Memory an external-owner dependency. OD-06 asks which governs.
**Pinned:** discovery at main `2b98bfa` (3.4.4); re-checked against main `7e6568b` (3.4.5), whose delta touches only runtime readiness. Nothing under `ingestion/`, `services/memory_service.py`, `graph/`, `contracts/` or `adapters/graphiti_projection.py` changed since `4f3c7622`.
**Evidence ([`evidence/discovery/MEM-DISCOVERY.md`](evidence/discovery/MEM-DISCOVERY.md)):**
- `SUPPORTED_PLAN_VERSIONS = ("1.0.0",)` (`ingestion/topology_publication.py:77`); `extra=forbid` (`:115`); no scope field (`:182-195`). A real TOP 1.1.0 plan is refused on `extra_forbidden` even with an empty scope list.
- **Strip `scope_observations` + relabel 1.0.0 + rewrite manifest → accepted (61 candidates).** Memory never recomputes the plan semantic hash or `plan_id` (`:344-354`).
- Idempotency lookup ignores record state (`sqlite_store.py:872-886`): restored identical bytes come back as DUPLICATE of the archived record. Archived→active requires ADMIN (`memory_service.py:163`) with no CLI/MCP door.
- `invalidate_by_source` (`memory_service.py:1048-1196`) is atomic, replay-safe and conflict-checked, but its selectors match only `cursor-governance-generated-data` (`contracts/generated_data.py:529-575`), and it has no revision fence (`from_sha`/`to_sha` are evidence text only). Memory has no scope, predecessor-vector or frontier concept.
- Graph: projection writes episode text; edges are LLM-extracted; templates traverse only `RELATES_TO` (`neo4j_graph_templates.py:13-47`); allowlist `RELATES_TO|MENTIONS|HAS_EPISODE` (`graph/ports.py:70`); graph labelled advisory (`graph/contracts.py:43`).
- Manual entrypoint: `l9-memory ingest-topology-plan` (`cli.py:1227,1925`), preflight by default, per-operation writes (not plan-atomic), principal from runtime settings.
- Release container carrier smoke failed for v3.4.2–v3.4.4 (Neo4j hostname did not resolve; `/readyz` never answered). C1 serves 3.0.0 / schema 2.2.0, projection disabled (public `/healthz`, 2026-12-03T23:59Z); its exact commit is UNKNOWN. Main `7e6568b` (3.4.5) moves readiness probes off the event loop. That may fix the smoke failure; unverified.

**What ADR-0041 (TOP, accepted) assigns to Memory:** classify each observed fact (`added | retained | revised | restored | no-longer-supported | insufficient-evidence`) against durable state at admission time, atomically; evaluate both retirement gates (scope-local verified comparable completeness later than last presence; sole-support removal); order observations per scope by publication time; reopen currentness by restoration.

**Questions for the owner (H-MEM-AGREE, issue now):**
1. Will one adapter support plan 1.1.0 alongside 1.0.0, and in which release?
2. Will Memory model `scope_observations` exactly as the **post-T3** TOP contract defines (ADR-0041 shape: no TOP disposition), and will it recompute the plan `semantic_hash`/`plan_id` from the producer canonical view (closing X27), or require signing?
3. Legacy policy: a 1.0.0 plan, or a 1.1.0 plan with empty or partial scope, never authorizes retirement (proposed). How are pre-existing TOP records migrated?
4. What typed provenance/selector will TOP records carry so that a sibling of `invalidate_by_source` can target them without posing as generated data?
5. Where does the accepted frontier live (tenant/namespace/repo scope); does compare-and-set happen at the durable commit; how are non-ancestral vectors, force-pushes and rebaselines handled?
6. Restore: a new occurrence record or a lawful non-ADMIN reactivation; must `find_by_idempotency` stay state-agnostic; how is "exactly one ACTIVE occurrence, prior interval preserved" guaranteed (L11)?
7. On retirement, is `valid_to` taken from source evidence time or processing time; which historical query is supported?
8. Transaction boundary: does the frontier advance only after the reconciliation effects commit; is interrupted-prefix replay safe (L17.m1, S6)?
9. Which readback separates the canonical frontier from the graph frontier (pending ingest, outbox backlog, link state)?
10. Typed blast radius: the owner decided TOP owns the view (VIEW-OWNER) and Memory adds only what a typed query provably needs. Which minimal read (for example returning the relation predicate, or a typed canonical-record query over admitted topology facts) will Memory serve?
11. The owner decided P3/P4 run on an isolated Neo4j 5.26.31 / Graphiti stack from Memory's own fixtures, with C1 untouched (P3-TARGET). Which carrier (sqlite or postgres), namespace, tenant and grant for S0–S7? How will the deployed build be read back after the separately approved C1 upgrade (C1-UPGRADE)?

**Acceptance proof (H-MEM exit):** owner-signed contract diff; consumer matrix (1.0.0 accepted with no retirement; 1.1.0 accepted with scope honoured; tampered/stripped refused before effects with zero preflight mutation); L01–L17 receipts on a supported backend; X27; restore single-occurrence (L11); stale projector cannot resurrect (L14); cross-namespace invalidation refused atomically (L04).
**H-MEM-REVIEW:** owner validates the actual T2/T8 plan envelope bytes against the reader.
**H-MEM-REL:** released reader; release container smoke green; deployed build identity read back by an owner-run dispatch. **Rollback lever:** the reader keeps 1.0.0; scope-driven retirement is off by default until qualified; producers do not emit 1.1.0 to any production consumer before the reader is released; nothing is deleted destructively (projection is rebuildable, ADR-074).
**Wake trigger:** owner named (OD-06), then answers to 1–11; re-ping with the actual envelope after T2.

## 2. Replay environment — H-ENV (CTO + Memory owner; decided by owner P3-TARGET)
The owner's decision "2 now, 1 later" fixes it: an isolated Neo4j/Graphiti stack started from Memory's own test fixtures, plus the candidate Memory commit, for Q1, with C1 untouched. Upgrading C1 to 3.4 with the graph on is a later, separately approved production change (open item C1-UPGRADE). Ask the owner only for fixture entrypoints and the carrier. Proof: build identity, namespace, capabilities and a before/after snapshot procedure recorded in the Q1 envelope. No C1 production write.

## 3. TOP compile access — OD-04 (Operator / org admin)
Ask: grant `Quantum-L9/l9-constellation-topology` visibility of the existing least-privilege `L9_GITHUB_READ_TOKEN` org secret (the pattern Meta #181 uses), or accept the operator-run local compile as the supported manual path. Unknown today whether TOP already holds it (Actions secrets API 403 through this proxy).

## 4. `.github` — H-GH-BIND (non-blocking)
`l9.domain-consumer-binding/strategic-planner@1` (`semantics/domain_consumer_bindings.yaml:133-166` @ `95015fc`): `repository_ref` and `entrypoint` are `unresolved` (`blocks: binding_activation`); predecessor migration open; consumer identity `strategic-planner` vs skill `l9-strategic-plan`; profile version drift (`contracts-conformance@1` there vs `@2` in Cursor-Governance `governance/planner-mode/MODE.yaml:80`). Ask: resolve the coordinates through the `.github` admission path. Also: grant this principal read on the namespace that holds the Strategic Plan, or name it.

## 5. Cursor-Governance — H-GOV-HOOK (non-blocking friction)
`ops/autonomy/coding_agent_binding_gate.py@e8c1bdc`. `_segment_reads` (`:449-463`) takes the first non-flag word as the git subcommand, so `git -C <dir> status` reads as a write. `_READ_PROGRAMS` (`:133-151`) omits `find`, `echo`, `sed`, `jq`, `gh` and shell keywords. `_SEGMENT_SPLIT` (`:166`) splits heredoc bodies by line. Write segments expand named directories via git authorship lookups (`:629-677`). This applies to every non-auditor Bash call (`:756-778`). The effect was observed this session: read-only discovery commands were refused. A fix direction is in [`evidence/discovery/GOV-DISCOVERY.md`](evidence/discovery/GOV-DISCOVERY.md) §7. Also: `planner_mode.py on` does not evaluate the canonical consumer binding (`projection_mode.py:736-814`), and no status command reports it.
