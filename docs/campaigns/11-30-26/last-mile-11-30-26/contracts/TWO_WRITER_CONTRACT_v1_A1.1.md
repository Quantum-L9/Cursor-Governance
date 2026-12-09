Status: FROZEN — 2026-12-01. Split verbatim from [MASTER_LEDGER.md](../MASTER_LEDGER.md) §5.1.

### 5.1 Frozen two-writer contract v1 + A1.1
- Row property `line_provenance`: `observed` (Odoo) or `enriched` (EIE). One `sync_version` per row; CEG stores per-writer versions.
- `X_provenance` companions. LineItem `line_id` = bare decimal string of Odoo `plasticos.material.profile.id`; item `provenance` equals the row's.
- Line list semantics: omitted/null = no change; `[]`; `[items]`. Writer-scoped delete: a writer never removes the other's lines. `observed` beats `enriched`.
- CEG flag `sync_writer_scoped_line_delete_enabled` (requires provenance precedence, declared projection, buyer line identity).
- Ack: `ack_schema: "l9.ceg.sync-ack/v1"`, `rows[]{id,outcome: refused|stale,reason,stored_version,incoming_version}`, `rows_truncated`, `lines{upserted,removed_stale,retained_foreign,retained_legacy,unkeyed_skipped}`.
- Reasons: line_provenance_absent, line_provenance_invalid, line_provenance_mismatch, item_provenance_absent, line_id_absent, node_provenance_not_observed, line_provenance_not_permitted_for_node, writer_node_unmapped, stale_sync_version.
- A1.1 (2026-11-30): engine default writer map is `{}`; the deployment sets `SYNC_WRITER_NODE_PROVENANCE` (PlasticOS: `odoo-plasticos-sync` -> observed, `enrichment-engine` -> enriched); an `enriched` row carrying any `X_provenance: "observed"` is refused whole (`line_provenance_mismatch`); `sync_version_observed` is seeded from the legacy shared version, `sync_version_enriched` starts absent.

## A2 (frozen by CEG)
Source: CEG main 3388c68e, `docs/campaigns/last-mile-11-30-26/contracts/two-writer-contract-v1-A2.md` (Quantum-L9/Cognitive.Engine.Graphs). Ack clause, quoted verbatim from line 19:

> "(c) Ack: all v1 fields unchanged and `ack_schema` stays "l9.ceg.sync-ack/v1". Added: `ack_extensions`: "l9.ceg.sync-ack/v1.1"; `extensions`: `{ captured: {<key>: <count>}, rejected_rows: <int> }`; two new `rows[].reason` values: `extension_property_rejected` (bounds: >32 keys, value >4 KiB, bad name, non-scalar), `confidence_invalid`. v1 consumers must treat an unknown reason as a refusal."

Consumer rule: an ack is identified by `ack_schema == "l9.ceg.sync-ack/v1"` in both versions; when `ack_extensions` is present it must equal "l9.ceg.sync-ack/v1.1".

## A3

> "A v1 or v1.1 sync ack may also carry the legacy summary members `status`, `entity_type`, `synced_count`, `stale_count`, `undeclared_properties`, `unmatched_count`, `rejected_count`; consumers ignore them when classifying rows. Under A2 (v1.1) it also carries `ack_extensions` and `extensions`. Any other unknown member is refused. A result without `ack_schema` is not a two-writer ack and is classified by `status`."

All-rejected edge case: `{status: "all_rejected", entity_type, synced_count: 0, rejected_count}`.

Scope: an unknown `rows[].reason` or `rows[].outcome` refuses that ROW only (classified refused: fix and resend, never a blind retry, never confirmed). Only an unknown top-level member outside the A3 set, an `ack_schema` other than "l9.ceg.sync-ack/v1", or an `ack_extensions` other than "l9.ceg.sync-ack/v1.1" rejects the whole ack. Rows an ack does not list are governed by `rows_truncated` as before.
