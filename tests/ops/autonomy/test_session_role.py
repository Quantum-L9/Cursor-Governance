"""Swarm-child role registry (ops/autonomy/session_role.py).

A role record only narrows what a session may do, so self-registration is safe; an
unregistered or foreign record never makes a session a child.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import projection_mode  # noqa: E402
import session_role  # noqa: E402


@pytest.fixture
def roles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "local-child-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    return tmp_path / "roles"


def test_an_unregistered_session_is_not_a_child(roles: Path) -> None:
    assert session_role.is_child() is False
    assert session_role.child_record() == {}


def test_register_child_marks_only_this_session(roles: Path) -> None:
    path = session_role.register_child("session_cto_1")
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["role"] == "swarm_child" and record["cto_session"] == "session_cto_1"
    assert session_role.is_child() is True
    assert session_role.is_child("another-session") is False


def test_a_record_naming_another_session_is_ignored(roles: Path) -> None:
    path = session_role.register_child("session_cto_1")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["session_id"] = "someone-else"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert session_role.is_child() is False


def test_session_envs_match_the_mode_resolver() -> None:
    assert session_role.SESSION_ENVS == projection_mode.SESSION_ENVS


def test_unresolved_session_cannot_register(roles: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="SESSION_UNRESOLVED"):
        session_role.register_child("session_cto_1")


def test_cli_status_exit_codes(roles: Path) -> None:
    assert session_role.main(["status"]) == 1
    assert session_role.main(["register-child", "--cto-session", "session_cto_1"]) == 0
    assert session_role.main(["status"]) == 0
    assert session_role.main(["clear"]) == 0
    assert session_role.main(["status"]) == 1


def test_remote_session_id_maps_cse_to_the_cross_session_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_017abc")
    assert session_role.remote_session_id() == "session_017abc"
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID")
    assert session_role.remote_session_id() == ""


def test_child_prompt_tells_the_child_to_register_and_pins_no_remediation() -> None:
    import cto_mode  # noqa: PLC0415

    text = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_z")
    assert 'session_role.py" register-child --cto-session session_cto_z' in text
    assert "PR_REMEDIATE=1 make pr" in text
    assert "PR_REMEDIATE=0" not in text
    assert text.index("ROLE REGISTRATION") < text.index("coding_agent_mode.py")


# --- G13: auditor role -----------------------------------------------------


def test_register_auditor_and_trailer(roles: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert session_role.main(["trailer"]) == 1
    session_role.register_auditor("session_cto_1")
    assert session_role.is_auditor() and session_role.role_of() == session_role.ROLE_AUDITOR
    assert session_role.is_child() is False
    capsys.readouterr()
    assert session_role.main(["trailer"]) == 0
    assert capsys.readouterr().out.strip() == session_role.AUDITOR_TRAILER
    assert session_role.main(["status"]) == 0


def test_role_of_distinguishes_absent_from_unreadable(roles: Path) -> None:
    assert session_role.role_of() is None
    path = session_role.record_path("local-child-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[]", encoding="utf-8")
    assert session_role.role_of() == session_role.ROLE_UNKNOWN


def test_test_path_scope() -> None:
    for path in ("tests/ops/x.py", "pkg/tests/y.py", "ops/test_z.py", "test_a.py"):
        assert session_role.is_test_path(path), path
    for path in ("ops/x.py", "ops/autonomy/tests_helper.py", "docs/test.md"):
        assert not session_role.is_test_path(path), path


# --- A1: cto_session_mode is the one CTO-role answer end-session reads ---------------


@pytest.fixture
def cto_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_LCTO_PEC_SESSION_DIR", str(tmp_path / "pec-sessions"))
    workspace = tmp_path / "ws"
    workspace.mkdir()
    return workspace


def _marker(workspace: Path, mode: str, session: str) -> None:
    schema = {"cto": "l9.cto-mode-session/v1", "lcto-pec": "l9.lcto-pec-mode-session/v1"}[mode]
    path = workspace / ".l9" / f"{mode}-mode" / "session.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": schema, "session_id": session}), encoding="utf-8")


def test_cto_mode_none_for_an_ordinary_session(cto_env: Path) -> None:
    assert session_role.cto_session_mode("s_plain", cto_env) is None


def test_cto_mode_registered_cto_role(cto_env: Path) -> None:
    session_role.register_cto("s_master", session_id="s_sub")
    assert session_role.cto_session_mode("s_sub", cto_env) == "lcto"


def test_cto_mode_root_cto_marker_of_this_session(cto_env: Path) -> None:
    _marker(cto_env, "cto", "s_root")
    assert session_role.cto_session_mode("s_root", cto_env) == "lcto"


def test_cto_mode_marker_of_another_session_is_not_this_one(cto_env: Path) -> None:
    _marker(cto_env, "cto", "s_other")
    assert session_role.cto_session_mode("s_me", cto_env) is None


def test_cto_mode_lcto_pec_receipt(cto_env: Path) -> None:
    _marker(cto_env, "lcto-pec", "s_pec")
    assert session_role.cto_session_mode("s_pec", cto_env) == "lcto-pec"


def test_cto_mode_child_is_not_a_cto(cto_env: Path) -> None:
    session_role.register_child("s_cto", session_id="s_child")
    assert session_role.cto_session_mode("s_child", cto_env) is None


# B4 / item 4: the reporting line records its directive; REPARENT needs an operator instruction.
_DIGEST = "a" * 64


def test_register_cto_records_the_directive_digest(roles: Path) -> None:
    path = session_role.register_cto("s_master", session_id="s_sub", directive_digest=_DIGEST)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["cto_session"] == "s_master" and record["directive_digest"] == _DIGEST


def test_register_cto_refuses_a_malformed_digest(roles: Path) -> None:
    with pytest.raises(ValueError, match="DIRECTIVE_DIGEST_MALFORMED"):
        session_role.register_cto("s_master", session_id="s_sub", directive_digest="not-a-sha")


def test_reparent_without_an_operator_instruction_is_refused(roles: Path) -> None:
    session_role.register_cto("s_master", session_id="s_sub")
    with pytest.raises(ValueError, match="REPARENT_NEEDS_OPERATOR_INSTRUCTION"):
        session_role.register_cto("s_other_master", session_id="s_sub", require_instruction=True)
    record = session_role.read_role("s_sub")
    assert record is not None and record["cto_session"] == "s_master"


def _recorded_instruction(tmp: Path, master: str = "s_new_master") -> tuple[Path, str]:
    """A live reparent written by the real host prompt hook recorder (the §6.2.13 store).

    FR-NEW-REPARENT: only a ``reparent`` receipt naming the new master, carried by a typed human
    turn of the session's host transcript, moves a sub-CTO; a merge instruction never does
    (tests/ops/autonomy/test_cto_reparent_instruction.py)."""
    import operator_merge_instruction as omi  # noqa: PLC0415

    store = tmp / "operator-merge-instructions.json"
    prompt = f"report to {master}"
    transcript = tmp / "transcript.jsonl"
    transcript.write_text(
        json.dumps(
            {
                "type": "user",
                "sessionId": "s_sub",
                "turnOrigin": "human",
                "origin": {"kind": "human"},
                "message": {"role": "user", "content": prompt},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    recorded = omi.capture_reparent_instructions(
        prompt,
        host="claude-code",
        session_id="s_sub",
        path=store,
        provenance={
            "hook_event_name": "UserPromptSubmit",
            "session_id": "s_sub",
            "transcript_path": str(transcript),
            "cwd": None,
        },
    )["recorded"]
    assert recorded, "the recorder wrote no instruction"
    return store, str(recorded[0]["id"])


def test_reparent_with_a_recorded_instruction_records_both_masters(
    roles: Path, tmp_path: Path
) -> None:
    store, instruction = _recorded_instruction(tmp_path, "session_NewMaster01")
    session_role.register_cto("s_master", session_id="s_sub")
    path = session_role.register_cto(
        "session_NewMaster01",
        session_id="s_sub",
        instruction_id=instruction,
        instruction_store=store,
    )
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["cto_session"] == "session_NewMaster01"
    assert record["reparented_from"] == "s_master"
    assert record["reparent_instruction_id"] == instruction


def test_reparent_with_an_unknown_id_is_refused_even_when_the_store_has_others(
    roles: Path, tmp_path: Path
) -> None:
    store, _ = _recorded_instruction(tmp_path, "session_NewMaster01")
    session_role.register_cto("s_master", session_id="s_sub")
    with pytest.raises(ValueError, match="REPARENT_INSTRUCTION_NOT_RECORDED"):
        session_role.register_cto(
            "s_new_master",
            session_id="s_sub",
            instruction_id="op-instr-42",
            instruction_store=store,
        )
    with pytest.raises(ValueError, match="REPARENT_INSTRUCTION_NOT_RECORDED"):
        session_role.register_cto(
            "s_new_master",
            session_id="s_sub",
            instruction_id="op-instr-42",
            instruction_store=store,
            require_instruction=False,
        )
    record = session_role.read_role("s_sub")
    assert record is not None and record["cto_session"] == "s_master"


def test_re_registering_under_the_same_master_needs_no_instruction(roles: Path) -> None:
    session_role.register_cto("s_master", session_id="s_sub")
    path = session_role.register_cto("s_master", session_id="s_sub", directive_digest=_DIGEST)
    assert "reparented_from" not in json.loads(path.read_text(encoding="utf-8"))


def test_register_cto_cli_takes_the_digest_and_refuses_a_bare_reparent(
    roles: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = ["register-cto", "--session-id", "s_sub"]
    assert session_role.main([*base, "--reports-to", "s_m", "--directive-digest", _DIGEST]) == 0
    assert session_role.main([*base, "--reports-to", "s_m2"]) == 2
    assert "REPARENT_NEEDS_OPERATOR_INSTRUCTION" in capsys.readouterr().out
