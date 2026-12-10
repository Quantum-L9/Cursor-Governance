Status: FACTS — 2026-12-01. Split verbatim from [MASTER_LEDGER.md](../MASTER_LEDGER.md) §5.2.

### 5.2 Gate `sync` envelope (facts from Gate main 2908157, CEG main 7c4ce3c)
- One TransportPacket to `POST /v1/execute`; `header.action="sync"`; `address.source_node="odoo-plasticos-sync"`; `tenant.org_id="plasticos"`; key id `odoo-plasticos-sync-v1` (ed25519); `provenance.origin_kind="node"`, `destination_node` = Gate's local node. Payload opaque to Gate.
- Payload: `entity_type`, `batch` (non-empty list of flat rows). Gate max packet 262144 bytes; no row limit in CEG.
- UNKNOWN until CEG #604: the pack's Facility `entity_type`, id property name, childsync field name.
- Gate config (operator adds): caller policy consumer / tenants [plasticos] / actions [sync]; public key; algorithm ed25519. Never in the node registry.
