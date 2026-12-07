---
name: Use C1 memory
overview: This Cursor session will use the already-configured C1 l9-graphite-memory 3.4.0 HTTP service. The laptop will not take the Postgres DSN; that database is only reachable inside the C1 Docker network.
todos:
  - id: auth-c1-mcp
    content: Authenticate the existing l9-graphite-memory Streamable HTTP entry; no new URL and no DSN
    status: in_progress
  - id: prove-hosted-store
    content: Read the hosted service health store and the hook carrier name; do not treat local SQLite health as proof
    status: pending
  - id: stop-before-c1-env
    content: If the hosted store is not Postgres l9_memory, stop for an explicit C1 environment approval
    status: pending
isProject: false
---

# Use the C1 memory service

The local health result and the C1 service are two different processes.

```mermaid
flowchart LR
  cli["ops.memory.cli health"] --> sqlite["This Mac sqlite memory.sqlite3"]
  cursor["Cursor MCP l9-graphite-memory"] -->|"OAuth not completed"| c1["C1 memory 3.4.0 HTTPS"]
  c1 --> store["Server store"]
  store -.-> pg["Postgres l9_memory on l9-runtime"]
```

## What is already true

- [~/.cursor/mcp.json](/Users/ib-mac/.cursor/mcp.json) already has `l9-graphite-memory` as native Streamable HTTP to the resource in [ops/config/memory-auth0-onboarding.yaml](/Users/ib-mac/.cursor-governance/ops/config/memory-auth0-onboarding.yaml): `https://memory.quantumaipartners.com/mcp`. Public PKCE client, scopes `memory.read` and `memory.write`, no client secret. The bound release is `l9-graphite-memory` 3.4.0 in [ops/config/memory-binding.json](/Users/ib-mac/.cursor-governance/ops/config/memory-binding.json). §8.10 is only the native HTTP consumer rule.
- That MCP namespace is `needsAuth`. Until OAuth completes, this session cannot call it.
- `python -m ops.memory.cli health` is the operator CLI. §8.10 item 7 says it is not the agent transport. It correctly reported this Mac's SQLite file and will keep doing that.

## What will not be changed

Do not set `L9_MEMORY_STORE_BACKEND` or `L9_MEMORY_POSTGRES_DSN` on this Mac, in [ops/memory/run_memory_mcp.sh](/Users/ib-mac/.cursor-governance/ops/memory/run_memory_mcp.sh), or in any MCP/settings file.

- [tests/ops/memory/test_secret_isolation.py](/Users/ib-mac/.cursor-governance/tests/ops/memory/test_secret_isolation.py) forbids those names on every spawn surface until a host-trusted pre-spawn hides the DSN. This Cursor session can read a child process environment, so a launcher DSN is visible.
- [ops/memory/README.md](/Users/ib-mac/.cursor-governance/ops/memory/README.md) records the Postgres container `l9-graphiti-memory-postgres` with no published port, database `l9_memory`. A laptop DSN cannot reach it. The secret stays in Infisical project `l9-graphite-memory`, not in project `cursor-governance`.
- §8.10 forbids a local stdio-to-HTTP bridge and forbids installing stdio as a fallback. [rules/93-c1-server-protection.mdc](/Users/ib-mac/.cursor-governance/rules/93-c1-server-protection.mdc) forbids Docker and `.env` edits on C1 without an explicit yes.

## Execution

1. Authenticate the existing `l9-graphite-memory` MCP entry. You complete the OAuth prompt. No file edit and no new URL.
2. Call the hosted service's own health tool and record the store it reports. Accept it only when `package_version` is `3.4.0`. Do not use the local CLI as proof.
3. Check the hook carrier with `resolve_carrier()` and print only the carrier name. `hosted` means session hooks also land in the C1 service. `local` means hooks still write the Mac SQLite ledger; report that split and stop. Do not invent a second write path.
4. If the hosted health store is already Postgres `l9_memory`, this session is on the shared store and the work stops.
5. If the hosted service is still on its own ledger, stop. Selecting Postgres is a C1 process environment change for the MemoryService that already holds `L9_MEMORY_POSTGRES_DSN`. That needs an explicit yes under rule 93, and it is not a change in this repository.
