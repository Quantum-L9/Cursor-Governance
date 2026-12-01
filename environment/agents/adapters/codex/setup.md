<!-- L9_META
l9_schema: 1
repo: Quantum-L9/Cursor-Governance
path: environment/agents/adapters/codex/setup.md
layer: adapter
owner: governance-control-plane
status: active
version: 2.1.0
updated: 2026-12-01
/L9_META -->

# Codex setup

## Prerequisites

1. Memory live: GET `resource.identifier` (from `ops/config/memory-auth0-onboarding.yaml`) with the path `/mcp` replaced by `/healthz` → 200.
2. The public Auth0 client `codex-native` is provisioned. Its public client id
   is `clients.codex-native.client_id` in
   [`ops/config/memory-auth0-onboarding.yaml`](../../../../ops/config/memory-auth0-onboarding.yaml);
   this page does not repeat it.
3. The operator has bound your `(sub, codex-native client_id)` pair to
   `l9.actor-registry/global@1#codex`. Without it you can log in and read, but
   memory refuses writes.

## CLI / IDE extension (`~/.codex/config.toml`)

1. Merge [`config.toml.example`](config.toml.example) into
   `~/.codex/config.toml`, replacing `REPLACE_WITH_MEMORY_RESOURCE_IDENTIFIER`
   with `resource.identifier` from
   [`memory-auth0-onboarding.yaml`](../../../../ops/config/memory-auth0-onboarding.yaml)
   and `REPLACE_WITH_CODEX_NATIVE_CLIENT_ID` with
   `clients.codex-native.client_id` from the same file. Keep the callback
   (`http://127.0.0.1:8788/callback`, port 8788): it is the registered one.
2. Export the identity variables from
   [`environment.env.example`](environment.env.example) in the shell that
   launches Codex (`L9_MEMORY_AGENT_ID=codex` is actor evidence only).
3. `codex mcp login l9-graphite-memory` (add `--no-browser` on a headless
   host and paste the redirect URL back). Sign in through Auth0.
4. Append [`agents-block.md`](agents-block.md) to each governed repo's
   `AGENTS.md`.
5. Merge [`hooks.json.example`](hooks.json.example) into
   `$CODEX_HOME/hooks.json` (default `~/.codex/hooks.json`), then review and
   trust the hook when Codex asks. It only prints the lifecycle reminder; the
   lifecycle itself is the agent's ([README](README.md#memory-lifecycle-agent-driven)).

## Cloud tasks

OpenAI documents MCP for the desktop app, CLI and IDE extension; it does not
document MCP servers in Codex cloud tasks. No cloud entry is rendered. Command
hooks do not run under cloud orchestration either, so the `SessionStart`
reminder is absent there. Use the same `AGENTS.md` block. Memory from a cloud
task stays UNKNOWN until OpenAI documents it; codex-cloud is a recorded
limitation, not a target.

## Verify

- Unauthenticated `POST /mcp` → 401 with a `WWW-Authenticate` resource
  metadata pointer.
- `codex mcp login l9-graphite-memory` completes and the memory tools load.
- A new session shows the "L9 memory lifecycle" developer context from the
  `SessionStart` hook.
- A write succeeds only after the actor binding; refused writes are reported.

## Never

A stdio memory server, `bearer_token`, `bearer_token_env_var`, an
`Authorization` header, `oauth.client_secret`, or a pasted token in the
environment.
