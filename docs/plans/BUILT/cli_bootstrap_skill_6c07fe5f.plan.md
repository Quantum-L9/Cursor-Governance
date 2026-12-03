---
name: CLI bootstrap skill
overview: Retarget the auto-invoked Claude Code skill so CLI comes up through the
  same installer Web already uses, and DeepSeek stays an Infisical check instead of
  a second bootstrap.
todos:
- id: rewrite-skill
  content: Rewrite ~/.cursor-governance/skills/l9-claude-code-deepseek/SKILL.md so
    CLI calls make claude-install and only checks DEEPSEEK_API_KEY via l9-secrets
    --check
  status: completed
- id: retarget-routing
  content: Update the auto_invoke use_when line in skills/AUTONOMY_MANIFEST.yaml so
    the description no longer tells the model to write an env file or wrapper
  status: completed
- id: regen-registry
  content: Run make claude-skill-registry and make claude-skills-check from ~/.cursor-governance;
    do not hand-edit the generated registries
  status: completed
isProject: false
built: true
status: built
---

# Point the Claude Code CLI skill at the shared bootstrap

The change belongs in [Quantum-L9/Cursor-Governance](file:///Users/ib-mac/.cursor-governance), not in this repo. [skills/l9-claude-code-deepseek/SKILL.md](file:///Users/ib-mac/.cursor-governance/skills/l9-claude-code-deepseek/SKILL.md) is the file Claude Code CLI auto-loads (`auto_invoke`, `model_allowed`). The copies under `~/.claude/skills` and this repo's `.claude/skills` are projections. Do not edit them.

## What is wrong

The skill is a second installer. It tells the session to write a clone `.env.local`, a clone `scripts/claude-deepseek.sh`, Cursor `claudeCode.claudeProcessWrapper`, and `.claude/settings.local.json` containing `ANTHROPIC_AUTH_TOKEN`. That is the work the live session was blocked from doing. Web does not do any of it.

Web and CLI already meet at one installer:

```
Web:  web/setup.bootstrap.sh → web/setup.sh → install.sh
CLI:  make claude-install → install.sh
```

`install.sh` calls `ops/scripts/bootstrap_agent_environment.sh`, which runs `ops/secrets/session_start_secrets.py`. `DEEPSEEK_API_KEY` is already an Infisical name (`ops/secrets/infisical-cursor-governance.yaml`). `capability_bind` returns it in-process and never writes `os.environ`, a file, or a receipt. The account template [web/environment.env.example](file:///Users/ib-mac/.cursor-governance/environment/agents/adapters/claude-code/web/environment.env.example) and [settings.template.json](file:///Users/ib-mac/.cursor-governance/environment/agents/adapters/claude-code/settings.template.json) carry posture only. Neither sets a DeepSeek URL or a key.

## What the skill will say

Rewrite the description, the manifest `use_when`, and the body. Keep the name so the existing projection baseline stays valid.

- CLI entry is `make claude-install WS=<workspace>` from `~/.cursor-governance`. That is the same `install.sh` Web reaches. Do not restate installer steps.
- DeepSeek hydration is `l9-secrets` `--check` of `DEEPSEEK_API_KEY` (legacy ref `openclaw-igorbot/deepseek#apikey`). Presence only. Never print the value. Never write `.env`, `.env.local`, a wrapper, `settings.local.json`, or `claudeCode.environmentVariables`.
- Identity and projection admission stay on the `Quantum-L9/.github` checkout at `~/.l9/authority/.github`. Do not name a consumer repo or Website-Bot.
- If CLI is missing something Web has, add it to `install.sh` or the shared bootstrap. The skill does not grow a CLI-only path.
- Pass: `~/.l9/claude/bootstrap-state.json` reports the required plane `READY`, `L9_GOVERNANCE_SURFACE=claude-code`, and `/status` shows `https://api.deepseek.com/anthropic` and `deepseek-v4-pro[1m]` with a token that is not `sk-ant…`. If the route is absent, report that gap. Do not fill it with a file.
- Fail the old behavior: bare `claude`, `$HOME/.cursor-governance/scripts/claude-deepseek.sh`, a clone copy of that script, and any key in chat, git, or tracked settings.

Description and `use_when` must stop saying "hydrate `DEEPSEEK_API_KEY`" and "Website-Bot". While they say that, CLI keeps auto-loading the installer.

## What stays untouched

- `scripts/claude-deepseek.sh` and governance `.env.local` preservation. `ops/scripts/tests/test_governance_activate_fresh.sh` carries `.env.local` across a governance swap. The skill must not call or copy that script. Deleting it is a separate change.
- `settings.template.json` and `web/environment.env.example`. Putting `ANTHROPIC_BASE_URL` there would switch every governed Web and CLI session to DeepSeek. Web does not do that today, and ADR-0020 keeps provider choice out of program artifacts. One later edit to the template `env` object is how both surfaces would switch together.
- This repo, `l9-meta-injector`.

## Regenerate and check

From `~/.cursor-governance`:

- `make claude-skill-registry` so [ops/generated/skill-registry.json](file:///Users/ib-mac/.cursor-governance/ops/generated/skill-registry.json) and the Claude adapter mirror pick up the new description and digest. Do not hand-edit either registry.
- `make claude-skills-check` to confirm the activation record still allows the skill.

The three surface-only pieces stay as they are: Web's pasted Setup script, Web's pasted account environment, and Web's network policy. CLI uses `make claude-install` and the projected settings `env` object. None of those is a second secret file.

## Build evidence (auto)

- detected_at: `2026-11-21T23:46:16Z`
- conversation_id: `cd718ca9-8b5c-4982-80b9-923e502196a3`
- generation_id: `3ce0e482-310e-49c6-9db9-f4b6c68b205a`
- transcript: `/Users/ib-mac/.cursor/projects/Users-ib-mac-Dropbox-Repo-Dropbox-IB-l9-meta-injector-1/agent-transcripts/cd718ca9-8b5c-4982-80b9-923e502196a3/cd718ca9-8b5c-4982-80b9-923e502196a3.jsonl`
- todos at build time:
- `rewrite-skill`: completed
- `retarget-routing`: completed
- `regen-registry`: completed

