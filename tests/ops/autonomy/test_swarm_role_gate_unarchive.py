"""POOL-UNARCHIVE: an archived child comes back only after the host proves parentage.

``archive_session`` removes the child from the CTO's pool record, and the pool gate refuses
its unarchive until a host record re-records it: ``get_session`` on it, or a
``list_sessions(children: true)`` sweep, whose ``parent_session_id`` is this CTO
(``swarm_pool_posttool.py``, #1644). CTOs hit the bare "not in this CTO's pool" refusal and
never learned that remedy (CTO ANSWER POOL-UNARCHIVE). Now:

1. refusing a session this CTO archived names the remedy, ``get_session`` on that child;
2. a children sweep that lists archived children re-records them.

A foreign session, and any target when the archive record cannot be read, keep the plain
pool refusal. Nothing here admits a session the pool does not list.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pool_archive  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402
from test_session_role_untrusted_envelope import wrap  # noqa: E402 - the host's live wrapping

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


def _get_session(hook, child: str, parent: str = "session_cto") -> str | None:
    """A get_session result in the host's shape (``{"ccr": {"id", "parent_session_id"}}``)."""
    return hook.record(
        {
            "tool_name": PREFIX + "get_session",
            "session_id": "session_cto",
            "tool_input": {"session_id": child},
            "tool_response": {
                "ccr": {
                    "id": child,
                    "parent_session_id": parent,
                    "session_status": "SESSION_STATUS_ARCHIVED",
                }
            },
        },
        session_role,
    )


