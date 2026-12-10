---
name: ChatGPT memory actor
overview: Admit ChatGPT as its own actor and required surface in the organization
  identity registry, project that identity into Cursor-Governance, and register a
  distinct public OAuth client so the existing memory door can attribute ChatGPT on
  the namespace l9-graphiti-memory.
todos:
- id: admit-identity
  content: Add actor chatgpt and surface chatgpt-web to Quantum-L9/.github and land
    that commit on the authority checkout
  status: completed
- id: bind-and-project
  content: Add the Cursor-Governance agent binding with required surface_refs and
    regenerate canonical_identity.yaml plus its receipt
  status: completed
- id: oauth-client
  content: Declare chatgpt-account-connector as a hosted public PKCE client and extend
    the native provisioner and tests
  status: completed
- id: provision
  content: Dry-run then apply the provisioner, record the public client id, and publish
    the Cursor-Governance PR
  status: completed
isProject: false
built: true
status: built
---

# Admit ChatGPT as a memory actor

ChatGPT stays a separate consumer from Codex. The live tenant has no ChatGPT application. The provisioner in [ops/secrets/provision_memory_operator_grants.py](ops/secrets/provision_memory_operator_grants.py) refuses a binding until both the actor and the surface are current in [generated/governance/canonical_identity.yaml](generated/governance/canonical_identity.yaml). That file is a projection of `Quantum-L9/.github`, and it only includes identities requested by [environment/agents/agent_registry.yaml](environment/agents/agent_registry.yaml).

```mermaid
flowchart LR
  github[".github actor and surface"] --> project["canonical identity projection"]
  registry["agent_registry binding"] --> project
  project --> provisioner["native OAuth provisioner"]
  provisioner --> auth0["Auth0 public client"]
  provisioner --> actors["OAuth actor binding"]
  actors --> memory["memory.quantumaipartners.com/mcp"]
```

## Identity to admit

- Actor `chatgpt`, kind `agent`, status `current`, in [Quantum-L9/.github semantics/actor_registry.yaml](file:///Users/ib-mac/.l9/authority/.github/semantics/actor_registry.yaml).
- Surface `chatgpt-web`, status `current`, in [semantics/surface_registry.yaml](file:///Users/ib-mac/.l9/authority/.github/semantics/surface_registry.yaml). One hosted surface, same class as `manus-cloud` and `claude-code-web`.
- No alias, no role, no credential, and no grant in that repository. The registry only names the coordinates.

## Cursor-Governance binding

Add one operating-plane binding in [environment/agents/agent_registry.yaml](environment/agents/agent_registry.yaml):

- `actor_ref`: `l9.actor-registry/global@1#chatgpt`
- `surface_refs`: `l9.surface-registry/global@1#chatgpt-web` only. The projector rejects an empty surface list.
- `role`: `researcher-builder` (writes assigned namespaces, cannot promote, not admin)
- `assigned_groups`: `l9-graphiti-memory` only
- `adapter`: `none` (no local shell adapter and no new `environment/agents/adapters/chatgpt/` tree)
- Omit `token_env`. The hosted OAuth door is the credential, as it already is for Codex and Gemini.

Do not add `chatgpt` to `DERIVED_IDENTITIES` or `ADAPTER_IDENTITIES` in [ops/memory/agent_identity.py](ops/memory/agent_identity.py). Those sets resolve a local process. ChatGPT has no local runtime marker.

Regenerate the projection only after the `.github` change is on the authority checkout the projector reads:

`tools/authority/project_canonical_identity.py --authority-root ~/.l9/authority/.github`

The current authority checkout is not on `main` (`fix/composer-cache-restore`). Point the projector at a checkout of the merged registry commit.

## OAuth client

Extend the Claude Account Connector shape, not the Codex loopback client. Declaration in [ops/config/memory-auth0-onboarding.yaml](ops/config/memory-auth0-onboarding.yaml), registration key `chatgpt-account-connector`:

- Auth0 name: `L9 Memory - ChatGPT Account Connector`
- Native public client, PKCE S256, token endpoint auth `none`, no client secret
- Grants: authorization code and refresh token; user-lane grant scopes `memory.read` and `memory.write`
- Rotating expiring refresh tokens, same policy the native provisioner already applies
- One callback: `https://chatgpt.com/connector_platform_oauth_redirect`

That stable callback is the one ChatGPT uses because the live authorization server advertises `authorization_response_iss_parameter_supported: true` and an authorize error redirect returned `iss=https://quantum-ai-partners.us.auth0.com/`, matching the protected-resource metadata. Do not register a wildcard. Do not reuse client `tI2dDg828EDKuPBfM04HkzyQENJobXvq`.

Wire it in [ops/memory/auth0_native_oauth.py](ops/memory/auth0_native_oauth.py) as a hosted public registration (not `LOOPBACK_CLIENTS`) and in the provisioner's `ACTOR_BINDINGS` / `APP_NAMES` as `(chatgpt, chatgpt-web)`. Update the onboarding and provisioner tests that enumerate those registrations.

## What this does not change

The operator subject's `L9_MEMORY_OAUTH_GRANTS_JSON` already grants read and write on `l9-graphiti-memory` plus eight other repositories, with empty roles and empty `promote_namespaces`. Grants are per Auth0 subject, shared with Claude, Cursor, Codex, Gemini, and Manus. Binding the new client does not widen that list, and this plan does not shrink it.

No second memory server, Auth0 tenant, proxy, or OpenAI API dependency. No deploy of `l9-graphiti-memory`.

## Order

This checkout is dirty on `feat/codeql-merge-bind`, so the Cursor-Governance edit goes in a clean worktree. Publish against `origin/main` unless an explicit stack is requested.

1. Pull request to `Quantum-L9/.github` adding the actor and the surface. Wait until that commit is what the authority checkout resolves.
2. Cursor-Governance pull request: agent binding, regenerated projection and receipt, OAuth declaration, provisioner wiring, tests.
3. After the projection contains `chatgpt` and `chatgpt-web`, run `provision_memory_operator_grants.py --native-clients` dry, then `--apply`. Record the printed public client id back into the onboarding file in that same change. The script writes the actor binding into Infisical and does not print secrets.
4. Operator, in ChatGPT Business: Plugins, add custom MCP server, name `L9-Memory`, URL `https://memory.quantumaipartners.com/mcp`, OAuth predefined public client, the new client id, no secret. Confirm the page shows the stable callback. If it shows `https://chatgpt.com/connector/oauth/{callback_id}`, stop and register that exact URI instead.

Acceptance of the code is the registry projection plus a provisioner run that binds `chatgpt` on `chatgpt-web`. ChatGPT login and the Claude record round trip stay an operator gate after that client exists. They are not claimed by the pull request.

## Build evidence (auto)

- detected_at: `2026-12-04T01:38:31Z`
- conversation_id: `ba4ace05-303a-448f-bbf3-b96b5d0df0f5`
- generation_id: `1787fcaa-7796-441f-98c6-87bc37f44e10`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-Cursor-Governance/agent-transcripts/ba4ace05-303a-448f-bbf3-b96b5d0df0f5/ba4ace05-303a-448f-bbf3-b96b5d0df0f5.jsonl`
- todos at build time:
- `admit-identity`: completed
- `bind-and-project`: completed
- `oauth-client`: completed
- `provision`: completed
