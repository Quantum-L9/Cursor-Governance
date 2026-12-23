"""Local native L9 LSP plugin (lsp_plugin.py): render, coexistence, exclusivity.

The renderer must name the installed server by absolute path, route only the
declared extensions, never displace another enabled language server, skip
hosted surfaces, and record native delivery so the observer lane goes silent
only where the native plugin is active.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import lsp_plugin  # noqa: E402
import manifest  # noqa: E402

SPEC = {
    "marketplace": "l9-local",
    "plugins": {
        "l9-debt-lsp": {
            "description": "d",
            "tool": "l9-debt-lsp-check",
            "server": "l9-debt-lsp",
            "path_tools": ["semgrep"],
            "extensions": {".py": "python", ".pyi": "python"},
        }
    },
}


def test_repository_declares_the_local_plugin_against_the_pinned_tool() -> None:
    spec = lsp_plugin.load_spec()
    loaded = manifest.load()
    (name, cfg), *_ = spec["plugins"].items()
    assert name == "l9-debt-lsp"
    assert cfg["tool"] in loaded.tools  # the runtime pin lives in tools.yaml
    assert all(tool in loaded.tools for tool in cfg["path_tools"])
    assert cfg["extensions"] == {".py": "python", ".pyi": "python"}
    assert loaded.lanes["l9-debt-lsp"].extra.get("skip_when_native") == cfg["server"]


def test_render_names_the_server_by_absolute_path_and_only_declared_extensions(
    tmp_path: Path,
) -> None:
    server = tmp_path / "bin" / "l9-debt-lsp"
    files = lsp_plugin.render_files(SPEC, {"l9-debt-lsp": server}, {"l9-debt-lsp": "bed01358f2fa"})
    lsp = json.loads(files["plugins/l9-debt-lsp/.lsp.json"])
    cfg = lsp["l9-debt-lsp"]
    assert cfg["command"] == str(server) and Path(cfg["command"]).is_absolute()
    assert cfg["extensionToLanguage"] == {".py": "python", ".pyi": "python"}
    assert "env" not in cfg  # inherits the user's PATH; never a rendered machine PATH
    market = json.loads(files[".claude-plugin/marketplace.json"])
    assert market["name"] == "l9-local" and market["owner"]["name"]
    (entry,) = market["plugins"]
    assert entry["source"] == "./plugins/l9-debt-lsp"
    assert entry["version"] == "bed01358f2fa"
    plugin = json.loads(files["plugins/l9-debt-lsp/.claude-plugin/plugin.json"])
    assert plugin["name"] == "l9-debt-lsp" and plugin["version"] == "bed01358f2fa"


def test_write_files_is_idempotent(tmp_path: Path) -> None:
    files = {"a/b.json": "{}\n"}
    assert lsp_plugin.write_files(tmp_path, files) is True
    assert lsp_plugin.write_files(tmp_path, files) is False


def test_extension_claims_see_other_enabled_servers_only(tmp_path: Path) -> None:
    pyright = tmp_path / "pyright"
    pyright.mkdir()
    (pyright / ".lsp.json").write_text(
        json.dumps(
            {"pyright": {"command": "pyright-langserver", "extensionToLanguage": {".py": "python"}}}
        )
    )
    plugins = [
        {"id": "pyright-lsp@claude-plugins-official", "enabled": True, "installPath": str(pyright)},
        {
            "id": "gopls-lsp@claude-plugins-official",
            "enabled": False,
            "lspServers": {"g": {"extensionToLanguage": {".pyi": "python"}}},
        },
        {
            "id": "l9-debt-lsp@l9-local",
            "enabled": True,
            "lspServers": {"l9-debt-lsp": {"extensionToLanguage": {".py": "python"}}},
        },
    ]
    claims = lsp_plugin.extension_claims(plugins, exclude={"l9-debt-lsp@l9-local"})
    assert claims == {".py": "pyright-lsp@claude-plugins-official"}


@pytest.mark.parametrize(
    "env",
    [{"CLAUDE_CODE_REMOTE": "true"}, {"SKIP_PLUGIN_MARKETPLACE": "true"}],
)
def test_hosted_surfaces_are_skipped_and_change_nothing(
    env: dict[str, str], tmp_path: Path
) -> None:
    env = {**env, "L9_NATIVE_LSP_MARKER": str(tmp_path / "m.json")}
    report = lsp_plugin.ensure(apply=True, env=env)
    assert report["status"] == "skipped"
    assert not (tmp_path / "m.json").exists()


def test_native_marker_gates_the_observer_lane(tmp_path: Path) -> None:
    marker = tmp_path / "native.json"
    env = {"L9_NATIVE_LSP_MARKER": str(marker)}
    assert lsp_plugin.native_active("l9-debt-lsp", env) is False  # no marker: lane runs
    marker.write_text(json.dumps({"l9-debt-lsp": {"native": False}}))
    assert lsp_plugin.native_active("l9-debt-lsp", env) is False  # conflict: lane runs
    marker.write_text(json.dumps({"l9-debt-lsp": {"native": True}}))
    assert lsp_plugin.native_active("l9-debt-lsp", env) is True  # native: lane silent
    marker.write_text("not json")
    assert lsp_plugin.native_active("l9-debt-lsp", env) is False