def test_refusing_your_archived_child_names_the_get_session_remedy(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    denied = _call("unarchive_session", session_id="session_child1")
    assert denied is not None
    assert denied.startswith(POOL_DENIED)
    assert "session_child1 was archived" in denied
    assert "get_session with session_id=session_child1" in denied
    assert "retry unarchive_session" in denied


def test_get_session_proving_parentage_then_admits_the_unarchive(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    assert _get_session(hook, "session_child1") == "recorded children session_child1"
    assert _call("unarchive_session", session_id="session_child1") is None


def test_a_foreign_child_gets_the_plain_refusal(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    for ids in (["session_other_ctos_child"], ["session_child1", "session_other_ctos_child"]):
        denied = _call("unarchive_session", session_ids=ids)
        assert denied and denied.startswith(POOL_DENIED), ids
        assert "was archived" not in denied, ids


def test_a_child_archived_by_another_cto_is_refused(env: Path) -> None:
    pool_archive.record_archived("session_other_cto", "session_theirs", session_role.ROLE_CHILD)
    session_role.add_pool_member("session_cto", "session_mine", session_role.ROLE_CHILD)
    denied = _call("unarchive_session", session_id="session_theirs")
    assert denied and denied.startswith(POOL_DENIED)
    assert "was archived" not in denied


def test_a_foreign_host_parent_does_not_recover_the_child(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    assert _get_session(hook, "session_child1", parent="session_other_cto") is None
    denied = _call("unarchive_session", session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)


def test_an_unreadable_archive_record_is_refused_never_allowed(env: Path) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    pool_archive.archive_path("session_cto").write_text("{not json", encoding="utf-8")
    denied = _call("unarchive_session", session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)
    assert "was archived" not in denied


def test_a_children_sweep_listing_archived_children_re_records_them(env: Path) -> None:
    hook = _hook()
    for child in ("session_child1", "session_child2"):
        _launch(hook, child)
        _archive(hook, child)
    rows = [
        {"id": "session_child1", "parent_session_id": "session_cto", "status": "archived"},
        {
            "id": "session_child2",
            "parent_session_id": "session_cto",
            "session_status": "SESSION_STATUS_ARCHIVED",
        },
        {"id": "session_stranger", "parent_session_id": "session_other_cto", "status": "archived"},
    ]
    listed = hook.record(
        {
            "tool_name": PREFIX + "list_sessions",
            "session_id": "session_cto",
            "tool_input": {"children": True},
            "tool_response": {"content": [{"type": "text", "text": json.dumps({"data": rows})}]},
        },
        session_role,
    )
    assert listed == "recorded children session_child1, session_child2"
    for child in ("session_child1", "session_child2"):
        assert _call("unarchive_session", session_id=child) is None, child
    denied = _call("unarchive_session", session_id="session_stranger")
    assert denied and denied.startswith(POOL_DENIED)


def test_a_recovered_archived_auditor_returns_beside_one_live_auditor_but_not_beside_two(
    env: Path,
) -> None:
    hook = _hook()
    _launch(hook, "session_audold", AUDITOR_PROMPT)
    _archive(hook, "session_audold")
    _launch(hook, "session_audnew", AUDITOR_PROMPT)
    _get_session(hook, "session_audold")
    assert _call("unarchive_session", session_id="session_audold") is None
    _launch(hook, "session_audnew2", AUDITOR_PROMPT)
    assert _call("unarchive_session", session_id="session_audold") == (
        swarm_role_gate.SECOND_AUDITOR_REASON
    )


# --- the host's untrusted envelope (L-31) ------------------------------------------------------
#
# The host wraps another session's record in one envelope. The observer parsed the bare text, so
# the remedy the refusal names recorded nothing and the unarchive was refused for ever.

CHILD_ROW = {"id": "session_child1", "parent_session_id": "session_cto", "title": "lane"}
SESSION = {"ccr": CHILD_ROW}
SWEEP = {"ccr": {"data": [CHILD_ROW], "has_more": False}}


def _host_read(hook, tool: str, response: object) -> str | None:
    event = {
        "tool_name": PREFIX + tool,
        "session_id": "session_cto",
        "tool_input": {},
        "tool_response": response,
    }
    return hook.record(event, session_role)


@pytest.mark.parametrize("blocks", [False, True], ids=["text", "mcp-blocks"])
@pytest.mark.parametrize(("tool", "record"), [("get_session", SESSION), ("list_sessions", SWEEP)])
def test_a_wrapped_host_record_proves_parentage_and_admits_the_unarchive(
    env: Path, tool: str, record: dict, blocks: bool
) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    assert _call("unarchive_session", session_id="session_child1")
    text = wrap(json.dumps(record))
    response = [{"type": "text", "text": text}] if blocks else text
    assert _host_read(hook, tool, response) == "recorded children session_child1"
    assert _call("unarchive_session", session_id="session_child1") is None


GOOD = json.dumps(SESSION)
CLAIM = json.dumps(CHILD_ROW)


@pytest.mark.parametrize(
    "response",
    [
        wrap(json.dumps({"ccr": {**CHILD_ROW, "parent_session_id": "session_other_cto"}})),
        wrap(GOOD, close_nonce="0" * 32),
        wrap(GOOD).rsplit("\n", 1)[0],
        wrap(GOOD) + "\n" + wrap(GOOD),
        wrap(wrap(GOOD)),
        "see " + wrap(GOOD),
        wrap(GOOD) + " trailing",
        wrap(json.dumps({"ccr": {"id": "session_x", "title": CLAIM}})),
        wrap(
            json.dumps({"ccr": {"id": "session_x", "post_turn_summary": {"needs_action": CLAIM}}})
        ),
        wrap(json.dumps({"ccr": {"id": "session_x", "title": wrap(GOOD, nonce="b" * 32)}})),
    ],
    ids=[
        "foreign-parent",
        "wrong-closing-nonce",
        "unclosed",
        "repeated",
        "nested",
        "text-before",
        "text-after",
        "json-in-title",
        "json-in-summary",
        "envelope-in-title",
    ],
)
def test_a_wrapped_record_that_proves_nothing_records_nothing(env: Path, response: str) -> None:
    hook = _hook()
    _launch(hook, "session_child1")
    _archive(hook, "session_child1")
    for tool in ("get_session", "list_sessions"):
        assert _host_read(hook, tool, response) is None
    denied = _call("unarchive_session", session_id="session_child1")
    assert denied and denied.startswith(POOL_DENIED)
