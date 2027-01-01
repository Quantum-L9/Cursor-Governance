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

import cto_mode  # noqa: E402
import session_state  # noqa: E402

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
    command = 'make -C "$HOME/.cursor-governance" venv'
    assert command in step and "when no line says so, skip this)" in step
    assert step.index("this step needs no access to another repository") < step.index(command)
    assert "add_repo" not in step and "install_state_client.py" not in step
    assert "whenever your container is replaced" in step


def test_the_condition_quotes_what_the_hooks_print(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "l9_state_absent_for_this_test")
    said = "The State client is not installed in this container"
    remedy = session_state._client_remedy()
    assert said in remedy and 'make -C "$HOME/.cursor-governance" venv' in remedy
    backend = (REPO / "ops/autonomy/cto_state_backend.py").read_text(encoding="utf-8")
    assert "l9-state client not installed" in backend
    for name in TEMPLATES:
        assert said in _step(name) and '"l9-state client not installed"' in _step(name)
