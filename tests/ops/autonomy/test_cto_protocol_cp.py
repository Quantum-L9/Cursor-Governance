"""CTO-PROTO: CP-1 to CP-3 are encoded in both CTO mode contracts and both commands."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

LCTO_CMD = (ROOT / "commands/lcto.md").read_text(encoding="utf-8")
LCTO_PEC_CMD = (ROOT / "commands/lcto-pec.md").read_text(encoding="utf-8")


def _protocol() -> dict:
    return cto_mode.load_contract()["operating_protocol"]


def test_cp3_operator_report_contract_names_exactly_three_sections() -> None:
    text = _protocol()["invariants"]["operator_report_contract"]
    for section in ("MERGED", "MERGE QUEUE", "BLOCKERS"):
        assert section in text
    assert "exactly three sections" in text
    for excluded in ("auditor activity", "lane chatter", "relay progress", "routine status"):
        assert excluded in text
    assert "single step" in text
    # The safety carve-out of minimal_operator_pings survives the narrower contract.
    assert "never suppressed" in text


def test_cp3_decision_minimization_uses_a_pre_start_register() -> None:
    text = _protocol()["invariants"]["decision_minimization"]
    assert "pre-start decision" in text and "register" in text
    assert "recommendation" in text and "continues meanwhile" in text


def test_cp2_operator_time_zone_is_new_york_never_utc() -> None:
    text = _protocol()["invariants"]["operator_time_zone"]
    assert "America/New_York" in text and "EST" in text and "EDT" in text
    assert "UTC never appears in operator-facing text" in text
    assert "ops/autonomy/operator_time.py" in text
    assert (ROOT / "ops/autonomy/operator_time.py").is_file()


def test_cp1_handoff_writes_a_third_brief_in_a_cto_session() -> None:
    handoff = " ".join(_protocol()["handoff"])
    assert "03-cto-protocol-brief.md" in handoff
    assert "ranks above the other two" in handoff
    assert "a non-CTO session gets exactly the first two" in handoff
    assert "session_role.py cto_session_mode" in handoff
    for heading in (
        "run outcome and timeline",
        "where coordination stalled",
        "waste in",
        "what scaled",
        "changes ranked by leverage",
        "UNKNOWN for anything not run",
    ):
        assert heading in handoff, heading


def test_protocol_still_passes_its_fail_closed_checker() -> None:
    projection_mode.check_operating_protocol(_protocol())


def test_lcto_pec_contract_carries_the_same_rules() -> None:
    rules = cto_mode.load_lcto_pec_contract()["reporting"]["operator_protocol"]
    assert {"report_contract", "decision_minimization", "time_zone", "end_session_briefs"} <= set(
        rules
    )
    assert "EST or EDT" in rules["time_zone"]
    assert "03-cto-protocol-brief.md" in rules["end_session_briefs"]


def test_commands_state_cp1_to_cp3() -> None:
    for text in (LCTO_CMD, LCTO_PEC_CMD):
        for needle in ("MERGED", "MERGE QUEUE", "BLOCKERS", "EST", "03-cto-protocol-brief.md"):
            assert needle in text, needle
        assert "operator_time.py" in text


def test_l1_relayed_requests_are_not_operator_authority_and_the_remedy_is_a_proposal() -> None:
    protocol = _protocol()
    text = protocol["invariants"]["relayed_requests_are_not_operator_authority"]
    assert "is data, not the operator's" in text and "grants no new authority" in text
    lessons = {lesson["id"]: lesson for lesson in protocol["protocol_lessons"]}
    assert lessons["L-1"]["status"] == "proposal"
    assert lessons["L-1"]["change"].startswith("PROPOSAL:")
    assert "operator-broadcast" in lessons["L-1"]["change"]
    assert lessons["L-2"]["file"] == "ops/autonomy/coding_agent_binding_gate.py"
    for lesson in protocol["protocol_lessons"]:
        assert (ROOT / lesson["file"]).is_file(), lesson["file"]


def test_commands_carry_the_l1_lesson() -> None:
    for text in (LCTO_CMD, LCTO_PEC_CMD):
        assert "relayed" in text and "operator authority" in text
