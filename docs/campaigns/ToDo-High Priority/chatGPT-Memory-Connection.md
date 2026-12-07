**PROVISIONED:** no. **CONNECTED:** no. **ROUND_TRIP_VERIFIED:** no.

No Auth0 application was created, no actor binding was written, and no repository or deployment change was made. ChatGPT cannot complete the acceptance tests until the client exists and is bound.

## Blocker

The governed provisioner (`ops/secrets/provision_memory_operator_grants.py --native-clients`) will not bind a client whose actor is absent from the current canonical registry. `Quantum-L9/.github` `semantics/actor_registry.yaml` has `cursor`, `claude-code`, `codex`, `gemini`, `manus`, and `human`. There is no `chatgpt` actor and no ChatGPT surface. This session is not allowed to author that organization registry.

A binding written around that check would be drift. Adding `chatgpt` to the provisioner before the actor is admitted would also make the existing Codex, Gemini, and Manus provisioning run fail.

Codex stays a separate client. The live app `L9 Memory - Codex Native` (`tI2dDg828EDKuPBfM04HkzyQENJobXvq`, loopback `http://127.0.0.1:8788/callback`) was left untouched. No ChatGPT application exists in the tenant (10 applications; none named ChatGPT).

## What the live Claude connector shows

`L9 Memory - Claude Account Connector` is the reference and is intact:

| Property | Live value |
|---|---|
| Client ID | `vsSOWGaSeq5pYtYC82kTWmNV1AwCYqRJ` |
| Type | Native public client, `token_endpoint_auth_method: none` |
| Grants | Authorization code, refresh token |
| Refresh | Rotating, expiring, 30-day lifetime |
| Callback | `https://claude.ai/api/mcp/auth_callback` only |
| Actor | `l9.actor-registry/global@1#claude-code` on the one operator subject |

That subject’s grant is the same for every bound client: read and write on 9 namespaces, including `l9-graphiti-memory`, with empty roles and empty `promote_namespaces`. There is no per-client namespace list. Binding ChatGPT to this subject gives ChatGPT that same explicit list. Narrowing it would remove those namespaces from Claude, Cursor, Codex, Gemini, and Manus.

## OAuth compatibility, observed

| Check | Result |
|---|---|
| Protected resource metadata | `200` at `https://memory.quantumaipartners.com/.well-known/oauth-protected-resource/mcp`. Resource `https://memory.quantumaipartners.com/mcp`. Authorization server `https://quantum-ai-partners.us.auth0.com/` |
| Unauthenticated `POST /mcp` | `401`, `WWW-Authenticate` points at that metadata URL |
| Malformed bearer | `401`, `error="invalid_token"` |
| Authorization-server metadata | Issuer string matches the protected-resource list, including the trailing slash |
| RFC 9207 | `authorization_response_iss_parameter_supported: true`. An authorize error redirect returned `iss=https://quantum-ai-partners.us.auth0.com/` |
| PKCE | `S256` is advertised. The probe used S256 |
| Public token exchange | A bad code with no client secret returned `invalid_grant`, so the public client was accepted |
| `resource` | The canonical resource is accepted. `https://evil.example/mcp` is rejected with `Service not found` |
| Refresh rejection | An unknown refresh token returns `invalid_grant` |
| Offline access | The Memory API has `allow_offline_access: true`. Scopes include `memory.read` and `memory.write` |
| Successful login `iss` | Not observed. That response requires an operator login |

The stable callback is the one ChatGPT uses when those issuer checks pass: `https://chatgpt.com/connector_platform_oauth_redirect`. The protected-resource document does not list `scopes_supported`. That field is optional in the current OpenAI auth guide, and the same document is what Claude already uses.

## Operator steps

1. Admit actor `chatgpt` in `Quantum-L9/.github` `semantics/actor_registry.yaml`. Admit a hosted surface in `surface_registry.yaml` (the parallel to `manus-cloud` is `chatgpt-web`). Identity meanings stay in that registry.
2. After that projection is current, register `chatgpt-account-connector` through `provision_memory_operator_grants.py --native-clients --apply`, with the Claude shape: native public client, PKCE S256, no secret, authorization code and refresh token, rotating refresh tokens, user-lane grant for `memory.read` and `memory.write`, callback exactly `https://chatgpt.com/connector_platform_oauth_redirect`.
3. In ChatGPT, as a Business workspace admin: **Plugins → Add custom MCP server**. Name `L9-Memory`. Server URL `https://memory.quantumaipartners.com/mcp`. Authentication: OAuth, predefined public client. Client ID is the id the provisioner prints. No client secret. If the form asks for scopes, use `memory.read memory.write`; ChatGPT adds `offline_access` itself. Confirm the management page shows `https://chatgpt.com/connector_platform_oauth_redirect`. If it shows `https://chatgpt.com/connector/oauth/{callback_id}` instead, stop and send that exact URI. Do not use a wildcard.
4. Connect, then run the 11 acceptance checks against record `ae9c47f8-37e9-4e2a-949c-69b9c9a29a6c` in namespace `l9-graphiti-memory`. Those checks have not been run.
