"""A reporting CTO's upward send to its master is mandatory, never optional.

Operator directive 2026-12-11 (governance/cto-mode/MODE.yaml
invariants.cto_upward_send_is_mandatory): "Messages must reach the intended Master CTO
without unnecessary Founder intervention or waiting for periodic transcript polling."
Positive controls: the rendered prompts mandate the send for every blocker, question and
integration or completion event, and the gate admits it. Negative controls: coding agents
and auditors stay denied, the master is never steered, and the role record no longer tells
a reporting CTO it may not call its master.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402
import session_role  # noqa: E402
import swarm_role_gate  # noqa: E402

REMOTE = "mcp__claude-code-remote__"
MASTER = "session_master_upward"
CTO = "local-reporting-cto-upward"
TRIGGERS = ("every CTO-BLOCKER", "every CTO-QUESTION", "actionable integration or completion event")


@pytest.fixture
def roles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("L9_UNBRIEFED_LAUNCH_AUTHORIZED", raising=False)
    return tmp_path / "roles"


@pytest.fixture
def reporting_cto(roles: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", CTO)
    session_role.register_cto(MASTER)
    return CTO


def _upward_rule(text: str) -> str:
    return text[text.index("UPWARD SEND IS MANDATORY") :].split("\n", 1)[0]


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_the_reporting_cto_prompt_mandates_the_send(trigger: str) -> None:
    text = projection_mode.render_reporting_cto_prompt(cto_mode.load_contract(), MASTER)
    rule = _upward_rule(text)
    assert 'supersedes "you may also send that same line"' in rule
    assert f"In the same turn you write it, send the same line to session {MASTER}" in rule
    assert trigger in rule
    assert "routine progress stays in your transcript only" in rule
    assert f"never steer session {MASTER}" in rule
    assert "grants you no authority" in rule


@pytest.mark.parametrize("trigger", TRIGGERS)
def test_the_lcto_pec_prompt_mandates_the_send(trigger: str) -> None:
    text = cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), MASTER)
    rule = _upward_rule(text)
    assert f"In the same turn you write it, send the same line to session {MASTER}" in rule
    assert trigger in rule


def test_dropping_the_rule_from_the_lcto_pec_prompt_fails_closed() -> None:
    assert "UPWARD SEND IS MANDATORY" in cto_mode.LCTO_PEC_PROMPT_REQUIRED


def test_the_contract_invariant_supersedes_the_optional_wording() -> None:
    invariants = cto_mode.load_contract()["operating_protocol"]["invariants"]
    rule = " ".join(invariants["cto_upward_send_is_mandatory"].split())
    assert 'supersedes "it may also send the master"' in rule
    assert "in the same turn it writes it" in rule
    assert "never call a cross-session tool" in rule
    assert "grants no authority" in rule


def test_the_role_record_permits_the_report_line(reporting_cto: str) -> None:
    effect = session_role.read_role(CTO)["effect"]
    assert "no call toward the master" not in effect
    assert "sends the master its" in effect
    assert "never steers it" in effect


@pytest.mark.parametrize(
    "message",
    [
        "CTO-BLOCKER: lane A needs a ruling",
        "CTO-QUESTION: Q1",
        "CTO-STATUS: ready-to-merge #12 abc1234",
    ],
)
def test_the_gate_admits_each_upward_line(reporting_cto: str, message: str) -> None:
    event = {"session_id": CTO, "tool_input": {"session_id": MASTER, "message": message}}
    assert swarm_role_gate.evaluate(REMOTE + "send_message", event) is None


@pytest.mark.parametrize(
    "tool", ["interrupt_session", "archive_session", "unarchive_session", "set_session_tags"]
)
def test_the_master_is_still_never_steered(reporting_cto: str, tool: str) -> None:
    event = {"session_id": CTO, "tool_input": {"session_id": MASTER}}
    assert swarm_role_gate.evaluate(REMOTE + tool, event) == swarm_role_gate.CTO_UPWARD_REASON


def test_a_coding_agent_is_still_denied(roles: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "child-upward")
    session_role.register_child(MASTER)
    event = {"session_id": "child-upward", "tool_input": {"session_id": MASTER, "message": "x"}}
    assert swarm_role_gate.evaluate(REMOTE + "send_message", event) == swarm_role_gate.REASON


def test_an_auditor_is_still_denied(roles: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "auditor-upward")
    session_role.register_auditor(MASTER)
    event = {"session_id": "auditor-upward", "tool_input": {"session_id": MASTER, "message": "x"}}
    assert (
        swarm_role_gate.evaluate(REMOTE + "send_message", event) == swarm_role_gate.AUDITOR_REASON
    )


def test_the_child_prompt_still_forbids_messaging() -> None:
    child = projection_mode.render_child_prompt(cto_mode.load_contract(), "session_cto_upward")
    assert "UPWARD SEND IS MANDATORY" not in child
    assert "never call a cross-session messaging tool" in child
