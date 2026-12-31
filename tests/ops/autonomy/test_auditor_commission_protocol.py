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


def test_the_rendered_auditor_prompt_states_the_limit_of_two() -> None:
    prompt = _flat(projection_mode.render_auditor_prompt(cto_mode.load_contract(), CTO))
    assert "TWO AUDITORS PER CTO" in prompt and "at most two live auditors" in prompt
    assert "Each pull request has exactly one auditor" in prompt
    assert "no pull request is audited twice" in prompt
    assert "a pull request you audited returns to you after its repair" in prompt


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


# --- AUD-SUCC-COMMISSION: the verified transitive commission chain ------------------------
# Spec: docs/campaigns/convergence-12-10/lanes/AUD-SUCC-COMMISSION.md. A sub-CTO a master
# launched has no operator-typed /lcto of its own (CNV-2). Its auditor's launch record carries
# ``commission.delegation``; the auditor verifies each hop from server records it read itself:
# the sub-CTO's create_session seed (``register-cto --reports-to <master>``), the server parent
# of the sub-CTO (get_session), and at the root the master's operator-typed /lcto.

from launch_record_fixture import commission_input  # noqa: E402
from test_auditor_launch_record import BODY  # noqa: E402

MASTER = "session_master_chain"
SUB_SEED_UUID = "5eed0000-0000-4000-8000-00000000c001"
MASTER_LCTO_UUID = "1c70a5e7-0000-4000-8000-00000000c002"


def _sub_cto_seed(master: str = MASTER) -> str:
    """The seed a master sends a sub-CTO: the contract-rendered /lcto-pec sub-CTO prompt."""
    return cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), master)


def _seed_event(uuid: str, text: Any, **catchall: Any) -> str:
    fields = {"inbound_origin": session_role.SEED_ORIGIN, **catchall}
    fields = {key: value for key, value in fields.items() if value is not None}
    user = {
        "uuid": uuid,
        "internal_anthropic_catchall": {"message": {"content": text, "role": "user"}, **fields},
    }
    return json.dumps({"ccr": {"data": [{"user": user}]}})


def _chained_seed(delegation: Any) -> str:
    body = BODY.rstrip("\n")
    assigned = session_role.seed_assignment(body)
    assert assigned is not None
    record = session_role.build_launch_record(
        cto_session=LAUNCHING_CTO,
        lane=assigned["lane"],
        lane_pr=assigned["lane_pr"],
        body=body,
        commission_event=SUB_SEED_UUID,
        nonce="00" * 16,
    )
    record["commission"]["delegation"] = delegation
    return body + "\n" + session_role.encode_launch_record(record)


def _hop(session: str = MASTER, event: str = MASTER_LCTO_UUID) -> list[dict[str, str]]:
    return [{"session": session, "event_uuid": event}]


def _chain_decision(
    home_dir: Path,
    *,
    delegation: Any = None,
    sub_seed: str | None = None,
    sub_parent: str | None = MASTER,
    root: str | None = None,
    root_input: dict[str, str] | None = None,
) -> list[str]:
    """An auditor under a sub-CTO; reads what the COMMISSION CHECK names, hop by hop."""
    session_role.register_auditor(LAUNCHING_CTO)
    host = Host(home_dir)
    host.call(
        session_role.SESSION_TOOL,
        {},
        json.dumps({"ccr": {"id": REMOTE, "parent_session_id": LAUNCHING_CTO}}),
    )
    host.call(  # hop 1: the sub-CTO's commissioning event is its launch seed
        session_role.ASSIGNMENT_TOOL,
        commission_input(LAUNCHING_CTO, SUB_SEED_UUID),
        sub_seed if sub_seed is not None else _seed_event(SUB_SEED_UUID, _sub_cto_seed()),
    )
    if sub_parent is not None:  # hop 1: the server's parent of the sub-CTO
        host.call(
            session_role.SESSION_TOOL,
            {"session_id": LAUNCHING_CTO},
            json.dumps({"ccr": {"id": LAUNCHING_CTO, "parent_session_id": sub_parent}}),
        )
    if root is not False:  # the root: the master's operator-typed /lcto
        host.call(
            session_role.ASSIGNMENT_TOOL,
            root_input or commission_input(MASTER, MASTER_LCTO_UUID),
            root or commission_response(uuid=MASTER_LCTO_UUID),
        )
    seed = _chained_seed(_hop() if delegation is None else delegation)
    host.call(
        session_role.ASSIGNMENT_TOOL, {"session_id": REMOTE, "event_uuid": SEED_UUID}, _event(seed)
    )
    return session_role.assignment_decision(PR)


