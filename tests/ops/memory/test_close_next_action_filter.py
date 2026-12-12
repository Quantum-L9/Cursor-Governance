"""CLOSE-NEXT-ACTION-FILTER (MEM-ON item 7; CANONICAL_LAW MEMORY_ON_V1 item 4).

A continuation's ``next_action`` and excerpt come from genuine user/assistant
text. A ``tool_result`` / ``tool_use`` / ``thinking`` block, or any non-string
content, is skipped and a message object is never stringified. Observed before
the fix: ``next: {'role': 'user', 'content': [{'tool_use_id': ..., 'type':
'tool_result', ...}]}``.
"""

from __future__ import annotations

import json
from pathlib import Path

from ops.graphiti.hydration import close_session as cs
from ops.graphiti.hydration.transcript import load_transcript_excerpt


def _claude_line(role: str, content: object) -> str:
    return json.dumps({"type": role, "message": {"role": role, "content": content}})


def _transcript(tmp_path: Path, lines: list[str]) -> Path:
    path = tmp_path / "session.jsonl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _pickup(tmp_path: Path, excerpt: str) -> dict[str, object]:
    project = tmp_path / "proj"
    project.mkdir(exist_ok=True)
    return cs._heuristic_pickup(
        project_dir=project, session_id="s", transcript=excerpt, reason="session_end:exit"
    )


def test_a_trailing_tool_result_never_becomes_next_action(tmp_path: Path) -> None:
    path = _transcript(
        tmp_path,
        [
            _claude_line("user", "ship the memory lane"),
            _claude_line(
                "assistant",
                [
                    {"type": "text", "text": "Running the tests."},
                    {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "x"}},
                ],
            ),
            _claude_line(
                "user",
                [{"tool_use_id": "t1", "type": "tool_result", "content": "2374 passed"}],
            ),
        ],
    )
    excerpt, _source = load_transcript_excerpt(transcript_path=str(path))
    assert "tool_use_id" not in excerpt and "tool_result" not in excerpt
    assert "{'role'" not in excerpt and '{"role"' not in excerpt
    assert "2374 passed" not in excerpt
    assert excerpt.splitlines() == ["user: ship the memory lane", "assistant: Running the tests."]
    pickup = _pickup(tmp_path, excerpt)
    assert pickup["next_action"] == "ship the memory lane"
    assert "tool_result" not in str(pickup["context_slice"])


def test_no_usable_text_leaves_the_default_next_action(tmp_path: Path) -> None:
    path = _transcript(
        tmp_path,
        [
            _claude_line("user", [{"tool_use_id": "t1", "type": "tool_result", "content": "x"}]),
            _claude_line("assistant", [{"type": "thinking", "thinking": "hmm"}]),
            json.dumps({"type": "user", "message": {"role": "user", "content": {"odd": 1}}}),
        ],
    )
    excerpt, _source = load_transcript_excerpt(transcript_path=str(path))
    assert excerpt == ""
    pickup = _pickup(tmp_path, excerpt)
    assert "tool" not in str(pickup["next_action"])
    assert pickup["next_action"] == "Resume from the canonical continuation and the user request"


def test_top_level_role_content_lines_still_read(tmp_path: Path) -> None:
    path = _transcript(
        tmp_path,
        [
            json.dumps({"role": "user", "content": "plain text turn"}),
            json.dumps({"role": "assistant", "content": [{"type": "text", "text": "ok"}]}),
        ],
    )
    excerpt, _source = load_transcript_excerpt(transcript_path=str(path))
    assert excerpt.splitlines() == ["user: plain text turn", "assistant: ok"]
