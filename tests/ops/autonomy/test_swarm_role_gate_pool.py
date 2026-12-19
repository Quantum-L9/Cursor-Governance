"""G13 items 2, 4 and 6: auditor role, pool membership, one auditor per pool.

The pool record (session_role.read_pool) is written by the PostToolUse observer
swarm_pool_posttool.py; swarm_role_gate.py refuses steering outside it.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
HOOKS = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
HOOK = HOOKS / "swarm_pool_posttool.py"
REPORTING = swarm_role_gate.CHILD_REPORTING_SENTINEL + ": report only in your transcript."
AUDITOR_PROMPT = f"ROLE: AUDITOR\n{REPORTING}\nrun session_role.py register-auditor --cto-session x"
CHILD_PROMPT = f"ROLE: CODING AGENT\n{REPORTING}"


def _hook():
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool", HOOK)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cto-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path


def _call(short: str, session: str = "cto-1", **tool_input: object) -> str | None:
    event = {"session_id": session, "cwd": "/nonexistent-workspace", "tool_input": tool_input}
    return swarm_role_gate.evaluate(PREFIX + short, event, hold_reader=lambda _ws: None)


def test_auditor_is_denied_every_cross_session_tool(env: Path) -> None:
    session_role.register_auditor("cto-1", session_id="aud-1")
    for short in ("send_message", "create_session", "send_later", "interrupt_session"):
        assert _call(short, session="aud-1", session_id="x") == swarm_role_gate.AUDITOR_REASON


def test_unreadable_role_record_fails_closed(env: Path) -> None:
    path = session_role.record_path("broken-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert session_role.role_of("broken-1") == session_role.ROLE_UNKNOWN
    assert (
        _call("send_message", session="broken-1", session_id="x")
        == swarm_role_gate.UNKNOWN_ROLE_REASON
    )


def test_cto_may_launch_an_auditor(env: Path) -> None:
    assert _call("create_session", append_system_prompt=AUDITOR_PROMPT) is None


def test_reporting_cto_may_launch_an_auditor_but_not_a_cto(env: Path) -> None:
    session_role.register_cto("session_master", session_id="cto-1")
    assert _call("create_session", append_system_prompt=AUDITOR_PROMPT) is None
    cto_prompt = AUDITOR_PROMPT + "\nregister-cto --reports-to x"
    denied = _call("create_session", append_system_prompt=cto_prompt)
    assert denied == swarm_role_gate.CTO_TIER_REASON


def test_second_auditor_in_a_pool_is_denied(env: Path) -> None:
    session_role.add_pool_member("cto-1", "session_aud1", session_role.ROLE_AUDITOR)
    assert (
        _call("create_session", append_system_prompt=AUDITOR_PROMPT)
        == swarm_role_gate.SECOND_AUDITOR_REASON
    )
    assert session_role.remove_pool_member("cto-1", "session_aud1")
    assert _call("create_session", append_system_prompt=AUDITOR_PROMPT) is None


def test_steering_outside_the_pool_is_denied(env: Path) -> None:
    session_role.add_pool_member("cto-1", "session_b1", session_role.ROLE_CHILD)
    assert _call("send_message", session_id="session_b1", message="GATE") is None
    assert _call("interrupt_session", session_id="session_b1") is None
    for short in ("interrupt_session", "archive_session", "unarchive_session"):
        denied = _call(short, session_id="session_other")
        assert denied and denied.startswith("denied: the target is not in this CTO's pool"), short


def test_cto_may_message_any_session(env: Path) -> None:
    """Operator ruling 2026-12-03: messaging is not pool-scoped (D6 messaging retired)."""
    session_role.add_pool_member("cto-1", "session_b1", session_role.ROLE_CHILD)
    assert _call("send_message", session_id="session_other_cto", message="handoff") is None
    path = session_role.pool_path("cto-1")
    path.write_text("garbage", encoding="utf-8")
    assert _call("send_message", session_id="session_other_cto", message="handoff") is None


def test_children_and_auditors_still_never_message(env: Path) -> None:
    session_role.register_child("cto-1", session_id="child-1")
    session_role.register_auditor("cto-1", session_id="aud-1")
    assert _call("send_message", session="child-1", session_id="x") == swarm_role_gate.REASON
    assert _call("send_message", session="aud-1", session_id="x") == swarm_role_gate.AUDITOR_REASON


def test_master_stays_reachable_with_a_pool(env: Path) -> None:
    session_role.register_cto("session_master", session_id="cto-1")
    session_role.add_pool_member("cto-1", "session_b1", session_role.ROLE_CHILD)
    assert _call("send_message", session_id="session_master", message="CTO-STATUS: x") is None


def test_no_pool_record_leaves_steering_unchanged(env: Path) -> None:
    assert _call("send_message", session_id="session_anyone", message="hi") is None


def test_unreadable_pool_refuses_steering(env: Path) -> None:
    path = session_role.pool_path("cto-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("garbage", encoding="utf-8")
    denied = _call("interrupt_session", session_id="session_b1")
    assert denied and "pool record cannot be read" in denied


def test_hook_records_launches_and_archives(env: Path) -> None:
    hook = _hook()
    created = {
        "tool_name": PREFIX + "create_session",
        "session_id": "cto-1",
        "tool_input": {"append_system_prompt": AUDITOR_PROMPT},
        "tool_response": {"session_id": "session_aud9", "status": "running"},
    }
    assert hook.record(created, session_role) == "added session_aud9 (auditor)"
    child = dict(created, tool_input={"append_system_prompt": CHILD_PROMPT})
    child["tool_response"] = "Created session session_b7 (idle)"
    assert hook.record(child, session_role) == "added session_b7 (swarm_child)"
    pool = session_role.read_pool("cto-1")
    assert pool is not None
    assert session_role.pool_member_ids(pool) == {"session_aud9", "session_b7"}
    assert session_role.pool_has_auditor(pool)
    archived = {
        "tool_name": PREFIX + "archive_session",
        "session_id": "cto-1",
        "tool_input": {"session_id": "session_aud9"},
    }
    assert hook.record(archived, session_role) == "removed session_aud9"
    assert not session_role.pool_has_auditor(session_role.read_pool("cto-1"))


def test_hook_never_overwrites_an_unreadable_pool(env: Path) -> None:
    path = session_role.pool_path("cto-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("garbage", encoding="utf-8")
    hook = _hook()
    event = {
        "tool_name": PREFIX + "create_session",
        "session_id": "cto-1",
        "tool_input": {"append_system_prompt": CHILD_PROMPT},
        "tool_response": {"session_id": "session_b8"},
    }
    with pytest.raises(session_role.PoolUnreadable):
        hook.record(event, session_role)
    assert path.read_text(encoding="utf-8") == "garbage"


def _activate_root(workspace: Path, session: str = "cto-1") -> None:
    import cto_mode

    cto_mode.request(workspace, session_id=session)
    cto_campaign_init = [
        "--workspace",
        str(workspace),
        "init",
        "--campaign",
        "c1",
        "--cto-session",
        session,
        "--repo",
        "Quantum-L9/Cursor-Governance",
    ]
    import cto_campaign

    assert cto_campaign.main(cto_campaign_init) == 0


def test_root_cto_assign_without_ledger_intent_is_denied(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace = env / "ws"
    workspace.mkdir()
    subprocess = __import__("subprocess")
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "config", "user.email", "fixture@example.invalid"], cwd=workspace, check=True
    )
    subprocess.run(["git", "config", "user.name", "fixture"], cwd=workspace, check=True)
    _activate_root(workspace)
    event = {
        "session_id": "cto-1",
        "cwd": str(workspace),
        "tool_input": {"message": "CTO ASSIGN lane-1 [M-1]"},
    }
    reason = swarm_role_gate.evaluate(PREFIX + "send_message", event, hold_reader=lambda _ws: None)
    assert reason is not None
    assert "ledger" in reason


def test_root_cto_assign_with_committed_intent_passes(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cto_campaign

    workspace = env / "ws"
    workspace.mkdir()
    subprocess = __import__("subprocess")
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "config", "user.email", "fixture@example.invalid"], cwd=workspace, check=True
    )
    subprocess.run(["git", "config", "user.name", "fixture"], cwd=workspace, check=True)
    _activate_root(workspace)
    item = cto_campaign.ledger_add(
        workspace, kind="directive", request="do lane", source_quote="do lane"
    )
    cto_campaign.ledger_dispatch(
        workspace, item_id=item["id"], to="session_a", send_id="M-1", kind="ASSIGN"
    )
    event = {
        "session_id": "cto-1",
        "cwd": str(workspace),
        "tool_input": {"message": f"CTO ASSIGN lane-1 {item['id']} [M-1]"},
    }
    assert (
        swarm_role_gate.evaluate(PREFIX + "send_message", event, hold_reader=lambda _ws: None)
        is None
    )


def test_plain_message_and_unmarked_session_are_not_ledger_gated(env: Path) -> None:
    event = {
        "session_id": "cto-1",
        "cwd": "/nonexistent-workspace",
        "tool_input": {"message": "CTO ASSIGN lane-1 [M-1]"},
    }
    assert (
        swarm_role_gate.evaluate(PREFIX + "send_message", event, hold_reader=lambda _ws: None)
        is None
    )
    plain = {
        "session_id": "cto-1",
        "cwd": "/nonexistent-workspace",
        "tool_input": {"message": "hello"},
    }
    assert (
        swarm_role_gate.evaluate(PREFIX + "send_message", plain, hold_reader=lambda _ws: None)
        is None
    )
