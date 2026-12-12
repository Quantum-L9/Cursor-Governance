# Lane CG-ORG-NS — campaign cg-consolidation-12-11

DEPLOY PREREQUISITE (master M-ASN-CG-192, M-DIR-CG-75). CTO ASSIGN to the builder session.

Why now: Memory #332 (ADR-111, organization namespace `quantum-l9`) is merged to
`l9-graphiti-memory` main. Before any Memory release carrying it deploys, CG's hook client and
agent-write builder must send `repository`, because `provenance.repository` is required and the
server refuses writes without it.

Operator ruling (verbatim): "I feel like namespace should be the org. And get added once. Then
repos get treated like you said."

## SPEC

- The namespace resolver collapses to the org namespace: resolve returns `quantum-l9`, and
  repository identity becomes `provenance.repository`. Remove the read-hint fan-in
  (`l9-workspace`, legacy hints), keeping backward-compatible reads of old per-repository
  namespaces.
- `MemoryControlPlaneClient` and `ops/memory/agent_write` stamp `repository` from the resolved
  workspace and target namespace `quantum-l9`. Move the contract to `l9.agent_memory_write.v3` if
  the schema changes.
- `ops/secrets/provision_memory_hook_principal.py` `ENVELOPE`: operations add `hydrate`, `search`,
  `health`, `capabilities` and `conflicts`; read and write apply on the org namespace.
- Handle the server's filter-and-report response, and map `-32010` `AuthorizationError` to
  `UNAUTHORIZED_NAMESPACE`. Fix `tests/ops/memory/test_hosted_hook_read.py`.
- Not in this lane: the `mcp__L9-Memory__` settings allowlist and `WRITE_TOOL` change moved to
  lane MEMORY-ALLOW-PREFIX (master M-ASN-CG-291), which mirrors each tool explicitly, no wildcard
  (see **Open question**).
- Law: amend invariant E9, rules 96 and 98, and the CANONICAL_LAW §8 namespace contract,
  append-only, citing the ruling. Cite sections by their HTML marker, never by number.

Acceptance: tests cover the resolver collapse, `provenance.repository` on every write, the envelope
operations, filter-and-report handling, the `-32010` mapping, the allowlist form and
backward-compatible reads; validators green. The lane edits no Memory release and no pin. It does
not touch `Repo.mk` or `ops/config/pr-test-coverage-baseline.json`.

## ADR-111 field names used (read from `Quantum-L9/l9-graphiti-memory` main `1397362`)

| Name | Where | Use |
|---|---|---|
| `repository` | required input of `memory.write_agent`, `memory.write_governed`, `memory.ingest`, `memory.close`; optional selector of `memory.search` / `memory.hydrate` | `owner/name`; becomes `provenance.repository` |
| `prefer_repository` | optional input of `memory.search` / `memory.hydrate` | ranking boost only; **not sent** by this lane |
| `namespaces_authorized`, `namespaces_refused` | `SearchReceipt`, `HydrationResult` | filter-and-report evidence |
| `ORG_NAMESPACE = "quantum-l9"` | `authz/org_namespace.py` | the write and default-read namespace |
| `-32010` / `AuthorizationError` | JSON-RPC error | → `UNAUTHORIZED_NAMESPACE` |

`repository` and `prefer_repository` read selectors are deliberately not sent on hydrate/search:
the bound release (3.4.7/3.4.8) declares `additionalProperties: false` without them, and this lane
edits no pin. They are a one-line follow-up once the pin follows the deployed release.

## What changed

| Path | Change |
|---|---|
| `ops/memory/namespace_context.py` | `ORG_NAMESPACE`; resolver returns it as the write hint; new `repository` / `legacy_namespace`; shared fan-in no longer requested; root selection keyed by repository |
| `ops/graphiti/group_registry.yaml` | `shared_read_namespaces: []` |
| `ops/memory/agent_write.py`, `schemas/l9.agent_memory_write.v3.schema.json`, `AGENT_WRITE_CONTRACT.md` | `repository` required; default idempotency key includes it |
| `ops/memory/control_plane_client.py` | `repository` on hosted `write` / `close`; `-32010` → `UNAUTHORIZED_NAMESPACE`; refused/authorized namespaces kept on the integration receipt |
| `ops/memory/hosted_hook_transport.py` | `repository` declared and required for `write` and `close`; `HostedUnauthorized`; parked records stamped at drain |
| `ops/memory/receipts.py`, `search_identity.py` | `namespaces_refused`; legacy alias is not a contradicted search |
| `ops/memory/cli.py` | `resolve` prints `repository` |
| `ops/secrets/provision_memory_hook_principal.py` | `ENVELOPE` |
| `ops/autonomy/session_debt.py`, `cto_memory_snapshot.py` | send `repository`; campaign namespace is the org namespace |
| `CANONICAL_LAW.md`, `rules/96`, `rules/98` | append-only amendments (`MEMORY_ORG_NAMESPACE_V1`) |

## Deployment order (read before merging)

CG must merge before the Memory release carrying ADR-111 deploys, and this client talks to the
**currently deployed** server until then. A deployed server that predates ADR-111 declares
`memory.ingest` / `memory.close` with `additionalProperties: false` and no `repository`, so the
hosted door will refuse a write that carries it. Until the operator applies the new grants
(`L9_MEMORY_HOOK_PRINCIPALS_JSON`, `L9_MEMORY_OAUTH_GRANTS_JSON`) writes to `quantum-l9` are
refused as unauthorized. The lane is a prerequisite precisely so both flip together.

## Open question

The brief names `mcp__L9-Memory__*` for the `WRITE_TOOL` constant and both settings allowlists.
The repo records that form as retired: `settings.template.json` says a named cloud form "was once
recorded pending a proof step and no surface ever showed it" (CONNECTOR-PREFIX), `mcp__*` is never
allowed, and `test_single_owner_capability_planes.py` pins `HOSTED_PREFIXES` to
`mcp__claude_ai_L9-Memory__`. A wildcard allow would also pre-approve the tools the template
denies. This lane therefore does **not** add it. Resolved by master M-ASN-CG-291: lane
MEMORY-ALLOW-PREFIX owns the change, with explicit per-tool allow and deny entries.
