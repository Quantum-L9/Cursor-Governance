"""Seam S5: a launched session whose container has no State client gets one, and only then.

The client is the public Gate SDK, locked with the governance environment. Every launch prompt
states the one remedy for a container without it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as binding  # noqa: E402
import cto_mode  # noqa: E402
import local_execution_gate as local_gate  # noqa: E402
import session_role  # noqa: E402
import session_state  # noqa: E402
import swarm_role_gate  # noqa: E402

REBUILD = 'make -C "$HOME/.cursor-governance" venv'
TEMPLATES = ("child_system_prompt", "auditor_system_prompt", "reporting_cto_system_prompt")


def _step(name: str) -> str:
    text = cto_mode.load_contract()["operating_protocol"][name]
    lines = [line for line in text.splitlines() if line.startswith("STATE CLIENT (")]
    assert len(lines) == 1, name
    assert text.index(lines[0]) < text.index("FIRST ACTION, ROLE REGISTRATION (mandatory")
    return lines[0]


@pytest.mark.parametrize("name", TEMPLATES)
def test_every_launch_prompt_states_the_remedy_and_its_condition(name: str) -> None:
    step = _step(name)
    assert REBUILD in step and "when no line says so, skip this)" in step
    assert step.index("it needs no access to another repository") < step.index(REBUILD)
    assert "add_repo" not in step and "install_state_client.py" not in step
    assert "whenever your container is replaced" in step


def test_the_condition_quotes_what_the_hooks_print(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "l9_state_absent_for_this_test")
    said = "The State client is not installed in this container"
    remedy = session_state._client_remedy()
    assert said in remedy and REBUILD in remedy
    backend = (REPO / "ops/autonomy/cto_state_backend.py").read_text(encoding="utf-8")
    assert "l9-state client not installed" in backend
    for name in TEMPLATES:
        assert said in _step(name) and '"l9-state client not installed"' in _step(name)


@pytest.mark.parametrize("role", [None, session_role.ROLE_CHILD, session_role.ROLE_AUDITOR])
def test_every_command_gate_allows_the_rebuild(role: str | None) -> None:
    """The step stands before role registration, and again in a replaced container."""

    def refused(command: str) -> list[str]:
        said = [
            local_gate.evaluate("Bash", {"command": command}, root=REPO),
            swarm_role_gate.evaluate("Bash", {"session_id": "s"}),
        ]
        ruling = binding.evaluate(
            "Bash",
            {"command": command},
            cwd=REPO,
            env={},
            session_id="s",
            is_child=lambda _sid: role == session_role.ROLE_CHILD,
            role_of=lambda _sid: role,
        )
        return [text for text in said if text] + ([] if ruling.allow else [ruling.reason])

    assert refused(REBUILD) == []
    assert refused("make push"), "control: these gates do refuse"
    if role == session_role.ROLE_CHILD:
        assert refused("python3 -c 'print(1)'"), "control: the builder's role is seen"
