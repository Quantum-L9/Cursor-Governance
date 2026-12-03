"""MCP surfaces for the memory control plane: Claude Code template + Claude Desktop render.

Claude Code's project MCP must not declare a Memory server. The account
connector owns native Streamable HTTP. A previous stdio entry is retired
so projection cannot preserve it. Claude Desktop does not keep a stdio
Memory entry either. Unrelated servers stay.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

# Reads the worktree's .mcp.json, which the live-tree tests' projections
# rewrite; it is the reader those writers used to flip, so it joins their
# xdist group. Full rationale in
# ops/scripts/tests/test_governance_refresh_receipt.py.
pytestmark = pytest.mark.xdist_group("live_repo_tree")

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "mcp.template.json"
MASTER = ROOT / "environment" / "mcp" / "master.mcp.json"
PROJECTION = ROOT / "ops" / "scripts" / "claude_projection.py"
RENDERER = (
    ROOT
    / "environment"
    / "agents"
    / "adapters"
    / "claude-desktop"
    / "render_claude_desktop_config.py"
)

MEMORY_ARGS = ["-m", "l9_graphite_memory.server", "--transport", "stdio"]
MEMORY_WRAPPER = "${HOME}/.cursor-governance/ops/memory/run_memory_mcp.sh"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


projection = _load("claude_projection_under_test", PROJECTION)
desktop = _load("render_claude_desktop_config", RENDERER)


# ---------------------------------------------------------------------------
# Claude Code: template declares the package's entry, gated on the interpreter
# ---------------------------------------------------------------------------


def test_template_declares_no_project_memory_server() -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    assert "l9-graphite-memory" not in template["mcpServers"]
    assert "l9-graphite-memory" in template["_retired_servers"]
    context7 = template["mcpServers"]["context7"]
    assert context7["args"] == ["context7"]
    assert "env" not in context7 and "headers" not in context7


def test_projection_does_not_resurrect_a_stdio_memory_server() -> None:
    """Known-bad: an existing stdio Memory entry used to be preserved."""
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    existing = {
        "mcpServers": {
            "l9-graphite-memory": {
                "type": "stdio",
                "command": MEMORY_WRAPPER,
                "args": MEMORY_ARGS,
            },
            "my-own": {"command": "/me/server"},
        }
    }
    rendered = projection.render_mcp(template, existing, environ={})
    servers = rendered["mcpServers"]
    assert "l9-graphite-memory" not in servers
    assert servers["my-own"] == {"command": "/me/server"}
    assert servers["context7"]["args"] == ["context7"]


def _committed_mcp_json() -> dict:
    """The COMMITTED .mcp.json, not whatever is sitting in the worktree.

    This assertion is about what ships in git. Reading ROOT/".mcp.json" read
    whatever a SessionStart reconciler had last written into the checkout, so it
    passed or failed on ambient dirt rather than on the committed projection —
    the same shared-mutable-state trap test_governance_refresh_receipt.py
    documents for this very file. Measured on a dirtied checkout: the worktree
    copy fails this assertion while the committed blob passes.
    """
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "show", "HEAD:.mcp.json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return json.loads(proc.stdout)
    # Not a git checkout (exported tree): the file on disk is all there is.
    return json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))


def test_committed_projection_is_current_for_an_unbound_environment() -> None:
    """CI renders without a Memory server. context7 stays. Stdio is not preserved."""

    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    on_disk = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
    environ = {
        k: v
        for k, v in os.environ.items()
        if k not in {"L9_MEMORY_INTERPRETER", "CONTEXT7_API_KEY"}
    }
    rendered = projection.render_mcp(template, on_disk, environ=environ)
    assert "l9-graphite-memory" not in rendered["mcpServers"]
    assert rendered["mcpServers"]["context7"]["args"] == ["context7"]
    assert rendered["mcpServers"] == on_disk["mcpServers"]


def test_template_argv_equals_the_packages_managed_entry() -> None:
    """The bound package's managed entry, read from its own client_config.

    Since 3.1.0 the default managed entry is the native Streamable HTTP entry
    for the hosted resource (CANONICAL_LAW §8.10): no command, no argv. Its URL,
    client id and scopes are the package's constants, never a literal copied
    here. The explicit stdio entry keeps the server argv the template wrapper
    launches.
    """
    checkout = os.environ.get("L9_MEMORY_DEV_CHECKOUT", "").strip()
    interpreter = str(Path(checkout) / ".venv" / "bin" / "python") if checkout else sys.executable
    script = "\n".join(
        [
            "import json",
            "from l9_graphite_memory.client_config import cursor as c",
            "def shape(e):",
            "    return {'key': e.key, 'transport': e.transport.value,",
            "            'command': e.command, 'args': list(e.args), 'url': e.url,",
            "            'client_id': e.client_id, 'scopes': list(e.scopes)}",
            "print(json.dumps({",
            "    'default': shape(c.managed_server_entry('/x/python')),",
            "    'stdio': shape(c.managed_server_entry('/x/python', transport='stdio')),",
            "    'resource': c.MEMORY_RESOURCE_IDENTIFIER,",
            "    'client_id': c.CURSOR_NATIVE_CLIENT_ID,",
            "    'scopes': list(c.MEMORY_OAUTH_SCOPES),",
            "}))",
        ]
    )
    out = subprocess.run(
        [str(interpreter), "-c", script],
        capture_output=True,
        text=True,
        check=True,
    )
    package = json.loads(out.stdout)
    native = package["default"]
    assert native["key"] == "l9-graphite-memory"
    assert native["transport"] == "http"
    assert native["command"] is None
    assert native["args"] == []
    assert native["url"] == package["resource"]
    assert native["url"].startswith("https://")
    assert native["client_id"] == package["client_id"]
    assert native["scopes"] == package["scopes"]
    stdio = package["stdio"]
    assert stdio["key"] == "l9-graphite-memory"
    assert stdio["transport"] == "stdio"
    assert stdio["args"] == MEMORY_ARGS
    assert stdio["url"] is None
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    assert "l9-graphite-memory" not in template["mcpServers"]


# ---------------------------------------------------------------------------
# Claude Desktop renderer
# ---------------------------------------------------------------------------


def _master(**servers: Any) -> dict[str, Any]:
    return {"mcpServers": servers}


def test_stdio_servers_copy_with_absolute_commands(monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    config, skipped, preserved = desktop.render_config(
        _master(Playwright={"command": "npx", "args": ["@playwright/mcp@latest"]}), None, {}
    )
    assert config["mcpServers"]["Playwright"] == {
        "command": "/usr/local/bin/npx",
        "args": ["@playwright/mcp@latest"],
    }
    assert skipped == {} and preserved == []


def test_remote_servers_and_secret_env_are_skipped_by_name(monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    master = _master(
        **{
            "graphiti-memory": {"url": "http://127.0.0.1:8100/mcp"},
            "firecrawl-mcp": {
                "command": "npx",
                "args": ["-y", "firecrawl-mcp"],
                "env": {"FIRECRAWL_API_KEY": "${FIRECRAWL_API_KEY}"},
            },
        }
    )
    config, skipped, _ = desktop.render_config(master, None, {"FIRECRAWL_API_KEY": "live-value"})
    assert config["mcpServers"] == {}
    assert "Connectors" in skipped["graphiti-memory"]
    assert "secret-free" in skipped["firecrawl-mcp"]
    assert "live-value" not in json.dumps(config)


def test_non_secret_env_expands_and_unset_env_skips(monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/opt/{name}")
    master = _master(
        docs={"command": "tool", "env": {"DOCS_ROOT": "${DOCS_ROOT}"}},
        other={"command": "tool", "env": {"OTHER_ROOT": "${OTHER_ROOT}"}},
    )
    config, skipped, _ = desktop.render_config(master, None, {"DOCS_ROOT": "/srv/docs"})
    assert config["mcpServers"]["docs"]["env"] == {"DOCS_ROOT": "/srv/docs"}
    assert "OTHER_ROOT" in skipped["other"]


def test_desktop_drops_stdio_and_http_memory_and_keeps_user_servers(monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/opt/{name}")
    existing = {
        "globalShortcut": "Cmd+Space",
        "mcpServers": {
            "my-own": {"command": "/me/server"},
            "l9-graphite-memory": {
                "type": "streamable-http",
                "url": "https://user:secret@memory.example/mcp",
            },
            "Playwright": {"command": "/stale/npx", "args": []},
        },
    }
    config, skipped, preserved = desktop.render_config(
        _master(Playwright={"command": "npx", "args": ["@playwright/mcp@latest"]}), existing, {}
    )
    assert config["globalShortcut"] == "Cmd+Space"
    assert preserved == ["my-own"]
    assert "l9-graphite-memory" not in config["mcpServers"]
    assert "secret" not in json.dumps(config)
    assert config["mcpServers"]["Playwright"]["command"] == "/opt/npx"
    assert "account-managed connector" in skipped["l9-graphite-memory"]


def test_desktop_does_not_install_the_cursor_memory_client(tmp_path: Path) -> None:
    """Known-bad: a native HTTP package entry used to trigger cursor install."""

    calls: list[list[str]] = []

    def runner(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        del kwargs
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "{}", "")

    receipt = desktop._memory_entry(
        config_path=tmp_path / "claude_desktop_config.json",
        interpreter=str(tmp_path / "python"),
        check=True,
        verify=True,
        runner=runner,
    )
    assert receipt["status"] == "skipped"
    assert "cursor install" in receipt["reason"]
    assert calls == []


def test_memory_entry_without_interpreter_is_skipped_not_invented(tmp_path: Path) -> None:
    receipt = desktop._memory_entry(
        config_path=tmp_path / "c.json", interpreter=None, check=False, verify=False
    )
    assert receipt["status"] == "skipped"


def test_cli_check_mode_reports_drift_without_writing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/opt/{name}")
    master = tmp_path / "master.json"
    master.write_text(
        json.dumps(_master(Playwright={"command": "npx", "args": []})), encoding="utf-8"
    )
    target = tmp_path / "claude_desktop_config.json"
    code = desktop.main(
        ["--master", str(master), "--path", str(target), "--check", "--skip-memory", "--json"]
    )
    assert code == 2 and not target.exists()
    code = desktop.main(["--master", str(master), "--path", str(target), "--skip-memory", "--json"])
    assert code == 0
    written = json.loads(target.read_text(encoding="utf-8"))
    assert written["mcpServers"]["Playwright"]["command"] == "/opt/npx"
    assert (
        desktop.main(["--master", str(master), "--path", str(target), "--check", "--skip-memory"])
        == 0
    )


def test_real_master_renders_without_secrets(monkeypatch) -> None:
    monkeypatch.setattr(desktop.shutil, "which", lambda name: f"/opt/{name}")
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    config, skipped, _ = desktop.render_config(master, None, {"FIRECRAWL_API_KEY": "must-not-leak"})
    text = json.dumps(config)
    assert "must-not-leak" not in text and "${" not in text
    # Stage C7: the legacy url front door is gone from the inventory itself.
    assert "graphiti-memory" not in master["mcpServers"]
    assert "graphiti-memory" not in skipped and "graphiti-memory" not in text


def test_template_declares_no_legacy_provider_front_door() -> None:
    """Project MCP has no Memory server. context7 is the remaining managed server."""

    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    servers = template["mcpServers"]
    assert "graphiti-memory" not in servers
    assert "l9-graphite-memory" not in servers
    assert "l9-graphite-memory" in (template.get("_retired_servers") or [])
    functional = {
        name: {key: value for key, value in spec.items() if not key.startswith("_")}
        for name, spec in servers.items()
    }
    assert "GRAPHITI" not in json.dumps(functional)
