"""User-authored text extraction for the L9 skill router (G24).

Both prompt-submit adapters (Claude ``UserPromptSubmit`` and Cursor
``beforeSubmitPrompt``) receive more than what a person typed: the host relays
task notifications, wake events, webhook payloads, cross-session messages and
subagent hand-backs through the same channel, and a person may paste logs,
fenced code or quoted reports. The router scores only what the user wrote, so
everything else is removed here before scoring.

Envelope names follow the relay markers already recorded in
``ops/autonomy/operator_merge_instruction.py`` (``RELAY_MARKERS``) and the
typed-command record shape ``<command-name>/x</command-name>``; this module is
deliberately self-contained so the hooks load it by file path with no package.

Rules, fail-safe in the direction of *less* routing:
  * a closed relay envelope is removed with its body;
  * a relay marker that is still present afterwards (unclosed or bare) means
    the prompt is host-relayed, and nothing of it is user text;
  * fenced code, ``<pasted_content>`` and ``>`` blockquotes are removed;
  * a typed slash-command record collapses to ``/name args`` — that *is* the
    user's invocation — while local command output is removed.
"""

from __future__ import annotations

import re

#: Tags whose body the host relayed rather than a person typed.
_RELAY_TAGS = (
    "task-notification",
    "wake",
    "event",
    "webhook-payload",
    "standing_owner_message",
    "child-session-event",
    "untrusted_external_data",
    "scheduled-task",
    "cross-session-message",
    "agent-message",
    "teammate-message",
    "system-reminder",
    "pasted_content",
    "local-command-stdout",
    "local-command-stderr",
    "local-command-caveat",
    "command-message",
)

#: Markers that, once closed envelopes are gone, still mark a relayed prompt.
RELAY_MARKERS = (
    "<task-notification",
    "<wake ",
    "<wake>",
    "<event source=",
    "<webhook-payload",
    "<<autonomous-loop",
    "[artifact comment sent to claude]",
    "<standing_owner_message",
    "<child-session-event",
    "<untrusted_external_data",
    "<scheduled-task",
    "<cross-session-message",
    "<agent-message",
    "<teammate-message",
    "[subagent hand-back]",
    "<system-reminder",
)


def _block(tag: str) -> re.Pattern[str]:
    # The host may stamp the closing tag too: ``</system-reminder id="…">``.
    return re.compile(rf"<{re.escape(tag)}\b[^>]*>.*?</{re.escape(tag)}\b[^>]*>", re.I | re.S)


_RELAY_BLOCKS = tuple(_block(tag) for tag in _RELAY_TAGS)
_FENCES = (re.compile(r"```.*?(?:```|\Z)", re.S), re.compile(r"~~~.*?(?:~~~|\Z)", re.S))
_BLOCKQUOTE = re.compile(r"^[ \t]*>.*$", re.M)
_COMMAND_NAME = re.compile(r"<command-name>\s*(?P<name>[^<]*?)\s*</command-name>", re.I | re.S)
_COMMAND_ARGS = re.compile(r"<command-args>(?P<args>.*?)</command-args>", re.I | re.S)


def _typed_command(text: str) -> str:
    """Collapse a typed slash-command record to ``/name args``."""
    name = _COMMAND_NAME.search(text)
    if not name:
        return text
    command = name.group("name").strip()
    if command and not command.startswith("/"):
        command = "/" + command
    args = _COMMAND_ARGS.search(text)
    typed = f"{command} {args.group('args').strip()}".strip() if args else command
    text = _COMMAND_ARGS.sub("", _COMMAND_NAME.sub("", text))
    return f"{typed}\n{text}"


def user_authored_text(prompt: str) -> str:
    """Return only the text a person typed; empty when nothing remains."""
    if not prompt:
        return ""
    text = _typed_command(prompt)
    for pattern in _RELAY_BLOCKS:
        text = pattern.sub(" ", text)
    lowered = text.lower()
    if any(marker in lowered for marker in RELAY_MARKERS):
        return ""
    for pattern in _FENCES:
        text = pattern.sub(" ", text)
    text = _BLOCKQUOTE.sub(" ", text)
    return "\n".join(line.rstrip() for line in text.strip().splitlines() if line.strip())
