---
name: Auth0 memory cutover
overview: Cut governed agents off the local SQLite ledger and onto the Memory service already published at https://memory.quantumaipartners.com/mcp, using the Auth0 onboarding contract. Do not install a local fallback and do not touch the Hetzner host.
todos:
  - id: bind-auth0
    content: Record the discovered Auth0 issuer and the existing public client ids in ops/config/memory-auth0-onboarding.yaml without inventing them or copying secrets
    status: pending
  - id: gate-package-entry
    content: Install the Memory MCP entry only when the bound package classifies it as native_http for https://memory.quantumaipartners.com/mcp; otherwise stop for an l9-graphiti-memory release and rebind
    status: pending
  - id: retire-sqlite
    content: After a remote read and write receipt, stop governed sessions from opening or recreating ~/.local/share/l9-memory/memory.sqlite3 and move that file aside
    status: pending
isProject: false
---

# Cut over to the deployed Auth0 memory

The change belongs in [Quantum-L9/Cursor-Governance](file:///Users/ib-mac/.cursor-governance). This repo is not the memory client. The Hetzner host is already the deployment; nothing in this plan edits C1 Docker, Compose, or `.env` (`rules/93-c1-server-protection.mdc`).

## What is wrong

`l9-memory` 3.0.1 defaults to `store_backend=sqlite`. This machine never sets `L9_MEMORY_STORE_BACKEND` or `L9_MEMORY_POSTGRES_DSN`, so health opened `~/.local/share/l9-memory/memory.sqlite3` (713 records). [ops/memory/control_plane_client.py](file:///Users/ib-mac/.cursor-governance/ops/memory/control_plane_client.py) calls `prepare_v2_sqlite_store` before every CLI operation, which opens that file.

That is the fallback [ops/config/memory-auth0-onboarding.yaml](file:///Users/ib-mac/.cursor-governance/ops/config/memory-auth0-onboarding.yaml) forbids (`issuer.forbidden` includes `sqlite_fallback` and `stdio`). The resource is already `https://memory.quantumaipartners.com/mcp`. `validate_onboarding` currently returns `unbound` with gaps `issuer.domain`, `clients.cursor-native.client_id`, and `clients.claude-account-connector.client_id`. Those values must be supplied. This repository must not invent them (`binding_gaps` in [ops/memory/auth0_native_oauth.py](file:///Users/ib-mac/.cursor-governance/ops/memory/auth0_native_oauth.py)).

The bound wheel cannot be installed as the remote client. `inspect_package_managed_entry` on this 3.0.1 install classifies the package Cursor entry as `stdio_only`. [ops/memory/mcp_instantiation.py](file:///Users/ib-mac/.cursor-governance/ops/memory/mcp_instantiation.py) then returns `upstream_blocked` and will not write a hand-made URL. A local Postgres DSN is not this cutover.

```mermaid
flowchart LR
  agents[Cursor and Claude]
  onboarding[Auth0 onboarding]
  pkg[Package managed entry]
  remote[memory.quantumaipartners.com/mcp]
  sqlite[Local sqlite ledger]
  agents --> onboarding
  onboarding --> pkg
  pkg -->|native_http only| remote
  pkg -->|stdio_only today| sqlite
```

## Cutover

1. Bind the tenant facts into [ops/config/memory-auth0-onboarding.yaml](file:///Users/ib-mac/.cursor-governance/ops/config/memory-auth0-onboarding.yaml). Discover the issuer from the resource's protected-resource metadata, the same way [ops/memory/hosted_hook_transport.py](file:///Users/ib-mac/.cursor-governance/ops/memory/hosted_hook_transport.py) does when `issuer.domain` is empty. Set `issuer.domain` and `issuer_url` to `https://<domain>/`. Set the two public client ids from the existing Auth0 apps. Record `l9-memory-hooks.client_id` from the already-bound Infisical name `L9_MEMORY_HOOK_CLIENT_ID`. Leave `client_secret: forbidden` on the public clients. Do not print or copy `L9_MEMORY_HOOK_CLIENT_SECRET`.
2. Gate on the package. Re-run `inspect_package_managed_entry`. Install only when the classification is `native_http`, the URL is `https://memory.quantumaipartners.com/mcp`, and `authorize_cursor_package_entry` returns `install: true`. If it is still `stdio_only`, stop. The fix is a release of `Quantum-L9/l9-graphiti-memory` whose `managed_server_entry` is that native entry, then an exact rebind of [ops/config/memory-binding.json](file:///Users/ib-mac/.cursor-governance/ops/config/memory-binding.json). Do not author an MCP entry in this repo.
3. After that install succeeds, retire the local ledger. Stop `prepare_v2_sqlite_store` from running for a governed session whose selected backend is not sqlite, and do not leave the unset default on sqlite for those sessions. A missing remote binding must fail closed, matching `test_postgres_selection_refuses_without_sqlite_fallback`. Move `~/.local/share/l9-memory/memory.sqlite3` aside only after one remote `memory.read` and one `memory.write` receipt succeed. Do not delete it first. The next launch must not create a new sqlite file.

## Proof

- `validate_onboarding` returns `bound`.
- Cursor install status is `authorized`, not `upstream_blocked` or `stdio_only`.
- A read and a write against `https://memory.quantumaipartners.com/mcp` succeed with scopes `memory.read` and `memory.write`.
- `l9-memory health` no longer reports `store.name=sqlite`.

## Out of scope

- C1 Docker, Compose, `.env`, and git on the server.
- Hand-writing a Cursor or Claude MCP URL.
- Putting `L9_MEMORY_POSTGRES_DSN` or `L9_MEMORY_AGENT_AUTHORITY_JSON` into project `cursor-governance` as a substitute for the OAuth resource.
- This `l9-meta-injector` checkout.
