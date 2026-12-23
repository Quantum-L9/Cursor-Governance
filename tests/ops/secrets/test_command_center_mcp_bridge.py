"""Agents reach the Command Center service's own MCP endpoint through the vault bridge.

``command_center_status`` and ``command_center_read`` are served by
Quantum-L9/l9-command-center, so a governance MCP outage does not take them away. The
client never holds the token: the bridge binds it from Infisical at spawn and sends it
only to the declared host.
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

from ops import command_center_client as client  # noqa: E402

NAME = "l9-command-center"
CLAUDE = REPO_ROOT / "environment/agents/adapters/claude-code"


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_bridge_sends_the_token_only_to_the_service_the_shell_client_reads() -> None:
    config = bridge.load_bridge(NAME)
    assert config == {
        "url": f"https://{client.HOST}/mcp",
        "secret": client.TOKEN_NAME,
        "header": "Authorization",
        "format": "Bearer {value}",
    }
    assert bridge.Bridge(config, "sentinel-value").host == frozenset({client.HOST})
    inventory = yaml.safe_load(
        (SECRETS_DIR / "infisical-cursor-governance.yaml").read_text(encoding="utf-8")
    )
    assert client.TOKEN_NAME in inventory["root_env_keys"]


def test_claude_code_connects_in_every_session_and_carries_no_credential() -> None:
    assert _json(CLAUDE / "mcp.template.json")["mcpServers"][NAME] == {
        "type": "stdio",
        "command": "${HOME}/.cursor-governance/ops/secrets/run_vault_mcp_bridge.sh",
        "args": [NAME],
    }


def test_the_two_read_only_tools_need_no_prompt() -> None:
    allowed = _json(CLAUDE / "settings.template.json")["permissions"]["allow"]
    assert [tool for tool in allowed if NAME in tool] == [
        f"mcp__{NAME}__command_center_status",
        f"mcp__{NAME}__command_center_read",
    ]


def test_cursor_spawns_the_same_bridge_with_no_credential_in_the_inventory() -> None:
    server = _json(REPO_ROOT / "environment/mcp/master.mcp.json")["mcpServers"][NAME]
    assert server["command"] == "bash"
    assert server["args"][-1].endswith(f'run_vault_mcp_bridge.sh" {NAME}')
    assert "env" not in server
