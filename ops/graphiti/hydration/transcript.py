"""Transcript load + cap + PII redact for session close."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
from ops.graphiti.hydration.redaction import redact_pii  # noqa: E402

DEFAULT_TRANSCRIPT_CHARS = 12_000


def transcript_char_cap() -> int:
    raw = os.environ.get("MEMORY_CLOSE_TRANSCRIPT_CHARS", "").strip()
    if raw.isdigit():
        return max(500, int(raw))
    return DEFAULT_TRANSCRIPT_CHARS


def load_transcript_excerpt(
    *,
    transcript_path: str | None = None,
    conversation_id: str | None = None,
    max_chars: int | None = None,
) -> tuple[str, str]:
    """Return (excerpt, source_label). Empty excerpt if nothing found."""
    cap = max_chars if max_chars is not None else transcript_char_cap()
    path: Path | None = None
    source = "none"
    if transcript_path:
        candidate = Path(transcript_path).expanduser()
        if candidate.is_file():
            path = candidate
            source = "stdin_transcript_path"
    if path is None and conversation_id:
        path = _find_agent_transcript(conversation_id)
        if path is not None:
            source = "agent_transcripts_fallback"
    if path is None:
        return "", source
    raw = _read_transcript_text(path)
    cleaned = redact_pii(raw)
    if len(cleaned) > cap:
        cleaned = cleaned[-cap:]
    return cleaned, source


def _find_agent_transcript(conversation_id: str) -> Path | None:
    root = Path.home() / ".cursor" / "projects"
    if not root.is_dir():
        return None
    matches: list[Path] = []
    for projects in root.iterdir():
        transcripts = projects / "agent-transcripts"
        if not transcripts.is_dir():
            continue
        # Exact uuid.jsonl or uuid/uuid.jsonl layouts
        direct = transcripts / f"{conversation_id}.jsonl"
        if direct.is_file():
            matches.append(direct)
        nested = transcripts / conversation_id / f"{conversation_id}.jsonl"
        if nested.is_file():
            matches.append(nested)
        for path in transcripts.glob(f"*{conversation_id}*.jsonl"):
            if path.is_file():
                matches.append(path)
    if not matches:
        return None
    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return matches[0]


#: Content blocks that are not conversation text: a tool call, its result, or
#: model reasoning. Never part of an excerpt line (CLOSE-NEXT-ACTION-FILTER).
_NON_TEXT_BLOCKS = frozenset({"tool_use", "tool_result", "thinking", "redacted_thinking", "image"})


def _block_text(content: object) -> str:
    """Genuine text in ``content``: a string, or the ``text`` of text blocks.

    ``tool_use`` / ``tool_result`` / ``thinking`` blocks and any non-string,
    non-list value yield nothing: a message object is never stringified.
    """
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block[:800])
        elif isinstance(block, dict):
            if str(block.get("type") or "text") in _NON_TEXT_BLOCKS:
                continue
            text = block.get("text")
            if isinstance(text, str):
                parts.append(text[:800])
    return " ".join(p for p in parts if p.strip())


def _role_and_text(obj: dict[str, object]) -> tuple[str, str]:
    """``(role, text)`` for one transcript line.

    Claude Code nests the turn under ``message`` (``{"type": "user", "message":
    {"role": "user", "content": [...]}}``); Cursor and older lines carry
    ``role`` / ``content`` / ``text`` at the top level. Either way only genuine
    user or assistant text survives (CANONICAL_LAW MEMORY_ON_V1 item 4).
    """
    message = obj.get("message")
    if isinstance(message, dict):
        role = str(message.get("role") or obj.get("type") or obj.get("role") or "")
        return role, _block_text(message.get("content"))
    role = str(obj.get("role") or obj.get("type") or "")
    content = obj.get("content")
    if content is None or content == "":
        content = obj.get("text")
    if content is None or content == "":
        content = message if isinstance(message, str) else ""
    return role, _block_text(content)


def _read_transcript_text(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    if path.suffix == ".jsonl":
        lines_out: list[str] = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                lines_out.append(line[:500])
                continue
            if not isinstance(obj, dict):
                continue
            role, content = _role_and_text(obj)
            # Skip huge tool dumps
            if len(content) > 2000:
                content = content[:2000] + "…"
            if content.strip():
                lines_out.append(f"{role}: {content.strip()}")
        return "\n".join(lines_out)
    return text
