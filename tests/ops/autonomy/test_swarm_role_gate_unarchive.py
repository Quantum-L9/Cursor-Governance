"""POOL-UNARCHIVE: a CTO may unarchive its own archived child; nothing else (G13).

``archive_session`` removes the child from the CTO's pool record, so the pool gate refused
to bring it back ("not in this CTO's pool") until the CTO first ran ``get_session`` on it.
The observer (``swarm_pool_posttool.py``) records each archived member beside the pool
(``pool_archive``), from the host's own ``archive_session`` result for a session that was
in the pool, and every pool member entered from the host (the CTO's ``create_session``
result, or a host ``parent_session_id`` equal to the CTO). That sidecar is the ownership
proof for the unarchive. A foreign session stays refused; an unreadable sidecar is refused,
never allowed.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import pool_archive  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py"
REPORTING = swarm_role_gate.CHILD_REPORTING_SENTINEL + ": report only in your transcript."
CHILD_PROMPT = f"ROLE: CODING AGENT\n{REPORTING}"
AUDITOR_PROMPT = f"ROLE: AUDITOR\n{REPORTING}\nrun session_role.py register-auditor --cto-session x"
POOL_DENIED = "denied: the target is not in this CTO's pool"


def _hook():
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool_unarchive", HOOK)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "session_cto")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path


def _call(short: str, session: str = "session_cto", **tool_input: object) -> str | None:
    event = {"session_id": session, "cwd": "/nonexistent-workspace", "tool_input": tool_input}
    return swarm_role_gate.evaluate(PREFIX + short, event, hold_reader=lambda _ws: None)


def _launch(hook, child: str, prompt: str = CHILD_PROMPT) -> None:
    hook.record(
        {
            "tool_name": PREFIX + "create_session",
            "session_id": "session_cto",
            "tool_input": {"append_system_prompt": prompt},
            "tool_response": {"session_id": child},
        },
        session_role,
    )


def _archive(hook, child: str) -> None:
    done = hook.record(
        {
            "tool_name": PREFIX + "archive_session",
            "session_id": "session_cto",
            "tool_input": {"session_id": child},
        },
        session_role,
    )
    assert done == f"removed {child}"


def test_unarchiving_your_own_archived_child_is_allowed(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    record = session_role.read_pool("session_cto")
    assert record is not None and "session_child1" not in session_role.pool_member_ids(record)
    # No get_session first: the archived record is the CTO's own proof.
    assert _call("unarchive_session", session_id="session_child1") is None


def test_unarchiving_a_foreign_child_is_refused(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    denied = _call("unarchive_session", session_id="session_other_ctos_child")
    assert denied and denied.startswith(POOL_DENIED)
    # One foreign id among own ones still refuses the whole call.
    denied = _call("unarchive_session", session_ids=["session_child1", "session_other_ctos_child"])
    assert denied and denied.startswith(POOL_DENIED)


def test_a_child_archived_by_another_cto_is_refused(env: Path) -> None:
    pool_archive.record_archived("session_other_cto", "session_theirs", session_role.ROLE_CHILD)
    session_role.add_pool_member("session_cto", "session_mine", session_role.ROLE_CHILD)
    denied = _call("unarchive_session", session_id="session_theirs")
    assert denied and denied.startswith(POOL_DENIED)


def test_an_unreadable_archive_record_is_refused_never_allowed(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    pool_archive.archive_path("session_cto").write_text("{not json", encoding="utf-8")
    denied = _call("unarchive_session", session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)


def test_an_unreadable_archive_keeps_the_one_auditor_rule_closed(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_aud", AUDITOR_PROMPT)
    session_role.add_pool_member("session_cto", "session_child1", session_role.ROLE_CHILD)
    pool_archive.archive_path("session_cto").parent.mkdir(parents=True, exist_ok=True)
    pool_archive.archive_path("session_cto").write_text("{not json", encoding="utf-8")
    assert _call("unarchive_session", session_id="session_child1") == (
        swarm_role_gate.SECOND_AUDITOR_REASON
    )


def test_an_archived_auditor_still_cannot_return_beside_a_live_auditor(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_aud_old", AUDITOR_PROMPT)
    _archive(hook, "session_aud_old")
    _launch(hook, "session_aud_new", AUDITOR_PROMPT)
    assert _call("unarchive_session", session_id="session_aud_old") == (
        swarm_role_gate.SECOND_AUDITOR_REASON
    )


def test_an_unarchived_child_is_restored_to_the_pool(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    assert _call("unarchive_session", session_id="session_child1") is None
    restored = hook.record(
        {
            "tool_name": PREFIX + "unarchive_session",
            "session_id": "session_cto",
            "tool_input": {"session_id": "session_child1"},
        },
        session_role,
    )
    assert restored == "restored session_child1 (swarm_child)"
    for short in ("interrupt_session", "set_session_title", "archive_session"):
        assert _call(short, session_id="session_child1") is None, short


def test_other_steering_of_an_archived_child_still_needs_the_pool(env: Path) -> None:
    """Only unarchive reads the archived record; steering an archived session otherwise
    is not admitted by it."""
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    denied = _call("set_session_title", session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)
