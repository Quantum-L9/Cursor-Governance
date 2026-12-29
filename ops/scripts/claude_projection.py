#!/usr/bin/env python3
"""The one Claude projection engine.

Single entrypoint that converges every managed Claude-native asset onto the
canonical sources in this repository, across all managed domains:

  skills    per-skill symlinks (SKILL_ADAPTER_ROOTS.yaml adapters)
  commands  per-command symlinks from commands/COMMANDS_MANIFEST.yaml
  rules     rules/*.mdc -> generated llm-rules mount -> directory symlinks
  settings  settings.template.json triad (gov / user / workspace merge)
  hooks     consumer hook files installed beside settings
  plugins   declarative state from plugins.desired.json; the imperative
            setup_claude_code_plugins.sh runs only as fallback
  mcp       project .mcp.json rendered from mcp.template.json (single MCP
            authority), unmanaged consumer servers preserved

Setup (install.sh) and SessionStart both call this entrypoint, so a cached
environment reconciles even when the bootstrap never ran. Every run emits a
structured projection receipt (schema l9.claude-projection.v1) to
~/.l9/claude/projection-receipt.json.

Domain logic lives in the existing reconcilers — this engine orchestrates
them; it does not reimplement them.

Usage:
  python3 ops/scripts/claude_projection.py --root "$HOME/.cursor-governance" \
      --workspace /path/to/repo [--check] [--domains skills,commands,rules]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

RECEIPT_SCHEMA = "l9.claude-projection.v1"
ALL_DOMAINS = ("skills", "commands", "rules", "settings", "hooks", "plugins", "mcp")
PLUGINS_DESIRED_REL = Path("environment/agents/adapters/claude-code/plugins.desired.json")
PLUGIN_CLASSIFIER_REL = Path("ops/hooks/workspace_open_plugin_loader.py")
MCP_TEMPLATE_REL = Path("environment/agents/adapters/claude-code/mcp.template.json")


def default_receipt_path() -> Path:
    return Path.home() / ".l9" / "claude" / "projection-receipt.json"


def governance_sha(root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "UNKNOWN"
    sha = proc.stdout.strip()
    return sha if proc.returncode == 0 and sha else "UNKNOWN"


class DomainOutcome:
    def __init__(self, name: str) -> None:
        self.name = name
        self.status = "ok"  # ok | drift | conflict | error | skipped
        self.projected = 0
        self.stale_removed = 0
        self.collisions: list[str] = []
        self.failures: list[str] = []
        self.detail: dict[str, Any] = {}

    def as_dict(self) -> dict[str, Any]:
        return {
            "domain": self.name,
            "status": self.status,
            "projected": self.projected,
            "stale_removed": self.stale_removed,
            "collisions": self.collisions,
            "failures": self.failures,
            "detail": self.detail,
        }


def owns_account_scope(root: Path) -> bool:
    """True only when ``root`` is the governance SSOT clone.

    The account projection (``~/.claude/skills``, ``~/.claude/rules``,
    ``~/.claude/commands``) must follow ``$HOME/.cursor-governance`` alone. A
    worktree or second clone still projects into its own workspace, but never
    re-points the account links at itself — otherwise every repository loads
    that checkout's unmerged code. Same boundary as #761, which guarded
    ``sync_generated_artifacts.py`` but not this engine (``run_pr_gate.sh``'s
    local-activation heal calls it with ``--root "$WS"``).
    """
    from sync_generated_artifacts import governance_ssot_root

    return root.resolve() == governance_ssot_root()


def _note_account_scope_skipped(outcome: DomainOutcome, root: Path) -> None:
    outcome.detail["account_scope"] = (
        f"skipped: {root} is not the governance SSOT clone; the account projection is left alone"
    )


def project_skills(
    root: Path, workspace: Path, check: bool, *, account_scope: bool = True
) -> DomainOutcome:
    outcome = DomainOutcome("skills")
    try:
        from reconcile_llm_skill_adapters import reconcile_adapters, run_orphan_migration

        if not account_scope:
            _note_account_scope_skipped(outcome, root)
        migration = run_orphan_migration(
            workspace, check=check, quiet=True, skip_user=not account_scope
        )
        if migration is not None:
            outcome.detail["orphan_migration"] = migration
            if migration.get("returncode", 0) != 0:
                outcome.failures.append("orphan-migration-conflict")
        payload = reconcile_adapters(
            root, workspace=workspace, check=check, skip_user=not account_scope
        )
    except Exception as exc:  # noqa: BLE001
        outcome.status = "error"
        outcome.failures.append(str(exc))
        return outcome
    outcome.detail["adapters"] = payload["results"]
    for result in payload["results"]:
        outcome.projected += len(result.get("current", [])) + len(result.get("created", []))
        outcome.stale_removed += len(result.get("removed", []))
        conflicts = list(result.get("conflicts", []))
        drift = list(result.get("drift", []))
        # A project-scope mount root is a repository the bootstrap does not own.
        # What that repository COMMITTED under .claude/skills (a tracked link or a
        # tracked manifest) is its content: reconcile_scope already refuses to
        # touch it, and a sibling repository's commits must not set this
        # session's skills status. In a cloud container every repository is a
        # mount root, so one consumer's stale links used to mark the whole
        # bootstrap DEGRADED with nothing the bootstrap could, or should, do.
        # The entries stay visible, per repository, as consumer_owned.
        if result.get("scope") == "project":
            owned = [c for c in conflicts if c.startswith("tracked-owned:")]
            owned += [d for d in drift if d.startswith("tracked-manifest:")]
            if owned:
                outcome.detail.setdefault("consumer_owned", {})[
                    str(result.get("mount_root") or result.get("target") or "")
                ] = owned
                conflicts = [c for c in conflicts if c not in owned]
                drift = [d for d in drift if d not in owned]
        outcome.failures.extend(conflicts)
        if drift:
            outcome.status = "drift"
            outcome.detail.setdefault("drift", []).extend(drift)
    if any(str(item).startswith("unmanaged-conflict:") for item in outcome.failures):
        outcome.status = "conflict"
    elif outcome.failures and outcome.status == "ok":
        outcome.status = "conflict"
    return outcome


def attach_skill_coverage(outcome: DomainOutcome, root: Path, workspace: Path) -> None:
    """Record unique canonical coverage on the skills outcome.

    `projected` sums links across every adapter and mount root, so it is not a
    skill count. The census is, carried in the existing free-form `detail` so
    the receipt schema does not change. It reads the user settings (sync policy,
    tier overrides), so `run` calls it after every domain has projected: taken
    inside `project_skills`, it would record the settings the settings domain
    was about to repair.
    """
    try:
        from reconcile_claude_l9_skills import REGISTRY_REL, SYNCED_DIR_NAME, coverage_census

        registry = json.loads((root / REGISTRY_REL).read_text(encoding="utf-8"))
        user_skills = Path.home() / ".claude" / "skills"
        outcome.detail["coverage"] = coverage_census(
            root,
            registry,
            [workspace / ".claude" / "skills", user_skills],
            synced_root=user_skills / SYNCED_DIR_NAME,
            user_settings=Path.home() / ".claude" / "settings.json",
        )
    except Exception as exc:  # noqa: BLE001
        outcome.detail["coverage"] = {"status": "unknown", "error": str(exc)}


def project_commands(
    root: Path, workspace: Path, check: bool, *, account_scope: bool = True
) -> DomainOutcome:
    outcome = DomainOutcome("commands")
    try:
        from reconcile_claude_commands import reconcile

        if not account_scope:
            _note_account_scope_skipped(outcome, root)
        scopes = ("user", "project") if account_scope else ("project",)
        payload = reconcile(root, workspace=workspace, check=check, scopes=scopes)
    except Exception as exc:  # noqa: BLE001
        outcome.status = "error"
        outcome.failures.append(str(exc))
        return outcome
    outcome.detail["scopes"] = payload["results"]
    for result in payload["results"]:
        outcome.projected += len(result.get("current", [])) + len(result.get("created", []))
        outcome.stale_removed += len(result.get("removed", []))
        outcome.collisions.extend(result.get("collisions", []))
        outcome.failures.extend(result.get("conflicts", []))
        if result.get("drift"):
            outcome.status = "drift"
            outcome.detail.setdefault("drift", []).extend(result["drift"])
    if outcome.failures and outcome.status in ("ok", "drift"):
        outcome.status = "conflict"
    # A command/skill namespace collision is fail-closed per entry (the skill
    # stays authoritative) and reported — it is not a projection failure.
    outcome.collisions = sorted(set(outcome.collisions))
    return outcome


def project_rules(
    root: Path, workspace: Path, check: bool, *, account_scope: bool = True
) -> DomainOutcome:
    outcome = DomainOutcome("rules")
    try:
        import project_llm_rules as rules_projector
        from reconcile_llm_rule_adapters import reconcile_adapters

        if check:
            errors = rules_projector.check_projection(root)
            if errors:
                outcome.status = "drift"
                outcome.detail["projection_errors"] = errors
        else:
            rules_projector.materialize(root)
        if not account_scope:
            _note_account_scope_skipped(outcome, root)
        payload = reconcile_adapters(
            root, workspace=workspace, check=check, skip_user=not account_scope
        )
    except Exception as exc:  # noqa: BLE001
        outcome.status = "error"
        outcome.failures.append(str(exc))
        return outcome
    outcome.detail["adapters"] = payload["results"]
    for result in payload["results"]:
        if result["status"] == "error":
            outcome.status = "error"
            outcome.failures.append(f"{result.get('adapter_id')}:{result.get('action')}")
        elif result["status"] == "drift" and outcome.status == "ok":
            outcome.status = "drift"
        elif result["status"] == "ok":
            outcome.projected += 1
    return outcome


def project_settings(
    root: Path, workspace: Path, check: bool, *, account_scope: bool = True
) -> tuple[DomainOutcome, DomainOutcome]:
    settings_outcome = DomainOutcome("settings")
    hooks_outcome = DomainOutcome("hooks")
    if not account_scope:
        # ~/.claude/settings.json is account scope: a worktree's template
        # (unmerged skill overrides, hooks) must not become every repo's.
        _note_account_scope_skipped(settings_outcome, root)
    try:
        from reconcile_claude_settings import run as settings_run

        payload = settings_run(root, workspace=workspace, user=account_scope, gov=True, check=check)
    except Exception as exc:  # noqa: BLE001
        settings_outcome.status = "error"
        settings_outcome.failures.append(str(exc))
        hooks_outcome.status = "error"
        return settings_outcome, hooks_outcome

    def is_hook_path(path: str) -> bool:
        return "/hooks/" in path.replace(os.sep, "/")

    wrote = [str(p) for p in payload.get("wrote", [])]
    drift = [str(p) for p in payload.get("drift", [])]
    settings_outcome.projected = sum(1 for p in wrote if not is_hook_path(p))
    hooks_outcome.projected = sum(1 for p in wrote if is_hook_path(p))
    settings_drift = [p for p in drift if not is_hook_path(p)]
    hooks_drift = [p for p in drift if is_hook_path(p)]
    if settings_drift:
        settings_outcome.status = "drift"
        settings_outcome.detail["drift"] = settings_drift
    if hooks_drift:
        hooks_outcome.status = "drift"
        hooks_outcome.detail["drift"] = hooks_drift
    settings_outcome.detail["scopes"] = {
        key: payload[key] for key in ("governance", "user", "workspace") if key in payload
    }
    return settings_outcome, hooks_outcome


def load_plugins_desired(root: Path) -> dict[str, Any]:
    path = root / PLUGINS_DESIRED_REL
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"plugin desired state must be a mapping: {path}")
    return data


def classify_workspace(root: Path, workspace: Path) -> str:
    classifier = root / PLUGIN_CLASSIFIER_REL
    if not classifier.is_file():
        return "core_default"
    try:
        proc = subprocess.run(
            [sys.executable, str(classifier), "--classify", str(workspace)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return "core_default"
    name = proc.stdout.strip()
    return name if proc.returncode == 0 and name else "core_default"


def plugin_desired_set(
    desired: dict[str, Any], workspace_class: str
) -> tuple[list[str], list[str]]:
    core = desired.get("core") or {}
    class_cfg = (desired.get("classes") or {}).get(workspace_class) or {}
    marketplaces = list(core.get("marketplaces") or [])
    for repo in class_cfg.get("marketplaces") or []:
        if repo not in marketplaces:
            marketplaces.append(repo)
    plugins = list(core.get("plugins") or []) + list(class_cfg.get("plugins") or [])
    for extra in desired.get("desktop_only") or []:
        if extra not in plugins:
            plugins.append(extra)
    return marketplaces, plugins


def plugin_desired_hash(marketplaces: list[str], plugins: list[str]) -> str:
    content = "\n".join([*marketplaces, *plugins]) + "\n"
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def installed_plugin_names() -> str | None:
    if shutil.which("claude") is None:
        return None
    try:
        proc = subprocess.run(
            ["claude", "plugin", "list"], capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def project_local_lsp(root: Path, check: bool) -> dict[str, Any]:
    """Reconcile the locally rendered native LSP plugins (plugins.desired.json
    ``local_lsp``). The reconciler is ops/ci_parity/lsp_plugin.py; this only
    calls it. It reports, never raises: a failure here must not stop the other
    plugins converging."""
    script = root / "ops" / "ci_parity" / "lsp_plugin.py"
    if not script.is_file():
        return {"status": "skipped", "reason": "reconciler missing"}
    argv = [sys.executable, str(script), "ensure", "--json"]
    if check:
        argv.append("--check")
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "error", "reason": str(exc)[:300]}
    try:
        report = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"status": "error", "reason": (proc.stderr or proc.stdout)[-300:]}
    return report if isinstance(report, dict) else {"status": "error"}


def project_plugins(root: Path, workspace: Path, check: bool) -> DomainOutcome:
    """Declarative-first plugin convergence.

    The declaration (plugins.desired.json) is the desired state; the stamp +
    `claude plugin list` are the observed state. Only when they disagree does
    the imperative fallback (setup_claude_code_plugins.sh) run — and only in
    apply mode.
    """
    outcome = DomainOutcome("plugins")
    try:
        desired = load_plugins_desired(root)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        outcome.status = "error"
        outcome.failures.append(f"desired-state-unreadable: {exc}")
        return outcome

    workspace_class = classify_workspace(root, workspace)
    marketplaces, plugins = plugin_desired_set(desired, workspace_class)
    outcome.detail["workspace_class"] = workspace_class
    outcome.detail["desired_plugins"] = plugins

    if os.environ.get("SKIP_PLUGIN_MARKETPLACE", "") == "true":
        outcome.status = "skipped"
        outcome.detail["reason"] = "marketplace disabled by the platform"
        return outcome

    installed = installed_plugin_names()
    if installed is None:
        outcome.status = "skipped"
        outcome.detail["reason"] = "claude CLI unavailable"
        return outcome

    outcome.detail["local_lsp"] = project_local_lsp(root, check)

    stamp = Path.home() / ".claude" / "plugins" / f".l9-plugin-desired-hash-{workspace_class}"
    want_hash = plugin_desired_hash(marketplaces, plugins)
    stamp_ok = stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == want_hash
    missing = [
        entry for entry in plugins if entry.split("@", 1)[0].lower() not in installed.lower()
    ]
    satisfied = stamp_ok and not missing
    outcome.detail["stamp_current"] = stamp_ok
    outcome.detail["missing"] = missing

    if satisfied:
        outcome.projected = len(plugins)
        return outcome
    if check:
        outcome.status = "drift"
        return outcome

    fallback = root / "ops" / "scripts" / "setup_claude_code_plugins.sh"
    if not fallback.is_file():
        outcome.status = "error"
        outcome.failures.append("imperative fallback missing")
        return outcome
    try:
        proc = subprocess.run(
            ["bash", str(fallback), "--quiet", "--workspace", str(workspace)],
            capture_output=True,
            text=True,
            timeout=600,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        outcome.status = "error"
        outcome.failures.append(f"fallback-failed: {exc}")
        return outcome
    outcome.detail["fallback_rc"] = proc.returncode
    installed = installed_plugin_names() or ""
    still_missing = [
        entry for entry in plugins if entry.split("@", 1)[0].lower() not in installed.lower()
    ]
    if still_missing:
        outcome.status = "drift"
        outcome.detail["missing"] = still_missing
        outcome.projected = len(plugins) - len(still_missing)
    else:
        outcome.projected = len(plugins)
        outcome.detail["missing"] = []
    return outcome


def _render_server(spec: Any, environ: dict[str, str]) -> Any:
    """Resolve one managed server spec against the environment.

    Returns None when the server must not be rendered. Private ``_``-prefixed
    keys are template directives and never ship, the same as ``_comment``:

    ``_requires_env``  list of variable names. The server renders only when all
                       of them are set and non-empty. A server whose credential
                       is not proxied is omitted rather than emitted in a state
                       where it cannot authenticate.
    ``_optional_headers``  ``{VAR: {header: value}}``. Each header block merges
                       into ``headers`` only when VAR is set and non-empty, so
                       an unproxied session keeps the previous wire behaviour
                       instead of sending an empty credential.

    Values stay as ``${VAR}`` references — Claude Code expands them at load, so
    no credential is ever written into the rendered file.
    """
    if not isinstance(spec, dict):
        return spec
    required = spec.get("_requires_env") or []
    if isinstance(required, str):
        required = [required]
    if any(not environ.get(str(name), "").strip() for name in required):
        return None

    out = {key: value for key, value in spec.items() if not key.startswith("_")}
    optional = spec.get("_optional_headers")
    if isinstance(optional, dict):
        headers = dict(out.get("headers") or {})
        for var, block in optional.items():
            if not environ.get(str(var), "").strip():
                continue
            if isinstance(block, dict):
                headers.update(block)
        if headers:
            out["headers"] = headers
    return out


def render_mcp(
    template: dict[str, Any],
    existing: dict[str, Any] | None,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Render the project .mcp.json from the canonical template.

    The template is the single MCP authority; .mcp.json is its projection. The
    private ``_comment`` block is documentation and never ships. Consumer-owned
    servers already present in .mcp.json — any key the template does not define —
    are preserved, so a repo may add its own MCP server without the projection
    clobbering it. A managed server always takes the template's definition.

    Managed servers additionally resolve through :func:`_render_server`, which
    honours the ``_requires_env`` / ``_optional_headers`` directives so a
    credential the platform has not proxied yields the previous behaviour rather
    than a server that loads and then cannot authenticate.
    """
    env = os.environ if environ is None else environ
    managed = template.get("mcpServers") or {}
    # ``_retired_servers``: keys the template used to manage and has withdrawn
    # (the legacy graphiti-memory front door, realignment stage C8). Without
    # this list a withdrawn key would survive every render as "consumer-owned"
    # — exactly the entry the retirement exists to remove.
    retired = template.get("_retired_servers") or []
    if isinstance(retired, str):
        retired = [retired]
    retired_names = {str(name) for name in retired}
    servers: dict[str, Any] = {}
    for name, spec in (existing or {}).get("mcpServers", {}).items():
        if name not in managed and name not in retired_names:
            servers[name] = spec
    for name, spec in managed.items():
        rendered = _render_server(spec, dict(env))
        if rendered is None:
            servers.pop(name, None)
            continue
        servers[name] = rendered
    return {
        "_generated": (
            "Rendered from environment/agents/adapters/claude-code/mcp.template.json "
            "by ops/scripts/claude_projection.py (domain: mcp). Do not edit — edit the "
            "template. Consumer-owned servers not defined by the template are preserved."
        ),
        "mcpServers": servers,
    }


