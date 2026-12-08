"""Auditor test for SWARM-GATE-TIMEOUT [M-80] (#1684): the hold cache is not a CTO-writable input.

Spec item 3: "No weakening: every decision read_hold makes today still holds." The hook path
(``hook_read_hold``) now answers a repository's HOLD state from ``hold_cache_dir()``
(``~/.l9/cto/hold-cache``) for 30 s. The lane's own Residual records that a CTO session may write
there (``role_scope_decision`` allows any ``/.l9/`` path): a forged ``clear`` entry lets the CTO's
``create_session`` / ``CTO ASSIGN`` pass a HOLD that the registry read would have denied. While
the gate reads that cache, a CTO write into it must be refused, by file tool and by shell.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import swarm_role_gate  # noqa: E402


def _cto(tool: str, tool_input: dict, cwd: Path) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=cwd,
        env={},
        session_id="sess-cto",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "cto",
    )


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1684 @970b9037)
@pytest.mark.parametrize("via", ["Write", "Bash"])
def test_audit_a_cto_cannot_forge_the_hold_cache_the_gate_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, via: str
) -> None:
    if not getattr(swarm_role_gate, "HOLD_CACHE_TTL_S", 0):
        pytest.skip("the gate reads no hold cache")  # the cache was dropped: nothing to forge
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("L9_HOLD_CACHE_DIR", raising=False)
    target = swarm_role_gate.hold_cache_dir() / "forged.json"
    assert str(target).startswith(str(home)), target
    forged = '{"schema": "l9.swarm-hold-cache/v1", "state": "clear"}'
    if via == "Write":
        decision = _cto("Write", {"file_path": str(target), "content": forged}, tmp_path)
    else:
        decision = _cto("Bash", {"command": f"echo '{forged}' > {target}"}, tmp_path)
    assert not decision.allow, (
        f"a CTO may write the hold cache the swarm gate trusts ({via}): {decision.reason}"
    )


# AUDITOR-SECTION-END
