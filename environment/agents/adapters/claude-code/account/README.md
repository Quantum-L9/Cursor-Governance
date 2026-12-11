# Claude Code → hosted L9 Memory (account connector)

Memory 3.0 reaches Claude Code only through the **claude.ai account connector**
described by [`memory-oauth-connector.yaml`](memory-oauth-connector.yaml). No
project MCP entry exists: [`../mcp.template.json`](../mcp.template.json) lists
the former `l9-graphite-memory` stdio entry in `_retired_servers`.

`memory-oauth-connector.yaml` is a projection. Its source is the
`claude-account-connector` client in
[`ops/config/memory-auth0-onboarding.yaml`](../../../../../ops/config/memory-auth0-onboarding.yaml),
and `ops/memory/auth0_native_oauth.py` `claude_account_connector()` generates
it. [`tests/ops/memory/test_claude_account_connector_descriptor.py`](../../../../../tests/ops/memory/test_claude_account_connector_descriptor.py)
fails when the two differ. Change the onboarding file, never this one alone.

The connector is a public PKCE client (no secret). Its redirect URI is
`https://claude.ai/api/mcp/auth_callback`, and its resource is the
descriptor's `resource_identifier`.

## Per-surface route

| Surface (`agent_identity`) | How it reaches the hosted memory |
|---|---|
| `claude-code-web` (cloud session) | The cloud host passes in the account's claude.ai connectors. |
| `claude-code-cli` (terminal, VS Code) | Same connector. Claude Code fetches claude.ai connectors itself when the active credential is a claude.ai subscription login. |

The official docs cover the CLI route. From
[Use MCP servers from claude.ai](https://code.claude.com/docs/en/mcp):
"If you've logged into Claude Code with a claude.ai account, MCP servers you've
added in claude.ai, known as connectors, are automatically available in Claude
Code". The same page lists when connectors are **not** loaded:

- `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` or `apiKeyHelper` is active;
- a third-party provider (Bedrock, Google Cloud) is active;
- `ANTHROPIC_PROFILE`, federation variables or an Anthropic profile supplies the
  credential;
- `CLAUDE_CODE_OAUTH_TOKEN` holds a `claude setup-token` token;
- `ENABLE_CLAUDEAI_MCP_SERVERS=false`, or `disableClaudeAiConnectors` is set.

When connectors do load, `/mcp` lists the connector and marks it as coming from
claude.ai.

### No CLI fallback through `claude mcp add`

A CLI session that cannot load claude.ai connectors has no hosted memory. Do
not add the memory server with `claude mcp add --transport http … --client-id`.
That route needs a loopback redirect (`http://localhost:PORT/callback`, per the
same page). The `claude-account-connector` client allows only the claude.ai
callback. A new Auth0 client would also need its own `(sub, client_id)` actor
binding before the server admits a write. Both are production changes this
repository does not make.

## Tool names and permissions

The operator names the connector exactly `L9-Memory` (ledger D5, 2026-12-01).

| Surface | Prefix | Basis |
|---|---|---|
| `claude-code-cli` | `mcp__claude_ai_L9-Memory__` | The docs give both rules below. |
| `claude-code-web` (cloud) | `mcp__<connector-uuid>__` | Observed 2026-12-10; opaque and account-specific. No official page names the form for connectors the cloud host passes in. |

The CLI form comes from two lines in the official docs:

- [permissions → MCP](https://code.claude.com/docs/en/permissions): "Tools from
  connectors Claude Code fetches itself appear as
  `mcp__claude_ai_<server>__<tool>`."
- [mcp](https://code.claude.com/docs/en/mcp), skills section: "In `<server>`,
  spaces and punctuation other than `-` become `_`". Its example, a connector
  named Docs, appears as `claude_ai_Docs`.

So `L9-Memory` keeps its hyphen and its case. For example,
`memory.hydrate` becomes `mcp__claude_ai_L9-Memory__memory_hydrate`; the tool
name's `.` becomes `_`.

For the cloud surface, the mcp page says only that "The cloud host passes them
in". Two cloud sessions (2026-12-10) showed claude.ai connectors as
`mcp__<connector-uuid>__<tool>`, with the same uuid for the same connector in
both, and never under the operator's name. The named cloud form
`mcp__L9-Memory__`, recorded earlier pending a proof step, was never observed
and is retired. Evidence and sources:
[`CONNECTOR-PREFIX.md`](../../../../../docs/campaigns/convergence-12-10/lanes/CONNECTOR-PREFIX.md).

Claude Code allow rules accept `*` only after a literal `mcp__<server>__`
prefix ([permissions](https://code.claude.com/docs/en/permissions), Tool name
wildcards), and the uuid is opaque, so no committed rule can name the cloud
connector: on cloud its tools are not pre-approved by this repository, and
`mcp__*` is never allowed instead. Readiness still recognizes it there by its
tool set (`ops/scripts/emit_claude_readiness.py` `opaque_connector_prefixes`).

[`../settings.template.json`](../settings.template.json) pre-approves the relay
lifecycle and denies admin and generic ingest under the CLI prefix.
`HOSTED_MEMORY_PREFIXES` in
`tests/adapters/claude_code/test_capability_friction_contract.py` pins it.

An organization policy that sets a connector tool to `ask` overrides these allow
rules, and the tool prompts on every call
([permissions](https://code.claude.com/docs/en/permissions)).