def project_mcp(root: Path, workspace: Path, check: bool) -> DomainOutcome:
    """Project .mcp.json from the canonical mcp.template.json (contract owner).

    Eliminates the parallel-authority hazard: before this, a hand-authored root
    .mcp.json diverged from the template and neither install path re-synced it.
    Now .mcp.json is a render of the template, committed (cloud sessions read it
    from the repo) and drift-checked here.
    """
    outcome = DomainOutcome("mcp")
    template_path = root / MCP_TEMPLATE_REL
    target = workspace / ".mcp.json"
    if not template_path.is_file():
        outcome.status = "error"
        outcome.failures.append(f"missing MCP template: {template_path}")
        return outcome
    try:
        template = json.loads(template_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        outcome.status = "error"
        outcome.failures.append(f"template-unreadable: {exc}")
        return outcome

    existing = None
    if target.is_file():
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = None
    rendered = render_mcp(template, existing)
    content = json.dumps(rendered, indent=2) + "\n"

    declared_names = sorted((template.get("mcpServers") or {}).keys())
    rendered_names = set((rendered.get("mcpServers") or {}).keys())
    managed_names = sorted(rendered_names & set(declared_names))
    gated_out = sorted(set(declared_names) - rendered_names)
    unmanaged = sorted(rendered_names - set(declared_names))
    outcome.detail["managed_servers"] = managed_names
    outcome.detail["preserved_unmanaged"] = unmanaged
    if gated_out:
        # Declared but not rendered: a _requires_env variable the platform has
        # not proxied. Named so the omission is legible instead of looking like
        # a template that forgot the server.
        outcome.detail["gated_out_servers"] = gated_out
    outcome.projected = len(managed_names)

    current = target.read_text(encoding="utf-8") if target.is_file() else None
    if current == content:
        return outcome
    if check:
        outcome.status = "drift"
        outcome.detail["drift"] = str(target)
        return outcome

    tracked, probed = _mcp_is_git_tracked(workspace)
    if not probed:
        # Ownership undeterminable (no git, probe timeout, import error). Fail
        # closed on the decision: an existing file might be repo-owned, and
        # overwriting it is exactly the failure this guard exists to catch, so
        # report drift instead. Only create a missing file, which cannot be
        # repo-owned and which a fresh consumer still needs.
        outcome.detail["ownership_probe"] = "unavailable"
        if target.is_file():
            outcome.status = "drift"
            outcome.detail["unprobed_drift"] = str(target)
            return outcome
    elif tracked:
        # Repo-owned: report, never overwrite. This is the doctrine
        # reconcile_claude_settings already applies to tracked settings and hooks
        # (#611, #281), and .mcp.json is the one projected worktree path that never
        # got it. A projection that rewrites a committed file makes every
        # SessionStart dirty the tree, and in a two-clone layout it writes the
        # OLDER clone's bytes over the newer clone's commit. Regenerating a
        # committed .mcp.json is a deliberate act on a branch, not a side effect
        # of opening a session.
        outcome.status = "drift"
        outcome.detail["tracked_drift"] = str(target)
        return outcome

    atomic_write(target, content)
    outcome.detail["wrote"] = str(target)
    return outcome


def _mcp_is_git_tracked(workspace: Path) -> tuple[bool, bool]:
    """(is_tracked, probe_succeeded) for `<workspace>/.mcp.json`.

    Reuses the settings reconciler's public probe — the sibling of
    `settings_is_git_tracked` and `hook_is_git_tracked` — rather than
    re-deriving one, and imports it lazily exactly as `project_settings`
    imports `run`.
    """
    # nosemgrep: l9.baseline.python.broad-except -- probe fault: not probed
    try:
        from reconcile_claude_settings import mcp_is_git_tracked
    except Exception:  # noqa: BLE001
        return False, False
    # nosemgrep: l9.baseline.python.broad-except -- probe fault: not probed
    try:
        return mcp_is_git_tracked(workspace), True
    except Exception:  # noqa: BLE001
        return False, False


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name, dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def overall_status(outcomes: list[DomainOutcome]) -> str:
    ranks = {
        status: idx for idx, status in enumerate(("ok", "skipped", "drift", "conflict", "error"))
    }
    worst = "ok"
    for outcome in outcomes:
        if ranks.get(outcome.status, 0) > ranks[worst]:
            worst = outcome.status
    if worst == "skipped":
        return "ok"
    return worst


def run(
    root: Path,
    workspace: Path,
    *,
    check: bool = False,
    domains: tuple[str, ...] = ALL_DOMAINS,
    receipt_path: Path | None = None,
    write_receipt: bool = True,
) -> dict[str, Any]:
    root = root.resolve()
    workspace = workspace.resolve()
    outcomes: list[DomainOutcome] = []
    wanted = set(domains)
    account_scope = owns_account_scope(root)

    if "skills" in wanted:
        outcomes.append(project_skills(root, workspace, check, account_scope=account_scope))
    if "commands" in wanted:
        outcomes.append(project_commands(root, workspace, check, account_scope=account_scope))
    if "rules" in wanted:
        outcomes.append(project_rules(root, workspace, check, account_scope=account_scope))
        if os.environ.get("SKIP_PLUGIN_MARKETPLACE", "") == "true":
            for outcome in outcomes:
                if outcome.name == "rules":
                    outcome.detail["hosted_context7"] = (
                        "MCP tools absent; obligation is skill l9-context7-docs "
                        "or official docs GET"
                    )
    if "settings" in wanted or "hooks" in wanted:
        settings_outcome, hooks_outcome = project_settings(
            root, workspace, check, account_scope=account_scope
        )
        if "settings" in wanted:
            outcomes.append(settings_outcome)
        if "hooks" in wanted:
            outcomes.append(hooks_outcome)
    if "plugins" in wanted:
        outcomes.append(project_plugins(root, workspace, check))
    if "mcp" in wanted:
        outcomes.append(project_mcp(root, workspace, check))
    for outcome in outcomes:
        if outcome.name == "skills" and outcome.status != "error":
            attach_skill_coverage(outcome, root, workspace)

    status = overall_status(outcomes)
    receipt = {
        "schema_version": RECEIPT_SCHEMA,
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "governance_SHA": governance_sha(root),
        "workspace": str(workspace),
        "check": check,
        "managed_domains": sorted(wanted & set(ALL_DOMAINS)),
        "projected_count_by_domain": {o.name: o.projected for o in outcomes},
        "stale_removed_by_domain": {o.name: o.stale_removed for o in outcomes},
        "collisions": sorted({c for o in outcomes for c in o.collisions}),
        "failures": [f"{o.name}:{f}" for o in outcomes for f in o.failures],
        "status": status,
        "domains": [o.as_dict() for o in outcomes],
    }
    # The default receipt is account scope too: a non-SSOT root records its run
    # only where the caller asked (receipt_path), never over the SSOT's receipt.
    if write_receipt and not check and (receipt_path is not None or account_scope):
        atomic_write(
            receipt_path or default_receipt_path(),
            json.dumps(receipt, indent=2, sort_keys=True) + "\n",
        )
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / ".cursor-governance")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--domains",
        type=str,
        default=",".join(ALL_DOMAINS),
        help=f"comma-separated subset of: {','.join(ALL_DOMAINS)}",
    )
    parser.add_argument("--receipt", type=Path, default=None)
    parser.add_argument("--no-receipt", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--summary", action="store_true", help="grep-friendly per-domain lines")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    domains = tuple(d.strip() for d in args.domains.split(",") if d.strip())
    unknown = [d for d in domains if d not in ALL_DOMAINS]
    if unknown:
        print(f"ERROR: unknown domains: {unknown}", file=sys.stderr)
        return 2

    try:
        receipt = run(
            args.root,
            args.workspace,
            check=args.check,
            domains=domains,
            receipt_path=args.receipt,
            write_receipt=not args.no_receipt,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.summary:
        for domain in receipt["domains"]:
            print(
                f"domain={domain['domain']} status={domain['status']} "
                f"projected={domain['projected']} stale_removed={domain['stale_removed']}"
            )
        print(f"projection={receipt['status']}")
    elif args.json or not args.quiet:
        print(json.dumps(receipt, indent=2, sort_keys=True))

    if receipt["status"] == "error":
        return 2
    return 0 if receipt["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())


# Qualification run; removed before this merges (see #2410).