def test_the_rendered_sub_cto_seed_reports_to_its_master_only() -> None:
    assert {m.group("master") for m in session_role._REPORTS_TO.finditer(_sub_cto_seed())} == {
        MASTER
    }


def test_an_auditor_under_a_master_launched_sub_cto_is_accepted(auditor_home: Path) -> None:
    """Acceptance: operator /lcto -> master -> sub-CTO -> auditor passes. Fails on main,
    which accepts only an operator-typed /lcto in the parent session (CNV-2)."""
    assert _chain_decision(auditor_home) == []


def test_a_sub_cto_derives_its_delegation_from_its_registered_reports_to(tmp_path: Path) -> None:
    sub_home = tmp_path / "sub-cto-home"
    session_role.register_cto(MASTER, session_id="sub-cto-host", home=sub_home)
    chain = session_role.launch_delegation(
        MASTER_LCTO_UUID, session_id="sub-cto-host", home=sub_home
    )
    assert chain == _hop()
    record = session_role.build_launch_record(
        cto_session=LAUNCHING_CTO,
        lane="LR",
        lane_pr=PR,
        body="b",
        commission_event=SUB_SEED_UUID,
        nonce="n",
        delegation=chain,
    )
    assert record["commission"]["delegation"] == _hop()


def test_a_session_that_reports_to_no_master_has_no_delegation(tmp_path: Path) -> None:
    session_role.register_auditor(MASTER, session_id="not-a-cto", home=tmp_path)
    with pytest.raises(ValueError, match="DELEGATION_CALLER_NOT_REPORTING_CTO"):
        session_role.launch_delegation(MASTER_LCTO_UUID, session_id="not-a-cto", home=tmp_path)


def test_without_delegation_the_launch_record_is_unchanged() -> None:
    kwargs = {
        "cto_session": LAUNCHING_CTO,
        "lane": "LR",
        "lane_pr": PR,
        "body": "b",
        "commission_event": COMMISSION_UUID,
        "nonce": "n",
    }
    record = session_role.build_launch_record(**kwargs)
    assert record["commission"] == {"session": LAUNCHING_CTO, "event_uuid": COMMISSION_UUID}
    assert session_role.build_launch_record(**kwargs, delegation=None) == record


# --- every broken, forged or missing hop fails closed, named ------------------------------

HOP1 = f"delegation hop 1 ({MASTER} -> {LAUNCHING_CTO}): "


def test_a_forged_reports_to_the_server_did_not_record_is_refused(auditor_home: Path) -> None:
    """The record and the seed both claim MASTER; the server says another session launched
    the sub-CTO. The claimed reporting line is forged."""
    assert _chain_decision(auditor_home, sub_parent="session_rogue_launcher") == [
        HOP1 + f"server parent of {LAUNCHING_CTO} is session_rogue_launcher, not {MASTER}: "
        "the claimed reporting line is forged"
    ]


def test_a_seed_reporting_to_another_master_is_refused(auditor_home: Path) -> None:
    seed = _seed_event(SUB_SEED_UUID, _sub_cto_seed("session_other_master"))
    assert _chain_decision(auditor_home, sub_seed=seed) == [
        HOP1 + f"launch seed reports to ['session_other_master'], not {MASTER}"
    ]


def test_a_seed_with_no_reports_to_line_is_refused(auditor_home: Path) -> None:
    seed = _seed_event(SUB_SEED_UUID, "ROLE: CTO. do the work")
    assert _chain_decision(auditor_home, sub_seed=seed) == [
        HOP1 + "launch seed carries no register-cto --reports-to line"
    ]


