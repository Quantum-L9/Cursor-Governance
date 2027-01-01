#!/usr/bin/env python3
"""A CTO wake-up starts from State (FO-30). Observer; never blocks, never rewrites, exits 0.

Founder, 2026-12-21: "Ring check state. Not blah blah x y z", then "Make it mechanical",
then "Just add the hook to get the desired behavior don't block all other behavior. I
might wanna add later."

A scheduled wake-up (a routine trigger, send_later, or ScheduleWakeup) reaches a CTO session
either as a prompt or as a queued notification that the session reads with
``ReadNotifications``. On either, in a CTO session only, this hook reads State's current
CTO view and adds it to that turn's context:

- ``inbox read`` for the session, with the ``inbox ack`` command for what it shows;
- ``ledger pending``;
- ``decide pending``;
- ``pool show``.

So the wake-up prompt needs no rules: the turn already holds what State says.

What it never does:

- refuse anything;
- change the prompt or the tool result, so any text the founder adds later still works;
- run the full ``tick``, which is too slow for a hook and stays the session's own first step.

Any failure prints one line and exits 0 within ``BUDGET_SECONDS``. A session that is not a
CTO, or a prompt that is not a wake-up, gets no output.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
BUDGET_SECONDS = 15.0
#: Text a host-delivered wake-up carries. A prompt without any of these is not a wake-up.
WAKE_MARKERS = (
    "Fired by routine (trigger_id",
    "queued-remote-notifications",
    "<<autonomous-loop",
)
MAX_SECTION_CHARS = 4000


def is_wakeup(event: dict) -> bool:
    """True for a ReadNotifications result or a prompt that carries a wake marker."""
    name = event.get("hook_event_name")
    if name == "PostToolUse":
        return event.get("tool_name") == "ReadNotifications"
    if name == "UserPromptSubmit":
        prompt = event.get("prompt")
        return isinstance(prompt, str) and any(m in prompt for m in WAKE_MARKERS)
    return False


def workspace_of(event: dict) -> Path:
    """The session's workspace: the event's ``cwd``, else ``CLAUDE_PROJECT_DIR``, else ROOT.

    A CTO's mode marker and campaign live in the workspace it runs in, which is not the
    governance clone this hook is installed from.
    """
    for candidate in (event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")):
        if isinstance(candidate, str) and candidate.strip():
            path = Path(candidate)
            if path.is_dir():
                return path
    return ROOT


def cto_session(event: dict) -> str | None:
    """The CTO's coordinating session id when this session is a CTO, else None."""
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
    import session_role  # noqa: PLC0415

    sid = event.get("session_id") or None
    if not session_role.cto_session_mode(sid, workspace=workspace_of(event)):
        return None
    return session_role.remote_session_id() or session_role.current_session_id(sid) or None


def _fit_inbox(out: str) -> str:
    """``out`` within ``MAX_SECTION_CHARS``: whole message lines, then every ``INBOX`` line.

    The ``INBOX`` lines carry the ack command. It also acknowledges messages that did not fit,
    so the text says how many those are and to read them first. After a resync there is no ack
    command and the messages may be old ones, so the text only says how many did not fit. An
    answer without ``INBOX`` lines holds no messages: its start is shown.
    """
    lines = out.splitlines()
    notes = [line for line in lines if line.startswith("INBOX ")]
    if len(out) <= MAX_SECTION_CHARS or not notes:
        return out[:MAX_SECTION_CHARS]
    messages = [line for line in lines if not line.startswith("INBOX ")]
    shown: list[str] = []
    room = MAX_SECTION_CHARS - sum(len(line) + 1 for line in notes) - 120
    for line in messages:
        room -= len(line) + 1
        if room < 0:
            break
        shown.append(line)
    left_out = len(messages) - len(shown)
    if any(line.startswith("INBOX coverage=resync") for line in notes):
        resync = (
            f"INBOX coverage=resync: {left_out} more messages not shown here; "
            "run `inbox read` for the full list"
        )
        others = [line for line in notes if not line.startswith("INBOX coverage=resync")]
        return "\n".join([*shown, resync, *others])
    cut = (
        f"INBOX {left_out} more unread not shown here: "
        "run `inbox read` and handle them before you acknowledge"
    )
    return "\n".join([*shown, cut, *notes])


def _run(args: list[str], timeout: float, workspace: Path = ROOT) -> str:
    script = ROOT / "ops" / "autonomy" / "cto_campaign.py"
    cmd = [sys.executable, str(script), "--workspace", str(workspace), *args]
    # nosemgrep: l9.baseline.python.broad-except -- an observer never fails the session
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except Exception as exc:  # noqa: BLE001
        return f"(unavailable: {type(exc).__name__})"
    out = (done.stdout or "").strip()
    if not out:
        err = (done.stderr or "").strip().splitlines()
        out = err[-1] if err else "(empty)"
    return _fit_inbox(out) if args[:1] == ["inbox"] else out[:MAX_SECTION_CHARS]


def state_context(cto: str, budget: float = BUDGET_SECONDS, workspace: Path = ROOT) -> str:
    reads = {
        "inbox": ["inbox", "read", "--session", cto],
        "ledger pending": ["ledger", "pending"],
        "decisions pending": ["decide", "pending"],
        "pool": ["pool", "show"],
    }
    with ThreadPoolExecutor(max_workers=len(reads)) as pool:
        futures = {k: pool.submit(_run, v, budget - 1.0, workspace) for k, v in reads.items()}
        parts = [f"## {k}\n{f.result()}" for k, f in futures.items()]
    return "L9 wake-up: current State (FO-30); act on it.\n\n" + "\n\n".join(parts)


def handle(event: dict) -> dict | None:
    if not is_wakeup(event):
        return None
    cto = cto_session(event)
    if not cto:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": event.get("hook_event_name"),
            "additionalContext": state_context(cto, workspace=workspace_of(event)),
        }
    }


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    # nosemgrep: l9.baseline.python.broad-except -- an observer never fails the session
    try:
        out = handle(event if isinstance(event, dict) else {})
    except Exception as exc:  # noqa: BLE001
        print(f"L9 wake-up State read: skipped ({type(exc).__name__}: {exc})"[:300])
        return 0
    if out:
        print(json.dumps(out), flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
