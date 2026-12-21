"""CTO-PROTO: CP-1 to CP-3 are encoded in both CTO mode contracts and both commands."""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_mode  # noqa: E402
import projection_mode  # noqa: E402

LCTO_CMD = (ROOT / "commands/lcto.md").read_text(encoding="utf-8")
LCTO_PEC_CMD = (ROOT / "commands/lcto-pec.md").read_text(encoding="utf-8")


def _protocol() -> dict:
    return cto_mode.load_contract()["operating_protocol"]


def _reporting() -> dict:
    return _protocol()["operator_reporting"]


def test_a3_operator_hears_exactly_merged_merge_queue_blockers() -> None:
    reporting = _reporting()
    assert [s["name"] for s in reporting["sections"]] == ["MERGED", "MERGE QUEUE", "BLOCKERS"]
    queue = reporting["sections"][1]["content"]
    assert "exact head sha" in queue
    blockers = reporting["sections"][2]["content"]
    for part in ("owner", "authority boundary", "unblocking action"):
        assert part in blockers
    assert "recommendation" not in blockers
    excluded = " ".join(reporting["excluded"])
    for word in ("auditor progress", "relays", "pushed"):
        assert word in excluded
    # The safety carve-out of minimal_operator_pings survives the narrower contract.
    assert "safety" in reporting["never_suppressed"]


def test_a3_escalation_follows_adr_035() -> None:
    escalation = _reporting()["escalation"]
    assert "ADR-035" in escalation["basis"] and "L9-AUTONOMY-003" in escalation["basis"]
    assert "pre-start decision register" in escalation["pre_start"]
    assert escalation["each_escalation_states"] == list(cto_mode.ESCALATION_STATES)
    assert "smallest" in escalation["escalates"]


def test_a2_operator_time_is_new_york_and_utc_only_in_labelled_fields() -> None:
    time_rule = _reporting()["time"]
    assert time_rule["zone"] == "America/New_York" and time_rule["labels"] == ["EST", "EDT"]
    assert (ROOT / time_rule["renderer"]).is_file()
    assert "_utc" in time_rule["machine_records"]
    assert "UTC never appears in operator-facing text" in time_rule["machine_records"]


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda r: r["sections"].pop(), "OPERATOR_REPORTING_SECTIONS"),
        (lambda r: r["sections"].reverse(), "OPERATOR_REPORTING_SECTIONS"),
        (lambda r: r["excluded"].remove("auditor progress"), "OPERATOR_REPORTING_EXCLUSIONS"),
        (
            lambda r: r["escalation"]["each_escalation_states"].pop(),
            "OPERATOR_REPORTING_ESCALATION_STATES",
        ),
        (lambda r: r["time"].update(zone="UTC"), "OPERATOR_REPORTING_TIME"),
        (lambda r: r.clear(), "OPERATOR_REPORTING"),
    ],
)
def test_malformed_operator_reporting_fails_closed(mutate: Any, code: str) -> None:
    reporting = copy.deepcopy(_reporting())
    mutate(reporting)
    with pytest.raises(projection_mode.ContractError, match=code):
        cto_mode.check_operator_reporting(reporting or None)


def test_cp1_cto_findings_are_memory_records_not_a_third_brief() -> None:
    """A1 as amended 2026-12-11 (END-SESSION IS MEMORY, master M-DIR-CG-52).

    The CTO findings keep their fixed outline and the session_role gate, but become
    insight and decision records for memory.write_agent; no brief is written.
    """
    handoff = " ".join(" ".join(_protocol()["handoff"]).split())
    assert "End-session writes the continuation and atomic memory records" in handoff
    assert "no brief is written" in handoff
    assert "memory.write_agent" in handoff
    assert "references, never supersedes" in handoff
    assert "A non-CTO session writes only the handoff records" in handoff
    assert "--briefs-root" in handoff and "explicit opt-in" in handoff
    assert "session_role.py cto_session_mode" in handoff
    for heading in (
        "run outcome and timeline",
        "where coordination stalled",
        "waste in",
        "what scaled",
        "changes ranked by leverage",
        "never inferred for a mode not run",
    ):
        assert heading in handoff, heading
    assert "03-cto-protocol-brief.md" not in handoff


def test_protocol_still_passes_its_fail_closed_checker() -> None:
    projection_mode.check_operating_protocol(_protocol())


def test_lcto_pec_contract_carries_the_same_rules() -> None:
    rules = cto_mode.load_lcto_pec_contract()["reporting"]["operator_protocol"]
    assert {"report_contract", "decision_minimization", "time_zone", "end_session_briefs"} <= set(
        rules
    )
    assert "EST or EDT" in rules["time_zone"]
    end_session = " ".join(rules["end_session_briefs"].split())
    assert "END-SESSION IS MEMORY" in end_session
    assert "memory.write_agent" in end_session
    assert "03-cto-protocol-brief.md" not in end_session


