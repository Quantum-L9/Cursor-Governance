"""Archived pool members keep their role aside (ops/autonomy/pool_archive.py; LCTO-D9, #1446).

The auditor's criterion on #1644: an archived auditor recovered from the host's
``parent_session_id`` must not be unarchived beside two live auditors (two per pool,
G13). These tests pin the sidecar the observer writes and the gate reads.
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import pool_archive  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
HOOK = REPO / "environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py"
CTO = "session_cto"


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", CTO)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    return tmp_path


def _hook() -> Any:
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool_archive", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _event(short: str, target: str) -> dict[str, Any]:
    return {"tool_name": PREFIX + short, "session_id": CTO, "tool_input": {"session_id": target}}


def _unarchive(target: str) -> str | None:
    event = {
        "session_id": CTO,
        "cwd": "/nonexistent-workspace",
        "tool_input": {"session_id": target},
    }
    return swarm_role_gate.evaluate(
        PREFIX + "unarchive_session", event, hold_reader=lambda _ws: None
    )


def test_archive_records_the_role_and_unarchive_restores_it(env: Path) -> None:
    hook = _hook()
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_AUDITOR)
    assert hook.record(_event("archive_session", "session_aud"), session_role) == (
        "removed session_aud"
    )
    assert pool_archive.archived_roles(CTO) == {"session_aud": session_role.ROLE_AUDITOR}
    assert not session_role.pool_has_auditor(session_role.read_pool(CTO) or {})
    assert hook.record(_event("unarchive_session", "session_aud"), session_role) == (
        "restored session_aud (auditor)"
    )
    assert pool_archive.archived_roles(CTO) == {}
    assert session_role.pool_has_auditor(session_role.read_pool(CTO) or {})


def test_an_archived_auditor_comes_back_when_no_auditor_is_live(env: Path) -> None:
    hook = _hook()
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_AUDITOR)
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    hook.record(_event("archive_session", "session_aud"), session_role)
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_CHILD)  # host recovery
    assert _unarchive("session_aud") is None


def test_an_archived_child_is_not_held_by_a_live_auditor(env: Path) -> None:
    hook = _hook()
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_AUDITOR)
    hook.record(_event("archive_session", "session_kid"), session_role)
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    assert _unarchive("session_kid") is None


def _archived_auditors(*sessions: str) -> None:
    """Auditors this CTO archived, recovered into the pool from the host's parentage."""
    hook = _hook()
    for session in sessions:
        session_role.add_pool_member(CTO, session, session_role.ROLE_AUDITOR)
        hook.record(_event("archive_session", session), session_role)
        session_role.add_pool_member(CTO, session, session_role.ROLE_CHILD)


def _unarchive_all(*targets: str) -> str | None:
    event = {
        "session_id": CTO,
        "cwd": "/nonexistent-workspace",
        "tool_input": {"session_ids": list(targets)},
    }
    return swarm_role_gate.evaluate(
        PREFIX + "unarchive_session", event, hold_reader=lambda _ws: None
    )


def test_an_archived_auditor_comes_back_beside_one_live_auditor_not_beside_two(env: Path) -> None:
    _archived_auditors("session_old")
    session_role.add_pool_member(CTO, "session_aud1", session_role.ROLE_AUDITOR)
    assert _unarchive("session_old") is None
    session_role.add_pool_member(CTO, "session_aud2", session_role.ROLE_AUDITOR)
    assert _unarchive("session_old") == swarm_role_gate.SECOND_AUDITOR_REASON


def test_one_unarchive_call_is_judged_whole(env: Path) -> None:
    _archived_auditors("session_old1", "session_old2", "session_old3")
    assert _unarchive_all("session_old1", "session_old2") is None
    assert _unarchive_all("session_old1", "session_old2", "session_old3") == (
        swarm_role_gate.SECOND_AUDITOR_REASON
    )
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_AUDITOR)
    assert _unarchive("session_old1") is None
    assert _unarchive("session_old2") is None
    assert _unarchive_all("session_old1", "session_old2") == swarm_role_gate.SECOND_AUDITOR_REASON


def test_an_archived_child_is_not_held_by_two_live_auditors(env: Path) -> None:
    hook = _hook()
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    hook.record(_event("archive_session", "session_kid"), session_role)
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    for auditor in ("session_aud1", "session_aud2"):
        session_role.add_pool_member(CTO, auditor, session_role.ROLE_AUDITOR)
    assert _unarchive("session_kid") is None


def test_an_unreadable_sidecar_fails_closed_beside_a_live_auditor(env: Path) -> None:
    session_role.add_pool_member(CTO, "session_aud", session_role.ROLE_AUDITOR)
    session_role.add_pool_member(CTO, "session_kid", session_role.ROLE_CHILD)
    path = pool_archive.archive_path(CTO)
    path.write_text("{broken", encoding="utf-8")
    assert _unarchive("session_kid") == swarm_role_gate.SECOND_AUDITOR_REASON
    with pytest.raises(pool_archive.ArchiveUnreadable):
        pool_archive.archived_roles(CTO)


@pytest.mark.parametrize(
    ("own_checkout", "already_listed"),
    [(True, False), (True, True), (False, False)],
    ids=["own-first", "own-already-listed", "installed-clone-only"],
)
def test_the_observer_loads_its_own_checkout_before_the_installed_clone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, own_checkout: bool, already_listed: bool
) -> None:
    """The hook judges with the modules it ships with; the clone is only a fallback (AD-A5)."""
    checkout, home = tmp_path / "checkout", tmp_path / "home"
    hook = checkout / HOOK.relative_to(REPO)
    hook.parent.mkdir(parents=True)
    shutil.copy(HOOK, hook)
    own = checkout / "ops" / "autonomy"
    clone = home / ".cursor-governance" / "ops" / "autonomy"
    clone.mkdir(parents=True)
    if own_checkout:
        own.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(sys, "path", [str(own)] if already_listed else [])
    spec = importlib.util.spec_from_file_location("swarm_pool_posttool_paths", hook)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    assert sys.path == [str(own if own_checkout else clone)]
