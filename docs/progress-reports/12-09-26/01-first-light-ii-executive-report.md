# First Light II — Executive Intelligence Report (2026-12-09)

**Released pair compiled with:** Meta-Injector v4.6.0 (`d2aa9e6`), Constellation Topology v4.1.0 (`ec92dc8`, which pins Meta `d2aa9e6`).
**Status:** advisory, non-admitted. Grants no permission. Self-verified by the producing agent; this is **not** independent assurance.

## 1. What the corrected pair changed (same frozen revisions as First Light)

The 61 repository revisions frozen for First Light were reprocessed unchanged. This section compares like with like and is therefore kept at the original org-enumerated scope; section 2 gives the corrected active scope. Validation and determinism passed on all four partitions. Artifact counts are identical, so every difference comes from the corrected pair.

| Measure | First Light | First Light II | Cause |
|---|---|---|---|
| Capabilities | 307 | 376 | +38 command, +31 library-export (Meta F8) |
| Dependencies with a consumer pin | 2 | 9 | pin predicates now observed |
| UNPINNED dependencies | 10 | 2 | same |
| Fixture-only dependency (compiler-engine ← Gate_SDK) | reported | removed | F2: `tests/specimens` no longer counts as production |
| UNSUPPORTED_PREDICATE unknowns | 84 | 68 | ADR-0053..0055 |
| missing-owner findings stating review responsibility | 0 of 76 | 47 of 76 | Meta #206 / ADR-0054 |
| MISSING_PRODUCER_OBSERVATION | 62 | 67 | more surfaces seen, so more gaps are named (honest increase) |

**Defect still open:** `missing-ci` is still reported for IdeaOS, Mack-5.0 and l9-state, even though they declare org CI in `.l9/ci.json`. ADR-0051 handles this only in Topology's legacy scanner. Meta does not observe that file. Fixing it requires a new Meta observation, which is a feature and outside this sprint.

## 2. Current active ecosystem (snapshot frozen 2026-12-09T21:45:22Z, registry-scoped)

**Scope rule (corrected 2026-12-09):** the observed set is derived from the admitted canonical repository registry, not from GitHub organization enumeration. It is the admitted registry (v3.48.0, commit `a545115`, sha256 `ee2d03e6…`) with lifecycle `current`, minus explicit operator decisions. Receipt: [`observation-scope.json`](first-light-ii/artifacts/snapshot-registry-scoped/observation-scope.json).

