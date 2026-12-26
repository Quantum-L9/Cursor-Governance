"""The utilization report keeps recommended, invoked, utilized and enforced apart."""

from __future__ import annotations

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
