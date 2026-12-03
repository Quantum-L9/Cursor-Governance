"""#1314 obligation (outside audits, round-2 PRIOR_OPEN_OBLIGATIONS.md:139): retired hosted stdio.

Auditor-authored red test (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

"Retired hosted stdio ingress with stale config/credentials must not open stdio; preserve the
explicitly allowed local path." At head b531718b, ``ops/memory/run_memory_mcp.sh`` on a hosted
container (``CLAUDE_CODE_REMOTE=true``, ``remote_mobile``) with no supplied authority and no
operator opt-out still mints the full signed agent door from keys left in
``~/.config/l9-memory`` by the retired provisioning step, and opens the stdio server (rc 0).
The harness is ``test_agent_memory_identity.py``'s ``_launch``, loaded by path and unchanged.
"""

from __future__ import annotations

import importlib.util
import json
import secrets
from pathlib import Path

_HARNESS = Path(__file__).with_name("test_agent_memory_identity.py")
_spec = importlib.util.spec_from_file_location("_memory_launcher_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

ROOT = _harness.ROOT
maa = _harness.maa


def _stale_workstation_keys(home: Path) -> None:
    """The maps the retired hosted provisioning step left in ``~/.config/l9-memory``."""
    directory = home / ".config" / "l9-memory"
    directory.mkdir(parents=True, mode=0o700)
    directory.chmod(0o700)
    authority = {
        "agents_door_secret": secrets.token_hex(24),
        "agent_signing_keys": {"claude-code": secrets.token_hex(24)},
    }
    maa.materialize(ROOT, directory, authority, "claude-code")
    assert json.loads((directory / "agent_tokens.local.json").read_text())


def test_hosted_container_with_stale_keys_does_not_open_stdio(tmp_path: Path) -> None:
    _stale_workstation_keys(tmp_path)
    result = _harness._launch(dict(_harness.MOBILE), tmp_path)
    assert result.returncode != 0, (result.returncode, result.stdout, result.stderr)
    assert not any(name in result.stdout for name in _harness.DOOR_VARS), result.stdout


def test_workstation_with_its_keys_still_launches(tmp_path: Path) -> None:  # control
    _stale_workstation_keys(tmp_path)
    result = _harness._launch({"CLAUDECODE": "1"}, tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split()[0] == "claude-code"
