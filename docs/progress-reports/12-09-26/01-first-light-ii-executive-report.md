# First Light II — Executive Intelligence Report (2026-12-09)

**Released pair compiled with:** Meta-Injector v4.6.0 (`d2aa9e6`), Constellation Topology v4.1.0 (`ec92dc8`, which pins Meta `d2aa9e6`).
**Status:** advisory, non-admitted. Grants no permission. Self-verified by the producing agent; this is **not** independent assurance.

## 1. What the corrected pair changed (same frozen revisions as First Light)

The 61 repository revisions frozen for First Light were reprocessed unchanged. Validation and determinism passed on all four partitions. Artifact counts are identical, so every difference comes from the corrected pair.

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

## 2. Current organization (snapshot frozen 2026-12-09T21:45:22Z)

- **Repositories:** 61 enumerated. 12 changed since First Light, 47 unchanged, and 2 empty or unreadable. All four partitions passed validation and determinism.
- **Totals vs First Light II:** capability, dependency, risk and uncertainty totals are unchanged. Three dependency relations changed, all pin moves.
- **Capabilities:** 376. Only 2 have observed production implementations. 139 are suspected overlaps (not proven equivalent). 346 are exposed but have no observed consumer. 2 are built but unreachable.
- **Risks:** 19 ci_gap/high, 58 ownership_gap/medium, 16 governance_gap/medium, 37 adr_gap/low.
- **Decision-blocking uncertainty:** CAPABILITY_REUSE, CHANGE_IMPACT, INTEGRATION_ACTIVATION and OWNERSHIP (4 each).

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

1. `ls-remote` inventory, diffed against the last delivered inventory.
2. Re-emit only the changed repositories.
3. Run `compile-packet`, `validate-packet` and `verify-determinism`.
4. Run `query-claims --compare-bundle` and `impact --resolution-aware`.
5. Publish the delta through the same progress-reports PR path.

## Coverage gaps (explicit)

- Two repositories were empty or unreadable at the freeze.
- Gate_SDK, l9-ci-sdk and LLM-Router were outside REST scope. Their history was read from public clones.
- `.l9/meta-authority.yaml` writer pins and vendored `SOURCE.txt` lineage are not observed by Topology.
- Change impact was computed on the governance partition only.
- `missing-ci` false positives persist for three repositories.
