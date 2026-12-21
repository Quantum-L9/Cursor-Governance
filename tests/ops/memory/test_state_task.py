"""State–Memory Integration M1: a lane read from State becomes one bounded hydrate."""

from __future__ import annotations

import json

import pytest

from ops.autonomy import cto_state_backend as backend
from ops.memory import state_task as st

DIGEST = "d" * 64
ON = {"L9_CTO_STATE_BACKEND": "1"}
OFF: dict[str, str] = {}


def _lane_read(**payload: object) -> dict:
    body = {
        "kind": "cto.lane",
        "campaign": "campaign-state-convergence",
        "lane": "STATE-MEMORY-INTEGRATION",
        "builder": {"agent": "cc-smi", "session": "session_private"},
        "state": "assigned",
        "prs": ["Quantum-L9/Cursor-Governance#2265"],
        "grants_permission": False,
        "repo": "Quantum-L9/Cursor-Governance",
        "claim": {"cto_session": "session_cto", "paths": ["ops/memory/**"]},
        **payload,
    }
    return {
        "contract_version": "1.0",
        "state_ref": {
            "contract_version": "1.0",
            "object_id": "lane.STATE-MEMORY-INTEGRATION",
            "scope_ref": "l9.cto.campaign/campaign-state-convergence",
            "revision": 7,
            "state_digest": DIGEST,
            "schema_ref": "l9/cto-state-lane/v1",
            "schema_digest": "e" * 64,
            "lifecycle": "active",
        },
        "payload_status": "present",
        "payload": body,
    }


class _Port:
    def __init__(self, result: object = None, exc: Exception | None = None) -> None:
        self.result, self.exc, self.calls = result, exc, []

    def call(self, action: str, request: dict) -> dict:
        self.calls.append((action, request))
        if self.exc:
            raise self.exc
        return self.result  # type: ignore[return-value]


def test_the_request_is_a_bounded_query_not_a_state_dump() -> None:
    request = st.build_request(_lane_read(), objective="Integrate memory with State.")
    args = request["arguments"]
    assert args["task"] == (
        "campaign campaign-state-convergence lane STATE-MEMORY-INTEGRATION (assigned) "
        "in Quantum-L9/Cursor-Governance: Integrate memory with State."
    )
    assert args["namespaces"] == ["quantum-l9"]
    assert args["prefer_repository"] == "Quantum-L9/Cursor-Governance"
    assert "repository" not in args  # a preference, never a filter hiding other repos
    assert (args["max_records"], args["token_budget"]) == (40, 2000)
    text = json.dumps(args)
    for private in ("session_private", "session_cto", "#2265", "ops/memory/**", DIGEST):
        assert private not in text
    assert request["state_ref"] == (
        f"state:l9.cto.campaign/campaign-state-convergence|lane.STATE-MEMORY-INTEGRATION@7#{DIGEST}"
    )


def test_a_blocker_description_shapes_the_query() -> None:
    request = st.build_request(_lane_read(blocker={"owner": "founder", "what": "release approval"}))
    assert request["arguments"]["task"].endswith("; blocked on: release approval")


def test_long_free_text_is_bounded() -> None:
    request = st.build_request(_lane_read(), objective="x " * 2000)
    assert len(request["arguments"]["task"]) <= st.TASK_MAX


def test_the_same_context_has_the_same_digest_and_a_change_has_another() -> None:
    first = st.build_request(_lane_read(), objective="o")
    again = st.build_request(_lane_read(), objective="o")
    moved = st.build_request(_lane_read(state="blocked"), objective="o")
    assert first["context_digest"] == again["context_digest"]
    assert first["context_digest"] != moved["context_digest"]


def test_an_erased_lane_is_refused() -> None:
    read = _lane_read()
    read["payload"] = None
    with pytest.raises(ValueError, match="no payload"):
        st.build_request(read)


def test_switch_off_builds_nothing_and_reads_nothing() -> None:
    port = _Port(_lane_read())
    result = st.run(campaign="c", lane="l", env=OFF, port_factory=lambda _t: port)
    assert result["status"] == st.STATE_NOT_ENABLED
    assert port.calls == []


def test_state_unreachable_is_unavailable_never_a_memory_fallback() -> None:
    def broken(_tenant: str):
        raise backend.StateUnavailable("no Gate identity")

    result = st.run(campaign="c", lane="l", env=ON, port_factory=broken)
    assert result["status"] == st.STATE_UNAVAILABLE
    assert "arguments" not in result


def test_a_failed_read_is_unavailable() -> None:
    port = _Port({"status": "failed", "code": "SCOPE_FORBIDDEN"})
    result = st.run(campaign="c", lane="l", env=ON, port_factory=lambda _t: port)
    assert result["status"] == st.STATE_UNAVAILABLE


def test_a_missing_lane_is_reported() -> None:
    port = _Port({"status": "failed", "code": "OBJECT_NOT_FOUND"})
    result = st.run(campaign="c", lane="l", env=ON, port_factory=lambda _t: port)
    assert result["status"] == st.LANE_NOT_FOUND


def test_one_state_read_builds_the_request_and_an_unchanged_context_is_reused() -> None:
    port = _Port(_lane_read())
    first = st.run(
        campaign="campaign-state-convergence",
        lane="STATE-MEMORY-INTEGRATION",
        objective="o",
        env=ON,
        port_factory=lambda _t: port,
    )
    assert first["status"] == st.REQUEST
    assert [action for action, _ in port.calls] == ["state.get"]
    assert port.calls[0][1]["scope_ref"] == "l9.cto.campaign/campaign-state-convergence"
    assert port.calls[0][1]["object_id"] == "lane.STATE-MEMORY-INTEGRATION"

    again = st.run(
        campaign="campaign-state-convergence",
        lane="STATE-MEMORY-INTEGRATION",
        objective="o",
        previous_digest=first["context_digest"],
        env=ON,
        port_factory=lambda _t: port,
    )
    assert again["status"] == st.REUSE
    assert "arguments" not in again
