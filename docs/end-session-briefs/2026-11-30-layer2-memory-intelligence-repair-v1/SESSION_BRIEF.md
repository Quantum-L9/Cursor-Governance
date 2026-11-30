# Session brief: memory campaign "Layer 2 memory intelligence repair"

> **Provisional.** Written before convergence on the operator's close-out instruction. Do not use as the next-session hand-off until the Status row says final.

| Field        | Value                                                                                                                                                                                                                               |
| ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Campaign     | `layer2-memory-intelligence-repair-v1`                                                                                                                                                                                              |
| Repository   | `Quantum-L9/l9-graphiti-memory` (`main`)                                                                                                                                                                                            |
| CTO session  | `session_013kCcgKxhNRUhG92WYHzfFa` (Claude Code cloud, `/lcto` CTO mode)                                                                                                                                                            |
| Period       | 2026-11-22 to 2026-11-30 (UTC)                                                                                                                                                                                                      |
| Audited base | `16491ab` (release 3.1.0)                                                                                                                                                                                                           |
| Sibling CTOs | Layer 1 `session_013kCcgMyuNJYE2u7kPp8pXt` (merge-train authority for layers 1–3); Layer 3 (via Layer 1 only)                                                                                                                       |
| Swarm        | 3 coding agents (Opus 5.5, medium effort); pool record in `CTO_SWARM_OPERATIONS_BRIEF.md`                                                                                                                                           |
| Status       | **PROVISIONAL — not the final hand-off.** Not converged: Lane P (projection erasure) is published as l9-graphiti-memory #193 but not merged; see §3. This brief becomes final only when it is updated on this PR after #193 merges. |

## 1. Inputs and verification

Four Layer 2 audits (A1 Deep, A2 Opus, A3 Grok, A4 focused extraction) were
verified by the CTO against `16491ab` before any launch: source reads with
file:line evidence, the audits' supplied regression tests, and CTO SQLite probes.

| Result                                     | Count                                                                                                                                                                                                            |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Confirmed (3 runtime-reproduced, 1 latent) | 20 rows (19 + X-06 from A4)                                                                                                                                                                                      |
| Refuted                                    | 3: G-01 episode-identity contradiction (adapter maps `memory:<record_id>`); M-04 watermark drops failed actions (digest re-eligibility); A4 "14 unit failures on main" (environment: Python 3.14 without extras) |
| CTO additions                              | CTO-L2-01: the distill key embeds line numbers, so fixing coordinates would re-key and duplicate                                                                                                                 |

Operator decisions, 2026-11-22: **D1** distill key `distill:v2:<sha256>` without
line numbers (one-time duplicates accepted, merged by dedupe); **D2** auto-supersede
skips same-source pairs and deterministic-extractor assertions; **D3** `/readyz`
honours each projection target's `required` flag; **D4** `memory.distill` confined
to a configured ingest root, disabled on HTTP when unset.

## 2. Shipped

| PR   | Lane                        | Merge     | Closes                                                                                                                                                                                                                               |
| ---- | --------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| #152 | M maintenance               | `fe8f6c8` | M-01 (auto-supersede retired true facts, P1), M-02 (no receipt on unexpected exception), M-03 (consent widening on consolidation); ADR-075 amendment (D2)                                                                            |
| #155 | X extraction                | `ce2aee4` | X-01 (wrong source lines, P1), X-02 (key >300 chars aborts mid-run, P1), X-03, X-04 (`written_count`), X-05 (provider grounding, latent), X-06 (hard-wrapped sentences), S-01 (distill path confinement); ADR-048 amendment (D1, D4) |
| #156 | R retrieval/readiness/graph | `96693f6` | R-01 (readiness ignored `required`), R-02 (per-namespace starvation), R-03 (record-id regex), R-05 (silent truncation), G-02 (stale docstring, support truncation); ADR-097 amendment (D3)                                           |
| #183 | R (R-04)                    | `40e0c60` | R-04 receipt names only strategies that ran; deterministic tie order                                                                                                                                                                 |

Layer 3 PRs #168 (XL-03) and #169 (XL-07) were stacked on #155 and #156 with this
CTO's consent and merged. The make-v2 migration needed by every PR landed as Layer 1
#157 (`483e8e7`); a duplicate Layer 2 lane for it was retired unpublished.

Evidence: CTO combined-tree runs in disposable git checkouts passed 2,552, 2,568,
then 2,807 tests as main moved, with one failure each time that also failed on
plain main (phase6 hardening test introduced by #147, being fixed in #164). The
Layer 1 merge train reports 3,062 tests against PostgreSQL before merging #152,
#155 and #156 (not re-run by this CTO).

## 3. Open at writing

| Item                                                                                                                                                                                      | State                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Owner / next step                                                                                                                                                                         |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Lane P** — P-01 (P1, verified deletion completes while Graphiti still holds the copy), P-02 (no per-aggregate claim serialization), P-03 (pending ingest shares the dead-letter budget) | Implemented on `l2-p/projection-erasure` (`5ecc897`, base `12effc6`): 29 L2-P tests (9 in-memory, 10 SQLite, 10 PostgreSQL, 0 skipped), 14 fail at base. Agent stalled 2026-11-24 22:25 on a weekly usage limit before publishing; resumed 2026-11-30, finishing two CTO-approved items: one mid-race assertion in `tests/security/test_legacy_projection_erasure.py` (DELETED → DELETION_PENDING, end-state unchanged) and an operator-visible `projection_pending_ingest_overdue` warning. | Published as l9-graphiti-memory #193 (`f8ff768`), CTO-audited in scope, merge-clean with main `67a2ca6`; Layer 1 merge train merges. This brief is updated on the same PR when it merges. |
| L2-m local commit `b885546`                                                                                                                                                               | Proven redundant with #157 ("nothing unique")                                                                                                                                                                                                                                                                                                                                                                                                                                                | Operator rules on the drop; then L2-m deletes it and is archived                                                                                                                          |
| Audit scope never covered                                                                                                                                                                 | Retrieval recall quality benchmark; Neo4j template confinement and GDS cleanup; concurrent maintenance runs; outbox lease fencing and provider deduplication after timeout                                                                                                                                                                                                                                                                                                                   | Operator decision: a follow-up audit pass                                                                                                                                                 |
| Live witnesses                                                                                                                                                                            | Neo4j and live Graphiti never run for G-02 and R-02                                                                                                                                                                                                                                                                                                                                                                                                                                          | Same follow-up                                                                                                                                                                            |

## 4. For the next session

- Lane P's PR is the only Layer 2 code still owed. Its cleared hunks: `outbox_worker.py`
  `run_once` only (not the F05 imports, `__init__` or `complete_verified_deletion`
  call), `claim_outbox` in the three stores, the remove path of
  `graphiti_projection.py`, tests, ADR-074.
- Archive L2-x only after Lane P merges; archive L2-m after the operator rules on
  `b885546`. L2-r is archived.
- Register of findings with file:line evidence was kept in the CTO scratchpad and is
  summarised in §1–§3; the merged PRs carry the per-finding regression tests.
