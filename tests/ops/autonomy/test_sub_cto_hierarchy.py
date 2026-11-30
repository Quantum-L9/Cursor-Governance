"""Two-tier CTO hierarchy: a master CTO over repository-scoped sub-CTOs.

Operator ruling 2026-11-30 (governance/cto-mode/MODE.yaml invariants.two_tier_hierarchy).
A sub-CTO runs its own swarm, so it keeps the cross-session tools a child loses. Its role
record still only narrows: no merge, no call toward its master, no further CTO tier.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import merge_gate  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

REMOTE = "mcp__claude-code-remote__"
MASTER = "session_master_1"
SUB = "local-sub-cto-1"
MODEL = "model-under-test"


@pytest.fixture
def sub_cto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SUB)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    session_role.register_sub_cto(MASTER)
    return SUB


def _event(tool_input: dict) -> dict:
    return {"session_id": SUB, "tool_input": tool_input}


def _child_prompt() -> str:
    return projection_mode.render_child_prompt(cto_mode.load_contract(), "session_sub_1")


def _sub_cto_prompt() -> str:
    return projection_mode.render_sub_cto_prompt(cto_mode.load_contract(), MASTER)


# --- role record ---


def test_a_sub_cto_is_not_a_child(sub_cto: str) -> None:
    assert session_role.is_sub_cto() is True
    assert session_role.is_child() is False
    record = session_role.sub_cto_record()
    assert record["role"] == "sub_cto" and record["cto_session"] == MASTER
    assert record["effect"].startswith("narrowing only")
    assert session_role.is_sub_cto("another-session") is False


def test_the_cli_registers_and_reports_a_sub_cto(
    sub_cto: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert session_role.main(["register-sub-cto", "--cto-session", MASTER]) == 0
    assert json.loads(capsys.readouterr().out)["role"] == "sub_cto"
    assert session_role.main(["status"]) == 0
    assert json.loads(capsys.readouterr().out)["role"] == "sub_cto"
    assert session_role.main(["register-sub-cto"]) == 2


# --- cross-session gate ---


def test_a_sub_cto_launches_and_steers_its_own_pool(sub_cto: str) -> None:
    launch = _event({"prompt": "lane A", "append_system_prompt": _child_prompt()})
    assert swarm_role_gate.evaluate(REMOTE + "create_session", launch) is None
    for tool in ("send_message", "interrupt_session", "archive_session"):
        assert (
            swarm_role_gate.evaluate(REMOTE + tool, _event({"session_id": "session_agent"})) is None
        )
    wakeup = _event({"message": "check in", "delay_minutes": 20})
    assert swarm_role_gate.evaluate(REMOTE + "send_later", wakeup) is None


def test_a_sub_cto_still_needs_the_child_prompt_to_launch(sub_cto: str) -> None:
    hand_written = _event({"prompt": "lane A", "append_system_prompt": "be helpful"})
    assert (
        swarm_role_gate.evaluate(REMOTE + "create_session", hand_written)
        == swarm_role_gate.LAUNCH_REASON
    )


@pytest.mark.parametrize(
    "tool", ["send_message", "interrupt_session", "archive_session", "set_session_title"]
)
def test_a_sub_cto_never_reaches_its_master(sub_cto: str, tool: str) -> None:
    assert (
        swarm_role_gate.evaluate(REMOTE + tool, _event({"session_id": MASTER}))
        == swarm_role_gate.SUB_CTO_UPWARD_REASON
    )


def test_a_sub_cto_never_retags_its_master(sub_cto: str) -> None:
    event = _event({"session_ids": ["session_agent", MASTER], "add": ["x"]})
    assert (
        swarm_role_gate.evaluate(REMOTE + "set_session_tags", event)
        == swarm_role_gate.SUB_CTO_UPWARD_REASON
    )


def test_a_sub_cto_never_launches_a_sub_cto(sub_cto: str) -> None:
    launch = _event({"prompt": "repo B", "append_system_prompt": _sub_cto_prompt()})
    assert (
        swarm_role_gate.evaluate(REMOTE + "create_session", launch)
        == swarm_role_gate.SUB_CTO_TIER_REASON
    )


def test_a_master_launches_a_sub_cto_with_the_rendered_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    launch = {
        "session_id": "master-local",
        "tool_input": {"prompt": "repo A", "append_system_prompt": _sub_cto_prompt()},
    }
    assert swarm_role_gate.evaluate(REMOTE + "create_session", launch) is None


# --- merge gate ---


@pytest.mark.parametrize("mode", ["disabled", "strict"])
def test_a_sub_cto_never_merges(sub_cto: str, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    monkeypatch.setattr(merge_gate.merge_authority_switch, "disabled", lambda: mode == "disabled")
    reason = merge_gate.evaluate(
        "Bash", {"command": "gh pr merge 12 --merge"}, event={"session_id": SUB}
    )
    assert reason == merge_gate.SUB_CTO_MERGE_REASON


# --- contract and launch-spec ---


def test_the_contract_declares_the_hierarchy() -> None:
    protocol = cto_mode.load_contract()["operating_protocol"]
    hierarchy = protocol["invariants"]["two_tier_hierarchy"]
    assert "at most ten coding agents" in hierarchy
    assert "no third" in hierarchy
    assert "operator interacts with the master only" in hierarchy
    assert "at most ten" in protocol["roles"]["sub_cto"]
    transport = protocol["transport"]["claude-code"]
    assert "--role sub-cto" in transport["sub_cto_launch"]


def test_the_sub_cto_prompt_is_rendered_complete() -> None:
    text = _sub_cto_prompt()
    assert "{cto_session}" not in text and MASTER in text
    assert swarm_role_gate.SUB_CTO_ROLE_SENTINEL in text
    assert swarm_role_gate.CHILD_REPORTING_SENTINEL in text
    assert f"register-sub-cto --cto-session {MASTER}" in text
    assert "send_message" not in text


@pytest.mark.parametrize("token", projection_mode.SUB_CTO_PROMPT_REQUIRED)
def test_a_sub_cto_prompt_missing_a_required_rule_fails_closed(token: str) -> None:
    template = cto_mode.load_contract()["operating_protocol"]["sub_cto_system_prompt"]
    with pytest.raises(projection_mode.ContractError):
        projection_mode.check_sub_cto_system_prompt(template.replace(token, ""))


def test_launch_spec_for_a_sub_cto() -> None:
    spec = projection_mode.build_launch_spec(
        cto_mode.load_contract(),
        MASTER,
        ["Quantum-L9/Constellation.Gate"],
        model=MODEL,
        role=projection_mode.ROLE_SUB_CTO,
    )
    create = spec["create_session"]
    assert spec["role"] == "sub-cto" and spec["grants_permission"] is False
    assert create["append_system_prompt"] == _sub_cto_prompt()
    assert create["model"] == MODEL
    assert create["source_url"] == "https://github.com/Quantum-L9/Cursor-Governance"
    assert create["tags"][:2] == [f"cto:{MASTER}", "role:sub-cto"]
    assert spec["add_repo"] == [
        {"owner": "Quantum-L9", "repo": "Constellation.Gate", "access": "push"}
    ]


def test_launch_spec_defaults_to_a_coding_agent() -> None:
    spec = projection_mode.build_launch_spec(
        cto_mode.load_contract(), "session_sub_1", ["Quantum-L9/Constellation.Gate"], model=MODEL
    )
    assert spec["role"] == "coding-agent"
    assert spec["create_session"]["append_system_prompt"] == _child_prompt()
    with pytest.raises(projection_mode.ContractError):
        projection_mode.build_launch_spec(
            cto_mode.load_contract(), MASTER, ["o/r"], model=MODEL, role="cto"
        )