@pytest.mark.parametrize(
    ("catchall", "reason"),
    [
        ({"inbound_origin": None}, "commission event is not a mcp_create_session launch seed"),
        (
            {"inbound_origin": "send_message"},
            "commission event is not a mcp_create_session launch seed",
        ),
        ({"tool_use_result": {"x": 1}}, "commission event is a tool result, not a launch seed"),
    ],
    ids=["typed-text-claim", "relayed-message", "tool-result"],
)
def test_a_hop_that_is_not_a_launch_seed_is_refused(
    auditor_home: Path, catchall: dict, reason: str
) -> None:
    seed = _seed_event(SUB_SEED_UUID, _sub_cto_seed(), **catchall)
    assert _chain_decision(auditor_home, sub_seed=seed) == [HOP1 + reason]


def test_a_hop_whose_server_parent_was_never_read_is_refused(auditor_home: Path) -> None:
    assert _chain_decision(auditor_home, sub_parent=None) == [
        HOP1 + f"host transcript holds no get_session of {LAUNCHING_CTO}"
    ]


def test_a_missing_root_event_is_refused(auditor_home: Path) -> None:
    assert _chain_decision(auditor_home, root=False) == [
        f"delegation root ({MASTER}): "
        "host transcript holds no get_event of the parent's commissioning event"
    ]


def test_a_root_that_is_itself_a_seed_is_refused(auditor_home: Path) -> None:
    """A chain must end at the operator; a master that was itself only seeded is not a root."""
    root = commission_response(
        uuid=MASTER_LCTO_UUID, inbound_origin=session_role.SEED_ORIGIN, client_platform=None
    )
    assert _chain_decision(auditor_home, root=root) == [
        f"delegation root ({MASTER}): commission event was not typed by the operator"
    ]


def test_a_root_read_from_another_session_is_refused(auditor_home: Path) -> None:
    root_input = commission_input("session_somewhere_else", MASTER_LCTO_UUID)
    assert _chain_decision(auditor_home, root_input=root_input) == [
        f"delegation root ({MASTER}): "
        "host transcript holds no get_event of the parent's commissioning event"
    ]


@pytest.mark.parametrize(
    ("delegation", "reason"),
    [
        ([], "launch record delegation is not a non-empty list of hops"),
        ("session_master_chain", "launch record delegation is not a non-empty list of hops"),
        (
            [{"session": MASTER}],
            "launch record delegation hop does not name a session and an event",
        ),
        (_hop(LAUNCHING_CTO), f"launch record delegation revisits session {LAUNCHING_CTO}"),
        (
            _hop() * (session_role.DELEGATION_MAX_HOPS + 1),
            f"launch record delegation exceeds {session_role.DELEGATION_MAX_HOPS} hops",
        ),
    ],
    ids=["empty", "not-a-list", "no-event", "cycle-to-parent", "too-long"],
)
def test_a_malformed_delegation_is_refused(
    auditor_home: Path, delegation: Any, reason: str
) -> None:
    assert _chain_decision(auditor_home, delegation=delegation) == [reason]


def test_an_unverified_hop_above_a_verified_one_is_refused(auditor_home: Path) -> None:
    """Two hops: sub-CTO <- MASTER is verified; MASTER <- grandmaster is claimed, but the
    master's commissioning event is an operator-typed /lcto, not a grandmaster's seed."""
    chain = [
        {"session": MASTER, "event_uuid": MASTER_LCTO_UUID},
        {"session": "session_grandmaster", "event_uuid": "a" * 8},
    ]
    assert _chain_decision(auditor_home, delegation=chain) == [
        f"delegation hop 2 (session_grandmaster -> {MASTER}): "
        "commission event is not a mcp_create_session launch seed"
    ]
    other = [{"session": MASTER, "event_uuid": "b" * 8}, chain[1]]
    assert _chain_decision(auditor_home, delegation=other) == [
        f"delegation hop 2 (session_grandmaster -> {MASTER}): "
        f"host transcript holds no get_event of {MASTER}'s commissioning seed"
    ]


def test_host_attestation_is_left_unaddressed() -> None:
    """host_attestation is unaddressed by every scope document and left unchanged (open gap):
    outside tests that patch it, a verified chain still meets the CA-Q7 refusal."""
    refused = session_role.host_attestation({}, "s")
    assert refused is not None
    assert refused.startswith(session_role.HOST_ATTESTATION_UNAVAILABLE)
