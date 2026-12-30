"""Seam S5: a launched session whose container has no State client gets one, and only then.

Three of six hosted container starts (2026-12-26 and 2026-12-30) could not read the private
l9-state release, so no State call worked. Every launch prompt states the one remedy.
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
    assert "add_repo for Quantum-L9/l9-state with access read" in step
    assert "install_state_client.py" in step and "--interpreter" in step
    assert "skip this and never run the installer" in step
    assert "whenever your container is replaced" in step


def test_the_condition_quotes_what_the_hooks_print(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "l9_state_absent_for_this_test")
    said = "The State client is not installed in this container"
    assert said in session_state._client_remedy()
    backend = (REPO / "ops/autonomy/cto_state_backend.py").read_text(encoding="utf-8")
    assert "l9-state client not installed" in backend
    for name in TEMPLATES:
        assert said in _step(name) and '"l9-state client not installed"' in _step(name)
