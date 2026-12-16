"""MC-G01: the pool observer recognises its own cross-session id as a host parent.

The PostToolUse payload's ``session_id`` is the host's LOCAL id (a uuid such as
``7a685080-...``), and ``swarm_pool_posttool.record`` keys the pool by it. ``get_session``
and ``list_sessions(children: true)`` name a parent by its CROSS-SESSION id
(``session_<suffix>``), so ``children_of`` compared a uuid with a ``session_`` id, never
matched, and an archived child was never re-recorded: ``unarchive_session`` stayed refused
by the G13 pool gate (CTO session_01FYrDGZ7SaEKX7XEmzKugTx could not unarchive its own
builders).

The fix accepts the caller's own cross-session id as well, resolved only from this hook
process's environment (``session_role.remote_session_id``, ``CLAUDE_CODE_REMOTE_SESSION_ID``
``cse_<suffix>`` -> ``session_<suffix>``). A foreign parent still never matches.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py"
REPORTING = swarm_role_gate.CHILD_REPORTING_SENTINEL + ": report only in your transcript."
CHILD_PROMPT = f"ROLE: CODING AGENT\n{REPORTING}"
POOL_DENIED = "denied: the target is not in this CTO's pool"

LOCAL = "7a685080-1b2c-4d3e-8f90-0a1b2c3d4e5f"
SUFFIX = "01CtoSuffixAbc"
REMOTE = f"session_{SUFFIX}"
FOREIGN = "session_01SomeoneElse"


def _hook() -> Any:
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool_mc_g01", HOOK)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", LOCAL)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", f"cse_{SUFFIX}")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path


def _event(short: str, owner: str, tool_input: dict[str, Any], response: Any) -> dict[str, Any]:
    return {
        "tool_name": PREFIX + short,
        "session_id": owner,
        "tool_input": tool_input,
        "tool_response": response,
    }


def _get_session_response(child: str, parent: str) -> dict[str, Any]:
    """The host's get_session shape, as an MCP text content item."""
    body = {"ccr": {"id": child, "parent_session_id": parent, "session_status": "archived"}}
    return {"content": [{"type": "text", "text": json.dumps(body)}]}


def _list_children_response(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps({"data": rows})}]}


def _gate(short: str, owner: str, **tool_input: object) -> str | None:
    event = {"session_id": owner, "cwd": "/nonexistent-workspace", "tool_input": tool_input}
    return swarm_role_gate.evaluate(PREFIX + short, event, hold_reader=lambda _ws: None)


# --- children_of ---------------------------------------------------------------------------


def test_local_uuid_owner_matches_its_own_cross_session_parent() -> None:
    hook = _hook()
    response = _get_session_response("session_child1", REMOTE)
    assert hook.children_of(LOCAL, response) == []
    assert hook.children_of(LOCAL, response, (REMOTE,)) == ["session_child1"]


def test_session_owner_still_matches_without_an_alias() -> None:
    hook = _hook()
    response = _get_session_response("session_child1", REMOTE)
    assert hook.children_of(REMOTE, response) == ["session_child1"]
    assert hook.children_of(REMOTE, response, ("",)) == ["session_child1"]


def test_a_foreign_parent_never_matches_with_or_without_the_alias() -> None:
    hook = _hook()
    response = _get_session_response("session_theirs", FOREIGN)
    assert hook.children_of(LOCAL, response) == []
    assert hook.children_of(LOCAL, response, (REMOTE,)) == []
    assert hook.children_of(REMOTE, response) == []


def test_the_callers_own_row_is_never_its_own_child() -> None:
    hook = _hook()
    rows = [
        {"id": REMOTE, "parent_session_id": REMOTE},
        {"id": "session_child1", "parent_session_id": REMOTE},
    ]
    assert hook.children_of(LOCAL, _list_children_response(rows), (REMOTE,)) == ["session_child1"]


def test_an_empty_alias_does_not_admit_a_parentless_row() -> None:
    hook = _hook()
    rows = [{"id": "session_orphan", "parent_session_id": ""}]
    assert hook.children_of(LOCAL, _list_children_response(rows), ("",)) == []


# --- record(): the alias comes only from the hook process environment ------------------------


def test_record_with_local_owner_recovers_children_under_the_local_pool_key(env: Path) -> None:
    hook = _hook()
    rows = [
        {"id": "session_child1", "parent_session_id": REMOTE, "status": "archived"},
        {"id": "session_child2", "parent_session_id": REMOTE},
        {"id": "session_theirs", "parent_session_id": FOREIGN},
    ]
    done = hook.record(
        _event("list_sessions", LOCAL, {"children": True}, _list_children_response(rows)),
        session_role,
    )
    assert done == "recorded children session_child1, session_child2"
    members = session_role.pool_member_ids(session_role.read_pool(LOCAL))
    assert members == {"session_child1", "session_child2"}
    assert session_role.read_pool(REMOTE) is None


def test_record_ignores_a_cross_session_parent_when_the_environment_names_none(
    env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)
    hook = _hook()
    done = hook.record(
        _event(
            "get_session",
            LOCAL,
            {"session_id": "session_child1"},
            _get_session_response("session_child1", REMOTE),
        ),
        session_role,
    )
    assert done is None


@pytest.mark.parametrize("raw", ["", "not-a-session", "cse_"])
def test_record_ignores_an_unusable_remote_environment(
    env: Path, monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", raw)
    hook = _hook()
    done = hook.record(
        _event(
            "get_session",
            LOCAL,
            {"session_id": "session_child1"},
            _get_session_response("session_child1", REMOTE),
        ),
        session_role,
    )
    assert done is None


def test_record_never_takes_the_parent_from_the_tool_input(env: Path) -> None:
    hook = _hook()
    done = hook.record(
        _event(
            "get_session",
            LOCAL,
            {"session_id": "session_theirs", "parent_session_id": FOREIGN},
            _get_session_response("session_theirs", FOREIGN),
        ),
        session_role,
    )
    assert done is None


# --- the witness: archive, recover with get_session, unarchive -----------------------------


def test_local_owner_recovers_an_archived_child_and_the_unarchive_is_admitted(env: Path) -> None:
    hook = _hook()
    hook.record(
        _event(
            "create_session",
            LOCAL,
            {"append_system_prompt": CHILD_PROMPT},
            {"session_id": "session_child1"},
        ),
        session_role,
    )
    assert (
        hook.record(
            _event("archive_session", LOCAL, {"session_id": "session_child1"}, {}),
            session_role,
        )
        == "removed session_child1"
    )
    denied = _gate("unarchive_session", LOCAL, session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)

    recovered = hook.record(
        _event(
            "get_session",
            LOCAL,
            {"session_id": "session_child1"},
            _get_session_response("session_child1", REMOTE),
        ),
        session_role,
    )
    assert recovered == "recorded children session_child1"
    assert _gate("unarchive_session", LOCAL, session_id="session_child1") is None


def test_a_foreign_parented_session_stays_refused_for_the_local_owner(env: Path) -> None:
    hook = _hook()
    session_role.add_pool_member(LOCAL, "session_mine", session_role.ROLE_CHILD)
    assert (
        hook.record(
            _event(
                "get_session",
                LOCAL,
                {"session_id": "session_theirs"},
                _get_session_response("session_theirs", FOREIGN),
            ),
            session_role,
        )
        is None
    )
    denied = _gate("unarchive_session", LOCAL, session_id="session_theirs")
    assert denied and denied.startswith(POOL_DENIED)
