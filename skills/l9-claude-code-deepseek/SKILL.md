---
name: l9-claude-code-deepseek
description: bring Claude Code CLI up through the shared installer Web already uses, and confirm the DeepSeek route is present. use when a Claude Code CLI session should load the same bootstrap as Claude Code Web.
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, claude-code, deepseek, bootstrap]
  owner: igor_beylin
  status: active
  version: 2.1.0
  updated: 2026-12-03
---

# l9-claude-code-deepseek

Bring Claude Code CLI up through the installer Claude Code Web already uses. Confirm the DeepSeek route. Never print a key, and never write one.

Identity and projection admission come from the `Quantum-L9/.github` checkout at `~/.l9/authority/.github`. Do not name a consumer repository.

## Do

1. Run `bash environment/agents/adapters/claude-code/cli/bootstrap.sh --workspace <workspace>` (from a governance checkout, or a copy of that one file on a clean host). It clones `~/.cursor-governance` only when absent, never fetches or resets an existing clone (`/ff` catches up), runs `environment/agents/adapters/claude-code/install.sh` — the same installer Web reaches through `web/setup.bootstrap.sh` → `web/setup.sh` — and provisions the `.github` authority checkout. With governance already present, `make claude-install WS=<workspace>` is the installer step alone. Do not restate installer steps.
2. Confirm `DEEPSEEK_API_KEY` with `l9-secrets`: `"$PY" "$SECRETS/capability_bind.py" --check DEEPSEEK_API_KEY`. The legacy ref `openclaw-igorbot/deepseek#apikey` checks the same name. Presence and source only. Follow `l9-secrets` for the interpreter. Do not bind the value into a file, the shell, or chat.
3. If CLI lacks something Web has, add it to `install.sh` or `ops/scripts/bootstrap_agent_environment.sh`. Do not grow a CLI-only path in this skill.

## Do not

- Write `.env`, `.env.local`, a wrapper, `.claude/settings.local.json`, or `claudeCode.environmentVariables`.
- Install the Cursor extension, set `claudeCode.claudeProcessWrapper`, or edit `~/.claude.json`.
- Run or copy `$HOME/.cursor-governance/scripts/claude-deepseek.sh`.
- Put `ANTHROPIC_BASE_URL` or a token into `settings.template.json` or `web/environment.env.example`. The owner ruled the template out for the key (2026-12-03, DEEPSEEK-KEY).

## Route for Program Execution workers

DeepSeek reaches PE workers only, through `environment/program-execution/peer_execution/inference_route.py` (ADR-0020). On the host, point `L9_PE_INFERENCE_ROUTE` at a non-secret JSON file (schema `l9.pe-inference-route.v1`): the `claude-code-direct` entry sets `ANTHROPIC_BASE_URL`/`ANTHROPIC_MODEL` and declares `credential: {name: DEEPSEEK_API_KEY, env: ANTHROPIC_AUTH_TOKEN}`. The key is bound in-process from Infisical and exists only in each worker's environment. The provider probe is BLOCKED when it is unbound; a worker never falls back to Anthropic.

## Pass

- `~/.l9/claude/bootstrap-state.json` reports the required plane `READY`.
- `L9_GOVERNANCE_SURFACE` is `claude-code`.
- With a route: the provider probe's `provider_metadata` shows `route_host: api.deepseek.com` and `route_model: deepseek-v4-pro[1m]`, and the probe is `PASS`.

If the route is absent, report that gap. Do not fill it with a file.

## Fail

- Bare `claude`.
- `$HOME/.cursor-governance/scripts/claude-deepseek.sh`, or a clone copy of that script.
- A key in chat, git, or tracked settings.
