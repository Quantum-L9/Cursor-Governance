"""A3 identity + assignment attestation (SPEC §2.4, §5; CTO DIRECTIVE M-A3-4).

A receipt attests nothing by its own fields. ``assignment_reasons`` re-derives the
assignment from the host-written transcript the receipt points at: this session's own
``get_event`` tool result (the create_session seed, CTO-authored) and its own
``get_session`` tool result (the server's parent). Self-declared or agent-generated
authorizations - a model-written receipt, a relayed transcript line, a self-posted
comment, a seed from a session the builder launched - are refused.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import session_role  # noqa: E402

HOST = "host-session-1"
CTO = "session_cto"
PR = "Quantum-L9/Cursor-Governance#4242"
SEED = f"CTO ASSIGN A9 [M-A9].\n\nBrief-Kind: auditor\nLane-PR: {PR}\n# Lane A9 audit\n"


def _event(text: str, origin: str = "mcp_create_session") -> str:
    return json.dumps(
        {
            "ccr": {
                "data": [
                    {
                        "user": {
                            "internal_anthropic_catchall": {
                                "inbound_origin": origin,
                                "message": {"content": text, "role": "user"},
                            }
                        }
                    }
                ]
            }
        }
    )


def _session(parent: str) -> str:
    return json.dumps({"ccr": {"id": "session_self", "parent_session_id": parent}})


def _tool_pair(use_id: str, name: str, result: str) -> list[dict]:
    return [
        {
            "type": "assistant",
            "message": {"content": [{"type": "tool_use", "id": use_id, "name": name, "input": {}}]},
        },
        {
            "type": "user",
            "message": {
                "content": [{"type": "tool_result", "tool_use_id": use_id, "content": result}]
            },
        },
    ]


def _write_transcript(path: Path, records: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return path


def _receipt(transcript: Path, seed: str = SEED, **over) -> dict:
    receipt = {
        "schema": session_role.ASSIGNMENT_SCHEMA,
        "recorder": session_role.ASSIGNMENT_RECORDER,
        "session_id": HOST,
        "seed_sha256": hashlib.sha256(seed.encode()).hexdigest(),
        "parent_session_id": CTO,
        "provenance": {
            "hook_event_name": "PostToolUse",
            "tool_name": session_role.ASSIGNMENT_TOOL,
            "session_id": HOST,
            "transcript_path": str(transcript),
            "tool_use_id": "toolu_event",
            "parent_tool_use_id": "toolu_session",
        },
    }
    receipt.update(over)
    return receipt


@pytest.fixture
def observed(tmp_path: Path) -> Path:
    return _write_transcript(
        tmp_path / "t.jsonl",
        _tool_pair("toolu_event", session_role.ASSIGNMENT_TOOL, _event(SEED))
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )


def _reasons(receipt: dict, lane_pr: str = PR) -> list[str]:
    return session_role.assignment_reasons(
        receipt, session_id=HOST, cto_session=CTO, lane_pr=lane_pr
    )


def test_a_host_observed_cto_seed_attests_the_assigned_auditor(observed: Path) -> None:
    assert _reasons(_receipt(observed)) == []


def test_a_self_registered_role_with_no_receipt_is_refused() -> None:
    # §10 "builder impersonates auditor": a role record or trailer is no receipt.
    assert _reasons({"schema": session_role.SCHEMA, "role": "auditor"}) != []


def test_the_same_auditor_targeting_another_lane_pr_is_refused(observed: Path) -> None:
    reasons = _reasons(_receipt(observed), lane_pr="Quantum-L9/Cursor-Governance#1")
    assert any("does not assign" in r for r in reasons)


# --- M-A3-4: agent-generated approvals presented as CTO/human authorization -----------


def test_a_model_written_receipt_without_host_evidence_is_refused(tmp_path: Path) -> None:
    # Every field claims success, but the transcript it names holds no tool result.
    empty = _write_transcript(tmp_path / "t.jsonl", [])
    assert _reasons(_receipt(empty)) == ["host transcript holds no matching get_event tool result"]


def test_a_receipt_naming_another_recorder_is_refused(observed: Path) -> None:
    reasons = _reasons(_receipt(observed, recorder="model"))
    assert any("recorder" in r for r in reasons)


def test_a_relayed_transcript_line_is_not_a_tool_result(tmp_path: Path) -> None:
    # The seed text appears, but only as a user turn and an assistant message: relayed
    # or written by the model, never returned by the host tool.
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        [
            {"type": "user", "message": {"content": [{"type": "text", "text": _event(SEED)}]}},
            {
                "type": "assistant",
                "message": {"content": [{"type": "text", "text": _event(SEED)}]},
            },
        ]
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )
    assert _reasons(_receipt(transcript)) == [
        "host transcript holds no matching get_event tool result"
    ]


def test_a_self_posted_comment_read_back_is_not_the_seed(tmp_path: Path) -> None:
    # The agent posts the assignment as a PR comment and reads it back with a tool:
    # the tool is not get_event, so the "evidence" is its own text.
    comment = json.dumps({"body": SEED, "user": {"login": "same-account"}})
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        _tool_pair("toolu_event", "Bash", comment)
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )
    reasons = _reasons(_receipt(transcript))
    assert reasons and "not mcp__claude-code-remote__get_event" in reasons[0]


def test_a_relayed_message_is_not_a_create_session_seed(tmp_path: Path) -> None:
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        _tool_pair("toolu_event", session_role.ASSIGNMENT_TOOL, _event(SEED, "send_message"))
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )
    assert any("inbound_origin" in r for r in _reasons(_receipt(transcript)))


def test_a_receipt_whose_digest_differs_from_the_observed_seed_is_refused(
    observed: Path,
) -> None:
    forged = SEED.replace("auditor", "builder")
    assert any("digest" in r for r in _reasons(_receipt(observed, seed=forged)))


def test_a_builder_seed_is_not_an_auditor_assignment(tmp_path: Path) -> None:
    seed = SEED.replace("Brief-Kind: auditor", "Brief-Kind: builder")
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        _tool_pair("toolu_event", session_role.ASSIGNMENT_TOOL, _event(seed))
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )
    assert any("Brief-Kind: auditor" in r for r in _reasons(_receipt(transcript, seed=seed)))


def test_a_seed_from_a_session_the_builder_launched_is_refused(tmp_path: Path) -> None:
    # The receipt claims the CTO; the host-observed parent is the builder.
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        _tool_pair("toolu_event", session_role.ASSIGNMENT_TOOL, _event(SEED))
        + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session("session_builder")),
    )
    assert any("parent" in r for r in _reasons(_receipt(transcript)))


def test_an_errored_tool_result_is_not_evidence(tmp_path: Path) -> None:
    pair = _tool_pair("toolu_event", session_role.ASSIGNMENT_TOOL, _event(SEED))
    pair[1]["message"]["content"][0]["is_error"] = True
    transcript = _write_transcript(
        tmp_path / "t.jsonl",
        pair + _tool_pair("toolu_session", session_role.SESSION_TOOL, _session(CTO)),
    )
    assert _reasons(_receipt(transcript)) != []


def test_a_receipt_for_another_host_session_is_refused(observed: Path) -> None:
    assert any("another host session" in r for r in _reasons(_receipt(observed, session_id="x")))
