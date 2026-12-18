#!/usr/bin/env python3
"""The governance MCP reports the released version, not a hard-coded one.

CG-RELEASE-C2: ``.l9/deployment.yaml`` ``health.post_deploy.version_field``
makes l9-deploy check that ``/health`` ``version`` equals the release tag, and
``.l9/release.json`` names ``pyproject.toml`` as the version authority.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
SERVER_PATH = ADAPTER / "mcp_server.py"

spec = importlib.util.spec_from_file_location("manus_mcp_server_version", SERVER_PATH)
assert spec is not None and spec.loader is not None
mcp_server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mcp_server
spec.loader.exec_module(mcp_server)


def _pyproject_version() -> str:
    document = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))
    return document["project"]["version"]


class ServerVersionTests(unittest.TestCase):
    def test_server_version_is_the_pyproject_version(self) -> None:
        self.assertEqual(mcp_server.SERVER_VERSION, _pyproject_version())
        self.assertNotEqual(mcp_server.SERVER_VERSION, mcp_server.UNKNOWN_VERSION)

    def test_governance_root_is_the_repository_root(self) -> None:
        self.assertEqual(mcp_server.GOVERNANCE_ROOT, REPOSITORY)

    def test_release_declaration_names_the_same_version_authority(self) -> None:
        release = (REPOSITORY / ".l9" / "release.json").read_text(encoding="utf-8")
        self.assertIn('"version_authority": "pyproject.toml"', release)

    def test_a_missing_pyproject_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(mcp_server.governance_version(Path(tmp)), "unknown")

    def test_invalid_toml_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text("[project\nversion = ", encoding="utf-8")
            self.assertEqual(mcp_server.governance_version(Path(tmp)), "unknown")

    def test_a_pyproject_without_a_version_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text(
                '[project]\nname = "x"\n', encoding="utf-8"
            )
            self.assertEqual(mcp_server.governance_version(Path(tmp)), "unknown")

    def test_an_explicit_version_is_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text(
                '[project]\nname = "x"\nversion = "9.8.7"\n', encoding="utf-8"
            )
            self.assertEqual(mcp_server.governance_version(Path(tmp)), "9.8.7")


if __name__ == "__main__":
    unittest.main()
