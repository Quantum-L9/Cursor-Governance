# AGENTS.md — L9 Governance (Cursor-Governance)

Operating rules for any agent working **in** this repository, and the activation
contract for any agent working **in a repo that consumes** this repository.

Read this file before touching activation, hooks, or symlink wiring.

Authority order: `CANONICAL_LAW.md` > `ops/autonomy/surface_profile.yaml` >
this file > skills. Agent-invented contracts are lowest.

---

## 1. Mission of this repo

`Cursor-Governance` is the single source of truth for L9/Quantum-L9 agent
governance: rules, skills, slash commands, learning corpus, and the automation
that wires all of it into every coding workspace.

This repo owns:

- the governance content itself (`rules/`, `skills/`, `commands/`, `learning/`)
- the symlink/wiring contract (`CANONICAL_LAW.md`)
- the session activation hooks (`ops/hooks/`)
- the Graphiti memory client and activation runbooks (`ops/graphiti/`)

This repo does **not** own:

- repo-specific rules (those live in the consumer repo's `.cursor/rules/`)
- app/product code of any kind

---

## 2. Activation — how a session boots L9 governance

**There is exactly one activation mechanism, and it is automatic.**

### 2.1 SessionStart (every session, no action needed)

`ops/hooks/session_start_bootstrap.sh` is installed as a real file at
`~/.cursor/hooks/session-start-bootstrap.sh` and registered in
`~/.cursor/hooks.json` under `sessionStart` (**60s** timeout). It:

1. Foreground-runs `governance_activate_fresh.sh` **before** resolving the
   SSOT. Tip authority is GitHub `origin/main` (ff-only when safe, else
   shallow clone + atomic swap). Prefers
   `$HOME/.cursor-governance/ops/scripts/governance_activate_fresh.sh`, then
   the `~/.cursor/hooks/governance-activate-fresh.sh` sidecar; chicken-egg
   minimal clone if both are missing. Parses the STATUS line
   (`action` / `sha` / `remote_sha` / `detail`).
   `governance_sync.sh` is **on-demand** bidirectional reconcile only — it is
   **not** the sessionStart tip-activation step.
2. Backgrounds `claude_projection.py --root "$GC" --workspace "$REPO" --quiet`
   — the one Claude projection engine (skills, commands, rules mount, settings
   triad, hooks, and declarative plugin state from
   `environment/agents/adapters/claude-code/plugins.desired.json`;
   `setup_claude_code_plugins.sh` runs only as the engine's fallback — see
   `environment/plugins/README.md`).
3. Auto-wires consumer `.cursor-commands`, `.cursor/plans` → `~/.cursor/plans`,
   and the `l9-governance` plugin when missing. SSOT must **not** self-alias
   `.cursor-commands`.
4. Backgrounds `install_ide_profile.sh --quiet` (extensions machine-wide;
   managed-key merge into `.vscode/settings.json`).
5. Loads Graphiti env, ensures the SSH tunnel, health-checks. Does **not**
   scaffold or excerpt `memory-bank/`. Resume SSOT is Graphiti (`inject` /
   PICKUP / hydration). See `ops/graphiti/MEMORY_BANK_POLICY.md`.
6. Runs `check_governance_wiring.sh` (PASS/FAIL, including tip freshness
   `HEAD == origin/main`).
7. Delegates to `ops/hooks/session_start_memory_orchestrator.sh` (code-graph
   on PlasticOS repos + Graphiti `inject "session start"` with
   `hydrate_stats`).
8. Emits sectioned markdown `additional_context` (Governance / Runtime /
   Graphiti hydrate / Code-graph / Plan audit) via COMBINED env. Exit 0 always.

Do not recreate a YAML `start-session.yaml` “protocol.” The `.sh` hook is the
canonical activation mechanism.

### 2.1.1 Worktree create ⇒ wire (not sessionStart)

`sessionStart` fires when Cursor opens a session in a folder. It does **not**
fire when an agent runs `git worktree add`. After creating a worktree:

```bash
# Default is PR_STACK=auto (Makefile): start on the unique open-PR tip.
# Opt out (origin/main): PR_STACK=  before the launcher.
bash "$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" --agent-id <id> --task-id <task>
# Existing worktree (already created):
bash "$HOME/.cursor-governance/ops/scripts/ensure_workspace_wired.sh" /path/to/wt
```

`make pr` heals missing links under its repo-write lock, then fail-closes on
`check_governance_wiring.sh`. A later branch on the same folder does not need
another wire. Do not treat `/start-session` as a per-branch ritual.

### 2.2 Manual / on-demand commands

```bash
make -C "$HOME/.cursor-governance" start WS="$(pwd)"
```

Consumer repos may add a two-line delegating `start` target so plain
`make start` works from inside the repo.

**Invariant:** `make pr` / PR pre-commit scan **changed files only** (vs
`PR_BASE`, default `origin/main`); full-corpus scans are nightly CI
(`make pr-full` / `make precommit` for intentional local full runs).

```bash
make -C "$HOME/.cursor-governance" pr WS="$(pwd)"
make -C "$HOME/.cursor-governance" pr-security WS="$(pwd)"
```

There is **no** `tools/l9_repo/` tree and **no** `Makefile.template` in this
repo. Consumers that only need governance `pr` use this delegate — they do
**not** copy this repo’s fat Makefile:

```makefile
pr:
	$(MAKE) -C "$(HOME)/.cursor-governance" pr WS="$(CURDIR)"
```

Piecewise repair (run from the consumer workspace unless noted):

```bash
bash "$HOME/.cursor-governance/ops/scripts/governance_activate_fresh.sh"
bash "$HOME/.cursor-governance/ops/scripts/governance_sync.sh"
bash "$HOME/.cursor-governance/ops/scripts/check_governance_wiring.sh" "$(pwd)"
bash "$HOME/.cursor-governance/ops/scripts/setup_workspace_symlinks.sh"
bash "$HOME/.cursor-governance/ops/scripts/validate_governance_symlinks.sh"
"$HOME/.cursor-governance/.venv/bin/python" \
  "$HOME/.cursor-governance/ops/scripts/claude_projection.py" \
  --root "$HOME/.cursor-governance" --workspace "$(pwd)" --summary
bash "$HOME/.cursor-governance/ops/scripts/install_ide_profile.sh" "$(pwd)"
"$HOME/.cursor-governance/.venv/bin/python" \
  "$HOME/.cursor-governance/ops/graphiti/graphiti_memory_client.py" health
```

`setup_workspace_symlinks.sh` and `validate_governance_symlinks.sh` resolve
the workspace as `$(pwd)`. Running them from inside `~/.cursor-governance`
must **not** create a `.cursor-commands` self-alias (setup removes it).
Prefer wiring consumers, not the SSOT clone.

### 2.3 Session-end backup

This clone reconciles with `origin/main` on demand via `governance_sync.sh`
(ff-only pull, then push via `backup_to_github.sh`) and pushes again at
session end (`backup_to_github.sh` via the `sessionEnd` hook). Both directions
are commit-preserving. The session-end push is gated by
`ops/scripts/backup_gate.sh`. If a backup you expected did not happen, read
`backup.log`. Do not weaken the gate; run `make backup` or set
`GOVERNANCE_BACKUP_FORCE=1`.

---

## 3. Autonomy and merge

SSOT: `ops/autonomy/surface_profile.yaml` (CANONICAL_LAW §6.1 / §6.2).

Shared autonomy brain is `ops/autonomy/` (Cursor-primary). Provider-neutral
bounded-concurrency runtime is
`environment/program-execution/peer_execution/autonomy/`. No provider owns a
scheduler. Do not rewrite the Python scheduler from Cursor.

Claude Code gold-standard pack: `environment/agents/adapters/claude-code/`.
`environment/claude-code/` does **not** exist. The pack has **no** `autonomy/`
subdirectory. Cloud Web/Mobile memory uses HTTPS Graphiti
(`GRAPHITI_MCP_URL=https://memory.quantumaipartners.com/graphiti/mcp`);
see ADR-0006 + ADR-0051.

**Cursor** scoped-commits locally without asking (pathspecs; rule 49).
Ask-first applies to push / `make pr` only.
Adapter surfaces (`claude-code`, `codex`, `gemini`, `manus`) with
`L9_AUTONOMY_ENABLED=true` may scoped-commit locally without per-action ask.
They still publish only via `make pr`. Install settings:
`make claude-settings WS="$(pwd)"`.

### 3.1 L4 local autonomy (default ON)

`L9_L4_LOCAL_AUTONOMY=1`. Local commits only through program/contract
execution — **no mid-execution push**. When finished locally, run
`kernels/Recursive Alignment.md` then `kernels/Validate & Repair.md`, then
`make improve IMPROVE_RECORD=1` (or `l4-begin` / `l4-record-kernels` /
`l4-authorize`). An L4 release receipt does **not** authorize merge.

Enforcement: `ops/autonomy/local_execution_gate.py` (Claude PreToolUse +
Cursor `beforeShellExecution`) and `open_pr_after_gate.sh`. Status:
`make l4-status`.

### 3.2 Merge authority (resolved)

Launching a program or clicking Build is **not** merge authorization.

- Campaigns and `make pr` end **green + merge-ready**. They do **not** merge.
- Invoking **`/l9-pr-remediation` (Converge)** **is** merge authorization for
  **all open PRs**. Write
  `"$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/authorize_merge.py --repo <owner/name> --all-open`,
  converge each PR, then merge oldest first, stack-safe.
- `/pr` is Diagnose-only (no merge).
- `L9_MERGE_AUTHORIZED=<reason>` is the human breakglass for ordinary merge.
- Force-push, hard-reset, and `--admin` stay denied.
- Squash/rebase is denied when the head branch is the base of an open PR
  (`ops/autonomy/merge_gate.py`). Land children bottom-up first, retarget
  them, or merge the parent with `--merge`. Breakglass:
  `L9_STACK_CHECK_BYPASS=<reason>`.
- After a parent is squash-merged, never merge `main` into the child. Use
  `git rebase --onto origin/main <old-parent-tip> <child>`.
- Do not split mixed work into a parent that deletes and a child that
  restores. Cut sibling branches from the pre-mix base instead.

For parallel non-dependent Tasks and background PR-poll, use `/autonomy` and
skill `l9-bounded-autonomy` (explicit-only). Authority is a **campaign
authorization packet**.

### 3.3 Campaigns

One integration branch per campaign (`campaign/<campaign_id>`). Set
`PR_BASE=origin/campaign/<campaign_id>`. Do **not** open campaign PRs against
`main`. Do **not** mix campaign work onto other feature branches. Branch map:
`environment/program-execution/campaigns/CAMPAIGN_EXECUTION_POLICY.yaml`.
Publish with `PR_REMEDIATE=0 make pr`.

---

## 4. Publish path (capability graph)

Makefile is a capability graph.

| Kind | Verbs |
|---|---|
| **PUBLIC** | `improve`, `pr` |
| **INTERNAL** | `pr-preflight`, `precommit`, `precommit-repo` |

This repo does **not** use a git commit hook. Do not run `pre-commit install`.

1. `make improve` composes L4 wrappers. Apply the two kernels, commit
   revisions, then `make improve IMPROVE_RECORD=1`.
2. **`make pr`** runs the changed-files pre-commit, locked ruff, security, and
   pytest gate after L4 release. Empty changeset vs `PR_BASE` is PASS. A PASS
   writes `.l9/pr/gate-receipt.json`, so the same HEAD + worktree + `PR_BASE`
   is not re-gated.
3. Preferred path to GitHub = **`make pr`** after L4 release — the only route
   that runs the checkers. Mechanically denied at every phase: `make push`,
   MCP `create_pull_request` / `push_files`. Raw `git push` / `gh pr create` /
   `gh pr edit` are **off doctrine but not blocked**: git and gh are exempt
   from the workflow plane and answer to `ops/autonomy/git_guardrails.py`,
   which denies by effect (CANONICAL_LAW §6.2.4). Do not expect a denial
   message to stop you — prefer `make pr` because it gates, not because the
   alternative errors. `make pr` / `PR` / `Pr` / `pR` are equivalent.
4. Failure loop: diagnose → fix → (`make improve` if kernels apply) →
   `make pr` **once**. Do not run a second full gate on an unchanged tree.
5. `make pr` runs INTERNAL `pr-preflight`, then
   `ops/scripts/run_pr_gate.sh` (receipt skip if unchanged), then
   `open_pr_after_gate.sh`.

`make pr` auto-heals derived artifacts via
`ops/scripts/sync_generated_artifacts.py` (WARN to stage, not a hard fail).

<!-- AGENTS_PR_CHECK_TARGET_REMOVED_V2 -->
### 4.0 Current publication command contract (2026-09-22)

This append-only amendment supersedes earlier text in this file wherever it
describes `pr-check` as an invocable Make target or a public capability. The
single publication ceremony is `make pr`. It runs `pr-preflight` followed by
`ops/scripts/run_pr_gate.sh`, and it opens or updates GitHub only when
`OPEN_PR=1`.

For a gate-only diagnosis, use `OPEN_PR=0 make pr` (or `OPEN_PR=0 l9 pr`). Do
not invoke `make pr-check`: the target is removed. `make precommit-repo`
remains a remediation-local verification leaf; it is not a replacement public
publication ceremony. This amendment is the current instruction when it
conflicts with the historical append-only material above.

**`PR_REMEDIATE`:** Makefile default is `1` (after open, emit
`L9_AGENT_REQUIRED` so the agent may spawn `l9-pr-remediation`).
`open_pr_after_gate.sh` itself defaults to `0` if the env is unset.
Campaign and L4 authorize-release publish **MUST** pass
`PR_REMEDIATE=0 make pr`. Spawn remediation only when `PR_REMEDIATE=1` or
the user invokes `/l9-pr-remediation`. Cap in the skill pack is **3**
(`skills/l9-pr-remediation`). `surface_profile.yaml` lists `max_cycles: 5`
— follow the skill pack until that key is aligned.

Handoff: `.l9/pr/pr-remediation-handoff.json`. Live rule:
`rules/48-make-pr-remediation.mdc`.

Do not open or push if `make pr` fails.

CI Lint is `uv run ruff`, not the pre-commit CLI. Pin lockstep:
`.pre-commit-config.yaml` ruff `rev` matches `requirements.txt`.

### 4.1 PR overlap

SSOT: `rules/53-pr-overlap-guardrail.mdc`; policy under
`pr_stacking.pr_overlap` in `ops/autonomy/surface_profile.yaml`.

`make pr` runs `ops/scripts/pr_overlap_check.py` between the L4 release
check and `git push`. Default `PR_OVERLAP=block`. Generated artifacts
(`GENERATED_PATH_PREFIXES` in `ops/scripts/sync_generated_artifacts.py`)
are exempt and merge via `merge=l9-generated`.

Overlap remedy: commit into the same-agent open PR, else wait, else
renegotiate scope. `PR_STACK=auto` is the default at start and at
`make pr` — not an opt-in exception. Empty `PR_STACK` keeps
`origin/main`. Fail-open on missing `gh` telemetry; fail-closed on a
detected non-generated textual conflict.

`agent_worktree_start.sh` bases the worktree on the unique open-PR chain
tip (implied `L9_TASK_BASE_AUTHORIZED` for that tip only). Do not invent
an `origin/main` fork and restack at `make pr`. Sibling open-PR chains
still fail closed.

Opt out with `PR_STACK= make pr` to publish against `main`. A stack
parent must merge with `--merge`, or children must land first — squash
of a parent silently drops the child.

After any merge touching generated paths, or while
`.l9/pr/regen-required.txt` is non-empty, run
`"$HOME/.cursor-governance/.venv/bin/python" ops/scripts/sync_generated_artifacts.py --force`,
stage, and commit before opening or updating a PR.

---

## 5. Interpreter

Makefile recipes MUST call `$(PYTHON)` / `$(RUFF)` / `$(MYPY)` —
`$(CURDIR)/.venv/bin/{python,ruff,mypy}` from `pyproject.toml` + `uv.lock`
(`make venv` → `uv sync --locked --extra dev`). macOS `/usr/bin/make` is
GNU Make 3.81 and does **not** export `export PATH :=` into recipe shells.

`make gov-python` is an auto-prereq of every goal except `help` / `venv`.
It runs `ops/scripts/ensure_gov_python.sh` and fail-closes unless
`sys.prefix` is `.venv` and `yaml`, `pydantic`, `jsonschema`, `structlog`,
`cryptography`, and `langgraph` import.

Manual Graphiti / secrets / L4 / `authorize_merge.py` /
`sync_generated_artifacts.py` / `port_aws_to_infisical.py` MUST use
`"$HOME/.cursor-governance/.venv/bin/python"` (or a `make` target).
`ModuleNotFoundError: No module named 'yaml'` means the wrong interpreter.

Exception (known): three `replay_campaign.py` recipes in the Makefile still
call bare `python3`. Do not copy that pattern.

Do not `uv pip install` past the lockfile for the default toolchain.

---

## 6. Toolchain pins (local `make pr` / pre-commit)

SSOT: [`requirements.txt`](requirements.txt) + `uv.lock`. Keep
`pyproject.toml` `[project.optional-dependencies] dev` and
`.pre-commit-config.yaml` ruff `rev` in lockstep.

Live authority in `requirements.txt`: ruff / mypy / pytest match
**l9-ci-core** `install-consumer-ci`. Other analysis tools follow l9-ci-sdk
when it pins them. Core owns gitleaks / bandit / pip-audit (sdk omits).

| Tool | Version | Install | Source |
|---|---|---|---|
| ruff | `0.16.1` | `make venv` | `requirements.txt`; pre-commit `rev: v0.16.1` |
| mypy | `2.3.0` | same | `requirements.txt` |
| pytest | `9.1.1` | same | `requirements.txt` |
| pytest-cov | `7.1.0` | same | `requirements.txt` |
| types-PyYAML | `6.0.12.20260724` | same | `requirements.txt` |
| bandit | `1.9.4` | same / `uvx` | `requirements.txt` |
| pip-audit | `2.10.1` | same / `uvx` | `requirements.txt` |
| gitleaks | `8.24.3` | `brew install gitleaks` | comment in `requirements.txt` |
| semgrep | `>=1.100.0,<2.0.0` | brew / pip / `uvx` | sdk SemgrepVersionPolicy |
| pre-commit | latest stable | pipx / pip / brew | framework only |
| uv | `>=0.8.0` | https://docs.astral.sh/uv/ | `[tool.uv] required-version` |

```bash
make -C "$HOME/.cursor-governance" venv
brew install gitleaks
```

**Not required for `make pr`:** `SEMGREP_APP_TOKEN` / `semgrep login`,
`SONAR_TOKEN`.

---

## 7. Graphiti

Graphiti memory is activated. C1 `graphiti-mcp` is pinned to
`zepai/knowledge-graph-mcp:1.0.2-graphiti-0.28.2-standalone` per
`ops/graphiti/docker-compose.yml`. Client tool names:
`add_memory`, `search_memory_facts`, `group_ids` (list).

Expect `"graphiti: healthy"` / a successful `tools/list`. If you see
`"MCP tools degraded"`, check the deployed image on C1
(`docker inspect graphiti-mcp-cursor --format '{{.Config.Image}}'` should say
`zepai/knowledge-graph-mcp`, not `zepai/graphiti`).

Health:

```bash
"$HOME/.cursor-governance/.venv/bin/python" \
  "$HOME/.cursor-governance/ops/graphiti/graphiti_memory_client.py" health
```

Residual `memory-bank/` trees are archival residue; wiring checks WARN if
present and PASS when absent. Agents must not recreate them.

On chat X-out (`sessionEnd`), archive user/assistant text + timestamps to S3
`l9-chat-transcripts-020125249784`
(`python -m ops.graphiti.hydration.archive_transcript` via the locked
interpreter). See `ops/scripts/RETIRED_export_chats_and_learning_processor.md`.

---

## 8. Secrets

**AWS name-inventory SSOT:** `ops/secrets/openclaw-igorbot.registry.yaml`
(`openclaw-igorbot/*`, `us-east-1`). `make secrets-sync` /
`make secrets-check REF='…'`. Skill `l9-aws-secrets`.

**Infisical (long-term values):** project **Cursor-Governance**
(`slug: cursor-governance`, env `prod`, path `/`). Inventory:
`ops/secrets/infisical-cursor-governance.yaml`. Hydrate from
`openclaw-igorbot/infisical-cursor-governance`. Re-port:
`"$HOME/.cursor-governance/.venv/bin/python" ops/secrets/port_aws_to_infisical.py`.

Secret **values** never in git/logs/receipts/chat. UI operator:
`ops/ui-operator/` / skill `l9-ui-operator` (explicit-only);
`make ui-operator-sync`.

**GitHub authority (`CANONICAL_LAW.md` §14):** resolve
`openclaw-igorbot/github#token` for `gh`/API work. Do **not** ask the human
to operate `github.com` UI when that PAT can complete the outcome. Do **not**
provision a second GitHub PAT in AWS while this ref works.

---

## 9. Source-of-truth files

- `CANONICAL_LAW.md` — symlink law, memory layer, anti-patterns (authoritative)
- `README.md` — directory structure and key-file index
- `ops/hooks/session_start_bootstrap.sh` — activation entry point (§2.1)
- `ops/scripts/resolve_governance_paths.sh` — path resolution (GitHub clone
  only, no Dropbox fallback)
- `ORG_INVARIANTS.yaml` — consumer mirror of `Quantum-L9/.github` `policies/ORG_INVARIANTS.yaml` at `ec3f5c6734530a3a90438a80827ebd8edd876734`; this repository does not author organization policy
- `ops/autonomy/surface_profile.yaml` — autonomy / L4 / campaign / overlap
- [`requirements.txt`](requirements.txt) — toolchain pins
- `ARCHITECTURE.md` — this-repo map (index; does not outrank this file or `CANONICAL_LAW.md`)
- `INVARIANTS.md` — this-repo invariant index (organization policy is authored in `Quantum-L9/.github`; `ORG_INVARIANTS.yaml` is the local consumer mirror)

Agents must keep code and these docs aligned — see `TODO.md` for known drift
not yet reconciled.

---

## 10. Symlink law (summary — `CANONICAL_LAW.md` §1–3 is authoritative)

| Workspace path | Target |
|---|---|
| `.cursor-commands` | `~/.cursor-governance/` (consumers only; SSOT must not self-alias) |
| `.cursor/governance/CANONICAL_LAW.md` | file symlink to the law file only |
| `.cursor/governance/` | local directory, **never** a symlink to the governance root |
| `.cursor/plans` | `~/.cursor/plans` |
| `~/.cursor/plugins/local/l9-governance` | governance root (plugin discovery) |

Do **not** create `~/.cursor/{skills,commands,rules}` whole-directory
symlinks — `setup_workspace_symlinks.sh` removes those pre-4.0.0 artifacts.
Cursor discovers `rules/`, `skills/`, `commands/` under the plugin root.

Forbidden: a second governance tree in any repo, `.cursor/commands` or
`.cursor/skills` duplicating `.cursor-commands/*`, hard-reset/force-push of
this clone.

**Cursor-primary ownership (`CANONICAL_LAW.md` §2.1):** build shared capability
in Cursor-primary / `ops/` first; wrap outward for Claude Code and other
adapters. Never implement a shared brain under an adapter tree and have
Cursor import it.

---

## 11. Workspace kinds

`ops/scripts/lib/workspace_kind.sh`: `ssot` | `ssot_checkout` | `consumer`
(identity files, not a `$HOME/.l9/gov-worktrees/` prefix).

1. `ssot` = live `$HOME/.cursor-governance`. No `.cursor-commands` self-alias.
2. `ssot_checkout` = worktree or second clone of this repo. `make pr` /
   `symlinks-check` must not require consumer IDE wiring.
3. `consumer` = every other governed repo. Unchanged.

Do not “fix” a gov worktree by running `setup_workspace_symlinks.sh` just
to pass `make pr`.

---

## 12. Change policy

### 12.1 Allowed

Bug fixes, dangling-reference repair, test/doc additions, new skills via
`l9-skill-compiler` → `l9-wire-into-repo`.

### 12.2 High-risk — extreme care

Changes to `CANONICAL_LAW.md`, `resolve_governance_paths.sh`,
`backup_to_github.sh`, `ops/hooks/session_start_bootstrap.sh`, or anything in
`ops/scripts/_archived/` (archived = intentionally retired, not missing —
verify the archival rationale in git history before restoring anything).

`pyproject.toml` is a **protected file** (`ORG_INVARIANTS.yaml`
`protected_paths` + CODEOWNERS): **append only — never overwrite existing
keys or lines.** Put additive pytest collection controls in root
`conftest.py` instead of rewriting `[tool.pytest.ini_options] addopts`.

### 12.3 Forbidden

- Reintroducing Dropbox as an SSOT fallback in any resolver script
- Owning shared cross-surface capability under a dependent adapter and wrapping
  Cursor to consume it (violates `CANONICAL_LAW.md` §2.1)
- Restoring archived pre-Graphiti daemons without confirming they're not
  superseded (`git log` the archiving commit first)
- A new YAML/manual “protocol” file duplicating the `.sh` hook’s job

Before restoring anything from `ops/scripts/_archived/`, run
`git log --oneline -- ops/scripts/_archived/<file>` and read the archiving
commit. Prefer fixing the stale checker over restoring the retired artifact.

### 12.4 KERNEL pack landing branch

Do **not** ask whether to land a KERNEL pack, PE overlay, or similar governed
architecture change on the current feature branch vs a new branch. Default:
new branch from `origin/main` (ff-only tip); do not mix unrelated WIP. Rule:
`rules/46-kernel-pack-new-branch.mdc`.

---

<!-- PROGRAM_EXECUTION_ADAPTER_LAYER_V1:AGENTS -->

## 13. Program Execution adapter layer

The reusable subsystem lives at `environment/program-execution/`. Do not copy
its core schemas, root `autonomy/`, the Claude bounded-autonomy scheduler,
the agent registry, or the Graphiti client into an adapter.

Program Execution tasks use the Program Execution Controller lease as the
sole authoritative work claim. They must not acquire a competing Graphiti
task claim. A Graphiti projection is observability only.

```bash
make program-execution-core-validate
make program-execution-adapters
make program-execution-conformance
make program-execution-probe
make pr
```

---

<!-- ROOT_FILE_APPEND_ONLY_PROTECTION_V1 -->

## 14. Repository-root files are append-only

Every file at the repository root is protected. Incoming changes may **add**
content freely, but may **not delete or overwrite** existing content in a
protected root file without both:

1. an `ALLOW-ROOT-DELETION: <path> — <reason with proof of necessity>` line
   in a commit message, and
2. CODEOWNERS approval from the repository owner.

Authoritative list: `ops/config/root-file-protection.json`.

- **additive_only** — deletions/overwrites fail the gate without the marker
- **managed** — edited freely with owner review; no marker
- **regenerable** — rewritten wholesale by tooling

A new root file must be registered with a tier. Enforcement:
`.github/workflows/root-file-protection.yml` →
`ops/scripts/validate_root_file_protection.py`. Removing or weakening the
gate is itself a protected-path change (`ORG_INVARIANTS.yaml`
`protected_paths`).

This file is `additive_only`. A whole-file fold (this revision) is authorized
only when the commit includes `ALLOW-ROOT-DELETION: AGENTS.md — …`.

<!-- PROTECTED_ROOT_PR_TEMPLATE_V1 -->

PRs that touch any `additive_only` root file (`Makefile`, `AGENTS.md`,
`CANONICAL_LAW.md`, `pyproject.toml`, `requirements.txt`, `conftest.py`,
`.pre-commit-config.yaml`, `.gitleaks.toml`, `.mcp.json`, `CODEOWNERS`,
`LICENSE`, `SECURITY.md`, `ORG_INVARIANTS.yaml`) **MUST** use
`.github/PULL_REQUEST_TEMPLATE/protected-root.md`. The body must contain the
stamp `<!-- L9_PROTECTED_ROOT_PR -->`. `make pr` injects that template.
The Root-file append-only gate fails CI without the stamp. Prefer
append-only so `ALLOW-ROOT-DELETION` is unnecessary; a rewrite still needs
that marker in a commit message.

Review threads (GitHub Code Quality, Copilot, Codex, humans) stay in scope
for `/l9-pr-remediation`. Inspect each proposed fix against current source
and apply it when justified. A finding whose **only** path is under `WIP/**`
cannot fail CI and is not a merge-blocking code defect.

---

## 15. WIP corpus on main

`WIP/` is a **dated tracked corpus on `main`**. Prefer `WIP/<M-D-YY>/<topic>/`.
Named series (`WIP/CG/`) stay and are inventoried.

Agents **may** read/write WIP for hygiene, filing loose root notes, and
high-evidence prune (`make wip-hygiene` / `ops/scripts/wip_corpus.py`).
Auto-prune only when a WIP file’s sha256 matches a tracked **non-WIP** path,
or inventory has an explicit `landed:` marker. Receipts:
`WIP/_receipts/`.

Do **not** park WIP under `/tmp` or `.l9/scratch-hold/`. Stage with pathspecs
only (rule 49). `WIP/Legal Defense/` and credential globs stay untracked.
`TODO.md` remains the agent task queue. `l9-git-work-preserve` inventories
git refs/stashes and never auto-deletes branches.

---

## 16. SessionStart Plan audit

Bootstrap `additional_context` includes `### Plan audit`, produced by
`skills/l9-plan-audit/scripts/audit_plans.py` (fail-open, ~2s budget).
Scans machine-global Cursor plans for **unbuilt** plans with mtime in the
last **7 days**. Findings are **display-only** — do not auto-Build.
On-demand: `/plan-audit`.

---

## 17. Stack-safe merge + automatic hygiene

Local residue is cleaned at `sessionEnd` by `ops/scripts/repo_hygiene.py`
(see `ops/scripts/REPO_HYGIENE.md`). Spent branches, spent worktrees, and
stale stashes go without being asked; every delete is preceded by a
`refs/l9/preserved/` ref. Dirty worktrees and untracked files are never
touched, only reported. Do not ask the human whether there are untracked
files — run the report.

A branch name is never reused after its PR merges
(`reused_after_merge` — hygiene refuses to delete it).

---

## 18. pre-commit “files were modified by this hook”

That message names a **window**, not a writer. `symlinks-check` has the
widest window and is repo-read-only. Do **not** audit the named hook first:

```bash
bash ops/scripts/attribute_tree_writers.sh "$(pwd)" <status-before> <precommit-log>
cat .l9/pr/gate-dirtiness.json
```

`make pr` separates a real `- exit code:` FAIL from a modified tree
(classify → attribute → quiesce → retry once). Every hook is
`read_only` or `writer` in `ops/config/precommit-hook-contract.json`.
Automated writers serialize behind `ops/scripts/lib/repo_write_lock.sh`.
Background: `learning/failures/precommit-hook-attribution.md`.

---

## 19. Guidance for AI coding agents

- Before restoring anything from `ops/scripts/_archived/`, read the
  archiving commit. “Nothing references it” is not sufficient to restore
  or to delete permanently.
- Prefer fixing the stale artifact over restoring the retired one.
- Never hand-edit files in a way that assumes a different sync model than
  ff-only pull + rebase-and-abort push.
- If `install_ide_profile` dirties only the generated formatter block,
  restore `AGENTS.md` from HEAD unless `environment/ide/policy.json` changed.

---

## 20. Final principle

This repo is the governance boundary for every L9/Quantum-L9 coding workspace.
Activation must stay boring and automatic — one hook, one clone, one symlink
per consumer repo. Optimize for that staying true; do not add a second
activation path, however convenient it seems in the moment.

<!-- BEGIN L9 FORMATTER OWNERSHIP (generated — do not edit) -->

## Formatter ownership

Workspace class: `biome_default` — Default for every governed workspace: Biome owns JS/TS/JSON, VS Code JSON language features owns JSONC (the Biome extension cannot format jsonc), Ruff owns Python, Prettier owns Markdown (format-on-save off so governance docs do not churn).

Exactly one formatter owns each language. Do not reformat a file with a tool other than its owner, and do not add config for a competing formatter: the result is a diff that churns on every save.

| Languages | Owner | Note |
|---|---|---|
| `javascript`, `javascriptreact`, `typescript`, `typescriptreact`, `json` | **biome** | bound by the governed IDE profile |
| `jsonc` | **vscode-json** | bound by the governed IDE profile |
| `python` | **ruff** | bound by the governed IDE profile |
| `markdown` | **prettier** | bound by the governed IDE profile |

Generated from `environment/ide/policy.json` in the governance clone by `ops/scripts/adapters/agentdocs.sh`. Edit the policy, not this block.

<!-- END L9 FORMATTER OWNERSHIP -->

<!-- CURSOR_PLANS_REPO_STORE_V1 -->
## Cursor plans store (2026-08-20) — supersedes “not governance SSOT” plans wording

Authoritative corrections (do not treat older “convenience / not SSOT” bullets
as the live store):

1. Machine-global Cursor plans are tracked at `docs/plans/` in this repository.
2. `~/.cursor/plans` is a symlink to that directory. Workspace `.cursor/plans`
   still points at `~/.cursor/plans` and therefore writes into `docs/plans/`.
3. First-run stamp: `$HOME/.cursor/l9-plans-store` (one absolute path). Prefer
   the `ssot` / `ssot_checkout` you ran setup from so an `activate_fresh` swap
   of `$HOME/.cursor-governance` cannot drop uncommitted plans.
4. Do not `mkdir -p ~/.cursor/plans` as a real directory. Use
   `ops/scripts/lib/cursor_plans_store.sh` → `ensure_machine_cursor_plans_store`.

<!-- MAKE_PR_CASE_INSENSITIVE_V1 -->
## `make pr` capitalization (2026-08-20)

`make pr` / `make PR` / `make Pr` / `make pR` all run the same gate.

<!-- PRECOMMIT_REPO_OWNS_RUFF_V1 -->
## `make precommit-repo` before `make pr` (2026-08-21)

After every local commit, run `make precommit-repo` (changed-file hooks +
locked `ruff check` / `ruff format --check`). If hooks rewrite files, commit
the rewrite and re-run. Do not auto-stage. Then `PR_REMEDIATE=0 make pr`.

`make pr-check` still runs pytest, wiring, and `run_pr_security.sh`. It does
**not** run a second ruff pass. There is no git commit hook — do not run
`pre-commit install`. Local autofix is `precommit-repo`. `.github/workflows/lint-autofix.yml`
is a post-merge janitor on `main` only.

<!-- L9_PLAN_SIMPLE_V1 -->
## Two plan skills (2026-08-21)

Ordinary Cursor Plan mode / Build uses **`l9-plan-simple`** (`/l9-plan-simple`).
It fills the same first-class template
(`environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md`)
and executes with the **Build** button on the current checkout. It does **not**
run `make campaign`, admit a Program Lock, or write `Lock: origin/main = <sha>`.

**`l9-plan`** (`/l9-plan`) stays the PE/campaign planner: same template **and**
the Program Execution execute path. Use it only when the user asks for
`/l9-plan`, `make campaign`, Program Lock, or PE+autonomy.

<!-- PR_GATE_VELOCITY_V1 -->
## PR-gate velocity vs `make pr-full` (2026-08-22)

`make pr` / `make pr-check` is the **velocity path**: changed-file pre-commit
hooks (filename + ruff) plus the landed scoped pytest selector
(`select_pr_pytest_paths.py` / `run_python_test_suites.py --changed-file`).
Corpus hooks (`repo-hygiene`, `legacy-doctrine-residue`, `rules-check`,
`skills-check`), residue / contract-surface / git-denial always-run, and the
full pytest catalog belong to `make pr-full` / `make precommit`
(nightly-adjacent).

Makefile `push` is `precommit-repo backup` (changed files), not `--all-files`.
sessionEnd (`backup_to_github.sh`) is unchanged and is not this path.

capability-contract runs on `make pr` only when the change set matches
`^(ops/secrets/|environment/agents/)`. Workflow pins run only when
`.github/workflows/` or `ops/scripts/validate_workflow_action_pins.py`
changed.

<!-- PLAN_KERNEL_AUTO_PASS_V1 -->
## Plan kernel pass (2026-08-21)

Hooks plus a hashed receipt force Improve then Validate & Repair on **one**
Cursor `.plan.md` in the machine plans store (`realpath($HOME/.cursor/plans)`).

1. `postToolUse` writes `$WS/.l9/plan/kernel-pass-required.json` when a store
   `.plan.md` fails `skills/l9-plan/scripts/validate_plan_kernel_receipt.py`.
2. `beforeSubmitPrompt` (existing skill router) prepends the inject block.
3. `beforeShellExecution` denies `make campaign` / `run_campaign.py` when that
   latch or an argv `.plan.md` still FAILs. `pec.py` and `make pr-check` stay
   allowed.
4. SessionStart plan audit may flag `kernel_unfired` (display-only).
5. Canonical sha is SHA-256 of the file after every `body_sha256` scalar is
   replaced with 64 zeros. Empty `deltas` is FAIL. Do not create a second plan.

<!-- ROOT_DOC_AUTHORITY_MAP_V1 -->
## Root-doc authority map (2026-08-21)

Do **not** fold this file into a thin pointer. `AGENTS.md` remains the
operating-instruction SSOT. This section is additive only.

| File | Role |
|---|---|
| `CLAUDE.md` | Load pointer — authority chain only; no doctrine dump |
| `AGENTS.md` | Operating-instruction SSOT (this file). Additive-only. Do not fold. |
| `README.md` | Index pointing at `CANONICAL_LAW.md` and this file |
| `CANONICAL_LAW.md` | Constitution. Not edited by the root-docs skill. |
| `skills/l9-*` | Task procedures. Cite kernels by path; do not wrap kernels. |

When refreshing root docs, use skill `l9-update-agent-docs`. That skill **reads**
`kernels/Recursive Alignment.md` for the audit and must not embed or compress
the kernel. Do not invent root `ARCHITECTURE.md` or `INVARIANTS.md`. Generated
formatter-ownership blocks are companions owned by `environment/ide/policy.json`.

<!-- ROOT_DOC_VR_REPAIR_V1 -->
## Root-doc repair citation (2026-08-21)

When `l9-update-agent-docs` repairs a confirmed pointer defect, it **reads**
`kernels/Validate & Repair.md` by path. It must not embed or compress that
kernel. Repairs stay the smallest source-aligned edit; report only validation
that ran (Passed / Failed / Skipped / Unknown / NotApplicable).

<!-- L9_FF_REPO_SYNC_V1 -->
## `/ff` in-place catch-up (2026-08-22)

Catch a named Cursor-Governance clone up to `origin/main` **in place** via
`/ff` or `make ff` (`skills/l9-repo-sync/scripts/ff.sh`). Unique commits,
dirty tracked bytes, and untracked copies that main now tracks are **parked**
(never deleted). `.venv` stays. Do not run `governance_activate_fresh.sh` as
sync. `make sync` remains `governance_sync.sh` and is not `/ff`.

<!-- L9_SSOT_MACHINE_LOCAL_KEEP_V1 -->
## Machine-local keep across `/ff` and sessionStart (2026-08-26)

`/ff` and `governance_activate_fresh.sh` (sessionStart / `/start-session`)
must not clobber `.venv`, `.env.local`, `env.local`, `.env.*.local`, or
`.claude/settings.local.json`. A shallow-clone swap carries those paths
from the bak onto the new live tree before bak prune. `/ff` parks and
restores the same keep-list around `reset --keep` / checkout. Values are
never printed. Lib: `ops/scripts/lib/ssot_machine_local_keep.sh`.

<!-- L9_CURSOR_AUTO_COMMIT_V1 -->
## Cursor local commits (2026-08-22)

Agents **must** scoped-commit work they authored this session without asking.
Ask only before push / `make pr` / other remote mutation. Rule:
`rules/99-no-auto-commit.mdc`.

<!-- L9_CURSOR_COMMIT_BEFORE_STOP_V1 -->
## Commit before you stop (2026-08-27)

`99-no-auto-commit.mdc` is **always on**. The filename means **do not auto-push**,
not leave the tree dirty. After each authored chunk, scoped-commit on **this**
branch (pathspecs; rule 49). Before you tell the user coding work is done,
`git status` must show **no unique dirty files you authored**. Asking “should I
commit?” is a rule failure. Cursor User Rules that say “only commit when asked”
are overruled here for authored work. Push / `make pr` stay ask-first.

Correction (operator, 2026-12-29), superseding "Push / `make pr` stay ask-first" here and
"Ask only before push / `make pr` / other remote mutation" above: finished work goes out
through `make pr` without a question. L4 binds a release to one clean tree, so each pull
request has its own worktree and branch (`rules/99-no-auto-commit.mdc` MUST 4). Pushes to a
default or protected branch, force-pushes, merges, releases and deploys are unchanged.

<!-- L9_AUDIT_PLANS_V1 -->
## Plans-store audit slash (2026-08-23)

On-demand shelf audit/organize is **`/l9-audit-plans`**
(`commands/l9-audit-plans.md`). Root stays current unbuilt only;
`partially-built/`, `built/`, `backlog/`, and `archive/superseded/` hold the
rest. `/plan-audit` is a compatibility alias of that command.

Skill **`l9-plan-audit`** is still the sessionStart 7-day live-queue scanner
(§16). It does not move files. Do not treat it as `/l9-audit-plans`.

<!-- L9_PIPELINE_AUDIT_V1 -->
## `/l9-pipeline-audit` (2026-08-28)

`/plan-audit` is a compatibility alias of **`/l9-pipeline-audit`**
(`commands/l9-pipeline-audit.md`). That command classifies Cursor plans,
`WIP/`, and `environment/program-execution/campaigns/` with the same
component verdicts, then harvests through skill `l9-intelligence-harvest`.
Compiled packets emit as a new plan, `WIP/<M-D-YY>/<concern>/`, or a
campaign `HARVEST_INTENT.md`. Execute via `/gmp`. Do not `make campaign`.
`/l9-audit-plans` remains the plans-store shelf organizer. SessionStart
`l9-plan-audit` is unchanged (plans-only, display-only).

<!-- L9_SESSION_PIPELINE_AUDIT_V1 -->
## SessionStart pipeline audit (2026-08-28)

§16 heading `### Plan audit` is unchanged. The producer is now
`skills/l9-pipeline-audit/scripts/audit_pipeline.py --format session-start`
(`~4s` fail-open). The plans store is the tracked `docs/plans/` directory
reached by `.cursor/plans` → `~/.cursor/plans`. The same scan covers
`WIP/` (skip Legal Defense and secret globs) and
`environment/program-execution/campaigns/*/CAMPAIGN_SOURCE.yaml`
(gov-root fallback on consumers).

SessionStart may archive spent root plans (`built/` or `archive/superseded/`)
and inventory-`landed` WIP (`WIP/_archived/`), cap 8, skip when the
repo-write lock is held. Mixed harvestable donors stay. Campaign sources
are never moved. Do not auto-Build. Do not auto-harvest.

The report lists pending counts and exactly three next executions in order:
compiled packets first (`/gmp`), then README live-queue names, then live
campaigns, then other unbuilt plans. `possible-landed` WIP is leftover, not
an execute slot.

`l9-plan-audit` remains the plans-surface scanner called by that CLI.
`/l9-pipeline-audit` remains the on-demand harvest slash.

<!-- FF_SHELF_WIP_PLANS_V1 -->
## `/ff` shelves leftover WIP and plans (2026-08-28)

After `skills/l9-repo-sync/scripts/ff.sh` succeeds, leftover **untracked**
`WIP/` and `docs/plans/` are shelved onto a sibling branch
(`feat/ff-shelf-<stamp>`, pathspecs only). `ff.sh` stays push-off.
Untracked bytes must be **copied** into the new worktree — a fresh checkout
does not have them. L4 state is workspace-local, so `begin` /
`record-kernels` / `authorize-release` run in that worktree before publish.
Publishing is **ask-first**: `/ff` catches a clone up, it does not authorize
`PR_REMEDIATE=0 make pr`. Skip paths an open `feat/ff-shelf-*` PR already
carries so repeat runs do not re-shelve the same bytes.
Secret globs and `WIP/Legal Defense/` stay out. Dirty-preserve refs stay
until `l9-git-work-preserve` triage + prune-policy.


<!-- FF_CLOSE_PUBLISH_LOOP_V1 -->
## `/ff` closes the shelf publish loop (2026-08-29)

Supersedes the "Publishing is ask-first" sentence in `FF_SHELF_WIP_PLANS_V1` only.

- When `/ff` shelves untracked WIP/plans/campaigns, the caller **must** finish:
  scoped commit → `l4_local.py authorize-release` →
  `PR_STACK=auto PR_REMEDIATE=0 make pr` in the shelf worktree unless
  `FF_SHELF_PUBLISH=0`.
- After publish (or when the shelf list is empty), run
  `bash ops/scripts/run_ff_post_shelf.sh "<clone>"` then
  `ops/scripts/verify_worktree_clean.py --workspace "<clone>"`.
- Claude Code / plan execution on a clean baseline: verify exit 0, then
  `agent_worktree_start.sh` when an isolated tree is required.
- `ff.sh` stays push-off; publish remains in the slash caller, not inside
  `ff.sh`.

<!-- L9_PR_REMEDIATE_SPEED_V1 -->
## `/l9-pr-remediation` publish is not `make pr` (2026-08-28)

§3.2 merge authority is unchanged: invoking **`/l9-pr-remediation` (Converge)**
**is** merge authorization for all open PRs. Campaigns and `make pr` stay
no-merge.

Remediator **publish** is a different path from the ceremony:

- Local verify is `PR_BASE=origin/main make precommit-repo` (changed-file
  hooks plus locked ruff). No pytest. No conformance. CI owns those.
- Publish is `git push` of the already-open PR branch. Pathspecs only.
- Do not run `make pr` or `make pr-check` from this skill.
- Do not poll CI after push. Continue the next independent PR, then
  MERGE_TRAIN. If merge is blocked by required checks, record the blocker
  and finish.

`make pr` / `make pr-check` remain the campaign / feature ceremony. This
section does not rewrite §4.

<!-- L9_GENERATED_SNAPSHOT_SCOPE_V1 -->
## Generated snapshot scope (2026-08-28)

`pull_request` `governance-self-check` uses `sync_generated_artifacts.py
--changed-file` (add `--pe-manifest` only when a path starts with
`environment/program-execution/`). `push` to `main` keeps
`--force --pe-manifest --check`. lint-autofix is the only generated janitor
(cleanup PR; never push to protected `main`).

`stack_safe_merge.py` keeps a parent ref while an open child still bases on
it. After the last child retargets or lands, the parent ref may be deleted.

Doctrine clause owners — later PRs **append a named fragment**. They do not
rewrite `ops/autonomy/surface_profile.yaml` `session_start_block` or the
whole `ops/scripts/run_pr_gate.sh`:

- remediator publish: `skills/l9-pr-remediation` + this file `L9_PR_REMEDIATE_SPEED_V1`
- unscoped pytest deny: `ops/scripts/run_pr_gate.sh`
- kernel hook: `ops/hooks/plan-kernel-gate.py`

<!-- L9_CEREMONY_STACK_AND_HEAL_V1 -->
## Ceremony stack-tip and generated heal (2026-08-28)

`PR_STACK=auto` resolves the unique open-PR chain tip at **precommit-repo /
pr-preflight / pr-check start**, not only after the gate in
`open_pr_after_gate.sh`. Empty `PR_STACK=` keeps `PR_BASE` (usually
`origin/main`). Sibling chains still fail closed. Missing `gh` keeps
`origin/main` with a WARN (fail-open telemetry). An explicit `PR_BASE` other
than `origin/main` / `main` is never rewritten. `open_pr_after_gate.sh` reuses
the stack-base receipt so the opened PR targets the same parent the gate used.

`sync_generated_artifacts.py` and `claude_projection.py` (no `--check`) run in
the **serialized writer** wave. Tracked dirt after that heal is "commit the
rewrite, then re-run" — same as ruff. Reader-wave yaml / projection `--check`
do not share a wall-clock window with that writer.
Reader `files were modified` with no hook exit code is classified (generated
WARN / window-only continue), not a hard Error 1.

Cherry-pick / rebase of `merge=l9-generated` paths still keep ours; the writer
heal regenerates from live sources. Do not publish until that regen is
committed.

<!-- FF_SWITCH_TO_MAIN_V1 -->
## `/ff` switches to `main` (2026-08-28)

`skills/l9-repo-sync/scripts/ff.sh` step 0: if HEAD is not `main`, park dirty
tracked and untracked paths that `origin/main` already tracks, then `git switch`
to `main`. Agents must not `git switch` themselves. The feature branch ref
stays. Unique feature commits are not `l9/ff-preserve-*`. Identity after
catch-up is same gitdir and HEAD on `main`.

<!-- FF_CORPUS_KERNELS_V1 -->
## `/ff` owns WIP / plans / campaign kernels (2026-08-28)

Leftover untracked `WIP/`, `docs/plans/`, and
`environment/program-execution/campaigns/` get Improve, then Recursive
Alignment, then Validate & Repair **before** commit and **before**
`.pre-commit-config.yaml` hooks. Shelved `*.plan.md` write `kernel_pass` with
those three blocks in `ran_at` order.

`ops/autonomy/kernel_gate.py` skips those prefixes. A corpus-only changeset
skips the tree latch too. L4 on the shelf worktree is `begin` then
`authorize-release` only — not `record-kernels`. Mid-session plan inject does
not apply those kernels; `/ff` is the apply site. This fragment supersedes
the `record-kernels` sentence in `FF_SHELF_WIP_PLANS_V1`.

<!-- CURSOR_SESSIONSTART_NO_CLAUDE_CLOUD_V1 -->
## Cursor SessionStart does not score Claude cloud (2026-08-29)

`ops/hooks/session_start_bootstrap.sh` does not run `claude_projection.py`.
Claude Code SessionStart (`session_start_claude_governance.sh`) is a no-op
unless a Claude runtime marker is set (`CLAUDE_CODE_REMOTE=true`,
`CLAUDECODE`, `CLAUDE_CODE_ENTRYPOINT`, or `CLAUDE_CODE_SESSION_ID`).
`.governance-build-lock` is local-only (gitignored); presence still skips
backup. This fragment supersedes §2.1 step 2 (Claude projection from Cursor
SessionStart) and the older “keep `.governance-build-lock` tracked” housekeeping
decision.

<!-- CURSOR_KERNEL_LATCH_ADAPTER_ONLY_V1 -->
## Tree kernels are Claude Code ceremony, not Cursor (2026-08-29)

`ops/autonomy/kernel_gate.py` on `make precommit-repo` fires only when
`L9_GOVERNANCE_SURFACE` is `claude-code` / `codex` / `gemini` / `manus`, or a
Claude runtime marker is set. Cursor (`CURSOR_AGENT`, surface `cursor`, or
unset) skips the latch. Cursor still scoped-commits after `make precommit-repo`
(hooks + ruff) without a kernel receipt. `/ff` corpus kernels are unchanged.

<!-- CAPABILITY_BROKER_RETIRED_V1 -->
## Capability broker retired (2026-08-29)

The capability broker never shipped. Session bootstrap does not probe it.
Adapter MCP templates use `${GRAPHITI_MCP_URL}`. Cursor `master.mcp.json`
does not route GitHub/Context7/Semgrep/GitGuardian through the broker.
`make capability-check` / `broker-serve` print RETIRED and exit 0 unless
`L9_BROKER_FORCE=1`. Cursor Graphiti is the local CLI / tunnel. Do not paste
secrets to “fix” a retired plane. See `ops/secrets/RETIRED.md`.

<!-- MAKE_381_PR_STACK_EXPORT_V1 -->
## `make precommit-repo` on Apple GNU Make 3.81 (2026-08-29)

macOS `/usr/bin/make` is GNU Make 3.81. `precommit-repo: export PR_STACK = $(PR_STACK)` is a recursive self-definition on 3.81 (Make 4.x snapshots that form). The live line is `export PR_STACK := $(PR_STACK)` so default `auto` and `PR_STACK=` opt-out reach `run_pr_precommit.sh`. Do not restore the `=` flavor. Homebrew `gmake` is not required.

<!-- TESTS_ONCE_MAKE_PR_V1 -->
## Finished work → scoped commit → `make pr` (2026-08-29)

This fragment supersedes the “after every local commit, run `make precommit-repo` then `make pr`” sentence in `PRECOMMIT_REPO_OWNS_RUFF_V1`. That paragraph stays on disk (additive_only). Do not fold it.

- After finished work: scoped-commit (pathspecs; rule 49), then **`make pr`**. The gate already runs writers (kernel + eof/whitespace + locked ruff) once.
- `make precommit-repo` is **optional local autofix** when you want the rewrite before publish. It is **not** a prerequisite of `make pr`. Do not add it as a Make prereq of `pr-check` / `pr`.
- Receipt skip already prevents a second pytest on an unchanged tree. Do not run a second full gate on an unchanged tree.
- Do not flip `PR_REMEDIATE`. Campaign and L4 authorize-release publish stay `PR_REMEDIATE=0 make pr`.

<!-- ONE_FINISH_MAKE_PR_V1 -->
## One finish path (2026-08-29)

This fragment supersedes Cursor “STOP after `make precommit-repo`” sentences
in Profile `session_start_block` / `llm_rules_override` (live text is rewritten
in `ops/autonomy/surface_profile.yaml`). Historical paragraphs stay on disk
where `additive_only`. It also supersedes the Cursor “scoped-commits after
`make precommit-repo`” sentence in `CURSOR_KERNEL_LATCH_ADAPTER_ONLY_V1`.

- All surfaces (Cursor, Claude Code desktop, Claude Code Mobile): finished
  work → scoped-commit → `l4_local.py authorize-release` →
  `PR_REMEDIATE=0 make pr` / `l9 pr`.
- Do not run `make precommit-repo` then `make pr`. Receipt skip is not a
  second ceremony.
- Tree kernels: Cursor skips the tree latch (`kernel_gate.py`). Desktop and
  Mobile still fire them on `make pr`. Plan-kernel and `/ff` corpus kernels
  are unchanged.
- Combined `beforeShellExecution` is Cursor-only. Claude uses PreToolUse
  (`local_execution_gate_wrap.py`). Do not copy the hook cut.

<!-- FF_PAIR_FLAGS_V1 -->
## `/ff` pairs this clone + SSOT (2026-08-29)

This fragment supersedes “name the clone (`ssot` vs `workspace`)” and
“stop until they name one” in `l9-repo-sync` clone-map / compact workflow
history. Those sentences stay on disk only where already rewritten.

- In this repo, bare **`/ff`** / `make ff` is **one** `ff.sh` that fast-forwards
  **this checkout and** `$HOME/.cursor-governance` **in parallel**.
- **`/ff --clone`** / `make ff-clone` = working copy only.
- **`/ff --ssot`** / `make ff-ssot` = SSOT only.
- Use the flags from other repos. Do not diagnose. Do not sequential-ff.

<!-- FF_SHELF_SCRIPT_V1 -->
## `/ff` shelf mutate is `ff_shelf.py` (2026-09-05)

This fragment supersedes the agent-improvised rsync/`git add` recipes in
`FF_SHELF_WIP_PLANS_V1` / `FF_CLOSE_PUBLISH_LOOP_V1` only. Those paragraphs
stay on disk (additive_only). Do not fold them.

- After `ff.sh` succeeds, leftover **untracked** `WIP/`, `docs/plans/`, and
  `environment/program-execution/campaigns/` are shelved by
  `skills/l9-repo-sync/scripts/ff_shelf.py`.
- The path list is `$CLONE/.l9/ff-shelf-untracked.txt`. `rsync --files-from`
  that file. No process substitution. No `/tmp` files-from.
- `git add --pathspec-from-file` is a separate command from `git commit`.
- Append an existing same-author `feat/ff-shelf-*` PR; do not cut a second stamp.
- Corpus kernels still apply; `kernel_pass` YAML only on `*.plan.md`.
- L4 is `begin` + `authorize-release` (not `record-kernels`).
- Shelf publish is `PR_STACK=auto PR_REMEDIATE=0 make pr` unless
  `FF_SHELF_PUBLISH=0`. `ff.sh` stays push-off.
- Then `run_ff_post_shelf.sh` and locked-interpreter `verify_worktree_clean.py`.

<!-- FF_SHELF_CORPUS_REMAINDER_V1 -->
## `/ff` shelf also owns the task-queue file and dirty-tracked corpus (2026-09-05)

This fragment supersedes only the untracked-only corpus sentence in
`FF_SHELF_SCRIPT_V1`. That paragraph stays on disk (additive_only). Do not
fold it.

- `ff_shelf.py` also shelves leftover **untracked** `TODO.md` and leftover
  **dirty-tracked** files under `TODO.md`, `WIP/`, `docs/plans/`, and
  `environment/program-execution/campaigns/`.
- The path list is still `$CLONE/.l9/ff-shelf-untracked.txt`.
- Secret globs and `WIP/Legal Defense/` stay out. `ff.sh` stays push-off.

<!-- L9_ISSUE_REMEDIATE_AUTOMATION_V1 -->
## `/issues` remediator (2026-08-29)

Remediator slashes **`/issues`** and **`/l9-issue-remediation`** are Converge
by default. `/issues diagnose` (or “what’s blocking?”) is the auditor: inventory
plus already-resolved close only. Diagnose never starts `/l9-pr-remediation`.

Converge drains all automatable clusters, highest leverage first. Land each
fix on the matching open PR, else a new stacked PR on the newest
(`PR_STACK=auto`). Close when `status=fixed` (`close_resolved_issue.py`) so
the issue does not stay OPEN.

**`/l9-pr-remediation` runs only after bound-target `open_issues=0`.** Zero
means zero. Leftover HUMAN/EXTERNAL OPEN issues are `BLOCKED_OPEN_ISSUES` —
do not weaken to an automatable subset. The issue skill never `gh pr merge`.

<!-- L9_ISSUE_CLOSE_NOW_V1 -->
## Issue close-now (2026-08-30)

This fragment supersedes only the timing of the close sentence in
`L9_ISSUE_REMEDIATE_AUTOMATION_V1`. That paragraph stays on disk
(additive_only). Live pack: `skills/l9-issue-remediation` v1.3.0.

- Close in the **same turn** as `already-fixed` / phantom / `status=fixed`.
- Do not report those verdicts and leave the GitHub issue OPEN.
- Do not wait for merge, `/l9-pr-remediation`, or a later session.
- A stale backup skill that says “Diagnose never close” is not authority.

<!-- L9_ISSUE_REMEDIATE_HANDOFF_V2 -->
## Issue remediation handoff and close evidence (2026-12-12)

This fragment supersedes only the zero-issue handoff sentence in
`L9_ISSUE_REMEDIATE_AUTOMATION_V1` and the close-on-open-PR timing implied by
`L9_ISSUE_CLOSE_NOW_V1`. Those paragraphs stay on disk (additive_only). Do not
fold them. Live pack: `skills/l9-issue-remediation` v1.4.0.

- `/l9-pr-remediation` may start for the PRs this issue run created without
  waiting for every HUMAN, EXTERNAL, or CI_PIPELINE issue to close. Report
  those leftovers. Do not close them to clear the gate.
- Diagnose never starts `/l9-pr-remediation`. A partial or errored inventory
  cannot look empty, CLEAN, or handoff-eligible.
- Close verified already-fixed, duplicate, superseded, and disproved defects
  in the same turn only when evidence names that issue and the owning
  revision contains the fix. Do not close because a fix is only on an open
  PR. A merged PR qualifies only when it is merged and names that issue. A
  commit qualifies only when it is on the default branch and addresses that
  issue. A nonempty string is not proof.
- Diagnose closes only when those evidence rules pass. It never commits,
  pushes, or chains PR remediation.

<!-- L9_ISSUE_REMEDIATE_CONVERGE_V3 -->
## Issue remediation classifies after verification and closes named repairs (2026-12-12)

This fragment supersedes only the keyword-only ownership implication and the
closing-keyword requirement for already-fixed evidence in
`L9_ISSUE_REMEDIATE_HANDOFF_V2`. Those paragraphs stay on disk (additive_only).
Do not fold them. Live pack: `skills/l9-issue-remediation` v1.5.0.

- After verification, a defect in source, tests, pins, or scripts whose fix
  does not require a workflow edit is CODEBASE and enters the mutation queue.
  A workflow path in the body stays location evidence unless the repair itself
  must edit `.github/workflows/**`. Standing registries and nightly trackers
  stay non-automatable.
- An already-fixed issue closes when a merged PR or default-branch commit
  names that issue and current-code confirmation bound to the current
  default-branch tip shows the defect is gone. `Fixes #n` remains the landing
  identity for a new fix PR. A nonempty string is not proof. An open PR is
  not closure.
- After verification, Converge closes or patches. A mutation run with
  automatable `exists` issues and no close, commit, or landed PR is incomplete.

<!-- L9_ISSUE_REMEDIATE_CONVERGE_V4 -->
## Issue remediation runs the shared-defect Converge runner (2026-12-13)

This fragment supersedes only the hand-assembled Converge steps and the
link-only cluster rule implied by `L9_ISSUE_REMEDIATE_CONVERGE_V3`. Those
paragraphs stay on disk (additive_only). Do not fold them. Live pack:
`skills/l9-issue-remediation` v1.6.0.

- Converge uses the pack whose `SKILL.md` version matches this contract.
  Until `1.6.0` is on `main`, the command names the execution checkout.
- After ingest with `--fetch-linked` and verification, run
  `scripts/converge_run.py`. Default mode writes the action plan and does
  not mutate GitHub. `--apply` may close only when the next action is close
  and evidence plus confirmation were supplied. `--apply` does not patch.
- Linked issues cluster only when they share one defect. A link alone does
  not union them. Each member keeps its owning repository.
- An already-fixed close requires observed facts, satisfied done criteria
  when a hold condition is named, and inspected paths that exist at the
  current tip. The close comment includes those facts.
- An automatable already-fixed issue whose next action is close and that
  was not closed is `INCOMPLETE_CONVERGE`.

<!-- L9_ISSUE_REMEDIATE_META_INJECTOR_LESSONS_V1 -->
## Issue remediation derives holds and binds verification (2026-12-13)

This fragment supersedes only the planned-namespace closeout and the
agent-supplied architecture flag implied by `L9_ISSUE_REMEDIATE_CONVERGE_V4`.
Those paragraphs stay on disk (additive_only). Do not fold them. Live pack:
`skills/l9-issue-remediation` v1.7.0.

- Converge uses the pack whose `SKILL.md` version matches this contract.
  Until `1.7.0` is on `main`, the command names the execution checkout.
  A loaded pack whose version is not `1.7.0` is refused.
- Ingest stores the full redacted body. Classification, candidate extraction,
  standing-surface detection, hold derivation, and finding-unit split read
  that body when present.
- A verification record binds the issue, the inspected tip SHA, nonempty
  observed facts, and inspected paths that exist at that tip. An unbound
  record does not authorize patch, close, or hold derivation.
- Architecture holds and contract holds are derived from verified evidence.
  An agent architecture flag cannot create a hold. Architecture holds return
  `ask_human`. Contract holds return `leave_contract`. Both stay
  non-automatable.
- An issue that names independent defects splits into finding units. The
  parent stays open until every unit is resolved, held, or left as a
  contract hold.
- A mutation Converge checks completeness unless `--dry-run` is explicit or
  the intent is diagnose.
- Nightly candidates keep counted findings and omit advisory `lint/` notes.
- Leave-standing issues are reported without a comment unless closed.
- Memory closeout requires the write receipt and records `namespace_used`
  from that receipt.

<!-- L9_PLAN_AUDIT_ABSORBED_V1 -->
## `l9-plan-audit` absorbed into `l9-pipeline-audit` (2026-08-29)

This fragment supersedes the live-scanner sentences in §16, `L9_AUDIT_PLANS_V1`,
`L9_PIPELINE_AUDIT_V1`, and `L9_SESSION_PIPELINE_AUDIT_V1`. Those paragraphs
stay on disk (additive_only). Do not treat `skills/l9-plan-audit/` as a live
pack.

- SessionStart `### Plan audit` is `skills/l9-pipeline-audit/scripts/audit_pipeline.py --format session-start`. The plans scanner is `skills/l9-pipeline-audit/scripts/audit_plans.py`.
- Plans, WIP, and PE campaigns are one family. NEXT 1–3 takes one slot per surface first, then fills leftovers (cap 3). Eligible WIP is harvestable or pending-active, not inventory-`landed`.
- Live skill is **`l9-pipeline-audit`**. The old pack is archived at `skills/_archived/l9-plan-audit/` (`superseded_by: l9-pipeline-audit`).
- `/plan-audit` remains a compatibility alias of `/l9-pipeline-audit`. `/l9-audit-plans` remains the plans-store shelf organizer. Do not auto-Build. Do not `make campaign`.

<!-- L9_PR_SECURITY_VELOCITY_V1 -->
## Local PR security velocity (2026-08-29)

`make pr` / `make pr-check` / default `make pr-security` use
`PR_SECURITY_PROFILE=velocity`: one gitleaks process over the changed set,
gitleaks+bandit+semgrep in parallel, Semgrep `p/secrets` plus
`.semgrep/l9-pr.yml`. `p/python` stays on CI and on
`PR_SECURITY_PROFILE=full make pr-security` / `make pr-security-full`
(also a `pr-full` prereq). `SEMGREP_CONFIGS` still overrides. Do not skip
the security wave. Do not default `gitleaks detect` without `--no-git`.

<!-- L9_PLAN_SIMPLE_STACK_PR_V1 -->
## `l9-plan-simple` Build publishes a stacked PR (2026-08-29)

This fragment supersedes the “Build button on the current checkout” sentence
in `L9_PLAN_SIMPLE_V1`. That paragraph stays on disk (additive_only). Do not fold it.

- Planning still binds the current workspace. Do not write `Lock: origin/main = <sha>`. Do not run `make campaign`.
- After **Build** todos complete: scoped-commit, `l4_local.py authorize-release`, then **`PR_STACK=auto PR_REMEDIATE=0 make pr`**.
- If any open PR exists: **never** branch from `origin/main`. Start from the unique open-PR chain tip. Sibling chains fail closed. Empty board may use `origin/main`.
- The finish reply **must** display the opened PR URL as proof.

<!-- L9_SESSION_END_DIRT_CLOSE_V1 -->
## SessionEnd dirt-close is the loop (2026-08-29)

`sessionEnd` classifies, cleans, and prunes leftover porcelain in **this
session workspace** via `ops/scripts/session_end_dirt_close.py` **before**
`repo_hygiene.py --apply`. It does **not** hand leftover dirt to `/ff`,
harvest, or a human inventory of preserve refs. `/ff` is unchanged and is
not the closer. Do not teach `/ff` to drain `l9/dirt-shelf`.

A **dirty file** is a porcelain path whose bytes are **novel**: not
`origin/main`, not an open-PR blob at the same path, not generated, not
secrets / `WIP/Legal Defense/`. Agents asked "what dirty files are there"
**MUST** run:

```bash
"$HOME/.cursor-governance/.venv/bin/python" \
  ops/scripts/session_end_dirt_close.py --workspace "$(pwd)" --status
```

`dirty_files` / `dirty_unique` is the only list that may be called dirty.
Do **not** answer from raw `git status --porcelain`. Copies already on
main or an open PR are removed from the tree and **not** parked. Novel
unique bytes go on one rolling `refs/heads/l9/dirt-shelf`. Absorbed parks
are deleted after the tip SHA is written to the receipt. Secrets and
Legal Defense stay on disk (`left_in_tree`) and are never temp-indexed.

Kill switch: `L9_HYGIENE_DIRT_CLOSE=0`. Skip `reason=aborted|error`,
background agents, the 120s quiet window, and a held repo-write lock.
Fail-open. SessionEnd does not `make pr`, push, or merge. Sibling
worktrees are not closed. Cap 200 novel paths per run; overflow stays in
`dirty_files`. If `novel_parked>0`, say "N unique paths on l9/dirt-shelf"
— not N dirty files.

<!-- L9_HYDRATE_CLOSE_VISIBLE_V1 -->
## Hydrate close visibility (2026-08-30)

This fragment does not rewrite `MEMORY_PIPELINE_MAP.md` or ADR-0005 / ADR-0006.

- SessionStart writes `.l9/memory/opens/` and rotates `previous_opened.json`.
  Compile treats a prior session with no receipt, `write_count=0`, or no
  `session=<id>` PICKUP as a **close-gap**. `additional_context` then **leads**
  with `DEGRADED` and `REPAIR: /end-session`.
- sessionEnd always writes a close receipt when the project dir is known.
  `write_count=0` gets one `graphiti_memory_client` pickup_context fallback.
  Local receipts are latches, not resume SSOT.
- `/end-session` primary is `graphiti_memory_client.py write` (or
  `hydration.cli repair-write`). Do not prefer `hydration.cli close`.
- Mid-session T2 writes (`lesson` / `insight` / structured PICKUP) stay the
  live path. Do not dump `reports/repo-index` bodies into Graphiti; `bootstrap`
  RepoManifest may list `reports/repo-index/` as a path pointer only.
- Authority: `docs/decisions/ADR-0028-session-hydrate-close-visibility.md`.

<!-- ONE_PR_TEMPLATE_AUTONOMOUS_V1 -->
## One PR template, autonomous compile (2026-08-30)

This fragment supersedes the live path in `PROTECTED_ROOT_PR_TEMPLATE_V1`.
That paragraph stays on disk (additive_only). Do not fold it.

- The only PR body is `.github/pull_request_template.md`. Root
  `PULL_REQUEST_TEMPLATE.md` and `.github/PULL_REQUEST_TEMPLATE/protected-root.md`
  are retired.
- `make pr` compiles the body via `ops/scripts/compose_pr_body.py` (Summary /
  Type / Risk / Rollback / Changes by intent). No human leftover.
- When any `additive_only` root file is in the diff, the same template's
  **Protected-root** block at the top is filled and the stamp
  `<!-- L9_PROTECTED_ROOT_PR -->` must be in the body. The Root-file
  append-only gate still fails CI without that stamp.
- Prefer append-only. A rewrite still needs
  `ALLOW-ROOT-DELETION: <path> — <reason>` in a commit message.

<!-- L9_PR_REMEDIATE_OWN_UNTIL_MERGED_V1 -->
## `/l9-pr-remediation` owns PRs until merged (2026-08-30)

This fragment supersedes only the “Do not poll CI after push / record the
blocker and finish” sentences in `L9_PR_REMEDIATE_SPEED_V1`. That paragraph
stays on disk (additive_only). Live pack: `skills/l9-pr-remediation` v4.4.0.

- Converge **subscribes** to every in-scope open PR and **owns** them.
  The human is not watching.
- After remediator `git push`, continue independent PRs, then **stay on
  MERGE_TRAIN**. Poll required checks (15s snapshots) until `CLEAN` and
  merge via `stack_safe_merge.py --run`.
- Never finish with “re-invoke `/l9-pr-remediation` when CI turns green.”
- A GitHub subscription 404/422 does not waive ownership.
- HUMAN / CI_PIPELINE leftovers still stop that PR. `--admin` stays denied.
- Poll workers never merge.

<!-- L9_PR_REMEDIATE_BOARD_AXIS_V1 -->
## The PR board is computed, not judged (2026-08-30)

This fragment supersedes only the sentence “HUMAN / CI_PIPELINE leftovers still
stop that PR” in `L9_PR_REMEDIATE_OWN_UNTIL_MERGED_V1`. That paragraph stays on
disk (additive_only). `--admin` stays denied. Live pack:
`skills/l9-pr-remediation` v4.5.0.

Two axes, and only one of them is a judgement:

- **edit** — may I patch this file? `CODEBASE` / `CI_PIPELINE` / `ENVIRONMENT` /
  `HUMAN` / `FALSE_POSITIVE`, per finding, from
  `skills/l9-pr-remediation/references/ownership-boundary.md`.
- **board** — what happens to this PR? `merge` / `fix` / `wait` / `leftover`,
  per PR, from **`ops/autonomy/pr_board.py`**.

`edit=CI_PIPELINE` is **not** `board=leftover`. A pipeline you may not patch can
still be a PR GitHub will merge.

- Required checks are the **union** of branch protection and repository
  rulesets. A ruleset-only repository reports zero required contexts through
  branch protection alone, and zero reads as “nothing is blocking”.
- A red check outside the required set never blocked merge.
  `mergeStateStatus: UNSTABLE` is a merge, not a wall.
- Zero required checks on an **unprotected base** (a stacked PR based on an
  agent branch) is an answer, not a gap: nothing is required, so a mergeable PR
  is `merge`. A protection probe that *fails* degrades to `wait` instead, so the
  two cases never collapse into one.
- Conflicted **paths** decide a conflict. Generated-only conflicts are
  regeneration work, not a wall.
- `leftover` is an evidenced **input**, never an inference:
  `--human-decision "<named decision>"` or `--unfixable-check "<required check>"`.
  Attempt the merge before parking a PR.
- Unknown telemetry degrades to `wait`, never `merge`.
- Mission is `open_prs=0`, the shape `L9_ISSUE_REMEDIATE_AUTOMATION_V1` already
  uses for issues. A status that reports blockers must quote the
  `.l9/pr/board-<pr>.json` receipt, not prose.
- `pr_board.py` advises only. `ops/autonomy/stack_safe_merge.py --run` stays the
  sole merge executor and still chooses the method.

<!-- SURFACE_HOOK_DIVERGENCE_V1 -->
## Surface-hook divergence (2026-09-04)

Claude Code gate-class hooks (`memory_gate`, `local_execution_gate_wrap`) must
not evaluate under Cursor. SSOT: `ops/autonomy/surface_detect.py` +
`ops/scripts/lib/surface_detect.sh`. Divergence point: `l9_hook_exec.sh`
self-guard (kill switch `L9_SURFACE_GUARD=0`). Contract:
`environment/agents/SURFACE_BOOTSTRAP_CONTRACT.md`. ADR-0029.

<!-- VIRTUAL_SKILL_PLANE_V2 -->
## Virtual Skill Plane v2 — Cursor virtual gateway (2026-09-06)

Canonical skill cardinality is decoupled from Cursor native discovery
cardinality. `skills/` stays the canonical capability corpus; the
`l9-governance` plugin now points Cursor at
`environment/agents/adapters/cursor/skills`, which holds exactly one native
skill, `l9-skill-gateway`. The gateway is an adapter: it owns no routing, no
scoring, and no inventory, and it never enters `skills/AUTONOMY_MANIFEST.yaml`
or `ops/generated/skill-registry.json`. This supersedes the "Cursor discovers
`skills/` under the plugin root" sentence in the workspace-path table above;
rules and commands are unchanged.

- Semantic routing authority is `skills/AUTONOMY_MANIFEST.yaml` → registry v2
  (`schema_version: 2`, per-skill `skill_md` + `skill_sha256`, registry
  `generation_id`); selection stays `ops/skill_routing/route_prompt.py`
  (explicit ties: score DESC, priority DESC, route_id ASC).
- Every Cursor prompt writes one conversation-scoped receipt
  (`l9.cursor-skill-route.v2`) at `~/.cursor/l9/routes/<conversation-key>/current.json`
  — `routed | no_route | disabled | degraded` — atomically. The global
  `~/.cursor/l9/skill-route.json` is retired. `beforeSubmitPrompt` emits only
  `{"continue": true}`; `sessionStart` prints `### Route locator`.
- Routed names are materialized to exact canonical `SKILL.md` paths
  (`ops/skill_routing/materialize.py`) before consumption; escapes, missing or
  corrupt resources fail closed.
- Planning doctrine is manifest-owned: ordinary plans / Plan mode / Build-button
  plans → `l9-plan-simple` (auto_invoke); campaign / PE / Program Lock →
  `l9-plan`; `make campaign INTENT=` → `l9-pe-campaign-activate`.
  `rules/23-l9-skill-routing.mdc` v2 carries no trigger table.
- Gates: `make cursor-projection-check` (also pre-commit and
  governance-self-check) and `make skill-plane-test`. Manual fallback:
  `ops/skill_routing/resolve.py --prompt "<request>"`.
- Rollback is one field: set `.cursor-plugin/plugin.json` `skills` back to
  `"skills"`. No canonical folder moves, no symlink farm.

<!-- L9_PR_DIGEST_BEFORE_REMEDIATE_V1 -->
## `/pr` runs digest then remediator Diagnose (2026-09-05)

This fragment supersedes only the implied “Diagnose starts at remediator”
reading of `/pr` is Diagnose-only. That sentence stays on disk (additive_only).
`/pr` still never merges.

- `/pr` runs `l9-pr-digest` first (machine mode → `.l9/pr/pr-digest-result.json`
  + `require_digest.py --mode diagnose`), then `l9-pr-remediation` Diagnose.
- `/l9-pr-digest` is the skill slash (`skills/l9-pr-digest`). Do not add a
  colliding `commands/l9-pr-digest.md`. It never mutates the PR.
- `/l9-pr-remediation` Converge requires a same-head READY digest
  (`require_digest.py --mode converge`) before any edit. Non-READY does not
  enter remediation.
- The poll-worker prompt already had this order; the remediator pack now
  consumes the same packet.

<!-- L9_PR_DIGEST_STREAM_V1 -->
## Manual digest streams findings (2026-09-05)

This fragment supersedes only the “machine mode → JSON file” sentence in
`L9_PR_DIGEST_BEFORE_REMEDIATE_V1`. That paragraph stays on disk (additive_only).

- Manual `/pr` and remediator Diagnose run `pr_digest.py` **without** `--quiet`.
  Stream `[digest]` finding lines and the 11-section unpack to the user.
- The JSON file remains the remediator handoff. It is not the human report.
- Poll workers / automation pass `--quiet`.

<!-- PLANS_REFINE_V1 -->
## Plans-store refine (2026-09-05)

This fragment is additive only. Do not fold `L9_AUDIT_PLANS_V1`.

- Every `.plan.md` has `status` from the closed set: `current` (live root only),
  `partially-built`, `built`, `stale`, `superseded`.
- `harvested: true` is a tag, not a status. After fold or compile the donor keeps
  folder status and is omitted on later `/l9-audit-plans` invokes.
- Leftover todos stay plan work: fold onto a same-concern root or
  `partially-built/` beneficiary, else compile one `status: current` packet per
  concern. Do not absorb into law. `uncategorized` never folds.
- `/l9-plan-simple` writes `status: current` on first draft.
- SessionStart must not call refine. Kill switch: `L9_AUDIT_PLANS_REFINE=0`.

<!-- MEMORY_CONTROL_PLANE_V1 -->
## Memory control plane (2026-09-06) — supersedes §7 Graphiti

Append-only. CANONICAL_LAW §8.2, ADR-0030. Where §7 (and §2's health line, and
the `/end-session` notes after §20) name `graphiti_memory_client.py`, a tunnel,
`add_memory` / `search_memory_facts`, or a C1 image, this section is current.

- Agent memory is the canonical `l9-graphite-memory` control plane, reached
  only through `ops/memory` (INV-03). Graphiti is a projection memory owns.
- Health and binding:

```bash
make -C "$HOME/.cursor-governance" memory-binding      # which exact runtime is bound
make -C "$HOME/.cursor-governance" memory-readiness    # R0 PACKAGE_BOUND … R9 PROJECTION_READY
cd "$HOME/.cursor-governance" && .venv/bin/python -m ops.memory.cli health
```

- `make graphiti-health` reaches the C11 tombstone and exits 2 naming the
  replacement; do not "fix" it by restoring the client.
- sessionEnd close is canonical (`ContinuationCapsuleV2` → governed candidate →
  `memory.close`, idempotent). `/end-session` repair is
  `hydration.cli repair-write`; there is no `graphiti_memory_client.py write`
  fallback any more (`write_count=0` is reported, not papered over).
- Transcript archive to S3 (`ops.graphiti.hydration.archive_transcript`) is
  unchanged; PII redaction lives in `ops/graphiti/hydration/redaction.py`.
- No surface holds a provider URL or bearer; `~/.cursor/graphiti.env` is
  switches only (`L9_MEMORY_ENABLED`, `L9_MEMORY_WRITE_GATES`).

## Interactive memory write contract (2026-09-07) — strengthens "Memory control plane (2026-09-06)"

Append-only. CANONICAL_LAW §8.3, ADR-0030 items 7–9. Where §7, §2's health
line, the `/end-session` notes after §20, or the 2026-09-06 amendment above
leave the *model's* write path or the phase-lock's meaning implicit, this
section is current.

- **Write path for a model-authored fact** (lesson, insight, decision, ADR
  delta recorded mid-session): `memory.phase_lock` → `memory.write_governed`
  on the package-owned `l9-graphite-memory` MCP server. That is the only
  model write. Agents MUST be able to write durable memory and MUST NOT write
  to a provider.
- **The memory phase-lock is a memory-write precondition only.** It never
  authorizes an edit, a commit, a push or a PR, and never serializes another
  agent's git work (`rules/96` E7/E8/E10, `rules/98`). Repository authority
  is a dedicated worktree, a branch off fetched `origin/main`, and `make pr`.
- **`python -m ops.memory.cli write` is the operator / deterministic-adapter
  form** (`/end-session` `repair-write`, reconciliation, Program Execution, a
  human operator). It is not the model's way around `write_governed`; neither
  is generic `memory.ingest`. An unbound MCP server is reported
  (`make memory-readiness`), not rerouted.
- **GMP Phase 0 `MEMORY_PREFETCH`** cites the canonical `conflicts` receipt
  (`namespace`, `snapshot_digest`, `checked_record_count`, `conflicts`,
  `policy_version`), never "episode names".
- **Ratchet.** `ops/scripts/validate_legacy_doctrine_residue.py` (pre-commit
  and `make pr`) fails a converged memory surface that regresses to the
  retired direct-Graphiti architecture and warns on surfaces a later locked
  run still has to converge; `--strict-memory-doctrine` fails those too.

<!-- SESSIONSTART_SECRETS_PLANE_V1 -->
## SessionStart owns the secrets plane (2026-09-07)

Append-only. Do not add Makefile ceremony.

- One owner: `ops/secrets/session_start_secrets.py`, called only from
  `bootstrap_agent_environment.sh`. It runs AWS CLI preflight, seeds
  `infisical_cli_login.py` when the machine profile is absent, then
  `capability_bind.py --check` for inventoried names.
- `aws_cli_preflight.py` and `infisical_cli_login.py` are libraries of
  that owner. They are not Make targets and not a second activation path.
- `session_start_runtime_report.py` is a derived view (`aws-cli` /
  `secrets-bind` lines + `### FAILED` banner). It does not own the plane
  and must not call `run_plane()`.
- Bind is Infisical only. `source=aws` on an app key is a fault. AWS is
  allowed only for the one login secret mapped in
  `ops/secrets/login_registry.py` unless the human explicitly asks to use
  AWS. Do not delete AWS SM objects.
- Existing `make secrets-sync` / `make secrets-check` stay operator
  inventory. Do not invent `secrets-bind` or `secrets-aws-preflight`
  targets. Values are never exported. Do not paste a token. Do not
  `hydrate --export` on a model surface.

<!-- CURSOR_KERNEL_LATCH_BEFORE_PYTEST_V1 -->
## Tree kernels fire on Cursor before pytest (2026-09-10)

This fragment supersedes only the Cursor-skip sentences in
`CURSOR_KERNEL_LATCH_ADAPTER_ONLY_V1` and `ONE_FINISH_MAKE_PR_V1`. Those
paragraphs stay on disk (additive_only). Do not fold them.

- `ops/autonomy/kernel_gate.py` takes the tree latch on Cursor and on
  adapter surfaces as the first writers step of `make pr` / `l9 pr`.
- Missing receipt fail-closes before pytest so RA + Validate & Repair
  apply once, then tests run once on that tree.
- CI / unknown still skip (receipt is gitignored under `.l9/`).
- Plan-kernel and `/ff` corpus kernels are unchanged. L4 is still
  `begin` + `authorize-release` (not `record-kernels`).

<!-- L9_PR_REMEDIATE_MERGE_NOW_V1 -->
## `/l9-pr-remediation` starts merge trains on `merge_now` (2026-09-10)

This fragment supersedes only the “REMEDIATE_ALL then MERGE_TRAIN” /
“do not merge because this one PR is green” / “watcher owns the wait;
main agent never polls” sentences in `L9_PR_REMEDIATE_OWN_UNTIL_MERGED_V1`
and the remediator pack v5.3 hot path. Those paragraphs stay on disk
(additive_only). Live pack: `skills/l9-pr-remediation` v5.4.0.

- Planner owner is still `ops/autonomy/pr_fleet.py`. It now emits
  `merge_now`: the oldest `board=merge` PRs that will not conflict a
  still-open stack parent or an older non-generated overlap.
- Launch `--kind merge` (via `stack_safe_merge.py --run`) as soon as
  `merge_now` is non-empty. Do not wait for every open PR to be green.
- Skill cap is `skill_subagent_cap: 10` (`pr_fleet.SKILL_SUBAGENT_CAP`).
  The execution profile may saturate higher; this skill does not.
- The remediator **polls** every PR in `first_wave.poll` until
  `open_prs=0`. Watchers never merge and never waive that poll duty.
- Mission remains `open_prs=0`.

<!-- SESSIONSTART_SECRETS_PLANE_V1 -->
## SessionStart owns the secrets plane (2026-09-07)

Append-only. Do not add Makefile ceremony.

- One owner: `ops/secrets/session_start_secrets.py`, called only from
  `bootstrap_agent_environment.sh`. It runs AWS CLI preflight, seeds
  `infisical_cli_login.py` when the machine profile is absent, then
  `capability_bind.py --check` for inventoried names.
- `aws_cli_preflight.py` and `infisical_cli_login.py` are libraries of
  that owner. They are not Make targets and not a second activation path.
- `session_start_runtime_report.py` is a derived view (`aws-cli` /
  `secrets-bind` lines + `### FAILED` banner). It does not own the plane
  and must not call `run_plane()`.
- Bind is Infisical only. `source=aws` on an app key is a fault. AWS is
  allowed only for the one login secret mapped in
  `ops/secrets/login_registry.py` unless the human explicitly asks to use
  AWS. Do not delete AWS SM objects.
- Existing `make secrets-sync` / `make secrets-check` stay operator
  inventory. Do not invent `secrets-bind` or `secrets-aws-preflight`
  targets. Values are never exported. Do not paste a token. Do not
  `hydrate --export` on a model surface.

<!-- MAX_VELOCITY_RESEARCH_V1 -->
## Maximum velocity + research fan-out (2026-09-10)

Append-only. Repo invariant: every committed execution profile is
`maximum_velocity` (`max_parallel>=480`, `max_mutation_lanes>=128`,
`native_subagent_limit>=480`). Enforced by
`ops/scripts/validate_max_velocity.py`. Live rule:
`rules/07-max-velocity-research.mdc`.

- Do not reintroduce `constrained` / 4/2 as a Cursor "economy" personality.
- Independent research, recon, and residue audits launch as concurrent
  Tasks (`explore` read-only; `generalPurpose` only when the child must
  edit). Main keeps synthesis.
- A denied Task admission is a gate defect to report, not a reason to
  keep recon in-session.

<!-- KERNEL_LATCH_BARE_LOCAL_V1 -->
## The tree-kernel latch covers a bare local shell (2026-09-11)

This fragment supersedes only the “CI / unknown still skip” sentence in
`CURSOR_KERNEL_LATCH_BEFORE_PYTEST_V1`. Those paragraphs stay on disk
(additive_only). Do not fold them.

It does **not** move kernels into L4. `CANONICAL_LAW`
`KERNEL_PRECOMMIT_HOOK_V1` is unchanged and outranks this file: post-finish
kernels are not an L4 phase and `authorize-release` does not require a
kernel stamp.

- Finish path is unchanged: `l4_local.py begin` → `authorize-release` →
  `PR_REMEDIATE=0 make pr`. The kernel hook fires inside `make pr`.
- `kernel_gate.py precommit` is the first writers step of `make pr`,
  before ruff / pytest, and fails closed there — not at `authorize-release`
  and not at `check-remote`.
- The latch now covers every local surface, including a bare shell.
  Previously `unknown` skipped, so a human publishing without an
  agent-surface marker silently bypassed it.
- Skip only unmarked CI (`GITHUB_ACTIONS` or `CI` with no agent-surface
  marker): the receipt lives under gitignored `.l9/` and cannot exist on
  GitHub Actions.
- When that hook fails it prints a record command bound to the governance
  checkout and the target workspace, so it is runnable from a consumer
  tree. `record-kernels` still stamps the same receipt (compat); do not
  treat it as the apply path.

<!-- FIRST_PUBLICATION_PLANE_V1 -->
## First publication is gated by effect (2026-09-12) — supersedes §4 item 3 "off doctrine but not blocked"

Append-only; CANONICAL_LAW §6.2.8 is the law. §4 item 3 above still holds for
`gh pr edit` and for a `git push` that advances a branch with an **open** PR
(the remediator path). It no longer holds for a **first publication**: a raw
`git push` of a branch with no open PR, or `gh pr create`, is denied by
`ops/autonomy/first_publication_gate.py` because none of the checkers ran.
Undeterminable PR state (no `gh`, no network, no GitHub remote) denies. The
route for a first publication is `PR_REMEDIATE=0 make pr`; breakglass is
human/ops only (`L9_LOCAL_PUSH_AUTHORIZED=<reason>` or a scoped receipt).

Two companions from the same audit: the L4 release receipt binds the exact
HEAD sha it attested (a later commit voids it; the phase file alone authorizes
nothing), and `make pr` push recovery re-runs the gate and
`l4_local.py extend-release` on the merged tree before it retries a push.

<!-- ZERO_FRICTION_AUTO_WIRE_V1 -->
## SessionStart auto-wires links; `/wire` is exhausted-repair fallback (2026-09-13)

Append-only. Does not rewrite §2.1 steps.

- SessionStart (`ops/hooks/session_start_bootstrap.sh`) realpath-validates
  `.cursor-commands` (consumers only), `.cursor/plans`, and
  `~/.cursor/plugins/local/l9-governance` via
  `ops/scripts/lib/workspace_link_health.sh` + `classify_workspace_kind`.
  Unhealthy links call `ensure_workspace_wired.sh` with `L9_WIRE_LINKS_ONLY=1`.
  A failed `check_governance_wiring.sh` gets one links-only retry before the
  report names `/wire` / `wire_governance_workspace.sh`.
- `ssot` / `ssot_checkout` must not demand `.cursor-commands`.
- First machine is `make cursor-install` or `make start` (chicken-egg clone
  already in bootstrap). A clone alone does not register hooks. Do not add a
  fourth installer script.
- Cursor SessionStart still must not run Claude projection
  (`CURSOR_SESSIONSTART_NO_CLAUDE_CLOUD_V1`).
- `/wire` (`commands/wire.md`) is the last-resort full setup after auto-repair
  is exhausted — not the day-to-day path.

<!-- SESSION_END_PRESERVE_V1 -->
## SessionEnd preserve is this conversation only (2026-09-13)

This fragment supersedes only the sessionEnd dirt-close / auto-hygiene /
`backup_to_github.sh` sentences in §2.3, `PR_GATE_VELOCITY_V1`, and
`L9_SESSION_END_DIRT_CLOSE_V1`. Those paragraphs stay on disk
(additive_only). Do not fold them. CANONICAL_LAW §5.1 is the law.

- Hook 1 (`graphiti-session-end.sh`) is unchanged: transcript archive +
  canonical `memory.close`.
- Hook 2 (`governance-backup.sh`) parks **this conversation's** authored
  paths onto `refs/l9/preserved/session/<session_id>` in the payload
  workspace only. Paths come from
  `~/.cursor/l9/sessions/<session_id>/authored.json` (`postToolUse`
  `session_authored_paths.py`). Empty ledger → skip. It does **not**
  read porcelain, `git add -A`, push, or call `backup_to_github.sh`.
  Operator push stays `make backup` / `backup_to_github.sh`.
- Hook 3 (`session-end-repo-hygiene.sh`) is **retired**. sessionEnd must
  not run `session_end_dirt_close.py` or `repo_hygiene.py`. Those scripts
  stay for on-demand use. A stale `hooks.json` merge only appends —
  `setup_workspace_symlinks.sh` strips the retired command.
  `check_governance_wiring.sh` fails if it is still registered.
- sessionEnd never affects another session, sibling worktree, or foreign
  ledger. Kill switch: `L9_SESSION_PRESERVE=0` (also honors
  `GOVERNANCE_BACKUP_SKIP=1`). Skip background agents and a missing
  `session_id`. Never delete worktree files.
- Agents asked "what dirty files are there" still run
  `session_end_dirt_close.py --status`. That is a report, not the closer.

## SessionStart emits no plan surface (2026-09-14) — supersedes §16 and the 2026-08-28 "SessionStart pipeline audit" section

- SessionStart no longer reads, scans, migrates, archives, or emits the plans
  store: `additional_context` carries no `### Plan audit` heading, and the
  bootstrap does not run `skills/l9-pipeline-audit/scripts/audit_pipeline.py`
  (`SESSIONSTART_NO_PLAN_SURFACE_V1`; PR #593).
- The links-only auto-wire the hook still performs runs
  `ops/scripts/ensure_workspace_wired.sh` with `L9_PLANS_STORE_MODE=links-only`:
  an existing `~/.cursor/plans` entry (real directory, file, or symlink) is
  left byte-for-byte untouched. Migration of a legacy real directory into the
  tracked store belongs to the manual setup commands
  (`setup_workspace_symlinks.sh`, `/wire`), never to SessionStart.
- Plan, WIP, and campaign audits are explicit invokes only:
  `/l9-pipeline-audit` (alias `/plan-audit`) with `--archive-spent` opt-in.
  §16's "display-only" findings and the 2026-08-28 producer description are
  historical.

<!-- RECEIPT_EVIDENCE_PLANE_V1 -->
## Kernel receipts are evidence, not stamps (2026-09-15)

Append-only. Law is `CANONICAL_LAW.md` §6.2.9. This supersedes only the shape of
the `kernel_gate.py record` step named in `CURSOR_KERNEL_LATCH_BEFORE_PYTEST_V1`
and `KERNEL_LATCH_BARE_LOCAL_V1`; those paragraphs stay on disk. The finish path
and the latch position are unchanged.

- Finish path is still: scoped-commit → `l4_local.py authorize-release` →
  `PR_REMEDIATE=0 make pr`. `kernel_gate.py precommit` is still the first
  writers step, before ruff and pytest.
- What changed is the record step. Write the apply report first, then record:

```bash
GOV="$HOME/.cursor-governance"
"$GOV/.venv/bin/python" "$GOV/ops/autonomy/kernel_gate.py" \
  apply-report-template --workspace "$(pwd)"        # skeleton to stdout
# fill in deltas: one entry per file you actually changed
"$GOV/.venv/bin/python" "$GOV/ops/autonomy/kernel_gate.py" \
  record --workspace "$(pwd)" --report ".l9/autonomy/kernel-apply.md"
```

- The report is the receipt: `l9.kernel_apply.v1` frontmatter, both kernels, a
  `convergence_status`, both body headings, and **non-empty `deltas`** whose
  paths exist. Empty deltas, a path outside `.l9/autonomy/`, or a delta naming a
  file that does not exist is refused, and **no receipt is written**.
- `verify` re-hashes the report every read, so editing or deleting it after
  recording fails the gate. `l9.kernel_receipt.v1` is rejected by name.
- `record-kernels` is still not the apply path, and still not how you satisfy
  this latch. `l4_local.py` no longer stamps the kernel receipt at all:
  `kernel_gate.record` is the sole writer (AST-enforced).
- `/ff` corpus kernels are unchanged, and a corpus-only changeset
  (`WIP/`, `docs/plans/`, PE campaigns) still needs no tree receipt.

## l9.kernel_apply.v2 schema (2026-09-19)

Append-only addition to `RECEIPT_EVIDENCE_PLANE_V1`. The schema bumps to v2 with
hardened predicates that close skip holes in v1:

**Phase 1 (mechanical):**
- `delta_paths_exist` now requires `is_file()` not just `exists()` — directories
  and dangling symlinks are rejected.
- `both_kernels_have_deltas` requires at least one delta per kernel.
- `notes_not_template` refuses template boilerplate patterns.
- `headings_are_atx` requires proper `## Heading` format, not substring match.
- `closed_frontmatter` allowlists keys; extra/junk keys are rejected.
- `no_duplicate_delta_paths` refuses duplicate paths in deltas.
- `deltas_cover_diff` checks deltas cover the git diff (when `--changed-file`
  is provided to `record`); corpus and generated paths are exempt.

**Phase 2 (finding ledger):**
v2 reports require a `findings` list with structured entries:
- `findings_nonempty_or_explicit_clean`: empty findings requires `audit_scope`
  and `passes_run` explaining the clean state.
- `finding_paths_exist`, `finding_rules_exist`: validate referenced paths/rules.
- `resolved_has_close_validation`: Resolved findings must name the test.
- `convergence_derived`: cannot claim `converged` with Open Critical/High.
- `passes_run_minimum`: must include `context_and_scope_lock` and
  `reconciliation_and_convergence`.
- `unknowns_key_required`: explicit unknowns list required.

**Phase 3 (seed findings):**
`seed_findings()` generates mandatory seeds from changed paths. Seeds cannot be
deleted — only disposed (Resolved with close_validation, FalsePositive/OutOfScope
with updated evidence).

v1 reports are still accepted during transition but should be upgraded. The
template from `apply-report-template` emits unstampable v2 scaffolding.

<!-- WORKTREE_ADD_TWO_ENTRANCES_V1 -->
## Raw `git worktree add` is denied; two sanctioned entrances (2026-09-15)

Append-only companion to §2.1.1. That section is unchanged.

- A bare `git worktree add …` (including `git -C <path> worktree add`) is
  denied at `beforeShellExecution` / PreToolUse by
  `ops/autonomy/worktree_isolation_gate.py`: the new folder would have no
  `.cursor` links and no L4 state, and sessionStart does not fire for it.
  A compound command is refused at that stage; later stages do not run.
- **New task** → `bash "$HOME/.cursor-governance/ops/scripts/agent_worktree_start.sh" --agent-id <id> --task-id <task>`
  (bases on the unique open-PR chain tip under `PR_STACK=auto`; begins L4).
- **Existing branch, or your own base** → `bash ops/scripts/worktree_add_wired.sh <git worktree add args…>`
  (same argv as `git worktree add` after the subcommand, e.g.
  `-b feat/x /path/to/wt origin/main`; wires links and the locked `.venv`).
- Do not set `L9_WORKTREE_ADD_AUTHORIZED` yourself to get past the gate; the
  two scripts set it for the one inner git call they own.

<!-- CLOSE_GAP_NOT_MEMORY_DEGRADED_V1 -->
## A close-gap is lifecycle; an unbound runtime is environment; only memory not answering is DEGRADED (2026-09-15)

Append-only. ADR-0032 supersedes ADR-0028 §9 and the "leads with `DEGRADED`
and `REPAIR: /end-session`" sentence in `L9_HYDRATE_CLOSE_VISIBLE_V1`. That
paragraph stays on disk (additive_only). Do not fold it.

- `SessionHydrationPacket` carries three typed conditions that are never
  ORed: `memory_degraded` (canonical memory ran and did not answer),
  `environment_fault` (`BINDING_FAILED` / `NAMESPACE_UNRESOLVED` — the runtime
  never reached memory), and `close_gap` + `close_gap_reason` (the prior
  session left no close receipt). `degraded` mirrors `memory_degraded` only.
  `continuation_stale` is a fact on the capsule, not a condition.
- `additional_context` leads by class: `ENVIRONMENT_FAULT` + `REPAIR: make
  -C ~/.cursor-governance memory-readiness`, then `CLOSE_GAP` + `REPAIR:
  /end-session`, then `DEGRADED`. The runtime report reserves
  `memory-hydrate: degraded` for `memory_degraded`; `ENVIRONMENT_FAULT` is
  listed under its own name; `CLOSE_GAP` / `STALE` are `ok` rows.
- `ops/scripts/classify_hydrate_state.py` derives `degraded` from
  `memory_degraded` and prints the condition on a third line. Claude's
  `memory_prefetch.py` calls that classifier and inherits the fix: a
  close-gap or stale continuation no longer skips a writeback. Do not add a
  second classifier in an adapter.
- The runtime binding (`ops/memory/runtime_binding.py`) anchors to a
  governance `.venv` (explicit > `L9_MEMORY_INTERPRETER` >
  `L9_GOVERNANCE_DIR` > `~/.cursor-governance` > this checkout) and reports
  `sys.executable` only as a last resort. Deterministic lock drift is healed
  once through `ops/scripts/ensure_uv_environment.sh <root> apply`
  (`environment_heal.py`; skipped in CI, under `L9_MEMORY_ENV_HEAL=0`, or
  while the repo write lock is held) and the verdict is on the binding as
  `environment_heal`. A `BINDING_FAILED` that survives the heal is an
  environment fault to fix, not memory to distrust.

<!-- MEMORY_TWO_LANES_V1 -->
## Two lanes, one `MemoryService` (2026-09-15) — supersedes "That is the only model write" in the Interactive memory write contract (2026-09-07)

Append-only. CANONICAL_LAW §8.6, ADR-0033, INV-03b. The 2026-09-07 paragraph
stays on disk (additive_only). Do not fold it.

- **Agent lane is direct.** A model-authored fact goes `memory.write_agent`
  on the `l9-graphite-memory` MCP server (or `l9-memory write` from a shell)
  and is visible to the next `hydrate` / `search` immediately. No SessionStart
  receipt, no phase completion, no session close, no PR lifecycle, no
  Cursor-Governance approval, no governance receipt is a precondition.
  `memory.phase_lock` → `memory.write_governed` is an **optional**
  conflict-sensitive pair, not the ordinary write. Cursor-Governance must not
  mediate or gate agent writes; the hydration gate exempts `l9-memory`,
  `python -m ops.memory.cli` and `memory_prefetch.py`.
- **Hook lane is bounded.** SessionStart / End, plan prefetch, PR publish and
  PE/SGD ingest go through `MemoryControlPlaneClient(surface=<name>)` with the
  envelope in `ops/config/memory-hook-envelopes.json` (allowed ops, record
  classes, `max_records`, `max_bytes`, `provenance_required`), enforced
  client-side before any spawn and stamped `principal.type=hook`. The
  no-surface operator form is for humans and deterministic adapters only.
- **Both lanes end at `MemoryService`.** Cursor-Governance holds no provider
  client, model id, promotion rule, scorer or distill queue (C15); sessionEnd
  hands the redacted excerpt to `l9-memory distill`. `graphiti_memory_client.py`
  is deleted; `make graphiti-health` is `make memory-readiness`.
- **Ratchets.** `validate_legacy_doctrine_residue.py` (`local-memory-cognition`,
  `agent-lane-interposition`), `validate_memory_egress_boundary.py` lane scan,
  `tests/ops/memory/test_hook_envelope.py`,
  `tests/ops/memory/test_no_agent_lane_interposition.py`.

<!-- SESSIONSTART_RECEIPT_HYDRATE_UNBUILT_V1 -->
## SessionStart writes the Cursor receipt, prints full hydrate, lists 5 unbuilt plans (2026-09-19)

Append-only. This supersedes only: the "Cursor SessionStart does not run
`claude_projection.py`" sentence does **not** waive receipt writing; the
"emits no plan surface" sentence in `SESSIONSTART_NO_PLAN_SURFACE_V1` for a
bounded 5-plan list; and tunnel / Neo4j SessionStart rows. Those paragraphs
stay on disk (additive_only). Do not fold them.

- `/start-session` **is** the bootstrap ceremony: `make start` runs
  `ops/hooks/session_start_bootstrap.sh` (same script as the SessionStart hook).
- Every Cursor bootstrap run **must** write `~/.l9/cursor/bootstrap-state.json`
  (`l9.cursor-bootstrap.v1`, `mode: session-start`) from this-run evidence.
  A 17-day-old file after `make start` is a ceremony defect. `never_ran` and
  TTL `unknown` are this-session failures, not `n/a`. `make cursor-install`
  remains the explicit adapter wire; it is not the only writer.
- Provider tunnel and local Neo4j `:7687` are not SessionStart planes. Canonical
  memory is Graphiti via the memory control plane. Do not probe them here.
- After Runtime, print the **full** `### memory hydrate` packet (all facts,
  continuation, JSON fence). Do not truncate with `…[truncated]`.
- After hydrate, print `### Unbuilt plans`: the 5 most recent unbuilt root
  `.plan.md` files (`audit_plans.py --format session-start --window-days 0
  --limit 5`). Display-only. No archive, no harvest, no auto-Build. Kill
  switch: `L9_SESSIONSTART_UNBUILT_PLANS=0`. Full harvest stays
  `/l9-pipeline-audit`. Links-only auto-wire is unchanged.

<!-- SESSIONSTART_CURSOR_BOOTSTRAP_V2 -->
## Cursor bootstrap receipt schema is v2 (2026-09-19)

Append-only. This supersedes only the `l9.cursor-bootstrap.v1` schema name in
`SESSIONSTART_RECEIPT_HYDRATE_UNBUILT_V1`. That paragraph stays on disk
(additive_only). Do not fold it. Claude remains `l9.claude-bootstrap.v1`.

- Writers emit **`l9.cursor-bootstrap.v2`** (`schema_for("cursor")`, SessionStart
  payload, `make cursor-install`). The newest Cursor bootstrap schema is v2;
  `l9.kernel_apply.v2` is a different receipt family.
- The reader still accepts `l9.cursor-bootstrap.v1` during transition. An
  unrecognised Cursor schema is `unknown`, not ready.
- v2 `n/a` stays `N/A` (not `READY`). `probes` names the this-run source
  (`venv`, `runtime_binding`, `alias:memory`, …). Identity fields (`surface`,
  `mode`, `stage`, `remediation`, `ttl_seconds`) remain constants.

<!-- PR_STACK_OPT_IN_V1 -->
## PR stacking is opt-in (2026-09-19) — supersedes §2.1.1 "Default is PR_STACK=auto" and §4.1 "`PR_STACK=auto` is the default at start and at `make pr`"

Append-only. SSOT: `ops/autonomy/surface_profile.yaml`
`pr_stacking.pr_overlap` (`auto_stack_env: PR_STACK`, `stack_default: none`),
`Makefile` (`PR_STACK ?=`), `rules/48-make-pr-remediation.mdc`,
`rules/53-pr-overlap-guardrail.mdc`. The §2.1.1 comment block, the §4.1
sentence, the 2026-08-28 "Ceremony stack-tip" section and the 2026-08-29 Make
3.81 note stay on disk (additive_only); where they say `auto` is the default,
this section wins.

- **`PR_STACK` is empty by default.** `agent_worktree_start.sh` bases a new
  task branch on fetched `origin/main`, and `make pr` / `l9 pr` publishes
  against `PR_BASE` (usually `origin/main`). Nothing stacks unless you say so.
- **`PR_STACK=auto` is the explicit opt-in**, at the launcher and at
  `make pr`. Only then is the unique open-PR chain tip resolved
  (`ops/scripts/resolve_stack_tip.py` via `resolve_pr_stack.sh`) and the branch
  or PR based on it. Ambiguous sibling chains still fail closed; an explicit
  `--base` is never rewritten.
- **Empty `PR_STACK=` is no longer an "opt-out"** — it is the default. Sections
  that spell `PR_STACK=auto PR_REMEDIATE=0 make pr` (shelf publish,
  `l9-plan-simple` Build, `/issues`) are deliberate opt-ins and stay valid as
  written.
- **Why:** with five sibling chains open against `main`, `auto` could not
  resolve a unique tip, so the default was a blocked publish that every caller
  cleared by passing `PR_STACK=` anyway. Stacking policy itself is unchanged
  once chosen: bottom-up merge order, no rebase, no conflict resolution.

<!-- HYDRATE_CLOSE_AGENT_LANE_V1 -->
## SessionStart reads sessionEnd + last-24h agent writes (2026-09-19)

Append-only. ADR-0034, ADR-0035. Does not rewrite the 2026-09-15 two-lanes
paragraph. That paragraph stays on disk (additive_only). Do not fold it.

- **One session-task string.** `session_task_objective(project_name)` is
  `Continue work in {name}`. SessionStart hydrate and sessionEnd close both
  use it. Do not reintroduce `Resume session in {folder}` as a second
  objective.
- **SessionStart is four control-plane calls** when a write-namespace hint
  exists: health, hydrate, `--tag session_continuation`, then
  `--recorded-after <now-24h>` on the primary namespace only. The fourth
  call is enrichment. A refused or unknown flag is a warning, never
  `memory_degraded`.
- **sessionEnd enriches the capsule** from that same 24h agent-lane window
  before `ingest_candidate`. Hook envelopes `cursor-session-end` and
  `claude-session-end` allow `search` as a read. They do not write
  agent-lane facts and must not constrain `write_agent`.
- **Classifier is `ops/memory/agent_lane.py`.** Typed continuations, META
  closes, and Cursor-Governance hook producers are excluded. Cursor-Governance
  does not open the memory store (INV-03).
- **Pin.** Live 24h recall needs the bound `l9-graphite-memory` to accept
  `--recorded-after` (ADR-0035). Until that pin is sealed, prefetch
  fail-opens. Do not invent a second store reader to paper over it.

<!-- L9_PR_REMEDIATE_AUDIT_VELOCITY_V1 -->
## `/l9-pr-remediation` binds audit, then concurrent non-overlapping remediations (2026-09-19)

Append-only. This supersedes only the `skill_subagent_cap: 10` sentence in
`L9_PR_REMEDIATE_MERGE_NOW_V1` and the digest-as-converge-gate sentences in
`L9_PR_DIGEST_BEFORE_REMEDIATE_V1` for this skill. Those paragraphs stay on
disk (additive_only). Do not fold them. Digest unwire is a separate lane.

- Converge binds a same-head `/l9-pr-audit` `remediation-handoff.json` via
  `skills/l9-pr-remediation/scripts/require_audit.py`, then
  `ops/autonomy/pr_fleet.py plan --audit-bind`. Same-head `mutation_eligible`
  units set `hold_merge` and enter `first_wave.remediate` first. Absent or
  stale is not a hold.
- Independent non-overlapping remediations launch in one message whether or
  not an audit packet exists. Safety is `claim_scopes_conflict` plus `waves()`.
- Mutation cap is the execution profile: `max_mutation_lanes=128`,
  `max_parallel=480`, `native_subagent_limit=480`. This skill has no
  raise-bypass. `L9_AUTONOMY_MAX_MUTATION_LANES` below 128 is a defect.
  A denied Task admission is a host gate defect (`rules/07-max-velocity-research.mdc`).
- Host `subagentStart` (`ops/hooks/lifecycle-subagent-start.sh`) runs
  `graphiti-prefetch.sh` after the parent spawn gate so the child's write
  gate sees a prefetch receipt. Host `subagentStop` runs
  `graphiti-session-end.sh` (canonical `memory.close`). Spawn still requires
  parent hydration.

<!-- MAKE_PR_SINGLE_GATE_SURFACE_V2 -->
## `make pr` is the sole Make publication and diagnosis surface (2026-09-21)

This canonical amendment supersedes prior material that describes `pr-check`
as a Make target, a dispatcher capability, or a prerequisite of `pr`. The
only public ceremony is `make pr` (any casing) or `l9 pr`. Gate-only
diagnosis is `OPEN_PR=0 make pr` or `OPEN_PR=0 l9 pr`. `make pr` invokes
`pr-preflight` and `ops/scripts/run_pr_gate.sh` directly. Remediation-local
verification remains `make precommit-repo`; do not create a second Make
gate alias.

<!-- INFISICAL_MACHINE_IDENTITY_V1 -->
## Claude binds Infisical with a machine identity; Cursor keeps its AWS seed (2026-09-24) — amends "SessionStart owns the secrets plane (2026-09-07)"

Append-only. Infisical project `cursor-governance` is the agent secret vault on
every surface. How a surface obtains its Infisical machine identity DIVERGES BY
PEER, by design:

- **Claude Code (hosted, model-controlled)** — no AWS anywhere on its path. ONE
  bootstrap secret, the Universal Auth client secret of a machine identity
  dedicated to that surface: `L9_INFISICAL_CLIENT_SECRET`, beside the
  non-secret `L9_INFISICAL_CLIENT_ID` (project, environment and host come from
  `ops/secrets/infisical-cursor-governance.yaml`), set once in the environment
  settings. SessionStart runs no AWS preflight and imports no AWS code there.
- **Cursor / operator machines** — unchanged: the AWS CLI preflight, then the
  existing `~/.infisical/l9-machine.json` or the AWS login seed that writes it,
  and the reporter's `aws-cli` line. Leave that path alone; Cursor needs no
  connector.
- `infisical_cli_login.py` resolves the identity in that order (environment,
  profile, AWS seed on Cursor / operator only). `capability_bind.py` binds each
  name in-process as that identity and refuses to hand out the bootstrap secret.
  `infisical_http.py` is the one Infisical transport; the AWS modules are
  imported lazily, only by the Cursor / operator seed.
- **No surface is exempt**: the `unavailable_by_surface` carve-out is retired. A
  hosted surface without its identity FAILS with the fix named (reporter line
  `infisical-identity`). Secrets are not optional.
- A remote MCP server that needs a key is a local stdio bridge
  (`ops/secrets/vault_mcp_bridge.py`, declared in `vault-mcp-bridges.json`) that
  binds the key from Infisical at spawn. Context7 is the first; its key is never
  in the environment, argv, `.mcp.json` or a file.
- On a hosted surface the bootstrap secret is readable by the model, like any
  environment value. Its mitigation is scope: one least-privilege identity per
  surface, revocable in Infisical without touching any other surface.

<!-- CI_PARITY_HOSTED_CLAUDE_V1 -->
## CI-parity scanners on hosted Claude; paid tiers through `capability_exec` (2026-09-24) — amends INFISICAL_MACHINE_IDENTITY_V1

Append-only. Hosted Claude Code sessions run the scanners CI runs, at the
versions CI runs them, before a push — so a CI-only finding stops costing a
push-and-wait cycle. Cursor is unchanged by construction.

- **One pin manifest**: `ops/ci_parity/tools.yaml` (CodeQL, Semgrep, Biome,
  pip-audit at CI's versions; actionlint, zizmor, shellcheck, osv-scanner,
  yamllint added). `ops/ci_parity/install.py` installs them sha256-verified
  from the hosted Setup script, and `session_deps_cloud.sh` reinstalls a
  missing or off-pin tool in the background. `validate_manifest.py` fails when
  a CI pin recorded in `ci_ref` moves without a re-pin.
- **Timing** (`ops/ci_parity/run.py`): fast lanes on the edited file after
  every Edit/Write (PostToolUse observer, findings as context); every lane on
  each new commit in the background, in a `git clone --shared` snapshot under
  `~/.cache/l9-ci-parity` (never the working tree); the PreToolUse push gate
  and the `make pr` wave (Claude surfaces only) reuse those receipts. Lanes
  share an nproc CPU budget at nice 10; a newer commit cancels an older run.
- **What blocks**: only a NEW finding on a line the change touched — for
  CodeQL, a data-flow result whose source or sink is in the diff, matching
  CI's diff-informed analysis — at a severity its lane lists as blocking.
  Pre-existing debt, absent tools and unbound tokens never block. CI stays
  authoritative: no local receipt skips or weakens a CI check.
  `L9_CI_PARITY=0` disables every lane and hook.
- **Paid tiers**: a tool that reads its credential from its own environment
  runs through `ops/secrets/capability_exec.py` — one registered entry in
  `capability-exec.json` (today only `semgrep ci --dry-run`), fixed argv,
  validated placeholders, the secret bound in-process by `capability_bind` and
  placed only in that child's environment built from nothing, output that
  echoes it withheld. **Residual, stated:** while that child runs, its
  environment is readable by the same uid via `/proc/<pid>/environ` — the same
  exposure class as the vault bridge's in-process key. `--dry-run` fetches the
  org policy without creating a scan; CI's record stays the only record.
- **SonarCloud** is read, never scanned locally (a scanner run publishes):
  `ops/ci_parity/sonar_status.py` holds `SONAR_TOKEN` in-process only.
- **The push check fails open.** `ci_parity_push_gate.py` is registered
  `--class observer`: it blocks (exit 2) when it evaluates and finds a blocking
  finding, and is skipped, never blocking, when it cannot evaluate. A
  fail-closed gate on every Bash call blocked the whole shell when a settings
  projection from a newer checkout named a hook the governance clone did not
  yet have; INV-1 fail-closed stays reserved for security and publication gates.

<!-- WIP_SUBSYSTEM_RETIRED_V1 -->
## Local WIP subsystem retired (2026-09-29) — supersedes §15 "WIP corpus on main" and every `WIP/` clause in L9_PIPELINE_AUDIT_V1, L9_SESSION_PIPELINE_AUDIT_V1, FF_SHELF_WIP_PLANS_V1, FF_CORPUS_KERNELS_V1, FF_SHELF_SCRIPT_V1, FF_SHELF_CORPUS_REMAINDER_V1 and the 2026-09-19 kernel-latch note

Those paragraphs stay on disk (additive_only). Do not fold them; do not act
on their `WIP/` sentences.

- `WIP/` is gone from this repository. The two approved survivors were
  extracted to `Quantum-L9/l9-wip` (`Quantum Animation/`, `World Model/`)
  with verified content identity; everything else is intentionally not
  migrated and is recoverable only from git history at the pre-eviction
  revision named in `reports/wip-eviction/eviction-receipt.json`. That
  receipt is evidence, not a lifecycle.
- The WIP inventory / prune engine (`ops/scripts/wip_corpus.py`, the
  `ops/config/wip-*` pack, `make wip-hygiene`, `make wip-inventory`,
  `WIP/INVENTORY.yaml`, `WIP/_receipts/`) and rule
  `15-work-tracking` are deleted. There is no compatibility shim.
- `/ff` corpus keep-list is `TODO.md`, `docs/plans/`,
  `environment/program-execution/campaigns/` (and `reports/repo-index`).
  `ssot_ff_corpus_skip_rel` is deleted. `/ff` has no WIP knowledge.
  Generic never-lose behaviour (park, hold, restore, `reset --keep`) is
  unchanged.
- "Sacred WIP" shell denials and the `scratch_hold.py` WIP refusal are
  removed. The generic never-lose scratch denials (public-temp holds,
  unproven forced cleans) remain.
- No scanner, linter, pre-commit, CodeQL, sonar, gitleaks or workflow
  `paths-ignore` exemption names `WIP/`. There is no WIP-only
  early-success path in CI.
- Corpus surfaces for the kernel latch and the pipeline audit are plans
  and PE campaigns only. The pipeline audit does not crawl `l9-wip`;
  Cursor-Governance does not own or manage `l9-wip`.
- `TODO.md` remains the agent task queue. Leftover notes go to `TODO.md`
  or `docs/plans/`, never to a recreated `WIP/`.
- Guard: `tests/ops/scripts/test_makefile_capability_graph.py::test_cursor_governance_has_no_local_wip_subsystem`.

<!-- LEGACY_PROVIDER_AND_BROKER_RETIRED_V1 -->
## Direct Graphiti provider residue and capability broker removed (2026-12-22) — supersedes the "Capability broker (retired)" paragraph that names `L9_BROKER_FORCE=1`, `make capability-check` and `broker-serve`, the §7 sentences that name `ops/graphiti/docker-compose.yml`, `ops/graphiti/MEMORY_BANK_POLICY.md` and a Graphiti tunnel, and every `make graphiti-health` sentence

Those paragraphs stay on disk (additive_only). Do not act on them.

- **Capability broker.** `capability_broker.py`, `capability_client.py`,
  `broker_identity.py`, `probe_broker.py`, `ops/secrets/_archived/capability-broker/`
  and the make targets `capability-check`, `capability-broker-preflight` and
  `broker-serve` are deleted. `L9_BROKER_FORCE` never had code behind it and
  means nothing. There is no stub and no flag. A model surface binds a named
  credential in-process with `ops/secrets/capability_bind.py` (skill
  `l9-secrets`); `bootstrap_agent_env.sh` is only the raw-export gate.
- **Direct Graphiti provider.** The provider compose and config files, the
  provider deploy and instantiation docs, the memory-bank template and policy
  file, the GATES-002 soak runbook, `ops/hooks/ensure_graphiti_tunnel.sh`, the
  tunnel LaunchAgent installer, `intelligence/context-memory/show_context_graphiti.py`
  and the `make graphiti-health` alias are deleted. Memory health is
  `make memory-readiness`.
- **Kept.** `ops/memory/**`, `ops/graphiti/hydration/**`,
  `ops/graphiti/group_registry.yaml`, `ops/graphiti/graphiti_gate_lib.py`, the
  gate e2e scripts, the `graphiti-*.sh` lifecycle hooks, Infisical binding,
  `capabilities.yaml` and `surface_trust.py` are live and unchanged.
- Evidence and the recovery revision:
  `reports/legacy-retirement/retirement-receipt.json`. Boundary test:
  `tests/ops/scripts/test_makefile_capability_graph.py`
  (`test_legacy_provider_and_broker_are_retired`).

<!-- SESSIONSTART_NO_PLAN_LIST_V1 -->
## SessionStart does not list plans (2026-09-30)

Append-only. This supersedes only the "print `### Unbuilt plans`" sentences
in `SESSIONSTART_RECEIPT_HYDRATE_UNBUILT_V1`. That paragraph stays on disk.

- SessionStart does not read, rank, or display plans. No `audit_plans.py`
  call, no `### Unbuilt plans`, no `### Plan audit`. Harvest stays
  `/l9-pipeline-audit`. Shelf stays `/l9-audit-plans`.
- Tip activation (`ops/scripts/governance_activate_fresh.sh`) fetches
  `origin/main` on the SSOT clone before the tip decision. The fetch updates
  the tracking ref only. It does not checkout or reset. A failed fetch keeps
  the `ls-remote` sha.

<!-- SESSIONSTART_SSOT_DIVERGENCE_REPORT_V1 -->
## SessionStart reports SSOT divergence and does not pull (2026-09-30)

Append-only. This supersedes only the fetch sentence in
`SESSIONSTART_NO_PLAN_LIST_V1`. That paragraph stays on disk.

- `governance_activate_fresh.sh` does not fetch, pull, reset, or swap an
  existing SSOT clone. A pull from SessionStart collides with local commits
  and a dirty tree.
- The ceremony counts commits ahead and behind versus the `ls-remote` tip.
  The count uses objects already in the clone, otherwise a GitHub compare
  that does not update the clone. Unknown stays unknown.
- The Governance banner prints `ssot divergence: ahead=N behind=M`. When
  that is not `0`/`0`, it names `/ff` and does not run it.

<!-- SESSIONSTART_NO_FF_V1 -->
## SessionStart does not name /ff (2026-09-30)

Append-only. This supersedes only the "`/ff`" sentence in
`SESSIONSTART_SSOT_DIVERGENCE_REPORT_V1`. That paragraph stays on disk.

- `/ff` is not part of the SessionStart ceremony. The banner does not name
  it, and the ceremony does not offer a catch-up command.
- Ahead/behind counts stay. `detail=diverged` when the clone is not at the
  `ls-remote` tip. The clone is still not fetched, pulled, reset, or swapped.

<!-- LOCAL_VENV_INTERPRETER_AND_COMMAND_ROOT_V1 -->
## One local sync owner; the gate judges the tree the command runs in (2026-10-04)

Append-only. This supersedes only the `make venv` → `uv sync --locked --extra dev`
spelling in §5 and the "`cd` into an unrelated repository still does not redirect"
sentence's implied scope in §4's publish path. Those paragraphs stay on disk. Do
not fold them. Toolchain pins in §6 are unchanged; `uv.lock` is unchanged.

- **`ops/scripts/ensure_uv_environment.sh` is the only local sync owner.**
  `make venv` delegates to it. A raw `uv sync` in the Make recipe was a second
  door without `--no-build`, without the environment lock, without the
  in-progress marker and without import verification — and `venv` is the one
  capability exempt from the `gov-python` auto-prereq, so a broken environment
  reached for the weaker door.
- **The interpreter is host-native, explicitly.** Outside CI the sync passes
  `--managed-python` (feature-probed, because the floor pin is uv >= 0.8.0).
  uv otherwise prefers an already-active environment: an activated x86_64
  conda base on Apple silicon produced a Rosetta `.venv`, `uv.lock` has no
  x86_64 macOS `cryptography` wheel, and the wheels-only sync failed with
  "no binary distribution". That is an interpreter fault, not a lock fault —
  do not regenerate `uv.lock` for it. `make venv` previously hid it by
  compiling the sdist.
- **A `.venv` built for another architecture is re-synchronized**, not reported
  as cached. The host's architecture is `hw.optional.arm64` on Darwin, not
  `uname -m`, which reports the emulated architecture under Rosetta.
- **CI is excluded by design.** Every workflow provisions its interpreter with
  `actions/setup-python`, and `uv sync` must bind that one.
- **`effective_root` resolves the checkout the command actually runs in.**
  A second *clone* of the same repository (the SSOT at `~/.cursor-governance`
  beside a consumer checkout) is related by its normalized `origin` remote, not
  by a shared git directory; a relative `cd ../sibling` resolves against the
  reported root; and `make -C <dir>` / `--directory=<dir>` names the acted-on
  tree exactly as `WS=` does (`WS ?= $(CURDIR)`). `WS=` still wins over `-C`.
- **Resolution is not authorization.** A fork with a different `origin`, a
  non-repository directory, and an unrelated repository still do not redirect,
  and the L4 release receipt must still exist at the resolved root and bind its
  head SHA. Publishing from a second clone that holds no receipt is denied even
  when the session's checkout holds a valid one.

<!-- IMMUTABLE_PR_STACKED_REMEDIATION_V1 -->
## Scope-invariant PR remediation (2026-10-04) — refines `L9_PR_REMEDIATE_SPEED_V1` and §4.0 item 3

Append-only. ADR-0052, CANONICAL_LAW §6.2.10. Where `L9_PR_REMEDIATE_SPEED_V1`
or earlier text discussed remediator publish, this amendment is current.

- **In-scope surgical fixes:** Pushing commits advancing an open PR branch is allowed
  via `git push` (after local verify `make precommit-repo`) provided the changes modify
  only files that were already created or modified by the original PR.
- **Scope expansion requires a new stacked PR:** If remediation requires modifying,
  adding, or deleting any file outside the original PR's file footprint, direct `git push`
  to that PR branch is strictly forbidden. It must be published as a new stacked child PR
  via `PR_STACK=auto PR_REMEDIATE=0 make pr` to prevent uncoordinated conflicts with newer open PRs.
- **Merge trains over sibling fan-out:** Because strict rulesets require branches
  to be up-to-date with `main` before merging (`strict_required_status_checks_policy: true`),
  remediations must stack linearly on their parent heads. Child PRs merge bottom-up
  via `stack_safe_merge.py`, eliminating the \(O(N^2)\) branch-updating cascade and
  cross-PR conflicts on overlapping files.

<!-- PUBLISH_ASSURANCE_DECOUPLING_V1 -->
## L4 / publication assurance correction (2026-10-06)

Append-only. This section supersedes earlier active instructions that require
Recursive Alignment, Validate & Repair, `record-kernels`, `kernel_gate.py`, or
Program Execution as part of L4 or `make pr`.

1. L4 owns local-execution phase and exact-tree release authorization only.
   Finished work is `begin` when needed → `authorize-release` → `make pr`.
2. Recursive Alignment and Validate & Repair remain explicit audit/repair
   capabilities. They are not publication prerequisites and are never invoked
   by `make pr`.
3. `make pr` may perform its existing deterministic preparation writers before
   validation. The validation phase itself is observational and fail-closed.
   Failed or unresolved validation stops publication; it does not self-repair.
4. Any authored repair that changes tree content requires fresh
   `authorize-release`.
5. The provider-neutral autonomy runtime is root `autonomy/`. Surviving
   autonomy, L4, and publication tooling must not depend on
   `environment/program-execution/` or its `peer_execution` runtime.
6. Program Execution is an eviction target. PE-owned files may remain until
   their eviction slice, but surviving capabilities may not invoke or require
   them.

<!-- PROGRAM_EXECUTION_EVICTION_REACHABILITY_V1 -->

## Program Execution eviction reachability (2026-10-07)

This section supersedes earlier still-live operating text only where that
text positively routes through Program Execution.

- `l9-plan`, `l9-pe-campaign-activate`, and `l9-pe-nuggets` are retired from
  live skill discovery and routing.
- There is no live `make campaign` / Program Lock execution route.
- `l9-plan-simple` remains ordinary planning and does not absorb retired
  PE semantics.
- `l9-pipeline-audit` no longer treats Program Execution campaigns as a
  live audit surface.
- `/ff` no longer special-cases `environment/program-execution/campaigns/`.
- Generic generated-artifact remediation does not generate or validate
  the PE MANIFEST.
- Surviving agent, autonomy, L4, publication, readiness, and adapter
  surfaces must not require `environment/program-execution/`.
- Negative containment may continue to reference the PE tree until
  physical eviction.

<!-- HUMAN_GATED_MERGE_V1 -->
## Merge authority is a human grant (2026-10-12) — supersedes §3.2 "Invoking `/l9-pr-remediation` (Converge) is merge authorization" and every `authorize_merge.py --all-open` instruction

Operating form of CANONICAL_LAW §6.2.12. §3.2's Converge bullet and its
`--all-open` command are history and confer nothing; that command is now
refused.

- `/l9-pr-remediation` (Converge) remediates every open PR to merge
  readiness and stops at **MERGE_PENDING**. For each PR, report the exact
  head SHA, the CI and review status, its position in the stack order, and
  the grant command. Then keep working on independent PRs. Neither the
  invocation, green CI, an L4 release, nor `make pr` authorizes a merge.
- A merge requires a **human grant** that binds one repository, one PR and
  one exact head SHA, and expires within four hours. The human issues it in
  their own terminal, from any directory, and types the target back to
  confirm:
  `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --repo <owner/name> --pr <n> --head-sha <sha>`.
- Agents never run `authorize_merge.py`, never write
  `merge-authorization.json`, and never enable auto-merge.
  `ops/autonomy/merge_gate.py` denies all three.
- With a grant, merge oldest first through
  `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <owner/name> --pr <n> --head-sha <sha> --run`.
  It rechecks the live head first. A moved head or stale grant returns
  MERGE_PENDING (exit 3). Stack-safe method selection is unchanged.
- `L9_MERGE_AUTHORIZED=<reason>` stays the human session breakglass for the
  hook. It is not the ordinary approval path.

<!-- GITHUB_MERGE_AUTHORIZATION_V1 -->
## Human merge authorization on GitHub or in the operator's prompt, agent execution (2026-10-15) — supersedes the terminal-grant sentences in HUMAN_GATED_MERGE_V1

Operating form of CANONICAL_LAW §6.2.13. The §6.2.12 paragraphs above stay on
disk. Where they require a controlling-terminal transcription before an agent
may merge, or forbid every agent run of `authorize_merge.py`, this section is
current.

- A human authorizes one repository, one PR and one exact head. Two records
  count. **GitHub:** an `APPROVED` review on that head by a human with write
  access, or a review or comment whose body contains the exact line
  `authorize merge <owner>/<name>#<n>@<40-hex>`. **Operator prompt:** an
  explicit merge instruction the operator typed ("merge PR #735 after the
  checks pass", "fix and merge #735", "remediate and merge all currently open
  PRs in <owner>/<name>"), recorded at prompt submission by the host's own
  prompt hook (Claude `UserPromptSubmit`, Cursor `beforeSubmitPrompt`) into
  `~/.l9/autonomy/operator-merge-instructions.json`. No terminal transcription
  and no redundant GitHub comment are required.
- Only the operator's own words count, and only a clause directed at the
  agent (imperative or first person). A question, a request to audit, review,
  publish, build or remediate without merge intent, pasted or quoted text,
  text after a colon ("the report says: merge #735"), a third-person report
  ("the reviewer recommends that we merge #735"), a tool result, a PR
  description, a repository file, and a host-relayed turn (scheduled task,
  subagent report, cross-session message, webhook) record nothing. Clauses
  are read independently: "don't merge #735, but merge #736" cancels one and
  authorizes the other. A cohort instruction names the repository; the
  recorder snapshots that repository's open PRs from GitHub at recording time
  and the instruction covers exactly that snapshot — never a later PR, never
  one closed at the time and reopened since, never standing repository-wide
  authority; a snapshot that could not be taken covers nothing.
- An explicit cancellation ("do not merge #735 after all", "cancel the merge
  of #735", "do not merge any open PRs in <owner>/<name>") is recorded by the
  same hook as a revocation. The latest instruction wins: it withdraws every
  earlier operator authority over that PR (an issued grant included) and a
  GitHub record for it until the operator authorizes again, leaves other PRs
  alone, is honoured by the gate, the grant writer and the executor alike,
  and survives a restart because every path reads the same receipt store.
- The agent transcribes a recorded instruction into a head-bound grant with
  `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/authorize_merge.py" --operator-instruction --repo <owner/name> --pr <n> --head-sha <live sha>`,
  which refuses unless the PR is open, the head is live, the instruction
  covers it, and no L9-ORG-007 path is touched. Then it merges with
  `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <owner/name> --pr <n> --head-sha <sha> --run`
  and reads the merge back from GitHub (`MERGED` with the merge commit, else
  `UNVERIFIED`). Invocation, green CI, an L4 release and `make pr` are still
  not authorization.
- The instruction survives authorized remediation of the same PR: when the
  head moves, the old grant is dead, the agent verifies the new head and its
  readiness, issues a fresh grant from the same instruction, and merges only
  that head. Do not ask the operator again for a commit their remediation
  created. A new PR, a PR outside the cohort, an expired instruction (eight
  hours), or a change they did not describe needs a fresh instruction.
- L9-ORG-007 paths reject authorization by the PR author and accept no
  operator-prompt grant: a prompt proves no GitHub identity, so the required
  independent authorization is the GitHub record from a different human with
  write access. Bots do not authorize. A head that moved after the record is
  `MERGE_PENDING`.
- `merge_gate.py` allows an agent to run `authorize_merge.py` only as
  `--operator-instruction` backed by a live, uncancelled recorded instruction
  for that repository and PR whose receipt is bound to the live session: the
  PreToolUse event's `session_id` and `transcript_path` match the receipt's
  hook provenance and a human turn of that transcript carries the
  instruction. `authorize_merge.py` rechecks the same provenance and
  corroboration before writing. Agents never run the terminal mode, never run
  the recorder (other than `show`) or its host adapters, never write
  `merge-authorization.json`, `operator-merge-instructions.json` or a host
  transcript, never submit an approving review, and never post the
  authorization line. Force, `--admin` and auto-merge stay denied. Required
  checks remain GitHub's refusal.
- `L9_MERGE_AUTHORIZED=<reason>` stays the human session breakglass for the
  hook. It is not a standing autonomous-merge permission.
- Write access is the repository permission `admin`, `maintain`, or `write`.
  `author_association` is not that permission. An agent write of a review or
  comment whose body is not visible in the command is denied. Cursor registers
  no merge gate hook and its receipts cannot be bound to a verifiable session,
  so on Cursor the operator prompt channel is `BLOCKED_HOST_ORIGIN`: the
  recorder still writes the receipt for audit, `authorize_merge.py` refuses
  it, and the GitHub record is the authorization there.
- Assurance, two kinds. Host-enforced: the receipt carries the prompt hook's
  own provenance and a human turn of the same session in the host-written
  transcript carries the same text (Claude Code's `turnOrigin: "human"`,
  observed 2026-10-15, not a documented contract; its absence fails closed).
  Best-effort software restriction: the gate's name-based denial of agent
  runs of the recorder, its adapters, and writes to the receipt or a
  transcript. The second is a filter, not a proof; a same-account forger
  defeats both (§6.2.12 item 7). A receipt is not cryptographic proof of who
  typed it and establishes no GitHub identity. Do not claim more.

<!-- CHAT_MERGE_AUTHORIZATION_V1 -->
## An authorized owner's chat instruction is merge authorization (2026-10-16) — supersedes the L9-ORG-007, cohort-repository and quoted-example sentences of GITHUB_MERGE_AUTHORIZATION_V1 (CANONICAL_LAW §6.2.14)

- One natural instruction from the operator is the merge authorization:
  "merge these PRs", "go ahead and merge everything we just fixed", "merge
  all open PR’s in https://github.com/<owner>/<name>", "fix and merge #96
  through #99 when green". Never ask the operator to repeat it, to use
  special wording, to post a GitHub comment or approval, or for any other
  confirmation. Contextual objects resolve from the conversation when spoken;
  a bare `#n` or an unnamed cohort takes the repository the conversation or
  workspace establishes.
- Read the prompt hook's `additionalContext`: it says what was recorded, or
  exactly why nothing was, or that the recorder failed. Never report an
  authorization it did not record; when nothing was recorded, ask the one
  plain question that resolves it.
- `authorize_merge.py --operator-instruction` binds the grant to the
  session's live GitHub identity (the operator's account) and requires
  `admin`, `maintain` or `write` on the repository. The operator may be the
  PR author and the PR may touch L9-ORG-007 paths (`pyproject.toml`,
  `.github/workflows/**`, governance files). A GitHub record from a
  write-capable author counts too. Required checks, branch protection,
  review threads, stack safety and the exact head still decide.
- A cancellation never lapses; "stop, don't merge yet" withdraws every
  earlier operator authority until the operator authorizes again.

<!-- DIRECT_INVOCATION_MERGE_AUTHORIZATION_V1 -->
## A typed `/l9-pr-remediation` authorizes its fleet (2026-10-16) — supersedes the "user-typed invocation is not authorization" sentences of HUMAN_GATED_MERGE_V1 and GITHUB_MERGE_AUTHORIZATION_V1, §3.2's "--all-open" bullet, and the "§3.2 merge authority is unchanged" line of L9_PR_REMEDIATE_SPEED_V1 (CANONICAL_LAW §6.2.15)

- The operator typing `/l9-pr-remediation [repo]` authorizes remediating and
  merging that repository's open pull requests, each once `pr_board.py` says
  `merge` at its live head. Never ask for PR numbers or another approval; if
  the repository is ambiguous, ask only which one. Arguments asking for
  Diagnose, review-only, dry-run or no merge authorize nothing.
- Recorded by the host `UserPromptExpansion` hook (typed commands only); an
  agent's own Skill call, `/pr`, an MCP prompt, quoted slash text and relayed
  turns (including a subagent's hand-back) are not authorization. Read the
  hook's `additionalContext` for what was recorded.
- The parent agent — the one the operator spoke to — transcribes each ready
  member with `authorize_merge.py --operator-instruction` at its live head;
  `merge_gate.py` denies that run from a subagent (`agent_id`). Merge workers
  run only `stack_safe_merge.py --run` against the parent's grant, and a merge
  is reported only on `MERGED` with GitHub's merge commit.
- A stacked successor the remediation opens on a member's branch is covered
  once `authorize_merge.py` proves the lineage on GitHub; any other later PR
  is not. Moved heads and lapsed grants are re-granted from the same
  invocation; after eight hours one new invocation is needed. `--all-open`
  stays refused.
- §3.2's "Invoking `/l9-pr-remediation` (Converge) is merge authorization for
  all open PRs … `--all-open`" and L9_PR_REMEDIATE_SPEED_V1's "§3.2 merge
  authority is unchanged" are history: the receipt they describe is never
  issued.

## Merge-authority kill switch (2026-10-20) — suspends the merge-authorization sections above while disabled (CANONICAL_LAW §6.2.16)

- `ops/config/merge-authority.json` ships `"enforcement": "disabled"`. While it
  does, merge authorization is not checked on any surface, Cursor and Claude
  Code alike: when the operator asks for a merge in chat or invokes
  `/l9-pr-remediation`, merge each ready PR with
  `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo <owner/name> --pr <n> --head-sha <live sha> --run`
  (or `gh pr merge`). No grant, receipt or MERGE_PENDING.
- `--admin`, force-push and hard reset stay denied; GitHub's required checks
  and thread resolution still apply; `make pr` still never merges.
- `"enforcement": "strict"` restores the 2026-10-12 → 2026-10-16 sections above
  unchanged.

<!-- SECRETS_INFISICAL_STORE_V1 -->
## Infisical is the secret store; AWS stays Cursor's bootstrap (2026-11-02) — supersedes §8's "AWS name-inventory SSOT" and "Infisical (long-term values)" paragraphs and its GitHub-authority ref

Append-only. Law: `CANONICAL_LAW.md` §14.1; decision: ADR-0053.

- **Add a secret:** create it in Infisical project `cursor-governance` (`prod`,
  `/`) under a bare env-var name, then add the name to `root_env_keys` in
  `ops/secrets/infisical-cursor-governance.yaml`. Never AWS first.
- **Bind / check:** `ops/secrets/capability_bind.py --check NAME` (a legacy
  `openclaw-igorbot/<svc>#<key>` ref is accepted and translated by
  `ops/secrets/legacy_refs.py`). `make secrets-check NAME=…` runs the same
  check. Skill: `l9-secrets` (was `l9-aws-secrets`).
- **GitHub (§14):** the one PAT is Infisical `GITHUB_TOKEN`.
- **AWS (`openclaw-igorbot/*`):** Cursor's bootstrap credential source (in place of a `.env`), unchanged —
  never where a new secret is added.
  `make secrets-aws-sync` / `make secrets-aws-check REF=…` keep the old
  operator tools reachable under names that say what they are.

<!-- L9_AUDIT_PLANS_REFINE_ONLY_V1 -->
## `/l9-audit-plans` is leftover-todo refine only (2026-11-03) — supersedes the shelf-organizer phrasing in `L9_AUDIT_PLANS_V1`, `L9_PIPELINE_AUDIT_V1`, `L9_PLAN_AUDIT_ABSORBED_V1` and `SESSIONSTART_NO_PLAN_LIST_V1`

Append-only. Those paragraphs stay on disk; where they call `/l9-audit-plans`
the plans-store shelf organizer, or point at `commands/l9-audit-plans.md`,
this section governs.

- `/l9-audit-plans` resolves to skill `l9-audit-plans`
  (`skills/l9-audit-plans/SKILL.md`); there is no `commands/` file.
- It refines leftover todos of plans already in `stale/` or `built/` (fold or
  compile onto a same-concern plan). It **moves no `.plan.md` file** between
  folders. `skills/l9-audit-plans/scripts/shelf_plans.py` is retired
  (`scripts/_archived/`) and must not run or be restored.
- Moving spent root plans stays with `/l9-pipeline-audit` / `/plan-audit
  --archive-spent` (`skills/l9-pipeline-audit/references/surfaces.md`).
  SessionStart still neither reads nor moves plans.

<!-- REPO_EXECUTION_V2_FACADE_V1 -->
## Root Makefile is the make-v1 facade; the capability graph lives in Repo.mk (2026-11-05) — supersedes "the root Makefile owns composition, the registry and introspection" wherever stated above

Append-only. l9-ci-core enrolls Cursor-Governance in **required** Repository
Execution V2 verification (Core `contract-policy.json`, projected from the org
repository registry). Its required `Analyze (central Core)` check fails any
repository without the V2 contract.

- `.l9/repo-workflow.json` declares `l9.repo-execution/v2`, facade `make-v1`,
  phases `setup`, `validate`, `check`, `test`.
- The root `Makefile` is Core's generated facade, byte-for-byte (verified by
  Core on every PR). **Never edit it**; it includes `Repo.mk` and routes each
  phase to one `repo-*` leaf.
- `Repo.mk` (canonical, additive-only) owns what the root `Makefile` owned:
  shared variables, `ops/make/*.mk` composition, `L9_TARGETS`, the single
  `L9_CONSUMER_SAFE_TARGETS` authority and introspection (`make capabilities`,
  formerly `make help`; `make help` now lists the facade phases).
- Leaves reuse existing capabilities: `repo-setup` → `venv` (installs
  `uv==0.12.1` if absent), `repo-validate` → `uv-lock-check rules-validate`,
  `repo-check` → `lint-ruff-full`, `repo-test` → `pytest-suites` (the former
  `test` recipe). `make test`, `make pr` and every other target keep working.

<!-- CI_PARITY_CORE_GATE_AT_PUBLISH_V1 -->
## `make pr` runs Analyze (central Core)'s Biome and SDK Semgrep gate (2026-11-06) — amends CI_PARITY_HOSTED_CLAUDE_V1

Append-only. #829 met two required Core checks only in CI: Biome and the SDK
Semgrep gate. The local gate had neither — it never ran Biome, and its Semgrep
scan used this repository's rules, not Core's.

- **Two lanes at publish.** `make pr`'s reader wave runs
  `ops/ci_parity/run.py --gate HEAD --lanes biome,semgrep-l9` on non-Cursor
  surfaces (Cursor stays unchanged). Exit 2 fails the gate. CodeQL and every
  other lane stay with CI and the commit-time hooks.
- **Core's tools at Core's pins.** `tools.yaml` stays the one pin source:
  Biome 2.5.8 at Core's locked sha256, Semgrep 1.171.0, and the `l9-ci` SDK at
  the revision `org-ci.yml` provisions. A `ci_ref` with `repo:` points into
  l9-ci-core; `validate_manifest.py --remote` reads it, and `make pr` prints a
  re-pin warning when Core has moved.
- **Core's verdict, not a re-implementation.** `semgrep-l9` runs the SDK's
  `semgrep run` and `gate evaluate` with the SDK source at
  `.l9/runtime/sdk/source` and Core's bundled `pr_fast` governance staged under
  `.l9/runtime/org-governance`, exactly where org-ci puts them. It blocks on
  whatever Core's gate blocks, across the whole tree. Biome blocks on any
  finding in a changed file. Replaying #829's pre-fix commit reports the same
  seven findings Core reported.
- **Unchanged.** An absent tool or an unstageable gate is a reported skip, not
  a pass and not a block. `L9_CI_PARITY=0` disables it. CI stays authoritative.

<!-- PROGRAM_EXECUTION_MANUAL_STAGE_V1 -->
## Program Execution manual stage (2026-11-12) — supersedes "Program Execution eviction reachability (2026-10-07)" and item 6 of the 2026-10-06 L4 / publication assurance correction

Append-only. Operating form of CANONICAL_LAW `PROGRAM_EXECUTION_MANUAL_STAGE_V1`.
Items 1–5 of the 2026-10-06 correction are unchanged.

- Program Execution is connected to root autonomy and runs **only when the
  operator explicitly asks for a campaign**. Do not start, resume or offer to
  run one on your own initiative. Do not set `L9_PE_OPERATOR_INVOCATION`
  yourself: it carries the operator's words for that run, verbatim.
- When the operator does ask, the entry is
  `environment/program-execution/scripts/run_campaign.py`. There is still no
  `make campaign` and no live `l9-pe-*` skill; `l9-plan`,
  `l9-pe-campaign-activate` and `l9-pe-nuggets` stay archived.
- The runner refuses, and the refusal is the answer, when: the surface profile
  has no `campaign_execution` block or an unknown stage; no operator statement
  is present; the coding-agent execution projection is not verified and
  admitted (it needs a `Quantum-L9/.github` checkout whose HEAD is its main,
  `L9_AUTHORITY_ROOT`); the concurrency policy exceeds the autonomy profile's
  lanes. Do not work around any of them.
- A campaign ends at verified local commits. Publish separately with
  `PR_REMEDIATE=0 make pr`.
- Root autonomy, L4, publication, readiness and the host hook wrapper still do
  not require `environment/program-execution/`. Program Execution's tests are
  not yet part of the generic `make pr` gate; run them directly.

<!-- PROGRAM_EXECUTION_MAKE_PR_FINISH_V1 -->
## Program Execution finishes with the SSOT make pr (2026-11-13) — supersedes "A campaign ends at verified local commits" in the 2026-11-12 manual-stage section and the §3.3 campaign `PR_BASE` rule for Program Execution

Append-only. Operating form of CANONICAL_LAW `PROGRAM_EXECUTION_MAKE_PR_FINISH_V1`.

- A campaign the operator asked for runs to its `pr` stage by default and
  publishes itself: the runner calls the governance SSOT
  `make -C <SSOT> pr WS=<campaign integration worktree>` with
  `PR_REMEDIATE=0`. Do not publish a campaign by hand, and do not open a
  second pull request for it.
- The pull request's head is `campaign/<campaign_id>`; its base is the
  target's remote default (`origin/main` here). It is converged and merged
  like any other pull request, through `/l9-pr-remediation`.
- `until=execute` still stops at verified local commits.
- When the `pr` stage fails, read `runtime/publication.log` in the campaign's
  pec workspace and repair what the gate reported, then resume the campaign.
  Do not push or open the pull request another way.

<!-- PROGRAM_EXECUTION_REGISTERED_STAGE_V1 -->
## Program Execution registered stage (2026-11-13) — supersedes "There is still no `make campaign`" in the 2026-11-12 manual-stage section

Append-only. Operating form of CANONICAL_LAW `PROGRAM_EXECUTION_REGISTERED_STAGE_V1`.

- When the operator asks for a campaign, the entry is:
  `L9_PE_OPERATOR_INVOCATION="<their words>" make -C "$HOME/.cursor-governance" campaign INTENT=<path> WS="$PWD"`.
  Classify the input first with `make campaign-check-input INTENT=<path> WS="$PWD"`.
  `INTENT` is resolved against `WS` when relative.
- `/coding-agent on` must be active in that session and that `WS` first. The
  runner refuses `CODING_AGENT_MODE_OFF` otherwise; turn it on, do not work
  around it, and never set `L9_PE_MODE_WORKSPACE` to a workspace the operator
  did not turn it on in.
- Do not start, resume or offer to run a campaign on your own initiative, and
  never set `L9_PE_OPERATOR_INVOCATION` yourself.

<!-- PROGRAM_EXECUTION_PLANNER_V1 -->
## l9-plan plans campaigns; Program Execution eviction withdrawn (2026-11-13) — supersedes the "stay archived" clause of the 2026-11-12 manual-stage section, "Program Execution's tests are not yet part of the generic `make pr` gate", the 2026-10-07 eviction-reachability section, and the `make campaign INTENT=` → `l9-pe-campaign-activate` row

Append-only. Operating form of CANONICAL_LAW `PROGRAM_EXECUTION_PLANNER_V1` and
`PROGRAM_EXECUTION_EVICTION_WITHDRAWN_V1`.

- When the operator invokes `/l9-plan` for a campaign, write the PLAN_DOCUMENT
  with per-todo `validation` and `acceptance`, then run
  `python3 skills/l9-plan/scripts/render_campaign_source.py <plan.json>`. Only
  `ADMITTED` is a deliverable; hand the operator the printed `make campaign`
  line. Do not run it yourself.
- `make campaign` runs the campaign itself (`ops/make/campaign.mk`); it no longer
  routes through the archived `l9-pe-campaign-activate` skill. Those archived
  packs are the runner's compile library, not skills to invoke.
- Program Execution's tests are part of the generic gate: the
  `claude-code-autonomy` and `program-execution-controller` suites in
  `ops/config/python-contract.json` run them in `make pr` and CI.
- Program Execution is not an eviction target. Do not plan its removal. Keep
  root autonomy, L4 and publication independent of it.
- The `make program-execution-*` targets in §13 live in the uncomposed
  `ops/make/program-execution.mk`; run them from the governance root as
  `make -f ops/make/program-execution.mk PYTHON=.venv/bin/python <target>`.

<!-- CI_PARITY_CONSTELLATION_SCOPE_V1 -->
## `semgrep-l9` stages Core's constellation-scoped policy (2026-11-13) — amends CI_PARITY_HOSTED_CLAUDE_V1 and its 2026-11-06 amendment

Append-only. l9-ci-core #237 (activated by #238) binds the four Gate routing
rules (`requests-direct-node-dispatch`, `httpx-direct-node-dispatch`,
`hardcoded-peer-node-url`, `gateclient-bypass-execute`) only to a repository
whose `.l9/ci.json` declares `product_kind: node`. The lane kept staging the
unscoped policy, so `make pr` blocked Gate_SDK and Constellation.Gate on rules
Analyze (central Core) does not block them on.

- **Core's resolver, not a copy.** `semgrep-l9` fetches Core's
  `resolve-consumer-metadata` and `resolve-governance` actions at `core_ref`
  (byte for byte, cached per Core commit) and runs them the way org-ci does:
  the first reads the scanned tree's `.l9/ci.json`, the second takes its
  `product-kind` and stages the policy and identity maps. No rule list or
  scoping logic lives in this repository.
- **Non-node.** The Gate routing rules run and are reported as `note`; they
  cannot block. Every other rule blocks exactly as before.
- **Node.** The policy is unchanged; the routing rules block.
- **Refusal blocks.** When a Core action exits non-zero (for example an
  inadmissible `product_kind`), Core fails the job before Semgrep runs, so the
  lane blocks with Core's message (`core/resolve-consumer-metadata` or
  `core/resolve-governance`). This narrows the 2026-11-06 "an unstageable gate
  is a reported skip" only for Core's own refusal; failing to fetch Core or the
  SDK is still a reported skip.

## Memory hook relay on cloud sessions (2026-11-16) — CANONICAL_LAW §8.11

Append-only. On a Claude Code cloud session (`CLAUDE_CODE_REMOTE=true`) hook-lane
memory writes are not written locally: they are queued in
`<repo>/.l9/memory/relay/outbox.jsonl`, and the Stop hook asks you to make each
listed call on the account-managed L9 Memory connector and acknowledge it with
`python -m ops.memory.relay ack <id> --receipt <receipt_id>`. Shared-store
hydration is `memory_hydrate` on that connector. `L9_MEMORY_HOOK_CARRIER=local|relay`
overrides the default. ADR-0054.

<!-- MEMORY_RELEASE_300_HOSTED_V1 -->
## Memory 3.0.0 hosted release (2026-11-16)

Append-only. Tag `v3.0.0` is the admitted hosted Memory release (source
`d8b33870c33dc4625f177282c5e99c888356efd8`), deployed 2026-11-16 by
Quantum-L9/l9-deploy run `43786931510`. Hosted MCP is authenticated
Streamable HTTP (CANONICAL_LAW §8.10 and §8.13). This checkout's bound
package remains `l9-graphite-memory==2.6.0` until a separate rebind. The
3.0.0 wheel is not on PyPI. Do not install 3.0.0 over that pin.

<!-- INFISICAL_VAULT_IS_THE_GRANT_V1 -->
## A vault name is the grant (2026-11-19)

Append-only. A name in Infisical project `cursor-governance` prod `/` is
authorized to bind when the task needs that system. `allowed_names()` is the
committed `root_env_keys` mirror plus one `viewSecretValue=false` listing, so
a new vault name is usable before the next commit. A listing failure uses the
mirror. Values stay in-process.

`CLAUDE_INFISICAL_CLIENT_SECRET`, `INFISICAL_CLIENT_SECRET`, and
`L9_INFISICAL_CLIENT_SECRET` are refused. The identity is used, never
re-issued. `operator_only_keys` is empty. `GITHUB_TOKEN` is the default GitHub
credential. `GITHUB_CLASSIC_PAT` binds when the task needs it. `make pr` still
does not require `SONAR_TOKEN` or `SEMGREP_APP_TOKEN`.

SessionStart prints the authorized name catalog and still probes only
`SEMGREP_APP_TOKEN`, `SONAR_TOKEN`, `GITHUB_TOKEN`, and `CONTEXT7_API_KEY`.
Stdio MCP servers whose env name is a vault name spawn through
`run_vault_mcp_bridge.sh spawn`. The child environment receives the bind.
`master.mcp.json` and a rendered config keep placeholders.

## Core's toolchain lock owns CI tool versions (2026-11-20) — supersedes the bandit, pip-audit, pre-commit and uv rows of the § toolchain table

`Quantum-L9/l9-ci-core` `.github/actions/install-consumer-ci/toolchain-lock.json`
is the one source of CI tool versions (operator decision 2026-11-20; Python is
3.12). Every pin this repository carries for a tool that lock names equals the
lock: bandit `1.8.6`, pip-audit `2.9.0`, pre-commit `4.4.0`, pip `26.2.1`
(resolved in `uv.lock`; pip arrives only transitively, and Dependabot now
ignores it), and uv `0.13.8` wherever a workflow installs uv. `Repo.mk`
`repo-setup` still names uv `0.12.1`: that line is append-only protected and
its rewrite waits for a human root-file authorization.
ruff, mypy, pytest, biome and semgrep already matched. "l9-ci-sdk wins over
l9-ci-core" in `ops/scripts/run_pr_security.sh` is withdrawn. A bump lands in
Core's lock first; this repository follows it and never leads it. Core's
`check-toolchain-alignment` action reports any declaration that drifts.
## Two dead CI workflows retired (2026-11-20) — supersedes "lint-autofix is the only generated janitor" and the `lint-autofix.yml` post-merge-janitor sentence

Campaign L9-CI-UNIFIED-LEVERAGE v1.7.1, lane CG-CUTOVER item 2.

- `lint-autofix.yml` opened its cleanup pull requests with `GITHUB_TOKEN`, so
  they never got required checks (campaign finding T46). Retired rather than
  given an App token: ruff check and format are required pre-merge
  ("Lint and Type Check", and Core repo-check) and also run on `merge_group`,
  and `governance-self-check` on `push` to `main` runs
  `sync_generated_artifacts.py --force --check --json` and fails on any diff,
  so drift on `main` is a red check, not a silent state a janitor must sweep.
  Local repair stays `make precommit-repo`.
- `on-org-update.yml` ran `scripts/sync_ci_from_pack.py`, which does not exist
  here, and `Quantum-L9/.github` retired the `on-org-update` seed category and
  forbids the file in every repository class (`policies/repo-classes.yml`).
- `l9-lint-test-node.yml` (SDK `l9-biome-scan.yml@f546f122`, deleted on SDK
  main) is **kept** for now. Core "Analyze (central Core)" runs the same Biome
  2.5.8 blocking on the same `biome.json` (run 44819081765, job 136574965996,
  PR #1088 head `4accb109`, `BIOME_STATUS: pass`), but that is a known-good
  witness only, and `L9-CI-CORE-004` keeps a consumer check until
  `CURSOR_CANARY_PASS`. It retires once a known-bad Biome witness fails both
  jobs and the canary passes.

## Semgrep 1.186.0 (2026-11-21) — supersedes "Semgrep 1.171.0" in § `make pr` runs Analyze (central Core)'s Biome and SDK Semgrep gate

- l9-ci-core #339 (`acb73463`) activated Semgrep 1.186.0 organization-wide:
  `install-consumer-ci/toolchain-lock.json` and the hash-locked
  `install-semgrep/locks/semgrep-1.186.0.txt`.
- `ops/ci_parity/tools.yaml` follows it (`version`, `expect` and the `ci_ref`
  `contains` line), so `validate_manifest.py --remote` and the `make pr` drift
  check pass again. The tools.yaml pin rule is unchanged: it follows Core's
  lock, never leads it.

<!-- REPO_EXECUTION_V2_FACADE_V2 -->
## Root Makefile is the make-v2 facade; PR tests are the bounded `test-fast` (2026-11-23, issue #1162) — supersedes the facade, phases and `make test` lines of "Root Makefile is the make-v1 facade"

Append-only. Core's required `Analyze (central Core)` check judges the test
expense of every `pull_request`, `merge_group` and `push`. Under make-v1 those
events ran `make test` → `repo-test` → the whole registry suite, which the
judge cannot prove bounded, so the check failed on every pull request.

- `.l9/repo-workflow.json` declares facade `make-v2`, phases `setup`,
  `validate`, `check`, `test-fast`, `test`.
- The root `Makefile` is Core's `tools/l9_repo/facades/make-v2.mk`, byte for
  byte (last changed `2308c2c`, #358; sha256 `7ac0aec8e961d2b7…`). Still
  **never edit it**. `tests/ops/scripts/test_makefile_capability_graph.py`
  pins the bytes.
- `Repo.mk` gains the `repo-test-fast` leaf: one `pytest` call over the literal
  list `REPO_TEST_FAST_PATHS` (`tests/ops/autonomy`, `tests/ops/scripts`,
  `ops/skill_routing/tests`, `environment/agents/adapters/cursor/tests`) with
  its own measured `--cov-fail-under`. Keep that list literal: no `.`, no
  `tests`, no `$VAR`, no registry runner.
- `make test` is unchanged and remains the whole suite. Core runs
  `setup validate check test-fast` on judged events and
  `setup validate check test` on every other event.
- `l9-lint-test.yml` "Test Suite" runs `make test-fast` on `pull_request`,
  `merge_group` and `push`. The registry runner `--profile ci` (the whole
  suite) runs on a nightly `schedule` and on `workflow_dispatch` only. The CI
  changed-file selection retired from that workflow. Local `make pr` keeps its
  changed-file gate (`run_pr_gate.sh`) unchanged.
- Every target and verb is still reachable: before and after the move, make's
  database lists the same targets plus `test-fast` and `repo-test-fast`.

## `l9-lint-test-node.yml` retired (2026-11-30) — supersedes the `l9-lint-test-node.yml` "is **kept** for now" bullet in § Two dead CI workflows retired (2026-11-20)

Append-only correction. That bullet (AGENTS.md line 2639) no longer describes
the tree.

- Commit `e68458b` deleted `.github/workflows/l9-lint-test-node.yml`. Its only
  job called SDK `l9-biome-scan.yml@f546f122`, which the SDK had deleted. The
  bullet's own retirement conditions held: a known-bad Biome witness failed
  both jobs, and `CURSOR_CANARY_PASS` is recorded (#1112).
- Biome now runs only in Core's required "Analyze (central Core)" check:
  `biome ci`, blocking, digest-locked 2.5.8, on this repository's `biome.json`
  (pin and parity: `ops/ci_parity/tools.yaml`, `biome`). On non-Cursor
  surfaces `make pr` runs the same gate locally (§ `make pr` runs Analyze
  (central Core)'s Biome and SDK Semgrep gate). On a Cursor host it does not:
  `_gate_run_ci_parity` in `ops/scripts/run_pr_gate.sh` skips it, as it does
  under `L9_CI_PARITY=0`, so Biome runs only later, in CI.
- `.github/workflows/l9-lint-test.yml` is the one consumer lint/test workflow
  left for that role: "Lint and Type Check" (ruff, mypy) and "Test Suite". It
  does not run Biome.

## Claude Code memory transport (2026-12-01) — supersedes "Cloud Web/Mobile memory uses HTTPS Graphiti (`GRAPHITI_MCP_URL=…/graphiti/mcp`); see ADR-0006 + ADR-0051" in § Claude Code gold-standard pack

Append-only correction. That sentence (AGENTS.md lines 164-166) no longer
describes the tree.

- No Claude Code surface uses a `GRAPHITI_MCP_URL` or raw Graphiti HTTP. The
  provider route is forbidden, and no surface holds a provider URL or bearer
  (CANONICAL_LAW §8.2, §8.10).
- Memory 3.0 reaches Claude Code only through the claude.ai account connector
  (native authenticated Streamable HTTP, public PKCE client
  `claude-account-connector`). Its descriptor is
  `environment/agents/adapters/claude-code/account/memory-oauth-connector.yaml`,
  generated from `ops/config/memory-auth0-onboarding.yaml`. No project MCP
  entry exists: `mcp.template.json` lists the former `l9-graphite-memory` stdio
  entry in `_retired_servers`.
- The same connector serves `claude-code-web` and `claude-code-cli`. The cloud
  host passes it into a cloud session. The terminal CLI fetches it itself, but
  only when the active credential is a claude.ai subscription login. The route,
  the exclusions and the tool prefixes are in
  `environment/agents/adapters/claude-code/account/README.md`.

## One owner per pull-request test and scan (2026-12-02, CI-DEDUP-CG) — supersedes the "`l9-lint-test.yml` "Test Suite" runs `make test-fast` on `pull_request`, `merge_group` and `push`" bullet in § Root Makefile is the make-v2 facade; PR tests are the bounded `test-fast`

Append-only correction. That bullet (AGENTS.md lines 2679-2682) no longer
describes the tree. Owner direction 2026-12-02 ("No duplicate tests."); the
spec, the proving pairs of runs and the saving are in `docs/ci/CI-DEDUP-CG.md`.

- On `pull_request` and `merge_group`, `make test-fast` has one owner: Core's
  required "Analyze (central Core)" check, which runs `setup validate check
  test-fast` on those events. "Test Suite" keeps its required name and always
  runs and concludes (#136); on those events it runs only
  `ops/scripts/validate_python_contract.py`, the stdlib test-topology drift
  validator. It still runs `make test-fast` on `push` to main, and the registry
  runner `--profile ci` on `schedule` and `workflow_dispatch`.
- `governance-self-check.yml` runs the skill-plane suites
  (`ops/skill_routing/tests`, `environment/agents/adapters/cursor/tests`, the
  `make skill-plane-test` gate) only on `workflow_dispatch`. On every other
  event both paths run inside `make test-fast` (`REPO_TEST_FAST_PATHS`).
- CodeQL on pull requests and merge groups has one owner: Core's org-ci
  `codeql` job (security-extended, blocking). `codeql.yml` no longer triggers
  on `pull_request`; it still runs on `push` to main (SARIF upload) and on
  `workflow_dispatch`. `codeql-nightly.yml` is unchanged.

## Auditor tests reach a lane PR placeholder-first (2026-12-03, pec-hardening-2026-12 Q14)

Append-only. Decision of master CTO session_01FYrDGZqNxLcMEnYvoD6VhW in CTO ANSWER Q14 (option B), recorded on the
campaign ledger `docs/campaigns/12-03-26/pec-hardening/PATCH_LEDGER.md` (row F3, issue #1484). No gate changes.

Two rules meet here, and both stand:

- The file-scope push gate (`ops/autonomy/first_publication_gate.py`, ADR-0052) refuses any push that adds a new file
  to an open pull request.
- The CTO protocol's one-PR-per-lane invariant requires the auditor's failing tests to land on the lane's own pull
  request.

The permanent path between them is placeholder-first:

- Before audit, the lane spec names the auditor's test path: `<builder test stem>_audit.py`, beside the builder's main
  test file, under a test directory that a required check collects.
- In the lane PR's first push, the builder commits that path as an empty placeholder (a module docstring only), so the
  path is inside the PR's scope. The builder never edits it afterwards.
- The auditor fetches the head, merges it (never rebases or forces), writes its tests into that file and pushes. Every
  audit verdict records the file's sha256 at the audited head.
- A placeholder is never empty at a head reported `ready`. Either the auditor fills it, or the builder removes it
  before reporting ready.
- Auditor fixtures are never secret-shaped. Use plainly inert markers such as `FAKE-NOT-A-SECRET-<n>`: secret scanners
  read history, so a sentinel that was later replaced still fails them.

Letting the gate itself admit auditor test paths would amend CANONICAL_LAW §6.2.10 item 2, and would need an auditor
identity that is not self-declared. That remains an owner option and is not adopted here.

<!-- AGENTS_STRUCTURAL_CORRECTIONS_V1 -->
## Structural correction amendment (2026-12-06) — CG-ARC-01 MD-08; corrects citations and facts, changes no doctrine

Append-only. Campaign CG-ARC-01 r3.2, lane ARC-L
(`docs/campaigns/CG-ARC-01/lanes/ARC-L.md`). Every paragraph above stays on
disk as written. This amendment grants no authority and changes no status.
Each entry names a defect, its coordinate at `59302a8`, and the reading that
applies from now on. The companion law entries are in `CANONICAL_LAW.md`
`LAW_STRUCTURAL_CORRECTIONS_V1`.

1. **A1 — `SESSIONSTART_SECRETS_PLANE_V1` appears twice.** "SessionStart owns
   the secrets plane (2026-09-07)" appears at lines 1452–1474 and again at
   lines 1510–1532, and the two bodies are identical. Corrected reading: it is
   one section. The second copy adds nothing and supersedes nothing. Cite the
   first.
2. **A2 — `ops/autonomy/kernel_gate.py` does not exist.** It is named at lines
   1000, 1021, 1066, 1482, 1563, 1665, 1670, 1676 and 1679 (`precommit`,
   `record`, `apply-report-template`, "tree latch"). Corrected reading: there
   is no such file, so no tree-kernel latch, receipt or record step runs.
   Those instructions are inert, and they were already superseded by "L4 /
   publication assurance correction (2026-10-06)"
   (`PUBLISH_ASSURANCE_DECOUPLING_V1`, this file) and `CANONICAL_LAW.md`
   `PUBLISH_ASSURANCE_DECOUPLING_V1` item 2 (the latch is retired). The finish
   path is `l4_local.py authorize-release` then `PR_REMEDIATE=0 make pr`.
3. **A3 — Wrong hook filename.** Line 958 reads
   "kernel hook: `ops/hooks/plan-kernel-gate.py`". Corrected reading: the file
   is `ops/hooks/plan_kernel_gate.py`.
4. **A4 — "Claude Code desktop" and "Claude Code Mobile" are not surfaces.**
   "One finish path (2026-08-29)" names them as surfaces at line 1061, and
   again as "Desktop and Mobile" at lines 1066–1067. The canonical surface
   registry (`generated/governance/canonical_identity.yaml`, projected from
   `Quantum-L9/.github`) records exactly two Claude Code surfaces,
   `claude-code-cli` and `claude-code-web`. It records `claude-code-desktop`
   and `claude-code-mobile` only as historical actor aliases of
   `claude-code`. Corrected reading: at those lines, read "Claude Code
   desktop", "Claude Code Mobile" and "Desktop and Mobile" as "Claude Code
   (`claude-code-cli` and `claude-code-web`)". The finish-path instruction
   already applies to every surface, so no obligation changes. The tree-kernel
   sentence at lines 1066–1067 is inert under A2.
5. **A5 — "Do not invent root `ARCHITECTURE.md` or `INVARIANTS.md`" (lines
   793–794).** Both files exist and are registered as `managed` in
   `ops/config/root-file-protection.json`. Corrected reading: they are the
   repository's architecture index and invariant index. The prohibition means
   do not create competing copies, and it does not deny that they exist. Edit
   them in place under the `managed` rule and refresh them through skill
   `l9-update-agent-docs`.
6. **A6 — A superseded memory pin in `MEMORY_RELEASE_300_HOSTED_V1`.** Lines
   2585–2586 name 2.6.0 as this checkout's bound package "until a separate
   rebind". The rebind has since happened, and the 2.6.0 statement is
   superseded. Corrected reading, a
   version-pin fact only and the same reading as `CANONICAL_LAW.md`
   `LAW_STRUCTURAL_CORRECTIONS_V1` item C7: this checkout's bound package is
   `l9-graphite-memory==3.4.5`, with the `postgres` extra at the same pin
   (`pyproject.toml:32,36`; `uv.lock`). `ops/config/memory-binding.json`
   `source.ref` is `e2784039bdd65c998af249dea46c3f91cd7ee08f`, at tag `v3.4.5`.
   The rest of that section stands: the hosted v3.0.0 release, the Streamable
   HTTP transport, and "do not install 3.0.0". The binding file is the live
   pin.

This amendment changes no rule, gate, test, status or admission field.

<!-- ORG_LAW_CONFLICT_RULINGS_V1 -->
## Org-law conflict rulings (2026-12-06) — CG-ARC-01 ARC-C; CF-01, CF-02, CF-03, CF-05

Append-only. Lane ARC-C (`docs/campaigns/CG-ARC-01/lanes/ARC-C.md`). The
`.github` Foundation CTO ruled AGREE on each item below. Org law is cited by
id at `Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39` and is
not restated here. The paragraphs named below stay on disk. Each entry gives
the reading that governs from now on. This section grants no authority, admits
nothing, and changes no status. Where an entry names code, this lane did not
change that code, and whether the code conforms is UNKNOWN until it is shown.

1. **O1 — CF-01, audit holds (AG-A62).** `L9_PR_REMEDIATE_AUDIT_VELOCITY_V1`
   (lines 1915–1919) says "Absent or stale is not a hold." That sentence
   conflicts with L9-AUDIT-001 (`semantics/invariants.yaml:359-376`) and is
   superseded. Corrected reading:
   - Where a change requires an audit, an absent or stale same-head audit
     verdict sets `hold_merge`, and so does an unresolved one.
   - A change that does not require an audit carries an explicit
     no-audit-required declaration. Absence of an audit is never read as that
     declaration.
   - The concurrency sentences at lines 1920–1921 (independent
     non-overlapping remediations) are unchanged. Merge is what holds, not
     remediation.
   - Realizers: `skills/l9-pr-remediation/scripts/require_audit.py` and
     `ops/autonomy/pr_fleet.py plan --audit-bind`.
2. **O2 — CF-02, retirement banner (AG-004-08).** RETIRED: the sentence
   "Fail-open on missing `gh` telemetry" (lines 302–303). It conflicts with
   L9-UNKNOWN-001 (`semantics/invariants.yaml:84-92`): an undeterminable
   collision state cannot be treated as no collision. The governing text is
   `rules/53-pr-overlap-guardrail.mdc:62` (autonomous publication fails closed
   on missing telemetry) and rule 96 invariant E6. The rest of that paragraph
   stands, and so does its fail-closed clause.
3. **O3 — CF-03, vault capability contract (AG-A88).** "A vault name is the
   grant" (`INFISICAL_VAULT_IS_THE_GRANT_V1`, lines 2590–2595) is replaced, as
   a reading, by this contract. It is an OPERATING-REALIZATION that narrows
   L9-CAPABILITY-001 (`semantics/invariants.yaml:173-179`). It adds no global
   primitive. A vault name is a declaration, never a grant. The contract has
   four distinct states:
   - **declared:** the name is in `allowed_names()`, meaning the committed
     `root_env_keys` mirror or the `viewSecretValue=false` listing.
   - **authorized-to-bind:** declared **and** needed by the current task. It
     holds iff both hold. Need is shown by the task, not by the name.
   - **available:** the value resolves in-process from Infisical project
     `cursor-governance` as this surface's machine identity.
   - **invocable:** the bound capability may be exercised by the command or
     tool in question under every gate that applies to it.

   Authorized-to-bind contains declared by its own definition. No other state
   implies another. Available does not make a capability invocable, and
   declared does not make it authorized-to-bind. Admission is not a state this
   repository asserts. The refused identity secrets, the empty
   `operator_only_keys` and the SessionStart probe list in that section are
   unchanged.
4. **O4 — CF-05, where this file sits.** The order in lines 8–9
   ("`CANONICAL_LAW.md` > `ops/autonomy/surface_profile.yaml` > this file >
   skills") is the order inside the org `authority_order` tier
   `repository_governance_files` (`policies/ORG_INVARIANTS.yaml:82-89`).
   - `.github` global semantics (ADR-001:6-8) and org policy rank above it.
   - Workspace conduct stays in `CANONICAL_LAW.md` (ADR-035:58-64).
   - This file may only narrow or strengthen org law (L9-MONOTONIC-001).
   - See `CANONICAL_LAW.md` `ORG_AUTHORITY_ABOVE_CG_LAW_V1`.

CF-04 is in `AGENTS_STRUCTURAL_CORRECTIONS_V1`. CF-06 is realized in
`rules/09-execute-as-instructed.mdc`.

## GitHub merge-authorization record: issue comments only, app-posted records refused (2026-12-07) — CG-ARC-01 D-02 R2a (#1578); supersedes the GitHub-record wording of "Human merge authorization on GitHub or in the operator's prompt, agent execution (2026-10-15)" (lines 2232-2235)

Operating form of `CANONICAL_LAW.md` "GitHub merge-authorization record: issue
comments only, app-posted records refused (2026-12-07)". The 2026-10-15
section above stays on disk. Where it counts "a review or comment whose body
contains the exact line", this section is current.

- The line `authorize merge <owner>/<name>#<n>@<40-hex>` counts only in an
  issue comment on the pull request, never in a review body: a REST review
  carries no `performed_via_github_app` field, so its author cannot be proven
  human.
- A comment or review GitHub marks `performed_via_github_app` is refused
  whatever its login. An agent posting through the claude App shows the
  operator's own login with type `User`.
- The commenter needs `admin`, `maintain` or `write`, read from the
  collaborator-permission API (`repos/{owner}/{repo}/collaborators/{login}/permission`),
  never from `author_association`.
- An `APPROVED` review at the exact current head by such a human stays valid;
  a moved head voids it.
- The GitHub record is the primary evidence channel; the operator-prompt
  record is a Claude-surface convenience minting the same head binding, never
  the only path.

An agent never posts the line, never approves, and never relays a human's
authorization (`.github` L9-ORG-007). Code:
`ops/autonomy/github_merge_authorization.py`, `ops/autonomy/stack_safe_merge.py`.

<!-- AUTHORIZED_INDEPENDENT_VERIFICATION_CONTRIBUTIONS_V1 -->
## Authorized independent verification contributions (2026-12-08) — conformance-auditor-2026-12-08 lane A2; supersedes "Auditor tests reach a lane PR placeholder-first (2026-12-03, pec-hardening-2026-12 Q14)" only for verified, authorized independent verification contributions

Append-only. Operator decision D4 of campaign conformance-auditor-2026-12-08.
The governing text is `CANONICAL_LAW.md` §6.2.22
(`AUTHORIZED_INDEPENDENT_VERIFICATION_CONTRIBUTIONS_V1`), which this section
applies and does not restate. Org law: L9-AUDIT-001 and
`l9.contract/independent-audit@1` at
`Quantum-L9/.github@aa10386465ed4945be11b1ce4c37678c8219fd39`. The
placeholder-first section above stays on disk as written.

1. **What changes.** A verified auditor under an explicitly authorized,
   bounded assignment may add a new repository-native test file to the lane's
   existing pull request through `make pr`, without a placeholder committed by
   the builder in advance. The test path need not be named before audit, since
   an auditor cannot always know which regression test it will need until it
   has read the implementation.
2. **Who counts as that auditor.** Identity, assignment, authorization and the
   evidence of the outgoing change must all agree (law item 3). A
   self-declared role, a session id, a commit trailer, an `auditor=true` field
   or a digest is not enough, and `session_role.py register-auditor` (or any
   registration) only narrows a session. A builder cannot become an auditor by
   registering as one.
3. **A test path is not test semantics.** Only a regression test reproducing
   an in-scope defect, or a necessary test-only fixture within authorized
   scope, is eligible. A test encoding an unapproved product requirement, test
   configuration that disables existing checks, product code inside a test
   directory, and any change to CI requiredness or publication policy are
   denied (law item 4).
4. **Intentional red.** The auditor's failing test is published as a VALID
   criterion against a REJECTED implementation. It carries no blanket skip,
   no green CI and no merge-gate waiver (law item 6).
5. **Preservation.** The builder never edits, removes or disables the
   auditor's test, including by disabling its collection, and repairs the
   implementation until it passes. The obligation survives integration; only
   authorized evolution that keeps it may replace the file (law item 7). The
   rule from the section above that every audit verdict records the test
   file's sha256 at the audited head still applies.
6. **What stays.** Non-secret-shaped auditor fixtures (`FAKE-NOT-A-SECRET-<n>`)
   still apply. Every other file-scope restriction of ADR-0052 and
   `CANONICAL_LAW.md` §6.2.10 (2026-10-04) still applies to every other
   contribution and every other contributor.
7. **When it takes effect.** Only where the publication gate
   (`ops/autonomy/first_publication_gate.py` and the canonical `make pr`
   publisher, campaign lane A3) realizes those identity and scope checks on
   the actual outgoing change. Until then placeholder-first, as written in
   the section above, remains the operating path.

This section changes no gate, test, status or admission field.

<!-- PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1 -->
## Program Execution: any instructed agent may invoke it (2026-12-08) — CL16; supersedes the invocation lines of "Program Execution manual stage (2026-11-12)" (lines 2466-2469) and "Program Execution registered stage (2026-11-13)" (lines 2509-2518)

Append-only. Operating form of CANONICAL_LAW
`PROGRAM_EXECUTION_INVOCATION_UNRESTRICTED_V1` (operator decision CL16,
authorized directly in the builder's session on 2026-12-08). Line 2242 is
about merge instructions and is unchanged.

- Program Execution is a tool any agent instructed to use it may invoke: the
  operator, a CTO, CTO-PEC, or a builder told to. Nothing refuses a run
  because of who called. The superseded "only when the operator explicitly
  asks", "never on your own initiative" and "never set
  `L9_PE_OPERATOR_INVOCATION` yourself" lines no longer apply.
- The entry is `make -C "$HOME/.cursor-governance" campaign INTENT=<path> WS="$PWD"`,
  with no invocation variable. Classify the input first with
  `make campaign-check-input INTENT=<path> WS="$PWD"`. To leave the requesting
  instruction in the run's audit record, set `L9_PE_INVOCATION_INSTRUCTION` to
  it (traceability only; never a gate).
- `/coding-agent on` in the invoking session is no longer a precondition. The
  run binds the coding-agent execution projection itself and still refuses a
  projection that is not admitted and current, or a resume under another
  bundle.
- Unchanged: every limit on what a run may do — scope, paths, budgets,
  provider, concurrency, verification and stack-proof, publication only through
  the SSOT `make pr`, no merge from Program Execution, workers never
  publishing, secrets by name. An invoking agent gains no authority it did not
  already have; a campaign still escalates material decisions (ADR-035,
  L9-AUTONOMY-001..003), and a decision is still accepted only by the operator.

**CL16 full (2026-12-08), appended to the operating form above.** Operator
decision, verbatim: "CL16 full. PEC invocation is unrestricted by agent identity
or role. Retire the invoker gate entirely. Existing campaign authorization,
scope, budgets, isolation, verification, publication and merge boundaries remain
binding. Invocation confers no independent authority."

- Invocation confers no independent authority: invoking Program Execution gives
  you, the run and its workers nothing you did not already hold.
- Existing campaign authorization, scope, budgets, isolation, verification,
  publication and merge boundaries remain binding on every run, whoever invoked
  it.

## Hook lane does not distill (2026-12-09) — MEM23-ROOT; supersedes lines 1803-1804

Append-only; records what MEM-G6 (#1791) and MEM23 (#1800) already made true,
and adds no rule. In the "Both lanes end at `MemoryService`" bullet, the clause
"sessionEnd hands the redacted excerpt to `l9-memory distill`" no longer holds:

- Hook principals cannot distill or `phase_lock`. The memory server forbids
  both for every hook principal (`HOOK_FORBIDDEN_OPERATIONS`, l9-graphiti-memory
  `src/l9_graphite_memory/authz/hook_principal.py`), and no surface in
  `ops/config/memory-hook-envelopes.json` admits either, so
  `MemoryControlPlaneClient(surface=…)` refuses them (`REJECTED`, envelope).
- The session-end close writes the close record (continuation capsule +
  `memory.close`) and reports distill as skipped
  (`report["distill"]["status"] == "SKIPPED"`, named in `warnings`;
  `ops/graphiti/hydration/close_session.py`).
- The rest of that bullet stands: Cursor-Governance holds no provider client,
  model id, promotion rule, scorer or distill queue (C15).

References: CANONICAL_LAW §8.19 (2026-12-09), ADR-0033
(`docs/decisions/ADR-0033-two-lanes-one-memoryservice.md`),
`rules/03-graphiti-memory.mdc`, `rules/87-cursor-memory-kernel.mdc`.

## Bounded decision autonomy (2026-12-10) — UNIVERSAL-AUTONOMY item D; appended, supersedes nothing

Operating glue only. It restates no canonical semantics and adds no gate, check
or receipt. The canonical owner of the semantics is `Quantum-L9/.github`
(invariants L9-AUTONOMY-001, L9-AUTONOMY-002 and L9-AUTONOMY-003 and their
associated vocabulary).

- Apply L9-AUTONOMY-001, L9-AUTONOMY-002 and L9-AUTONOMY-003, and their
  associated vocabulary, as released by the existing verified operating-plane
  reader or your bound role projection. Read them by id; do not work from a
  paraphrase:
  `python3 ops/scripts/operating_plane_v2_projection.py --mode admitted --source-class invariants --record-id L9-AUTONOMY-001`
  (and `-002`, `-003`; `--source-class vocabulary` for the vocabulary). A
  status other than `CURRENT` releases nothing; report it, do not reconstruct
  the text.
- Investigate, resolve and execute decisions that authoritative evidence,
  governing semantics, accepted architecture, an applicable plan or recorded
  operator direction already determine.
- Do not request redundant approval for authorized work or for a compliant,
  bounded realization choice. Adapt execution as verified evidence changes, and
  continue independent authorized work while another dependency is blocked.
- Escalate only the smallest genuinely unresolved material decision that needs
  higher authority.
- Unchanged and binding: every existing permission ceiling, reserved decision
  (merge authorization, deploy and C1, secrets, `Quantum-L9/.github`,
  admission, protected files), mandatory notification, verification and
  acceptance gate. Consuming a projection confers no execution authority.
- SessionStart stays report-only for the operating plane; this section adds no
  startup gate.

Lane record: `docs/campaigns/12-10-26/autonomy/lanes/AUTO-SHARED.md`.

<!-- MEMORY_PIN_347_STRUCTURAL_CORRECTIONS_V1 -->
## Memory pin correction 3.4.7 (2026-12-10) — MEM-REBIND-347; supersedes the 3.4.5 pin fact in `AGENTS_STRUCTURAL_CORRECTIONS_V1` A6

Append-only. A version-pin fact only, the same reading as `CANONICAL_LAW.md`
§8.20 (`MEMORY_RELEASE_347_V1`). This checkout's bound package is
`l9-graphite-memory==3.4.7`, with the `postgres` extra at the same pin
(`pyproject.toml`; `uv.lock`). `ops/config/memory-binding.json` `source.ref`
is `f7e3df4fdf0b1b02b550d07cfec3fa0eac9b0347`, at tag `v3.4.7`. A6 stays the
historical record of the 3.4.5 pin. The binding file is the live pin.

This amendment changes no rule, gate, test, status or admission field.

<!-- MEMORY_PIN_348_STRUCTURAL_CORRECTIONS_V1 -->
## Memory pin correction 3.4.8 (2026-12-11) — MEM-REBIND-348; supersedes the 3.4.7 pin fact above

Append-only. A version-pin fact only, the same reading as `CANONICAL_LAW.md`
§8.21 (`MEMORY_RELEASE_348_V1`). This checkout's bound package is
`l9-graphite-memory==3.4.8`, with the `postgres` extra at the same pin
(`pyproject.toml`; `uv.lock`). `ops/config/memory-binding.json` `source.ref`
is `493cd2903fc1567eb93fe136523cde82ffd19245`, at tag `v3.4.8`. The 3.4.7
correction above stays the historical record. The binding file is the live pin.

This amendment changes no rule, gate, test, status or admission field.

<!-- MEMORY_PIN_3410_STRUCTURAL_CORRECTIONS_V1 -->
## Memory pin correction 3.4.10 (2026-12-17) — MEMPIN (#2182); supersedes the 3.4.8 pin fact above

Append-only. A version-pin fact only, the same reading as `CANONICAL_LAW.md`
§8.25 (`MEMORY_RELEASE_3410_V1`). This checkout's bound package is
`l9-graphite-memory==3.4.10`, with the `postgres` extra at the same pin
(`pyproject.toml`; `uv.lock`). `ops/config/memory-binding.json` `source.ref`
is `e290e8c1e60cdd543b25392b1bc78af541858c65`, at tag `v3.4.10`. The 3.4.8
correction above stays the historical record. The binding file is the live pin.

This amendment changes no rule, gate, test, status or admission field.

<!-- MEMORY_ON_AGENTS_V1 -->
## Memory ON (2026-12-11) — M-DIR-CG-26; supersedes the default-off and health-only operating text for memory, the same reading as `CANONICAL_LAW.md` `MEMORY_ON_V1`

Append-only. Operator directive M-DIR-CG-26 (2026-12-11): memory was off only
temporarily; it is ON, and agents are to enable and use it.

- The governed Claude settings env sets `L9_MEMORY_SESSION_END_WRITES`,
  `L9_MEMORY_PR_PUBLISH_WRITES`, `L9_PLAN_MEMORY_PREFETCH` and
  `L9_MEMORY_PE_INGEST_WRITES` to `1`. Do not set any of them to `0` to "be
  careful".
- SessionStart hydrates one bounded resume (40 records, 2000 tokens) across the
  session's namespaces and injects it (Cursor now; Claude once its
  session-start envelope admits hydrate). Read it as advisory: verify against
  the code before acting.
- Before non-trivial work, hydrate on demand for the task
  (`python -m ops.memory.cli hydrate "<task>" --workspace <repo>` or the
  `l9-graphite-memory` MCP tools). Write durable lessons and decisions with
  `memory.write_agent` as they arise.
- Session continuations append; no hook record sends `supersedes`.
- Unchanged: the hook lane neither distills nor phase-locks (§8.19);
  `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` stays; `L9_MEMORY_WRITE_GATES` stays `0`,
  so no repository write requires hydration.

<!-- MEMORY_ON_DEFAULTS_AGENTS_V1 -->
## Memory ON in code (2026-12-12), the same reading as `CANONICAL_LAW.md` `MEMORY_ON_DEFAULTS_V1`

Append-only. The four automatic memory switches are ON in code as well:
only an explicit `0` turns one off, so Cursor runs them without a governed env.
Claude SessionStart now hydrates and injects its bounded resume as Cursor does,
and Claude `UserPromptSubmit` runs the planning-prompt memory prefetch.

<!-- MB12_RETIRED_2026_12_20 -->
## Test Suite no longer duplicates Core on default-branch pull requests (2026-12-20)

Append-only. Amends the CI-DEDUP-CG section above. On a pull request into the
default branch, `L9 Lint and Test / Test Suite` runs the test-topology
validator only; `make test-fast` there is Core's required check's alone. It
still runs here on push and on a pull request into another base, where Core
does not run. Founder decision of 2026-12-20 (l9-ci-core
CI-SELECTIVE-REUSE-01), retiring MB-12 (MC-A371). The record and its evidence
are in `docs/campaigns/ci/CI-DEDUP-CG.md`; the path `docs/ci/CI-DEDUP-CG.md`
named above does not exist.

<!-- ARCHIVE_RETIREMENT_2026_12_22 -->
## Archive retirement (2026-12-22)

Append-only. CG-ARCHIVE-RETIREMENT-01 deleted eleven retired archive
directories (571 files). The record is
`reports/archive-retirement/retirement-receipt.json`; every deleted path is
recoverable from the revision it names.

- `ops/scripts/_archived/`, `commands/_archived/`,
  `skills/l9-audit-plans/scripts/_archived/` and the old pack at
  `skills/_archived/l9-plan-audit/` no longer exist. Earlier sections that
  point at them are superseded by this one.
- `skills/_archived/` now holds only Program Execution's compile library
  (`l9-pe-campaign-activate`, `l9-pe-nuggets`).
- A retired pack or script may still be moved under `_archived/` first. Delete
  it once nothing reads it; git history is the store.
- Not retired: `environment/program-execution/archive/` (immutable evidence)
  and `docs/plans/archive/` (a live plan shelf).

<!-- HISTORICAL_INTELLIGENCE_RETIRED_AGENTS_V1 -->
## Historical transcripts and the old learning machinery (2026-12-22), the same reading as `CANONICAL_LAW.md` §8.27

Append-only. Supersedes the §7 pointer to
`ops/scripts/RETIRED_export_chats_and_learning_processor.md`, which is removed.

- The old chat transcripts, session caches and learning logs stay on disk but
  are no longer tracked. Never delete them. A fresh clone does not have them;
  restore one with the command in
  `reports/historical-intelligence-retirement/retirement-receipt.json`.
- The chat-export, learning-processor and Suite-6 context scripts are gone. Do
  not recreate them.
- Record a new lesson in `learning/failures/learned-lessons-corpus.md` and
  canonical Memory.

<!-- CI_DEBT_LSP_TELEMETRY_2026_12_22 -->
## The CI Debt LSP reports what its defense pack flags (2026-12-22)

Append-only. Amends `CI_PARITY_HOSTED_CLAUDE_V1` (CI-parity scanners on hosted
Claude), which names `semgrep ci --dry-run` as the only `capability-exec.json`
entry.

- Founder decision D4 of CI-INTELLIGENCE-LOOP-CONVERGENCE-01 (2026-12-22):
  organization-controlled telemetry on every surface where this repository
  installs the language server. The policy is
  `ops/config/ci-debt-lsp-telemetry-policy.json`.
- The policy applies only while the active defense pack is one
  `ops/ci_parity/defense_pack.py` installed from a published release. With no
  published pack nothing is configured, queued or sent.
- Delivery is the second registered `ops/secrets/capability_exec.py` entry,
  `ci-debt-lsp-telemetry`: the pinned LSP's own `telemetry-deliver`, with
  `L9_INTELLIGENCE_INGRESS_TOKEN` in that child's environment only. It runs
  detached and never blocks an edit or a session.
- What an event may carry, how to turn it off and the Cursor limit are in
  `ops/ci_parity/README.md` § Reporting what the pack flags.

<!-- MEMORY_PIN_POINTER_AGENTS_STRUCTURAL_CORRECTIONS_V1 -->
## The memory pin is stated once, in the binding file (2026-12-25), the same reading as `CANONICAL_LAW.md` §8.30; supersedes the 3.4.10 pin fact above

Append-only. The founder's rule is that the pin follows the release deployed on
C1 automatically (M-ASN-CG-30), and Core's binding engine moves it. The engine
edits the binding file, `pyproject.toml` and `uv.lock`, never this file, so a
version written here goes stale at the next bump. #2358 did that, and the nightly
suite failed (#2365).

The live memory pin is `ops/config/memory-binding.json`. Every version named
above is history. Do not add a new version section here for a bump.

<!-- CAPABILITY_UTILIZATION_CHECKS_V1 -->
## A capability is checked before it is asked for or rebuilt (2026-12-26)

Append-only. Lane L9-SCU-OPERATIONAL-CONSUMPTION-01. This is operating realization
of the vault capability contract in O3 above and of the vault-first wording in
`skills/l9-secrets/SKILL.md`. It adds no authority and no global primitive, and it
cites no SCU invariant: L9-SCU-001 is approved but not admitted.

Two Claude Code hooks compare what a session says with what it ran. Both are thin
adapters over `ops/autonomy/capability_evidence.py`, registered once for every mode.

- **Evidence** is a call the session made and the result it got, read from the host
  transcript: `capability_bind.py --check|--for-host`, `vault_http.py`,
  `topology_query.py find`. A recommendation, an installed tool or an attempt another
  gate refused is not evidence.
- **`capability_utilization_pretool.py`** (PreToolUse, `AskUserQuestion|Write`):
  - a question that asks the operator for a declared credential is denied until the
    session has run the bind check for that name or its host, at most twice a name;
  - the first new source file of a session, inside a repository and outside tests and
    docs, is denied once until the session has run a Topology `find`.
- **`capability_utilization_stop.py`** (Stop): records each capability call once with
  its outcome, then blocks once, at most twice a session, when the closing reply asks
  for a declared credential or says the vault or Topology is unavailable with no such
  call in the session. It stands aside on a stop that follows a publication.
  `L9_CAPABILITY_STOP_ENFORCE=0` turns the block off and keeps the recording.
- A check that answers unbound or `infisical-machine-absent` makes the request to the
  operator legitimate: quote that line. A bind is never an action grant.
- Both hooks are observers. When one cannot run, the tool call or the stop proceeds.
  Program Execution workers are exempt on the predicates SessionStart uses.
- Records are `capability_invocation` and `enforcement_decision` rows in
  `~/.claude/l9/skill-usage.jsonl`: names, hosts and outcomes, never a value.
  `python3 ops/scripts/capability_utilization_report.py` reads them.

Witnesses, coverage and limits:
`docs/campaigns/L9-SCU-OPERATIONAL-CONSUMPTION-01/EVIDENCE.md`.

<!-- TEST_FAST_QUICK_SET_V1 -->
## `make test-fast` is a quick set, then the affected tests (2026-12-27) — supersedes "one `pytest` call" in § Root Makefile is the make-v2 facade

Append-only. Law: `CANONICAL_LAW.md` TEST_FAST_QUICK_SET_V1.

- `repo-test-fast` runs `REPO_TEST_QUICK_PATHS` first, to the end, on every run. It then
  runs the wide selection only when `PYTEST_ADDOPTS` carries Core's `@argsfile`.
- Do not add a new test file to the quick set by habit: an affected test already runs on
  its own pull request, and every test runs nightly. An entry must guard merge,
  publication, destructive commands or test selection, and the whole set must still
  finish in under a minute. Measure with `time make test-fast`.
- An affected test runs there only when Core can name it. Core names none when a pull
  request adds a test file or changes a workflow, a make file or a lock file, which is
  most pull requests here. Those run the quick set alone in CI; the changed-file tests of
  `make pr` run a change's own tests before it is published.

<!-- TEST_FAST_SMOKE_BASELINE_V1 -->
## The quick set is a smoke baseline, and what Core selects (2026-12-27) — corrects the last bullet of TEST_FAST_QUICK_SET_V1

Append-only. Law: `CANONICAL_LAW.md` TEST_FAST_SMOKE_BASELINE_V1.

- **Correction.** The last bullet above is wrong about added test files. Core's relaxed
  selection is on here and does name tests for them: 901 of 901 files on #2404 and 410 of
  900 on #2399, which was the trouble. A change to a make file can still leave it unable
  to name any (#2406), and then only the quick set runs.
- From the Core pin that contains `Quantum-L9/l9-ci-core`#808, both cases run at most 40
  files, the nearest the change, and the step summary says how many went to the nightly.
- `REPO_TEST_QUICK_PATHS` is assigned twice in `Repo.mk`, which only accepts added lines.
  The last assignment is the live one.
- The Claude Code adapter suite (about 2 minutes) runs on a pull request only when the
  adapter, the lock or `governance-self-check.yml` changes. For any other change it runs
  right after the merge: read `Post-merge checks` on `main` once your pull request lands.

## One nightly test run, Core's (2026-12-29) — corrects the "nightly `schedule`" clauses on the registry runner above

Append-only. Law: `CANONICAL_LAW.md` "Tests run nightly over the whole repository
(2026-12-23)", item 1. Founder decision, 2026-12-22: one owner per repository.

- Read a nightly test failure in l9-ci-core `nightly-full-suite.yml`, the leg
  `Full suite Quantum-L9/Cursor-Governance`. `l9-lint-test.yml` no longer runs the suite
  on its schedule, which keeps the whole-tree mypy.
- To run the whole suite now, start `l9-lint-test.yml` by hand (`workflow_dispatch`).

<!-- CODEQL_PUSH_SCAN_REMOVED_V1 -->
## CodeQL no longer runs on push to main (2026-12-29) — corrects the last bullet of "One owner per pull-request test and scan (2026-12-02, CI-DEDUP-CG)"

Append-only. Audit rank 5 of the 2026-12-29 CI cost list. No ruleset or required-check change.

- **Correction.** That bullet says `codeql.yml` "still runs on `push` to main (SARIF
  upload)". It no longer does. `codeql.yml` runs on `workflow_dispatch` only.
- `main` is analysed every night by two scans, each wider than the push scan was:
  `codeql-nightly.yml` (security-extended, the same languages and ignored paths) and
  Core's nightly findings sink (security-extended, `actions` + `python` + `javascript`,
  the whole tree, uploaded as `l9-central/codeql-<language>`).
- The trade-off: a new alert on `main` is found up to a day later. A pull request is
  still scanned before it merges, by Core's `CodeQL` job.
- Do not remove the schedule of `codeql-nightly.yml`, narrow its suite, or ignore more
  paths there without giving `main` another scan at least as wide.
  `tests/github_workflows/test_codeql_main_coverage.py` holds this.
- The push scan's last analysis of `main` stays in code scanning as a configuration that
  no longer runs. An alert it reported stays open there after a fix until that
  configuration is removed from `main` (Security, Code scanning, an alert, Affected
  branches) or `codeql.yml` is dispatched again.

<!-- CAPABILITY_UTILIZATION_RELEVANT_REUSE_V1 -->
## Reuse discovery belongs to the work, and every graph read is counted (2026-12-31) — amends "the first new source file of a session" in § A capability is checked before it is asked for or rebuilt

Append-only. Lane L9-SCU-OPERATIONAL-CONSUMPTION-01 (resumed). Operating realization
only: no new authority, no SCU invariant cited (L9-SCU-001 is approved, not admitted).

- **The reuse check is asked once an area, not once a session.** The area is the new
  source file's directory in its repository. It is settled by an organization discovery
  read (`topology_query.py find`, `topology_ceg.py ask|dependents`, or the hosted
  `graph_find_providers` / `graph_find_references` tools) that belongs to the work: made
  since the operator's last prompt, or made earlier with a subject that names the file,
  its directory or its repository. A read made for other work earlier in the session
  does not settle it. Whatever the read answered settles it, `CEG_UNAVAILABLE` included.
- **Bounds.** One denial an area and three a session; after that each area is released
  and the release is recorded. Nothing runs on `Bash` or `Edit`.
- **Before broad reconnaissance, ask who already provides it.** When work needs to know
  which repositories provide a capability, what refers to a repository, or what a change
  reaches, ask the graph or the packets first, keep what the answer says it covers,
  verify what matters in the source, and report an unavailable answer as unavailable.
  This is advice SessionStart prints for every mode. It is never a precondition: work
  does not wait on CEG.
- **Counted.** `planner_ceg.py frontier` and the hosted graph tools are recorded as
  `graph` reads with their transport (`cli`, `mcp`). `frontier`, `status` and `bundle`
  are consumption, not reuse discovery.
- **Report.** `capability_utilization_report.py` prints a `funnel` per capability:
  declared, recommended, invoked, consumed, effective. They are separate counts.
  `--aggregate` prints counts with no session, workspace or subject. It covers this
  machine's sessions only.

Witnesses and limits: `docs/campaigns/L9-SCU-OPERATIONAL-CONSUMPTION-01/EVIDENCE.md`.

<!-- L9_PR_REMEDIATION_PUBLISH_ROUTES_V1 -->
## An open pull request is advanced by `git push` or by `make pr` (2027-01-01) — supersedes one line of § `/l9-pr-remediation` publish is not `make pr` (2026-08-28)

Append-only. It states what `CANONICAL_LAW.md` already says and grants nothing new.

- **Two routes for a pull request that is already open.** `make precommit-repo`, then
  `git push` of its branch (§6.2.8 item 2; §6.2.10 (2026-10-04) item 1), or `make pr`,
  which is always available (§6.2.8 item 3). On both, §6.2.24 decides which files the
  update may touch.
- **`/l9-pr-remediation` uses `make pr`.** The procedure is the skill's own
  (`skills/l9-pr-remediation/references/converge-laws.md`).
- **Superseded:** only "Do not run `make pr` or `make pr-check` from this skill", and only
  as far as it names `make pr`. The rest of that section stands.

<!-- TEST_FAST_ROOT_BOUNDARY_V1 -->
## The quick set also holds the root boundary test (2027-01-01) — amends the second bullet of TEST_FAST_QUICK_SET_V1 and the third bullet of TEST_FAST_SMOKE_BASELINE_V1

Append-only. Law: `CANONICAL_LAW.md` TEST_FAST_ROOT_BOUNDARY_V1.

- The quick set also holds `tests/ops/autonomy/test_root_pe_boundary.py`, because it reads
  every root file and must hold whatever changed. Every other condition for an entry stays.
- The last `REPO_TEST_QUICK_PATHS` assignment in `Repo.mk` is the live one, however many
  there are.

<!-- MATERIAL_CHOICES_V1 -->
## Research and reuse are decided by the objective (2027-01-02) — amends the second and third bullets of MAX_VELOCITY_RESEARCH_V1

Append-only. Live rules: `rules/00-global.mdc` (Material choices), `rules/07-max-velocity-research.mdc`,
`rules/09-execute-as-instructed.mdc`, `rules/91-existing-code-source-of-truth.mdc`.

- **Research.** Wide, independent research still launches as concurrent Tasks, and a denied
  Task admission is still a gate defect to report. A lookup with a known target, or of a few
  calls, is done in the session. The profile caps are ceilings and never a quota.
- **Locked action or required outcome.** A step that names the act is executed exactly and is
  never skipped; doubt about it goes to the plan's owner. A step that names a result may be
  closed with evidence when something that exists already meets every acceptance criterion.
- **Mismatch.** The declared owner decides, then the generator's source. Established code
  decides only when neither exists.
- **Unchanged:** the execution profile and its validator, the no-wait-for-merge latch, the
  autonomy bounds L9-AUTONOMY-001 to L9-AUTONOMY-003, and every permission. Nothing here
  grants one.
