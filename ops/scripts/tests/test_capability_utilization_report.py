"""The utilization report keeps recommended, invoked, utilized and enforced apart."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import capability_utilization_report as report  # noqa: E402


def test_report_separates_recommendation_invocation_use_and_enforcement() -> None:
    usage = [
        {"event": "router_recommendation", "session_id": "a", "primary": "l9-secrets"},
        {"event": "router_recommendation", "session_id": "b", "primary": "l9-secrets"},
        {"event": "skill_invocation", "session_id": "a", "skill_name": "Repo:l9-secrets"},
        {
            "event": "enforcement_decision",
            "session_id": "a",
            "obligation": "credential_request",
            "decision": "deny",
            "key": "credential:X",
            "ts": "2026-12-26T01:00:00Z",
        },
        {
            "event": "capability_invocation",
            "session_id": "a",
            "capability": "vault",
            "outcome": "succeeded",
            "ts": "2026-12-26T01:00:05Z",
        },
        {
            "event": "enforcement_decision",
            "session_id": "b",
            "obligation": "reuse_discovery",
            "decision": "deny",
            "key": "reuse:first-new-source-file",
            "ts": "2026-12-26T02:00:00Z",
        },
        {
            "event": "capability_invocation",
            "session_id": "b",
            "capability": "topology",
            "outcome": "blocked",
            "ts": "2026-12-26T02:00:05Z",
        },
    ]
    timings = [
        {"hook": "capability_utilization_pretool.py", "elapsed_ms": 60},
        {"hook": "capability_utilization_pretool.py", "elapsed_ms": 80},
        {"hook": "memory_gate.py", "elapsed_ms": 900},
    ]
    result = report.build(usage, timings)
    assert result["recommended"] == 2 and result["recommended_then_invoked"] == 1
    assert result["utilized"] == {"vault:succeeded": 1, "topology:blocked": 1}
    assert result["denials_followed_by_the_check"] == 1
    assert result["denials_with_no_check_after"] == 1
    assert result["hook_latency"] == {
        "capability_utilization_pretool.py": {"runs": 2, "median_ms": 70, "max_ms": 80}
    }


def test_report_of_nothing_is_empty_not_an_error() -> None:
    assert report.build([], [])["utilized"] == {}
    assert report.build([], [])["graph_reader"] == {
        "calls": 0,
        "sessions": 0,
        "by_action": {},
        "by_outcome": {},
        "by_transport": {},
    }


def _call(session: str, capability: str, action: str, outcome: str, ts: str) -> dict[str, str]:
    return {
        "event": "capability_invocation",
        "session_id": session,
        "capability": capability,
        "action": action,
        "subject": "example-org/widget-lib",
        "outcome": outcome,
        "ts": ts,
    }


def test_report_counts_live_graph_reads_by_action_and_outcome() -> None:
    usage = [
        _call("a", "graph", "dependents", "succeeded", "2026-12-30T01:00:00Z"),
        _call("a", "graph", "dependents", "not_observed", "2026-12-30T01:01:00Z"),
        _call("b", "graph", "ask", "unavailable", "2026-12-30T02:00:00Z"),
        _call("b", "topology", "find", "succeeded", "2026-12-30T02:01:00Z"),
        _call("c", "vault", "check", "succeeded", "2026-12-30T03:00:00Z"),
    ]
    result = report.build(usage, [])
    assert result["graph_reader"] == {
        "calls": 3,
        "sessions": 2,
        "by_action": {"dependents": 2, "ask": 1},
        "by_outcome": {"succeeded": 1, "not_observed": 1, "unavailable": 1},
        "by_transport": {"cli": 3},
    }
    assert result["utilized"]["graph:not_observed"] == 1
    assert result["utilized"]["topology:succeeded"] == 1


def test_a_graph_read_answers_a_reuse_denial_but_not_a_packet_unavailability_claim() -> None:
    def denial(session: str, obligation: str, decision: str, key: str) -> dict[str, str]:
        return {
            "event": "enforcement_decision",
            "session_id": session,
            "obligation": obligation,
            "decision": decision,
            "key": key,
            "ts": "2026-12-30T01:00:00Z",
        }

    usage = [
        denial("a", "reuse_discovery", "deny", "reuse:first-new-source-file"),
        _call("a", "graph", "ask", "succeeded", "2026-12-30T01:00:05Z"),
        denial("b", "unavailability_claim", "blocked", "unavailable:topology"),
        _call("b", "graph", "ask", "succeeded", "2026-12-30T01:00:05Z"),
    ]
    result = report.build(usage, [])
    assert result["denials_followed_by_the_check"] == 1
    assert result["denials_with_no_check_after"] == 1


def test_funnel_keeps_declared_recommended_invoked_consumed_and_effective_apart() -> None:
    usage = [
        {
            "event": "enforcement_decision",
            "session_id": "a",
            "obligation": "reuse_discovery",
            "decision": "deny",
            "key": "reuse:repo:ops",
            "ts": "2026-12-31T01:00:00Z",
        },
        _call("a", "graph", "dependents", "unavailable", "2026-12-31T01:01:00Z"),
        _call("a", "topology", "find", "succeeded", "2026-12-31T01:02:00Z"),
        {**_call("b", "graph", "ask", "not_observed", "2026-12-31T02:00:00Z"), "transport": "mcp"},
        _call("b", "vault", "check", "blocked", "2026-12-31T02:01:00Z"),
        {"event": "router_recommendation", "session_id": "a", "primary": "l9-secrets"},
        {"event": "router_recommendation", "session_id": "b", "primary": "l9-plan-simple"},
        {"event": "skill_invocation", "session_id": "a", "skill_name": "l9:l9-secrets"},
    ]
    result = report.build(usage, [], declared_skills=58)
    assert result["graph_reader"]["by_transport"] == {"cli": 1, "mcp": 1}
    assert result["funnel"] == {
        "vault": {"declared": 1, "recommended": 0, "invoked": 0, "consumed": 0, "effective": 0},
        "topology": {"declared": 1, "recommended": 1, "invoked": 1, "consumed": 1, "effective": 1},
        "graph": {"declared": 1, "recommended": 1, "invoked": 2, "consumed": 1, "effective": 1},
        "skills": {
            "declared": 58,
            "recommended": 2,
            "invoked": 1,
            "consumed": None,
            "effective": 1,
        },
    }


def test_aggregate_names_no_session_workspace_or_subject() -> None:
    usage = [_call("sess-private", "graph", "dependents", "succeeded", "2026-12-31T01:00:00Z")]
    usage[0]["workspace"] = "/home/someone/private-repo"
    text = json.dumps(report.aggregate(report.build(usage, [])))
    for private in ("sess-private", "private-repo", "widget-lib"):
        assert private not in text


def test_report_separates_who_recorded_a_read_and_counts_router_outcomes() -> None:
    usage = [
        {
            **_call("a", "graph", "dependents", "succeeded", "2027-01-01T01:00:00Z"),
            "source": "reader",
        },
        _call("a", "topology", "find", "succeeded", "2027-01-01T01:01:00Z"),
        _call("a", "vault", "check", "succeeded", "2027-01-01T01:02:00Z"),
        {"event": "router_outcome", "session_id": "a", "status": "no_route"},
        {"event": "router_outcome", "session_id": "a", "status": "no_route"},
        {"event": "router_outcome", "session_id": "b", "status": "routed"},
    ]
    result = report.build(usage, [])
    assert result["read_source"] == {"reader": 1, "transcript": 1}
    assert result["router_outcomes"] == {"no_route": 2, "routed": 1}


def _choice(choice_id: str, session: str, chose: str, ts: str, **rejected: str) -> dict:
    return {
        "event": "capability_choice",
        "choice_id": choice_id,
        "session_id": session,
        "workspace": "/w/secret-place",
        "subject": "lead-form",
        "chose": chose,
        "rejected": rejected,
        "ts": ts,
    }


def test_a_choice_is_counted_apart_from_the_call_and_from_its_result() -> None:
    read = {
        "event": "capability_invocation",
        "session_id": "a",
        "capability": "graph",
        "outcome": "succeeded",
        "ts": "2027-01-02T01:00:00Z",
    }
    usage = [
        read,
        {**read, "session_id": "c", "outcome": "unavailable"},
        _choice("1", "a", "adopt", "2027-01-02T01:05:00Z"),
        _choice("2", "a", "build", "2027-01-02T00:30:00Z", adopt="unfit"),
        _choice("3", "c", "build", "2027-01-02T01:05:00Z", adopt="none_found"),
        {
            "event": "capability_choice_result",
            "session_id": "a",
            "choice_id": "1",
            "result": "failed",
        },
        {
            "event": "capability_choice_result",
            "session_id": "a",
            "choice_id": "1",
            "result": "qualified",
        },
    ]
    built = report.build(usage, [])
    assert built["choices"] == {
        "recorded": 3,
        "chose": {"adopt": 1, "build": 2},
        "rejected": {"adopt:unfit": 1, "adopt:none_found": 1},
        # Not the read that came after the choice, and not the read that gave no answer.
        "after_discovery": 1,
        "results": {"qualified": 1, "unreported": 2},
    }
    assert built["funnel"]["graph"]["effective"] == 0
    shared = json.dumps(report.aggregate(built))
    assert "lead-form" not in shared and "secret-place" not in shared


def test_every_proxy_says_what_it_does_not_show() -> None:
    claims = report.build([], [])["claims"]
    assert set(report.build([], [])["funnel"]["vault"]) <= set(claims)
    assert claims["effective"].startswith("proxy:")
    assert "value" in claims["not_measured"]


def test_a_malformed_row_never_puts_its_text_in_the_counts() -> None:
    bad = _choice("1", "a", "my private sentence", "2027-01-02T01:00:00Z", secretthing="why not")
    result = {
        "event": "capability_choice_result",
        "session_id": "a",
        "choice_id": "1",
        "result": ["leak"],
    }
    choices = report.build([bad, result], [])["choices"]
    assert choices["chose"] == {"other": 1}
    assert choices["rejected"] == {"other:other": 1}
    assert choices["results"] == {"other": 1}


def test_effective_counts_failed_calls_and_its_claim_says_so() -> None:
    denial = {
        "event": "enforcement_decision",
        "session_id": "a",
        "decision": "deny",
        "key": "reuse:x",
        "ts": "2027-01-02T01:00:00Z",
    }
    call = {
        "event": "capability_invocation",
        "session_id": "a",
        "capability": "graph",
        "outcome": "failed",
        "ts": "2027-01-02T01:00:05Z",
    }
    built = report.build([denial, call, call], [])
    graph = built["funnel"]["graph"]
    assert (graph["effective"], graph["consumed"]) == (2, 0)
    assert "failed ones included" in built["claims"]["effective"]
    assert "no denial" in built["claims"]["effective.skills"]
