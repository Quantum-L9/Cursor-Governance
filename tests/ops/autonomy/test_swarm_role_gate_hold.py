"""G13 item 5: a held campaign refuses launches and CTO ASSIGN; an unreadable hold fails closed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
CHILD_PROMPT = swarm_role_gate.CHILD_REPORTING_SENTINEL + ": report only in your transcript."


@pytest.fixture(autouse=True)
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cto-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)


def _call(short: str, reader, **tool_input: object) -> str | None:
    event = {"session_id": "cto-1", "cwd": "/ws", "tool_input": tool_input}
    return swarm_role_gate.evaluate(PREFIX + short, event, hold_reader=reader)


def held(_ws: Path):
    return "held", "CG-X|Quantum-L9/Cursor-Governance"


def clear(_ws: Path):
    return "clear", ""


def unknown(_ws: Path):
    return "unknown", "Quantum-L9/Cursor-Governance: unknown registry unreadable"


def test_held_campaign_refuses_launch_and_assign() -> None:
    denied = _call("create_session", held, append_system_prompt=CHILD_PROMPT)
    assert denied and "on HOLD" in denied and "CG-X" in denied
    assign = _call("send_message", held, session_id="session_b1", message="CTO ASSIGN lane-x")
    assert assign and "on HOLD" in assign


def test_held_campaign_leaves_other_messages_alone() -> None:
    assert _call("send_message", held, session_id="session_b1", message="GATE 1335") is None


def test_released_campaign_allows_them() -> None:
    assert _call("create_session", clear, append_system_prompt=CHILD_PROMPT) is None
    assert _call("send_message", clear, session_id="s", message="CTO ASSIGN x") is None


def test_unreadable_hold_fails_closed() -> None:
    denied = _call("create_session", unknown, append_system_prompt=CHILD_PROMPT)
    assert denied and "cannot be read" in denied


def test_no_campaign_record_means_no_hold(tmp_path: Path) -> None:
    assert swarm_role_gate.read_hold(tmp_path) is None


def test_read_hold_fails_closed_on_a_broken_campaign(tmp_path: Path) -> None:
    state = tmp_path / ".l9" / "cto-mode"
    state.mkdir(parents=True)
    (state / "campaign.json").write_text("{broken", encoding="utf-8")
    verdict, detail = swarm_role_gate.read_hold(tmp_path)
    assert verdict == "unknown" and detail


def test_read_hold_reports_held_and_absent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import cto_campaign
    import cto_claims

    (tmp_path / ".l9" / "cto-mode").mkdir(parents=True)
    (tmp_path / ".l9" / "cto-mode" / "campaign.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        cto_campaign, "load_campaign", lambda _ws: {"campaign": "CG-X", "repos": ["o/a", "o/b"]}
    )
    monkeypatch.setattr(cto_claims, "GhRest", lambda: object())
    records = {"o/a": {"status": "absent"}, "o/b": {"status": "ok", "hold": {"held": True}}}
    monkeypatch.setattr(
        cto_claims, "read_records", lambda _client, *, repo, campaign: records[repo]
    )
    assert swarm_role_gate.read_hold(tmp_path) == ("held", "CG-X|o/b")
    records["o/b"] = {"status": "ok", "hold": {"held": False}}
    assert swarm_role_gate.read_hold(tmp_path)[0] == "unknown", "the home record is missing"
    records["o/a"] = {"status": "ok", "hold": {"held": False}}
    assert swarm_role_gate.read_hold(tmp_path) == ("clear", "")
    records["o/a"] = {"status": "unknown", "reason": "registry unreadable"}
    assert swarm_role_gate.read_hold(tmp_path)[0] == "unknown"
