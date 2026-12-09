"""FR-M1 (master decision, campaign FACTORY-RELIABILITY-01): the MODE.yaml parent-event step.

CG#1708 adds the additive ``cto_mode.py launch-spec --commission-event`` flag and the auditor's
check of the parent's commissioning event. Without a protocol step no CTO passes the flag and
no auditor reads that event, so every launch would stay unattested in practice. These tests
pin the step in ``governance/cto-mode/MODE.yaml`` (append-only; spec:
docs/campaigns/ci-core-analyze-01/lanes/AUDITOR-ATTEST.md, "FR-M1 remediation").
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

CTO = "session_cto_commission_protocol"


def _protocol() -> dict[str, Any]:
    return cto_mode.load_contract()["operating_protocol"]


def _flat(text: str) -> str:
    return " ".join(str(text).split())


def test_every_cto_is_told_to_launch_its_auditor_with_its_commission_event() -> None:
    rule = _flat(_protocol()["invariants"]["auditor_commission_event"])
    assert "--commission-event" in rule
    assert "/lcto" in rule and "list_events" in rule
    assert "CTO-BLOCKER" in rule
    # Append-only: it names the launch line it supersedes instead of editing it.
    assert "supersedes" in rule and "one_auditor_per_cto" in rule
    # The closure scope of #1623 is stated where the rule lives.
    assert "commissioning half of #1623 only" in rule and "CA-Q7" in rule


def test_the_rendered_auditor_prompt_reads_the_parents_commission_event() -> None:
    prompt = _flat(projection_mode.render_auditor_prompt(cto_mode.load_contract(), CTO))
    step = prompt[prompt.index("COMMISSION CHECK") :]
    assert "get_event" in step and f"session_id={CTO}" in step
    assert 'session_role.py" launch-record --line' in step
    assert "event_uuid" in step and "CTO-BLOCKER" in step
    # The step comes after the role registration it depends on.
    assert prompt.index("FIRST ACTION, ROLE REGISTRATION") < prompt.index("COMMISSION CHECK")
    projection_mode.check_auditor_system_prompt(_protocol()["auditor_system_prompt"])


# --- M-FR01-017: the real commissioned-auditor launch path, end to end ---------------------
# CTO: launch-spec --role auditor --commission-event <its own /lcto uuid> renders the seed.
# Auditor (COMMISSION CHECK): decodes the seed's last line with session_role.py launch-record,
# then reads get_event(session_id=<parent>, event_uuid=<commission.event_uuid>). Only that read
# of the operator's typed /lcto attests the launch.

import json  # noqa: E402
import subprocess  # noqa: E402

import pytest  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

import session_role  # noqa: E402
from launch_record_fixture import COMMISSION_UUID, commission_response  # noqa: E402
from test_auditor_launch_record import (  # noqa: E402
    AUDITOR_BRIEF,
    PR,
    REMOTE,
    SEED_UUID,
    Host,
    _event,
    _launch_spec,
)
from test_auditor_launch_record import CTO as LAUNCHING_CTO  # noqa: E402
from test_auditor_launch_record import HOST as AUDITOR_HOST  # noqa: E402

SESSION_ROLE = ROOT / "ops" / "autonomy" / "session_role.py"


@pytest.fixture
def auditor_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The auditor's host home, set up as test_auditor_launch_record's ``home`` fixture."""
    home = tmp_path / "auditor-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("L9_SESSION_ROLE_DIR", raising=False)
    monkeypatch.delenv("L9_SESSION_ASSIGNMENT_DIR", raising=False)
    monkeypatch.setattr(session_role, "_account_home", lambda: home)
    # A3b stays INERT (CA-Q7); the evidence checks behind it run with the capability patched,
    # exactly as #1708's launch-record suite does.
    monkeypatch.setattr(session_role, "host_attestation", lambda receipt, sid: None)
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", AUDITOR_HOST)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", REMOTE)
    return home


def _seed_from_launch_spec(tmp_path: Path) -> str:
    done = _launch_spec(
        tmp_path / "cto",
        AUDITOR_BRIEF,
        "--commission-event",
        COMMISSION_UUID,
        "--launch-lane",
        "LR",
    )
    assert done.returncode == 0, (done.stdout, done.stderr)
    return json.loads(done.stdout)["create_session"]["prompt"]


def _decoded(seed: str) -> dict[str, Any]:
    line = seed.rstrip("\n").split("\n")[-1]
    done = subprocess.run(
        [sys.executable, str(SESSION_ROLE), "launch-record", "--line", line],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, (done.stdout, done.stderr)
    return json.loads(done.stdout)


def _auditor_follows_the_step(
    home_dir: Path, seed: str, *, read_from: str | None = None, response: str | None = None
) -> list[str]:
    commission = _decoded(seed)["commission"]
    session_role.register_auditor(LAUNCHING_CTO)
    host = Host(home_dir)
    host.call(
        session_role.SESSION_TOOL,
        {},
        json.dumps({"ccr": {"id": REMOTE, "parent_session_id": LAUNCHING_CTO}}),
    )
    host.call(
        session_role.ASSIGNMENT_TOOL,
        {"session_id": read_from or commission["session"], "event_uuid": commission["event_uuid"]},
        response or commission_response(uuid=commission["event_uuid"]),
    )
    host.call(
        session_role.ASSIGNMENT_TOOL, {"session_id": REMOTE, "event_uuid": SEED_UUID}, _event(seed)
    )
    return session_role.assignment_decision(PR)


def test_the_commissioned_launch_path_is_accepted_end_to_end(
    auditor_home: Path, tmp_path: Path
) -> None:
    seed = _seed_from_launch_spec(tmp_path)
    assert _decoded(seed)["commission"] == {
        "session": LAUNCHING_CTO,
        "event_uuid": COMMISSION_UUID,
    }
    assert _auditor_follows_the_step(auditor_home, seed) == []


def test_the_path_refuses_a_commission_read_from_the_wrong_session(
    auditor_home: Path, tmp_path: Path
) -> None:
    seed = _seed_from_launch_spec(tmp_path)
    assert _auditor_follows_the_step(auditor_home, seed, read_from="session_somewhere_else") == [
        "host transcript holds no get_event of the parent's commissioning event"
    ]


@pytest.mark.parametrize(
    ("catchall", "reason"),
    [
        ({"client_platform": None}, "commission event carries no operator client evidence"),
        (
            {"inbound_origin": session_role.SEED_ORIGIN},
            "commission event was not typed by the operator",
        ),
    ],
    ids=["no-client-evidence", "self-commissioned-by-seed"],
)
def test_the_path_refuses_a_commission_the_operator_did_not_type(
    auditor_home: Path, tmp_path: Path, catchall: dict, reason: str
) -> None:
    seed = _seed_from_launch_spec(tmp_path)
    response = commission_response(**catchall)
    assert _auditor_follows_the_step(auditor_home, seed, response=response) == [reason]
