"""[M-80] D7 / ruling [M-131] (a): the swarm gate's hold cache is a protected store.

``swarm_role_gate.hook_read_hold`` keeps a per-repository hold cache under
``~/.l9/cto/hold-cache`` (``L9_HOLD_CACHE_DIR`` overrides it). A CTO session may otherwise
write any ``/.l9/`` path, so auditor-2 (AUDIT FAIL at a2ee1c8e) showed it could forge an
entry. Ruling (b) on #1684 makes a cached entry only ever deny; this stacked PR adds defence
in depth: the coding-agent binding gate refuses every role's tool or shell write, move,
delete or link into the cache, exactly as GATE-FX D7 protects the CTO assignment store.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402


def _decide(tool: str, tool_input: dict[str, str], cwd: Path, role: str) -> gate.Decision:
    return gate.evaluate(
        tool,
        tool_input,
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "home"
    (path / ".l9" / "cto" / "hold-cache").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(path))
    monkeypatch.delenv("L9_HOLD_CACHE_DIR", raising=False)
    return path


FORGED = '{"schema": "l9.swarm-hold-cache/v1", "state": "clear"}'


@pytest.mark.parametrize("role", ["cto", None, "swarm_child"])
def test_no_role_writes_the_hold_cache_with_a_file_tool(
    home: Path, tmp_path: Path, role: str | None
) -> None:
    target = home / ".l9" / "cto" / "hold-cache" / "x.json"
    decision = _decide("Write", {"file_path": str(target), "content": FORGED}, tmp_path, role)
    assert not decision.allow
    assert "hold cache" in decision.reason


@pytest.mark.parametrize(
    "command",
    [
        "echo '{forged}' > ~/.l9/cto/hold-cache/x.json",
        "cp /etc/hostname ~/.l9/cto/hold-cache/x.json",
        "rm ~/.l9/cto/hold-cache/x.json",
        "ln -s /etc/hostname ~/.l9/cto/hold-cache/x.json",
    ],
)
def test_no_shell_command_writes_the_hold_cache(home: Path, tmp_path: Path, command: str) -> None:
    decision = _decide("Bash", {"command": command.format(forged=FORGED)}, tmp_path, "cto")
    assert not decision.allow, command


def test_the_override_directory_is_protected_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override = tmp_path / "elsewhere"
    override.mkdir()
    roots = gate.assignment_store_roots({"L9_HOLD_CACHE_DIR": str(override)})
    assert override.resolve() in roots
    ruling = gate.assignment_store_decision(
        override / "x.json", "Write", "cto", env={"L9_HOLD_CACHE_DIR": str(override)}
    )
    assert ruling is not None and not ruling.allow


def test_reading_the_hold_cache_stays_allowed(home: Path, tmp_path: Path) -> None:
    decision = _decide("Bash", {"command": "cat ~/.l9/cto/hold-cache/x.json"}, tmp_path, "cto")
    assert decision.allow, decision.reason


def test_the_assignment_store_is_still_protected(home: Path, tmp_path: Path) -> None:
    target = home / ".l9" / "cto" / "assignments" / "x.json"
    decision = _decide("Write", {"file_path": str(target), "content": "{}"}, tmp_path, "cto")
    assert not decision.allow
