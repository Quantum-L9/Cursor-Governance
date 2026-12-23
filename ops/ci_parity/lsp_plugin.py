#!/usr/bin/env python3
"""Native L9 CI Debt language server for local Claude Code terminals.

LSP-PREVENTION-ACTIVATION L4. A local Claude terminal starts plugin language
servers, so it gets the L9 CI Debt diagnosis natively instead of through the
edit-time observer lane. This module provisions that natively and nothing else:

1. installs the pinned runtime with the existing idempotent installer
   (``install.py``; the pin is ``tools.yaml``), plus the tools the server needs
   on PATH (Semgrep);
2. renders a local directory marketplace with one plugin whose ``.lsp.json``
   names the installed server by absolute path (never a floating PATH lookup),
   with file extensions limited to the languages the SDK evaluator is
   witnessed on;
3. installs that plugin at user scope with the ``claude`` CLI, and records a
   marker so the observer lane stays silent where native delivery is active.

Coexistence. Claude Code gives each file extension to exactly one plugin
language server: when two claim ``.py`` the first registered wins and the
other is unused (code.claude.com/docs/en/plugins/components, "LSP servers").
So the native plugin is installed only when no other enabled plugin claims its
extensions; otherwise it is removed, the marker is cleared, and the observer
lane is the exclusive delivery. A type checker such as ``pyright-lsp`` is never
displaced.

Hosted sessions (``CLAUDE_CODE_REMOTE=true`` or ``SKIP_PLUGIN_MARKETPLACE=true``)
are skipped: plugin servers do not start there and the marketplace skip stays.

Usage::

    lsp_plugin.py ensure [--check] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GOV = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import defense_pack  # noqa: E402
import install  # noqa: E402
import manifest  # noqa: E402

DESIRED = GOV / "environment" / "agents" / "adapters" / "claude-code" / "plugins.desired.json"
CLAUDE_TIMEOUT = 120


def _truthy(env: Mapping[str, str], name: str) -> bool:
    return (env.get(name) or "").strip().lower() == "true"


def hosted(env: Mapping[str, str]) -> bool:
    """Plugin language servers are not started on this surface."""
    return _truthy(env, "CLAUDE_CODE_REMOTE") or _truthy(env, "SKIP_PLUGIN_MARKETPLACE")


def marketplace_root(env: Mapping[str, str]) -> Path:
    raw = env.get("L9_LOCAL_PLUGIN_ROOT") or str(
        Path.home() / ".l9" / "claude" / "local-marketplace"
    )
    return Path(raw).expanduser()


def marker_path(env: Mapping[str, str]) -> Path:
    raw = env.get("L9_NATIVE_LSP_MARKER") or str(Path.home() / ".l9" / "claude" / "native-lsp.json")
    return Path(raw).expanduser()


def native_active(server: str, env: Mapping[str, str] | None = None) -> bool:
    """True when this machine delivers ``server`` through the native plugin."""
    source = os.environ if env is None else env
    try:
        data = json.loads(marker_path(source).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    entry = data.get(server) if isinstance(data, dict) else None
    return isinstance(entry, dict) and entry.get("native") is True


def load_spec(path: Path = DESIRED) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    spec = data.get("local_lsp")
    if not isinstance(spec, dict) or not isinstance(spec.get("plugins"), dict):
        raise ValueError(f"{path}: no local_lsp.plugins declaration")
    return spec


# --- rendering -----------------------------------------------------------------


def render_files(
    spec: dict[str, Any],
    servers: Mapping[str, Path],
    versions: Mapping[str, str],
    lsp_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """The marketplace's files, keyed by path relative to its root.

    The server inherits the user's PATH; the SDK finds Semgrep there
    (``install.py`` links the pinned Semgrep into its ``bin_dir``). Without
    it the server reports the analysis incomplete, never clean.
    """
    name = str(spec["marketplace"])
    files: dict[str, str] = {}
    entries = []
    for plugin, cfg in spec["plugins"].items():
        version = versions[plugin]
        entries.append(
            {
                "name": plugin,
                "source": f"./plugins/{plugin}",
                "version": version,
                "description": str(cfg.get("description") or plugin),
            }
        )
        files[f"plugins/{plugin}/.claude-plugin/plugin.json"] = _dump(
            {
                "name": plugin,
                "version": version,
                "description": str(cfg.get("description") or plugin),
                "author": {"name": "Quantum-L9"},
            }
        )
        server_cfg: dict[str, Any] = {
            "command": str(servers[plugin]),
            "extensionToLanguage": dict(cfg["extensions"]),
            "diagnostics": True,
        }
        if lsp_env:
            # The state root holding the active defense pack (defense_pack.py),
            # shared with the edit-time lane. Never a rendered machine PATH.
            server_cfg["env"] = dict(lsp_env)
        files[f"plugins/{plugin}/.lsp.json"] = _dump({str(cfg["server"]): server_cfg})
    files[".claude-plugin/marketplace.json"] = _dump(
        {
            "name": name,
            "description": "Language-server plugins rendered on this machine by Cursor-Governance",
            "owner": {"name": "Quantum-L9"},
            "plugins": entries,
        }
    )
    return files


def _dump(data: Any) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def write_files(root: Path, files: Mapping[str, str]) -> bool:
    changed = False
    for rel, text in files.items():
        path = root / rel
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
        changed = True
    return changed


# --- the claude CLI ------------------------------------------------------------


def _claude(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["claude", "plugin", *args], capture_output=True, text=True, timeout=CLAUDE_TIMEOUT
    )


def installed_plugins() -> list[dict[str, Any]]:
    proc = _claude("list", "--json")
    if proc.returncode != 0:
        raise RuntimeError(f"claude plugin list failed: {proc.stderr.strip()[:300]}")
    data = json.loads(proc.stdout or "[]")
    return [p for p in data if isinstance(p, dict)]


def _lsp_servers(plugin: Mapping[str, Any]) -> dict[str, Any]:
    servers = plugin.get("lspServers")
    if isinstance(servers, dict):
        return servers
    root = Path(str(plugin.get("installPath") or ""))
    found: dict[str, Any] = {}
    try:
        found.update(json.loads((root / ".lsp.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    try:
        manifest_data = json.loads(
            (root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        manifest_data = {}
    inline = manifest_data.get("lspServers") if isinstance(manifest_data, dict) else None
    if isinstance(inline, dict):
        found.update(inline)
    return found


def extension_claims(plugins: list[dict[str, Any]], exclude: set[str]) -> dict[str, str]:
    """Extension -> id of an enabled plugin (not in ``exclude``) serving it."""
    claims: dict[str, str] = {}
    for plugin in plugins:
        pid = str(plugin.get("id") or "")
        if pid in exclude or plugin.get("enabled") is False:
            continue
        for cfg in _lsp_servers(plugin).values():
            if isinstance(cfg, dict):
                for ext in cfg.get("extensionToLanguage") or {}:
                    claims.setdefault(str(ext), pid)
    return claims


# --- reconcile -----------------------------------------------------------------


def ensure(*, apply: bool, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    source = dict(os.environ if env is None else env)
    report: dict[str, Any] = {"schema": "l9.local-native-lsp/v1", "plugins": {}}
    if hosted(source):
        report["status"] = "skipped"
        report["reason"] = "hosted surface: plugin servers do not start; the observer lane delivers"
        return report
    if shutil.which("claude") is None:
        report["status"] = "skipped"
        report["reason"] = "claude CLI unavailable"
        return report
    spec = load_spec()
    loaded = manifest.load()
    market = str(spec["marketplace"])
    servers: dict[str, Path] = {}
    versions: dict[str, str] = {}
    on_path = {
        Path(p).expanduser().resolve() for p in source.get("PATH", "").split(os.pathsep) if p
    }
    for plugin, cfg in spec["plugins"].items():
        tool = str(cfg["tool"])
        needed = [tool, *[str(t) for t in cfg.get("path_tools") or []]]
        for name in needed:
            if apply:
                install.install_tool(loaded, name)
        client = loaded.resolve(tool)
        if client is None:
            report["status"] = "drift" if not apply else "error"
            report["reason"] = f"{tool} {loaded.tools[tool].version} not installed"
            return report
        server = Path(client).resolve().parent / str(cfg["server"])
        if not (server.is_file() and os.access(server, os.X_OK)):
            report["status"] = "error"
            report["reason"] = f"installed {tool} has no executable {cfg['server']} beside it"
            return report
        servers[plugin] = server
        versions[plugin] = loaded.tools[tool].version[:12]
        for name in needed[1:]:
            if loaded.resolve(name) is None:
                report["status"] = "drift" if not apply else "error"
                report["reason"] = f"{name} not installed"
                return report
            if loaded.bin_dir.expanduser().resolve() not in on_path:
                report.setdefault("warnings", []).append(
                    f"{loaded.bin_dir} is not on PATH: the server will report "
                    f"{name} missing (incomplete analysis) until it is"
                )

    root = marketplace_root(source)
    if apply:
        pack = defense_pack.ensure(if_stale=True, loaded=loaded, env=source)
        report["defense_pack"] = defense_pack.describe(pack)
        # The native server spools here too, and no edit-time lane runs for it.
        defense_pack.start_delivery(loaded)
    lsp_env = defense_pack.lsp_env(loaded, source)
    if lsp_env:
        # Claude Code copies a plugin and re-copies it only when its version
        # changes, so the version names the rendered environment as well.
        suffix = hashlib.sha256(json.dumps(lsp_env, sort_keys=True).encode()).hexdigest()[:8]
        versions = {plugin: f"{version}-{suffix}" for plugin, version in versions.items()}
    files = render_files(spec, servers, versions, lsp_env)
    current = installed_plugins()
    ids = {f"{plugin}@{market}" for plugin in spec["plugins"]}
    claims = extension_claims(current, exclude=ids)
    marker: dict[str, Any] = {}
    status = "ok"
    for plugin, cfg in spec["plugins"].items():
        pid = f"{plugin}@{market}"
        conflicts = {ext: claims[ext] for ext in cfg["extensions"] if ext in claims}
        mine = next((p for p in current if p.get("id") == pid), None)
        entry: dict[str, Any] = {
            "id": pid,
            "version": versions[plugin],
            "server": str(servers[plugin]),
        }
        if conflicts:
            # Never displace another language server: fall back to the lane.
            entry.update(native=False, conflicts=conflicts)
            if mine is not None:
                entry["action"] = "uninstall"
                if apply:
                    _claude("uninstall", "-s", "user", "-y", pid)
        else:
            entry["native"] = True
            stale = mine is None or str(mine.get("version")) != versions[plugin]
            if stale:
                entry["action"] = "install" if mine is None else "update"
                if not apply:
                    status = "drift"
        report["plugins"][plugin] = entry
        marker[str(cfg["server"])] = {
            "native": bool(entry["native"]),
            "plugin": pid,
            "version": versions[plugin],
        }
    if not apply:
        report["status"] = status
        return report

    changed = write_files(root, files)
    known = _claude("marketplace", "list")
    if market not in (known.stdout or ""):
        added = _claude("marketplace", "add", str(root))
        if added.returncode != 0:
            raise RuntimeError(f"marketplace add failed: {added.stderr.strip()[:300]}")
    elif changed:
        _claude("marketplace", "update", market)
    for plugin, entry in report["plugins"].items():
        if entry.get("action") == "install":
            done = _claude("install", "-s", "user", entry["id"])
        elif entry.get("action") == "update":
            done = _claude("update", entry["id"])
        else:
            continue
        if done.returncode != 0:
            entry["native"] = False
            entry["error"] = done.stderr.strip()[:300]
            marker[str(spec["plugins"][plugin]["server"])]["native"] = False
            status = "error"
    path = marker_path(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_dump(marker), encoding="utf-8")
    report["status"] = status
    report["marketplace"] = str(root)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("ensure")
    cmd.add_argument("--check", action="store_true", help="report drift; change nothing")
    cmd.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = ensure(apply=not args.check)
    except (
        OSError,
        ValueError,
        RuntimeError,
        install.InstallError,
        subprocess.SubprocessError,
    ) as exc:
        report = {"schema": "l9.local-native-lsp/v1", "status": "error", "reason": str(exc)[:300]}
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(
            f"local-native-lsp: {report['status']}"
            + (f" ({report['reason']})" if report.get("reason") else "")
        )
    return {"ok": 0, "skipped": 0, "drift": 1}.get(report["status"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
