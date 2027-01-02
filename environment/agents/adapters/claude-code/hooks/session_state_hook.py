#!/usr/bin/env python3
"""Keep this session's record in l9-state (STATE-SESSION-HOOKS). Observer; always exits 0.

Registered ``--class observer`` on UserPromptSubmit (create the record a cold SessionStart
could not, with the operator's objective; a no-op once State holds it), Stop and SessionEnd
(refresh) and PostToolUse on Bash (record a push the session provably made); SessionStart
(create or adopt) runs it through ``session_state_start.py``, so only that name is in the
launcher's SessionStart refresh table. All logic is ``ops/autonomy/session_state.py``; this
file only reads the payload and prints what it returns: one line about the session record and,
for a session bound to a campaign, that campaign's State (L9-STATE-CAMPAIGN-CONTINUITY-01).
On SessionStart and UserPromptSubmit the host puts this output in the agent's context, which
is how a campaign's State reaches the agent before it works.

``L9_SESSION_STATE`` is OFF when unset; the governed Claude settings env sets it to ``1``
(FO-16, 2026-12-21). Off, this hook prints nothing and does nothing: every
other hook, and ``make pr``, behave exactly as before. On, any failure is one line and exit 0
within the budget (10 s; 13 s when it hydrates a campaign, 24 s for a prompt that continues
earlier work, 40 s at a cloud SessionStart). Nothing falls back to memory or a file.
The hook never touches the publication path: a push is observed after it happened, never gated
or altered.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

SWITCH_ENV = "L9_SESSION_STATE"
_ON = frozenset({"1", "on", "true", "yes"})
ROOT = Path(__file__).resolve().parents[5]


def main() -> int:
    # Read the switch before anything else is imported: off is a true no-op.
    if os.environ.get(SWITCH_ENV, "").strip().lower() not in _ON:
        return 0
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        print("L9 session state: skipped (hook payload is not JSON)")
        return 0
    try:
        sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
        import session_state  # noqa: PLC0415

        line = session_state.handle(event if isinstance(event, dict) else {})
        if (
            line
            and isinstance(event, dict)
            and event.get("hook_event_name") == "PostToolUse"
            and any(
                f"{session_state.CONTINUITY}: {word}" in line
                for word in ("HYDRATED", "REFUSED", "SUPERSEDED", "UNAVAILABLE", "DEGRADED")
            )
        ):
            # A tool call's plain output is not shown to the agent; its additionalContext is.
            # This is the hydration a cold start could not deliver at the first prompt, or the
            # reason there still is none: work must not go on believing State has it.
            line = json.dumps(
                {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": line}}
            )
    except Exception as exc:  # noqa: BLE001 - an observer never fails the session
        line = f"L9 session state: skipped ({type(exc).__name__}: {exc})"[:400]
    if line:
        print(line, flush=True)
    # The State worker may still be running after the budget: leave without waiting for it.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