| | Repositories |
|---|---|
| Hosted in the organization | 61 |
| Out of scope: admitted lifecycle `retired` | golden-repo |
| Out of scope: operator decision 2026-12-09 | L9_Original_Repo (registry retirement is candidate .github #348, **not admitted**) |
| **In scope** | **59**: 56 observed; Deckhouse and IB-Founderos-Runtime empty; odoo-enterprise a coverage gap (343 MB, over the 256 MiB packet bound) |
| Hosted but unregistered / registered but not hosted | 0 / 0 |

The affected partitions were recompiled: P1-platform (35 repositories, previously 36) and P3-applications-a (15, previously 16). P2 and P4 are byte-identical to the org-enumerated run. All four partitions passed validation; determinism is recorded per partition in the receipts.

| Measure | Org-enumerated (historical) | Registry-scoped (active) |
|---|---|---|
| Capabilities | 376 | **137** (66 http-route, 38 command, 31 library-export, 2 service-action) |
| With an observed production implementation | 2 | **0** |
| Suspected overlaps (not proven equivalent) | 139 | **49** |
| Exposed with no observed consumer | 346 | **122** |
| Built but unreachable | 2 | 0 |
| Risks | 19 ci_gap/high, 58 ownership, 16 governance, 37 adr | 19 ci_gap/high, **56** ownership, 16 governance, **35** adr |
| Dependency relations | — | unchanged (0 new, 0 gone, 0 changed) |
| Maturity (observed repositories) | — | 16 mature, 24 emerging, 16 nascent |

The two retired repositories carried 239 of the 376 capabilities and both observed production implementations. **The active ecosystem has no capability with observed production evidence.** That is a statement about observation, not proof that nothing runs in production.

The org-enumerated snapshot remains unchanged under [`artifacts/snapshot/`](first-light-ii/artifacts/snapshot/) as historical evidence. The registry-scoped set, comparisons and receipts are in [`artifacts/snapshot-registry-scoped/`](first-light-ii/artifacts/snapshot-registry-scoped/).

**Decision-blocking uncertainty:** CAPABILITY_REUSE, CHANGE_IMPACT, INTEGRATION_ACTIVATION and OWNERSHIP, in every partition. Ownership is blocked because no observed repository declares a product owner (CODEOWNERS counts only as review responsibility).

Actionable recommendations for the active ecosystem are in [`03-practical-utilization-recommendations.md`](03-practical-utilization-recommendations.md).

### Outdated dependency pins (verified against producer history)

| Consumer | Producer | Pinned | Behind | Note |
|---|---|---|---|---|
| L9-Ops-MCP | l9-meta-injector (meta-authority writer) | `983654d` (2026-11-03) | **206 commits** | older than v4.4.0; **not seen by Topology** |
| l9-state | l9-meta-injector (meta-authority writer) | `66aeecf` = v4.4.0 | **97 commits** | **not seen by Topology** |
| IdeaOS | Gate_SDK | `e20f6c4` (2026-09-04) | 38 | Topology: DIFFERS_FROM_OBSERVED |
| Mack-5.0 | Gate_SDK | `e9f829f` | 37 | Topology: DIFFERS_FROM_OBSERVED |
| l9-ci-debt-lsp | l9-ci-sdk | `3595cfa` (2026-12-05) | 5 | Topology: DIFFERS_FROM_OBSERVED |
| Constellation.Gate, l9-conformance, l9-state | Gate_SDK | `v1` = `5c1cfc2` | 4 | SYMBOLIC_PIN |
| l9-constellation-topology | l9-meta-injector | `d2aa9e6` = v4.6.0 | 0 | MATCHES_OBSERVED |

Enrichment.Inference.Engine and Cognitive.Engine.Graphs consume Gate_SDK unpinned. Gate_SDK's latest tag is v1.3.4.

### Actionable integration opportunity (verified by hand)

SEO-Bot and Website-Bot each vendor an identical built copy of `@quantum-l9/llm-router` 1.3.1 under `packages/llm-router`. That version was never released: LLM-Router's latest tag is v1.3.0.
- SEO-Bot's `SOURCE.txt` cites LLM-Router #129 at `b2dc76e`, which is not on LLM-Router main.
- Website-Bot cites #128 at `b2ded2a`, which is on main.

Proposed action: release LLM-Router, then replace both vendored copies with the released package.

Topology reports only a *suspected overlap* here. `SOURCE.txt` is not an observed dependency, so the source lineage comes from manual inspection.

## 3. Change impact (First Light II → current, governance partition)

- **Claims:** 3,234 added, 1,581 removed, 7 value-changed, 66,310 re-read without change.
- **Material changes:**
  - Topology 3.0.0 → 4.1.0 and Meta 4.4.0 → 4.6.0.
  - Topology's Meta pin moved from `22b1949` to `d2aa9e6`.
  - 50 Core internal action pins moved from `0e64377` to `b892d2a`.
  - Contract emits/accepts changes.
- **Resolution-aware downstream impact:**
  - From Meta: l9-constellation-topology only, with 0 unresolved and 0 held edges.
  - From l9-ci-core and l9-ci-sdk: no resolved downstream.
  - Core–SDK and Core–deploy coupling is **UNKNOWN**, because no direction is declared.

## 4. Decision informed by this intelligence

**Decision:** the Meta v4.6.0 release-qualification scope was the Meta v4.6.0 / Topology v4.1.0 pair, and that remains sufficient for **packet-contract** consumers. Resolution-aware impact shows Topology is Meta's only resolved packet consumer, and its pin now MATCHES_OBSERVED.

**Correction found while verifying that decision:** the impact result is not a complete consumer list. L9-Ops-MCP and l9-state pin Meta as their metadata *writer* in `.l9/meta-authority.yaml`, and Topology does not project that file as a dependency. This is a missing observation, not an absence. **Recommended campaign:** a v4.6.0 adoption pass that re-pins those two writer refs (206 and 97 commits stale), alongside the Gate_SDK re-pins for IdeaOS and Mack-5.0.

## 5. Memory publication (step 7) — blocked; exact prerequisites

- `l9-topology plan-publication` works on a bounded packet (the Meta+Topology pair): 4,848 candidates, 4,276 `memory.ingest` intents, 14,104 skipped. It dispatches nothing, by design.
- On a full partition (385 MB) it refuses, because the 256 MB write bound applies. That bound was not raised.
- Execution is blocked on three missing prerequisites:
  1. **No executor** for Topology publication plans (U-004, owned by l9-graphiti-memory).
  2. **No `topology` surface** in Cursor-Governance `ops/config/memory-hook-envelopes.json`.
  3. **This surface lacks the agent-lane MCP tools** (readiness R4/R5 fail). Generic `memory.ingest` is forbidden to agents.

No replacement interface was built.

## 6. Delivery and recipients

| Recipient | Existing intake | Status |
|---|---|---|
| Master CTO | Cursor-Governance `docs/progress-reports/<date>/` delta YAML | delivered by PR; automated read **unverified** |
| GAR (l9-global-architect) | none found | **UNKNOWN**: no intake mechanism exists |
| Strategic Planner | writes only via Plan Keeper; no inbound feed | **UNKNOWN** |
| CI CTO | no mode or intake defined | **UNKNOWN** |

## 7. Daily observation process

There is no existing Topology schedule, and the T-3 specification forbids adding one in Topology. The repeatable process is a runbook over existing CLIs (see [`02-daily-observation-runbook.md`](02-daily-observation-runbook.md); machine artifacts in [`first-light-ii/`](first-light-ii/MANIFEST.json)):

1. Derive scope from the **admitted** repository registry (`process/scope.py`); a candidate registry change is never read as authority.
2. `ls-remote` inventory of the in-scope repositories, diffed against the last delivered inventory.
3. Re-emit only the changed repositories.
4. Run `compile-packet`, `validate-packet` and `verify-determinism`.
5. Run `query-claims --compare-bundle` and `impact --resolution-aware`.
6. Publish the delta through the same progress-reports PR path.

## Coverage gaps (explicit)

- Two in-scope repositories were empty at the freeze (Deckhouse, IB-Founderos-Runtime).
- odoo-enterprise is in scope but unobserved: its input exceeds the 256 MiB packet bound, which was not raised. This gap applied to the org-enumerated run as well.
- Gate_SDK, l9-ci-sdk and LLM-Router were outside REST scope. Their history was read from public clones.
- `.l9/meta-authority.yaml` writer pins and vendored `SOURCE.txt` lineage are not observed by Topology.
- Change impact was computed on the governance partition only.
- `missing-ci` false positives persist for three repositories.
