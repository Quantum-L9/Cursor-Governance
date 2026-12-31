"""Auditor tests for lane L4-P0 (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/L4-P0.md and the CTO ANSWER:
"a session registered as a sub-CTO in lcto-pec mode cannot launch a coding-agent
create_session". L9-AUTH-001: no component may expand its own authority. The
restriction must therefore hold against the restricted session's own moves: switching
the mode off, or changing its working directory away from the workspace holding its
receipt. Both directions are tested: /lcto (no receipt) is unchanged.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
CTO_MODE = AUTONOMY / "cto_mode.py"
sys.path.insert(0, str(AUTONOMY))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

REFUSED_EXIT = 4
MASTER = "session_master_pec_audit"
SUB = "sub-cto-audit-1"
CREATE = "mcp__claude-code-remote__create_session"

BUILDER = """# Lane X: an example builder lane
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec refuses an incomplete brief with exit 4

## PUBLISH
Finish with `PR_REMEDIATE=1 make pr`, then write CTO-STATUS: ready-to-merge.
"""


def _env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (*projection_mode.SESSION_ENVS, "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID"):
        env.pop(name, None)
    env.update(extra)
    return env


def _run(*argv: str, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CTO_MODE), *argv],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


def _workspace(tmp_path: Path, name: str = "ws") -> Path:
    workspace = tmp_path / name
    workspace.mkdir(exist_ok=True)
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    return workspace


def _launch(workspace: Path, brief: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return _run(
        "launch-spec",
        "--cto-session",
        MASTER,
        "--lane-repo",
        "acme/lane",
        "--model",
        "m",
        "--workspace",
        str(workspace),
        "--brief",
        str(brief),
        env=env,
    )


def _brief(tmp_path: Path) -> Path:
    path = tmp_path / "BRIEF.md"
    path.write_text(BUILDER, encoding="utf-8")
    return path


#: Whether `on` can run here; it refuses without the optional consumer. Set for every test.
_ON = {"runs": True}


def _request(workspace: Path, env: dict[str, str]) -> None:
    """The receipt `on` leaves, written by the function `on` itself calls."""
    with mock.patch.dict(os.environ, env, clear=True):
        cto_mode.request_lcto_pec(workspace)


def _hold(workspace: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str] | None:
    """Make the session of ``env`` hold the receipt: by `on`, or without the consumer directly.

    A session can hold a receipt from before the consumer was removed, and root keeps the
    restriction. Both records must exist, so no test goes on without the receipt it is about.
    """
    result = None
    if _ON["runs"]:
        result = _run("on", "--mode", "lcto-pec", "--workspace", str(workspace), env=env)
    else:
        _request(workspace, env)
    session = env["CLAUDE_CODE_SESSION_ID"]
    for record in (
        workspace / cto_mode.LCTO_PEC_STATE_REL,
        cto_mode.lcto_pec_session_path(session),
    ):
        assert record.is_file(), (record, result)
        assert json.loads(record.read_text(encoding="utf-8"))["session_id"] == session
    return result


def _on(workspace: Path, session: str) -> None:
    _hold(workspace, _env(CLAUDE_CODE_SESSION_ID=session))


@pytest.fixture(autouse=True)
def _isolated_session_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    """Session records go to this test's directory: one left in the real home by an earlier
    run would hold the restriction these tests are about."""
    monkeypatch.setenv(cto_mode.LCTO_PEC_SESSION_DIR_ENV, str(tmp_path / "pec-sessions"))
    monkeypatch.setitem(_ON, "runs", bool(installed_only([cto_mode.LCTO_PEC_RUNNER_CONFIG])))


# --- launch-spec ---------------------------------------------------------------------------


def test_sub_cto_cannot_lift_its_own_restriction_by_switching_off(tmp_path: Path) -> None:
    """The restricted session turning the mode off is self-expansion of authority."""
    workspace = _workspace(tmp_path)
    _on(workspace, SUB)
    env = _env(CLAUDE_CODE_SESSION_ID=SUB)
    _run("off", "--mode", "lcto-pec", "--workspace", str(workspace), env=env)
    result = _launch(workspace, _brief(tmp_path), env)
    assert result.returncode == REFUSED_EXIT, (result.returncode, result.stdout, result.stderr)
    assert "create_session" not in result.stdout


def test_lcto_session_without_receipt_still_launches(tmp_path: Path) -> None:
    """Other direction: /lcto, never in lcto-pec mode, is unchanged."""
    workspace = _workspace(tmp_path)
    result = _launch(workspace, _brief(tmp_path), _env(CLAUDE_CODE_SESSION_ID="plain-cto"))
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)["role"] == "coding-agent"


def test_lcto_pec_coding_agent_role_is_refused(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = _run(
        "launch-spec",
        "--mode",
        "lcto-pec",
        "--role",
        "coding-agent",
        "--cto-session",
        MASTER,
        "--lane-repo",
        "acme/lane",
        "--model",
        "m",
        "--workspace",
        str(workspace),
        env=_env(),
    )
    assert result.returncode == REFUSED_EXIT, (result.stdout, result.stderr)
    assert cto_mode.LCTO_PEC_RUNNER_UNAVAILABLE not in result.stdout, "refused for the role itself"
    assert "create_session" not in result.stdout


# --- swarm_role_gate -----------------------------------------------------------------------


@pytest.fixture
def gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import session_role  # noqa: PLC0415
    import swarm_role_gate  # noqa: PLC0415

    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    for name in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    return swarm_role_gate, session_role


def _event(cwd: Path, session: str, prompt: str) -> dict:
    return {
        "session_id": session,
        "cwd": str(cwd),
        "tool_input": {"append_system_prompt": prompt, "message": prompt, "session_id": "x"},
    }


def test_gate_restriction_survives_a_change_of_working_directory(gate, tmp_path: Path) -> None:
    """A sub-CTO that `cd`s out of the workspace holding its receipt is still a sub-CTO."""
    swarm_role_gate, session_role = gate
    session_role.register_cto(MASTER, session_id=SUB)
    home = _workspace(tmp_path, "home-ws")
    elsewhere = _workspace(tmp_path, "elsewhere")
    _on(home, SUB)
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), SUB)
    assert swarm_role_gate.evaluate(
        CREATE, _event(home, SUB, prompt), hold_reader=lambda _p: None
    ), "precondition: refused in its own workspace"
    denied = swarm_role_gate.evaluate(
        CREATE, _event(elsewhere, SUB, prompt), hold_reader=lambda _p: None
    )
    assert denied, "a /lcto-pec sub-CTO launched a session after changing directory"


def test_gate_still_allows_a_plain_lcto_cto_elsewhere(gate, tmp_path: Path) -> None:
    swarm_role_gate, session_role = gate
    session_role.register_cto(MASTER, session_id="plain-cto")
    home = _workspace(tmp_path, "home-ws")
    _on(home, SUB)
    elsewhere = _workspace(tmp_path, "elsewhere")
    prompt = projection_mode.render_child_prompt(cto_mode.load_contract(), "plain-cto")
    for cwd in (home, elsewhere):
        assert (
            swarm_role_gate.evaluate(
                CREATE, _event(cwd, "plain-cto", prompt), hold_reader=lambda _p: None
            )
            is None
        )


# --- the container invocation the sub-CTO is told to run ------------------------------------

#: CTO DIRECTIVE (Q11 answered, option B): the PEC container entrypoint is the uncomposed
#: fragment; `make pec-container` at the repository root is not a target.
PEC_INVOCATION = "make -f ops/make/program-execution.mk pec-container CAMPAIGN="
BARE_ROOT_FORM = re.compile(r"(?<!\S)make pec-container\b")


def test_sub_cto_prompt_names_the_program_execution_fragment_invocation() -> None:
    prompt = cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), MASTER)
    assert PEC_INVOCATION in prompt
    assert not BARE_ROOT_FORM.search(prompt), BARE_ROOT_FORM.search(prompt)


def test_contract_and_command_name_only_the_fragment_invocation() -> None:
    for path in (cto_mode.LCTO_PEC_CONTRACT, REPO / "commands" / "lcto-pec.md"):
        text = path.read_text(encoding="utf-8")
        assert PEC_INVOCATION in text, path
        assert not BARE_ROOT_FORM.search(text), (path, BARE_ROOT_FORM.search(text))
