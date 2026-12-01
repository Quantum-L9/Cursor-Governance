Status: FROZEN — 2026-12-01. Split verbatim from [MASTER_LEDGER.md](../MASTER_LEDGER.md) §5.1.

### 5.1 Frozen two-writer contract v1 + A1.1
- Row property `line_provenance`: `observed` (Odoo) or `enriched` (EIE). One `sync_version` per row; CEG stores per-writer versions.
- `X_provenance` companions. LineItem `line_id` = bare decimal string of Odoo `plasticos.material.profile.id`; item `provenance` equals the row's.
- Line list semantics: omitted/null = no change; `[]`; `[items]`. Writer-scoped delete: a writer never removes the other's lines. `observed` beats `enriched`.
- CEG flag `sync_writer_scoped_line_delete_enabled` (requires provenance precedence, declared projection, buyer line identity).
- Ack: `ack_schema: "l9.ceg.sync-ack/v1"`, `rows[]{id,outcome: refused|stale,reason,stored_version,incoming_version}`, `rows_truncated`, `lines{upserted,removed_stale,retained_foreign,retained_legacy,unkeyed_skipped}`.
- Reasons: line_provenance_absent, line_provenance_invalid, line_provenance_mismatch, item_provenance_absent, line_id_absent, node_provenance_not_observed, line_provenance_not_permitted_for_node, writer_node_unmapped, stale_sync_version.
- A1.1 (2026-11-30): engine default writer map is `{}`; the deployment sets `SYNC_WRITER_NODE_PROVENANCE` (PlasticOS: `odoo-plasticos-sync` -> observed, `enrichment-engine` -> enriched); an `enriched` row carrying any `X_provenance: "observed"` is refused whole (`line_provenance_mismatch`); `sync_version_observed` is seeded from the legacy shared version, `sync_version_enriched` starts absent.
