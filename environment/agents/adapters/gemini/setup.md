<!-- L9_META
l9_schema: 1
repo: Quantum-L9/Cursor-Governance
path: environment/agents/adapters/gemini/setup.md
layer: adapter
owner: governance-control-plane
status: active
version: 2.1.0
updated: 2026-12-01
/L9_META -->

# Gemini CLI setup

## Prerequisites

1. Memory live: GET `resource.identifier` (from `ops/config/memory-auth0-onboarding.yaml`) with the path `/mcp` replaced by `/healthz` → 200.
2. The public Auth0 client `gemini-native` is provisioned. Its public client id
   is `clients.gemini-native.client_id` in
   [`ops/config/memory-auth0-onboarding.yaml`](../../../../ops/config/memory-auth0-onboarding.yaml);
   this page does not repeat it.
3. The operator has bound your `(sub, gemini-native client_id)` pair to
   `l9.actor-registry/global@1#gemini`. Without it you can log in and read, but
   memory refuses writes.

## Steps

1. Merge `mcpServers` from [`settings.template.json`](settings.template.json)
   into `~/.gemini/settings.json`, replacing
   `REPLACE_WITH_MEMORY_RESOURCE_IDENTIFIER` (`httpUrl`, `audiences`) with
   `resource.identifier` from the onboarding file, and
   `REPLACE_WITH_GEMINI_NATIVE_CLIENT_ID` with
   `clients.gemini-native.client_id` from the same file. Keep `redirectUri`
   (`http://localhost:8789/oauth/callback`): it is the registered callback,
   and without it Gemini CLI listens on a random port Auth0 would reject.
2. Export the identity variables from
   [`environment.env.example`](environment.env.example) in the shell that
   launches Gemini.
3. Start Gemini CLI and run `/mcp auth l9-graphite-memory`; sign in through
   Auth0.
4. Append [`gemini-block.md`](gemini-block.md) to each governed repo's
   `GEMINI.md`.
5. Merge `hooks` from [`settings.template.json`](settings.template.json) into
   the same `~/.gemini/settings.json`. The `SessionStart` hook only prints the
   lifecycle reminder; the lifecycle itself is the agent's
   ([README](README.md#memory-lifecycle-agent-driven)).

## Verify

- Unauthenticated `POST /mcp` → 401 with a `WWW-Authenticate` resource
  metadata pointer.
- `/mcp` lists `l9-graphite-memory` as connected after auth.
- A new session starts with the "L9 memory lifecycle" context from the
  `SessionStart` hook.
- A write succeeds only after the actor binding and only in a granted
  namespace; refused writes are reported.

## Never

A stdio memory server, a `headers.Authorization` bearer, `oauth.clientSecret`,
or a pasted token in the environment.
