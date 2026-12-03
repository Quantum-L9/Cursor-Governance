<!-- L9_META
l9_schema: 1
repo: Quantum-L9/Cursor-Governance
path: environment/agents/adapters/codex/README.md
layer: adapter
owner: governance-control-plane
status: active
version: 2.1.0
updated: 2026-12-01
/L9_META -->

# Codex Adapter — L9 governance node on OpenAI Codex (CLI + cloud)

Registry identity: `agents.codex` (actor `l9.actor-registry/global@1#codex`,
surfaces `codex-cli` and `codex-cloud`, role `implementer`). Contract:
[`../ADAPTER_CONTRACT.md`](../ADAPTER_CONTRACT.md).

| Need | Carrier |
|---|---|
| Skill discovery | git-tracked `AGENTS.md` in each governed repo |
| Boot context | [`agents-block.md`](agents-block.md) appended to `AGENTS.md` |
| Shared memory | [`config.toml.example`](config.toml.example) → `~/.codex/config.toml` (hosted OAuth MCP) |
| Identity env | [`environment.env.example`](environment.env.example) |
| Operator steps | [`setup.md`](setup.md) |
| Autonomy surface | `ops/autonomy/surface_profile.yaml` via `agents-block.md` + env |

## Memory

Hosted `l9-graphite-memory` over MCP Streamable HTTP at the resource
named by `resource.identifier` in `ops/config/memory-auth0-onboarding.yaml`, authorized by Auth0 OAuth
(authorization code + PKCE S256, public client `codex-native`, no secret,
scopes `memory.read memory.write`). The issuer and resource come from
[`ops/config/memory-auth0-onboarding.yaml`](../../../../ops/config/memory-auth0-onboarding.yaml).

The template carries no stdio entry, no static bearer and no per-agent memory
token (`L9_MEMORY_TOKEN__CODEX` is retired). The hosted OAuth door above is the
production MCP entry. A local signed-agent fallback door also exists: it is
operator-run, never a template entry, and its grants are this actor's
`assigned_groups` in `environment/agents/agent_registry.yaml`.

Status, as of 2026-12-01:

| Item | State |
|---|---|
| `codex-native` Auth0 client | provisioned (CTO, 2026-12-01); the template points at `clients.codex-native.client_id` in the onboarding file and does not repeat it; callback fixed at `http://127.0.0.1:8788/callback` |
| actor binding `(sub, codex-native)` → `#codex` on `codex-cli` | recorded in Infisical per the CTO; loads on C1 with the 3.1.0 deploy (not observed here: UNKNOWN) |
| Codex cloud tasks | MCP for cloud tasks is not documented by OpenAI; no cloud entry is rendered (UNKNOWN) |
| Live login | NOT RUN |

## Surface identity

`ops/memory/agent_identity.py` resolves `codex` only from the adapter's
`L9_MEMORY_AGENT_ID=codex`. Codex sets `CODEX_THREAD_ID` / `CODEX_SESSION_ID`
on commands it runs on both the CLI and a cloud task, so no documented marker
tells `codex-cli` from `codex-cloud`; the surface stays `unknown` rather than
guessed.

## Memory lifecycle (agent-driven)

Codex has a hook system (`SessionStart`, `SessionEnd`, `PreToolUse`, `Stop`, …;
learn.chatgpt.com/docs/hooks, on by default). The memory lifecycle is still
the agent's own, on the agent lane (CANONICAL_LAW §8.6 items 1–3):

| Point | Who | How |
|---|---|---|
| Start | hook (reminder only) | [`hooks.json.example`](hooks.json.example) `SessionStart` prints fixed context naming the memory door; startup stays health-only (CANONICAL_LAW §8.9) |
| On demand | agent | hydrate or search with the memory tools when the task needs prior context; never a precondition of work |
| During | agent | `memory.write_agent`, one atomic fact per call, immediately visible |
| Close | agent | durable facts written with `memory.write_agent` before the final reply |

The hook does no memory, network or credential I/O, so
`ops/config/memory-hook-envelopes.json` declares no Codex surface. Evidence
against a hook-lane close:

- `SessionEnd` fires after the model has stopped, so the model cannot write any more.
- Command hooks start from an empty environment and replay a session snapshot
  with restricted names filtered out (openai/codex
  `codex-rs/hooks/src/engine/command_runner.rs`). The hosted hook carrier's
  Infisical credentials therefore cannot be shown to reach a hook (§8.12 item 2).

`tests/ops/memory/test_hook_envelope.py` pins both properties: no `codex-*`
surface, and a `SessionStart`-only hook with no memory I/O.

**Codex cloud** (recorded limitation): "Command hooks and hooks from local
configuration or plugins aren't supported with cloud orchestration"
(learn.chatgpt.com/docs/config-file/config-advanced). A cloud task gets only
the `AGENTS.md` block.

## Autonomy

Codex mounts the shared Autonomy Surface Profile (CANONICAL_LAW §6.1): standing
A4 when `L9_GOVERNANCE_SURFACE=codex` and `L9_AUTONOMY_ENABLED=true`. Merge
remains human-only (`ops/autonomy/merge_gate.py` semantics).

## Role limits (implementer)

Code implementation and PR remediation in `assigned_groups` only. Claim before
starting (`WORK_CLAIM_PROTOCOL.md`); no promotion; write only as `codex`.
