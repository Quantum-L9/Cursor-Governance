<!-- L9_META
l9_schema: 1
repo: Quantum-L9/Cursor-Governance
path: environment/agents/adapters/gemini/README.md
layer: adapter
owner: governance-control-plane
status: active
version: 2.1.0
updated: 2026-12-01
/L9_META -->

# Gemini Adapter — L9 reviewer node on Gemini CLI

Registry identity: `agents.gemini` (actor `l9.actor-registry/global@1#gemini`,
surface `gemini-cli`, role `reviewer`). Contract:
[`../ADAPTER_CONTRACT.md`](../ADAPTER_CONTRACT.md).

| Need | Carrier |
|---|---|
| Skill discovery | git-tracked `GEMINI.md` / context files |
| Boot context | [`gemini-block.md`](gemini-block.md) in `GEMINI.md` |
| Shared memory | [`settings.template.json`](settings.template.json) → `~/.gemini/settings.json` (hosted OAuth MCP) |
| Identity env | [`environment.env.example`](environment.env.example) |
| Operator steps | [`setup.md`](setup.md) |
| Autonomy surface | Cite `ops/autonomy/surface_profile.yaml`; set `L9_GOVERNANCE_SURFACE=gemini` |

## Memory

Hosted `l9-graphite-memory` over MCP Streamable HTTP (`httpUrl`) at the
resource named by `resource.identifier` in `ops/config/memory-auth0-onboarding.yaml`, authorized by Auth0 OAuth
(authorization code + PKCE, public client `gemini-native`, no secret, scopes
`memory.read memory.write`). Issuer and endpoints are discovered from the
server's protected-resource metadata; the resource is
[`ops/config/memory-auth0-onboarding.yaml`](../../../../ops/config/memory-auth0-onboarding.yaml)
`resource.identifier`.

The template carries no stdio entry, no static bearer and no per-agent memory
token (`L9_MEMORY_TOKEN__GEMINI` is retired). The hosted OAuth door above is the
production MCP entry. A local signed-agent fallback door also exists: it is
operator-run, never a template entry, and its grants are this actor's
`assigned_groups` in `environment/agents/agent_registry.yaml`.

Status, as of 2026-12-01:

| Item | State |
|---|---|
| `gemini-native` Auth0 client | provisioned (CTO, 2026-12-01); the template points at `clients.gemini-native.client_id` in the onboarding file and does not repeat it; `redirectUri` fixed at `http://localhost:8789/oauth/callback` |
| actor binding `(sub, gemini-native)` → `#gemini` on `gemini-cli` | recorded in Infisical per the CTO; loads on C1 with the 3.1.0 deploy (not observed here: UNKNOWN) |
| Live login | NOT RUN |

## Surface identity

Gemini CLI sets `GEMINI_CLI=1` on every shell subprocess (gemini-cli
`docs/tools/shell.md`). `ops/memory/agent_identity.py` reads that host marker
as actor `gemini` on surface `gemini-cli`. The adapter's
`L9_MEMORY_AGENT_ID=gemini` alone still proves the actor but no surface.

## Memory lifecycle (agent-driven)

Gemini CLI has a hook system (`SessionStart`, `SessionEnd`, `BeforeTool`, …;
geminicli.com/docs/hooks, enabled by default since v0.26.0). The memory
lifecycle is still the agent's own, on the agent lane (CANONICAL_LAW §8.6
items 1–3):

| Point | Who | How |
|---|---|---|
| Start | hook (reminder only) | [`settings.template.json`](settings.template.json) `hooks.SessionStart` prints fixed context naming the memory door; startup stays health-only (CANONICAL_LAW §8.9) |
| On demand | agent | hydrate or search with the memory tools when the task needs prior context; never a precondition of work |
| During | agent | `memory.write_agent`, one atomic fact per call, immediately visible |
| Close | agent | durable facts written with `memory.write_agent` before the final reply |

The hook does no memory, network or credential I/O, so
`ops/config/memory-hook-envelopes.json` declares no Gemini surface. Evidence
against a hook-lane close:

- For `SessionEnd`, "The CLI does not wait for this hook"
  (geminicli.com/docs/hooks/reference), so a close write can be cut off.
- Hook environments drop `/TOKEN/i`, `/SECRET/i` and `/KEY/i` names under
  redaction or on GitHub (gemini-cli
  `packages/core/src/services/environmentSanitization.ts`), so the hosted hook
  carrier's credentials are not assured (§8.12 item 2).

`tests/ops/memory/test_hook_envelope.py` pins both properties: no `gemini-*`
surface, and a `SessionStart`-only hook with no memory I/O.

## Autonomy

Mount the shared Autonomy Surface Profile (CANONICAL_LAW §6.1 / ADAPTER_CONTRACT).
Standing A4 when enabled; human merge only. Do not fork Profile prose.

## Role limits (reviewer)

Review work only: PR findings, CI triage, quality audits. No implementation
claims, no promotion. Claims follow `WORK_CLAIM_PROTOCOL.md` with task titles
prefixed `review:`. Memory grants (`assigned_groups`) are decided by
`environment/agents/agent_registry.yaml` and enforced by memory.
