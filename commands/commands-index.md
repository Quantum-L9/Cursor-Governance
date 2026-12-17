---
name: commands-index
version: "3.0.0"
description: "Human index of enabled L9 slash commands (non-skill wrappers only)"
status: active
updated: "2026-08-29"
registry: commands/COMMANDS_MANIFEST.yaml
recognition_rule: rules/02-slash-commands.mdc
---

# L9 Cursor Commands — Index

**Skills are the SSOT.** Thin `commands/*.md` wrappers whose only job was
delegating to one skill pack are **retired** under `commands/_archived/`.
Invoke the skill directly (Cursor plugin / Claude Code `~/.claude/skills/` symlink).

Machine registry: [`COMMANDS_MANIFEST.yaml`](COMMANDS_MANIFEST.yaml) — **24** live
commands (executors, DAGs, bootstrap, or protocols with no 1:1 skill name).

---

## Live slash commands

| Command | What it does |
|---------|--------------|
| `/start-session` | Run L9 sessionStart bootstrap (`make start`) |
| `/wire` | Exhausted-repair fallback after SessionStart auto-wire |
| `/gmp` | GMP executor + plan Build (not a skill wrapper) |
| `/governance-backup` | Push governance SSOT to GitHub |
| `/clean` | Workspace cleanup via `make clean` |
| `/harvest` | Harvest deploy DAG (sed/copy path) |
| `/use-harvest` | Deploy harvested artifacts (executor) |
| `/migrate` | Autonomous migration executor |
| `/inspect` | External code gate (inspect DAG) |
| `/refactor` | Refactoring DAG |
| `/refactor-sweep` | Broad refactor sweep protocol |
| `/index` | Export repo indexes (script) |
| `/pr-train` | Stacked PR train DAG → halts for `l9-pr-remediation` |
| `/l9-plan-build` | Plan-simple + kernels + Build DAG |
| `/l9-audit-plans` | Leftover-todo refine (moves no plans) — skill `l9-audit-plans` (not `commands/`) |
| `/lcto` | L CTO strategic mode |
| `/lcto-pec` | L CTO PEC mode: sub-CTOs (as many as the master decides) whose workers are DeepSeek PEC coding agents in Docker containers |
| `/architect` | Architect mode: opt-in architecture + strategic-planning projections |
| `/coding-agent` | Coding-agent mode: opt-in coding-agent execution projection |
| `/planner` | Planner mode: opt-in strategic-planning projections + Plan Keeper context (read-only) |
| `/meta-planner` | Meta-planner mode: opt-in strategic-metacognition projections; advisory analysis of planning reasoning |
| `/spec` | Specification generator |
| `/rules` | List governance rules from `.cursor/rules/` |
| `/update-command` | Slash-command minimizer DAG (legacy) |

---

## Invoke skills directly (no `commands/` file)

Examples — full list: `skills/` + `ops/generated/skill-registry.json`.

| Skill | Typical invoke |
|-------|----------------|
| `l9-issue-remediation` | `/l9-issue-remediation` (Claude Code skill slash) |
| `l9-pr-digest` | `/l9-pr-digest` or `/pr` (digest then Diagnose) |
| `l9-pr-remediation` | `/l9-pr-remediation` (Converge); `/pr` is Diagnose after digest |
| `l9-plan-simple` | skill name or natural-language plan intent. PE campaign planning is the explicit-only `/l9-plan`. |
| `l9-pipeline-audit` | skill name or `/plan-audit` (compat alias) |
| `l9-code-analysis` | analyze / evaluate / extract_align modes in skill |
| `l9-bounded-autonomy` | `/autonomy` retired — invoke skill + packet |
| `l9-ynp` | skill name |
| `l9-repo-sync` | `/ff` retired — invoke skill or `make ff` |
| `l9-end-session` | skill name (force-retry close) |
| `l9-forge` | skill name |
| `l9-ci-ops`, `l9-setting-up-ci`, `l9-cli-optimization` | archived under `skills/_archived/`; `/ci` and `/ci-policy` retired; no successor skill |
| `l9-graphiti-memory` | `/mem` retired |

Claude Code: every registered skill is symlinked under `~/.claude/skills/` and
`<repo>/.claude/skills/` → `$HOME/.cursor-governance/skills/`. Type
`/skill-name` as a skill slash.

Cursor: skills load via the `l9-governance` plugin; attach or route per
`rules/23-l9-skill-routing.mdc`.

---

## Activation contract

| Mechanism | Role |
|-----------|------|
| `sessionStart` hook | Auto bootstrap + links-only realpath repair |
| `/start-session` / `make start` | Manual bootstrap |
| `/wire` | Last-resort full setup after auto-repair exhausted |
| `.cursor-commands` → SSOT | Command + skill reference plane |
| `l9-governance` plugin | Skill + rule activation |

If a retired slash is typed: resolve the matching **`skills/<name>/SKILL.md`**
from the registry — do not read `commands/_archived/`.