def test_commands_state_cp1_to_cp3() -> None:
    for text in (LCTO_CMD, LCTO_PEC_CMD):
        for needle in ("MERGED", "MERGE QUEUE", "BLOCKERS", "EST", "memory.write_agent"):
            assert needle in text, needle
        assert "operator_time.py" in text
        # CP-1 as amended 2026-12-11: end-session is memory, no brief obligation.
        assert "END-SESSION IS MEMORY" in text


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


def test_item1_liveness_is_a_recurring_trigger_and_master_owned() -> None:
    protocol = _protocol()
    wakeup = protocol["transport"]["claude-code"]["cto_wakeup"]
    assert "recurring mcp__claude-code-remote__create_trigger (cron)" in wakeup
    assert "replacing any chain of one-shot send_later calls" in wakeup
    check_in = " ".join(protocol["check_in"])
    assert "rate_limit_info.resetsAt" in check_in and "twice the check-in" in check_in
    assert "tick --children" in check_in and "send record" in check_in


def test_item2_ready_to_merge_needs_ready_check_and_auditor_checks_peers_at_pinned_sha() -> None:
    protocol = _protocol()
    check_in = " ".join(protocol["check_in"])
    assert "cto_campaign.py ready-check" in check_in and "is refused" in check_in
    audit = protocol["invariants"]["audit_runs_alongside_ci"]
    # CTO-DEDUP: the invariant references the owner; the owner states the method.
    assert "cto_mode.py AUDIT_VERDICT_INSTRUCTION" in audit
    assert "peer's code at its pinned SHA" in cto_mode.AUDIT_VERDICT_INSTRUCTION
    for text in (LCTO_CMD,):
        assert "ready-check" in text and "create_trigger" in text


# ---------------------------------------------------------------- PR-P2 doctrine


def test_b4_item4_reporting_line_transfer_packet_reparent_and_addressing() -> None:
    invariants = _protocol()["invariants"]
    line = invariants["cto_reports_to_master"]
    for needle in ("--directive-digest", "transfer-packet", "CTO REPARENT", "--instruction-id"):
        assert needle in line, needle
    for section in ("lanes", "PRs with heads", "audit state", "decisions", "schedule", "merge bar"):
        assert section in line, section
    assert "TO: <session-id>" in invariants["operator_directives_are_addressed"]
    prompt = _protocol()["reporting_cto_system_prompt"]
    assert "CTO REPARENT" in prompt and "--instruction-id" in prompt


def test_b3_b9_item13_invariants_are_stated() -> None:
    invariants = _protocol()["invariants"]
    assert "decide pending" in invariants["restate_outstanding_operator_decisions"]
    assert "AskUserQuestion" in invariants["restate_outstanding_operator_decisions"]
    assert "forbids" in invariants["spec_self_check"]
    assert "introduces-invariant" in invariants["invariant_lanes_serialize"]


def test_c_shared_coordinator_section_and_lcto_pec_points_to_it() -> None:
    coordinator = _protocol()["coordinator"]
    assert set(coordinator["converged"]) == {
        "liveness",
        "merge_bar",
        "audit",
        "publication",
        "brief_delivery",
    }
    for kept in ("worker trust", "write mediation", "container lifecycle"):
        assert kept in coordinator["mode_specific"]
    pec = cto_mode.load_lcto_pec_contract()
    assert "operating_protocol.coordinator" in pec["reporting"]["operator_protocol"]["coordinator"]


def test_b10_item16_lcto_pec_routing_is_explicit() -> None:
    pec = cto_mode.load_lcto_pec_contract()
    routing = pec["workers"]["routing"]
    for needle in ("Byte-exact, golden", "Claude lane", "never to a Write-only PEC", "grants no"):
        assert needle in routing, needle
    assert "ROUTING:" in pec["sub_cto_system_prompt"]
    assert "Routing (B10, item 16)" in LCTO_PEC_CMD


def test_campaign_tooling_names_the_p2_commands() -> None:
    tooling = _protocol()["campaign_tooling"]
    text = " ".join(
        str(item) for key in ("handoff", "pool", "decisions", "check_in") for item in tooling[key]
    )
    for needle in (
        "transfer-packet",
        "pool reconcile",
        "--parked-on",
        "assign-spec",
        "decide retract",
        "--decision-prefix",
        "UNANSWERED",
    ):
        assert needle in text, needle


def test_lcto_command_carries_the_p2_rules() -> None:
    for needle in (
        "TRANSFER-PACKET",
        "CTO REPARENT",
        "TO: <session-id>",
        "introduces_invariant",
        "assign-spec",
        "CTO-CHUNK",
        "operating_protocol.coordinator",
    ):
        assert needle in LCTO_CMD, needle
