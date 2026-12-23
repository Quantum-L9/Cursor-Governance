"""FO-8: while the operator's AUDITOR HOLD stands, an auditor test is an ordinary test.

Founder, 2026-12-21: "Stop asking about the ... auditor. I already disabled it. I already
said it's not blocking." The hold's machine form is ``ops/config/auditor-hold.json``; while
it says active, ``session_role.auditor_authored`` (and its bulk forms) report nothing, so the
G13 builder protection in ``coding_agent_binding_gate`` does not refuse an edit. The record
can only be turned on by the shipped file; ``L9_AUDITOR_HOLD_FILE`` can only narrow it.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

ACTIVE = {"schema": "l9.auditor-hold/v1", "active": True}


def _record(path: Path, body: object) -> Path:
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    (root / "tests" / "ops").mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "tests" / "ops" / "test_audit.py").write_text(
        "def test_contract() -> None:\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )
    _git(root, "add", "tests/ops/test_audit.py")
    _git(root, "commit", "-q", "-m", f"test: red\n\n{session_role.AUDITOR_TRAILER}")
    return root


@pytest.fixture
def hold_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_role, "AUDITOR_HOLD_PATH", _record(tmp_path / "s.json", ACTIVE))
    monkeypatch.setenv(
        session_role.AUDITOR_HOLD_NARROW_ENV, str(_record(tmp_path / "n.json", ACTIVE))
    )


def _edit(repo: Path) -> gate.Decision:
    return gate.evaluate(
        "Edit",
        {
            "file_path": str(repo / "tests/ops/test_audit.py"),
            "old_string": "1 + 1 == 2",
            "new_string": "2 + 2 == 4",
        },
        cwd=repo,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: "swarm_child",
    )


def test_shipped_hold_is_lifted_and_names_its_contract() -> None:
    record = json.loads((REPO / "ops/config/auditor-hold.json").read_text(encoding="utf-8"))
    assert record["schema"] == session_role.AUDITOR_HOLD_SCHEMA
    assert record["active"] is False
    assert record["operator_words"][-1]["text"] == "auditor hold is lifted"
    assert "one_auditor_per_cto" in record["contract"]


def test_shipped_hold_agrees_with_the_cto_mode_contract() -> None:
    """The machine record and the contract prose cannot drift apart."""
    mode = (REPO / "governance/cto-mode/MODE.yaml").read_text(encoding="utf-8")
    record = json.loads((REPO / "ops/config/auditor-hold.json").read_text(encoding="utf-8"))
    assert ("AUDITOR HOLD" in mode) is record["active"]


def test_hold_makes_no_test_auditor_authored(repo: Path, hold_on: None) -> None:
    path = repo / "tests/ops/test_audit.py"
    assert session_role.auditor_authored(path) is False
    deadline = time.monotonic() + 30
    assert session_role.auditor_authored_paths([path], deadline=deadline) == []
    assert session_role.auditor_authored_under(repo, deadline=deadline) == []


def test_hold_lets_a_builder_edit_an_auditor_test(repo: Path, hold_on: None) -> None:
    assert _edit(repo).allow


def test_without_the_hold_the_protection_applies(repo: Path) -> None:
    """The autouse fixture narrows the hold off: G13 refuses exactly as before."""
    assert session_role.auditor_hold_active() is False
    assert session_role.auditor_authored(repo / "tests/ops/test_audit.py") is True
    decision = _edit(repo)
    assert not decision.allow
    assert "auditor-authored" in decision.reason


def test_narrowing_record_cannot_turn_a_hold_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        session_role.AUDITOR_HOLD_NARROW_ENV, str(_record(tmp_path / "n.json", ACTIVE))
    )
    assert session_role.auditor_hold_active(tmp_path / "missing.json") is False
    off = _record(tmp_path / "off.json", {"schema": "l9.auditor-hold/v1", "active": False})
    assert session_role.auditor_hold_active(off) is False


@pytest.mark.parametrize(
    "body",
    ["not json", {"active": True}, {"schema": "l9.auditor-hold/v1", "active": "true"}, [1]],
)
def test_undeterminable_hold_keeps_the_protection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: object
) -> None:
    monkeypatch.delenv(session_role.AUDITOR_HOLD_NARROW_ENV, raising=False)
    path = tmp_path / "hold.json"
    if isinstance(body, str):
        path.write_text(body, encoding="utf-8")
    else:
        _record(path, body)
    assert session_role.auditor_hold_active(path) is False
