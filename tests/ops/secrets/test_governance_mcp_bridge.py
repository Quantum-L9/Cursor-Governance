"""The hosted governance MCP reaches Cursor and Claude Code through the vault bridge.

ADR-0061/0062 amendments (2026-12-20): the governance MCP on C2 serves the command
center tools behind a bearer token. A client never holds that token: the bridge
``l9-governance`` binds the existing ``L9_BOX_GOVERNANCE_BEARER_TOKEN`` from Infisical
at spawn and sends it only to the declared host, the same shape as ``context7``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SECRETS_DIR = REPO_ROOT / "ops" / "secrets"
if str(SECRETS_DIR) not in sys.path:
    sys.path.insert(0, str(SECRETS_DIR))

import vault_mcp_bridge as bridge  # noqa: E402

HOST = "governance.quantumaipartners.com"


def test_the_bridge_is_https_and_sends_the_bearer_only_to_its_host() -> None:
    config = bridge.load_bridge("l9-governance")
    assert config == {
        "url": f"https://{HOST}/mcp",
        "secret": "L9_BOX_GOVERNANCE_BEARER_TOKEN",
        "header": "Authorization",
        "format": "Bearer {value}",
    }
    live = bridge.Bridge(config, "sentinel-governance-value")
    assert live.host == frozenset({HOST})
    assert live.header_value == "Bearer sentinel-governance-value"


def test_the_bridge_reuses_the_existing_governance_bearer() -> None:
    """No new credential: the bridge binds the bearer the governance MCP already uses."""
    raw = (SECRETS_DIR / "vault-mcp-bridges.json").read_text(encoding="utf-8")
    assert '"L9_BOX_GOVERNANCE_BEARER_TOKEN"' in raw
    inventory = yaml.safe_load(
        (SECRETS_DIR / "infisical-cursor-governance.yaml").read_text(encoding="utf-8")
    )
    assert "L9_BOX_GOVERNANCE_BEARER_TOKEN" in inventory["root_env_keys"]
    assert "L9_GOVERNANCE_TOKEN" not in inventory["root_env_keys"]


def test_claude_code_renders_it_only_after_the_named_go_live_switch() -> None:
    template = json.loads(
        (REPO_ROOT / "environment/agents/adapters/claude-code/mcp.template.json").read_text(
            encoding="utf-8"
        )
    )
    comment = "\n".join(template.get("_comment") or [])
    assert "L9_BOX_GOVERNANCE_BEARER_TOKEN" in comment
    assert "binds L9_GOVERNANCE_TOKEN" not in comment
    server = template["mcpServers"]["l9-governance"]
    assert server["args"] == ["l9-governance"]
    assert server["command"].endswith("/ops/secrets/run_vault_mcp_bridge.sh")
    assert server["_requires_env"] == ["L9_GOVERNANCE_MCP_HOSTED"]
    assert "env" not in server and "headers" not in server


def test_cursor_spawns_the_same_bridge_with_no_credential_in_the_inventory() -> None:
    master = json.loads((REPO_ROOT / "environment/mcp/master.mcp.json").read_text(encoding="utf-8"))
    server = master["mcpServers"]["l9-governance"]
    assert server["command"] == "bash"
    assert server["args"][-1].endswith('run_vault_mcp_bridge.sh" l9-governance')
    assert "env" not in server
