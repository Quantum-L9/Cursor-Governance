#!/usr/bin/env python3
"""SessionStart entry of the session State record (STATE-SESSION-HOOKS). Observer; exits 0.

The same hook as ``session_state_hook.py``, under its own name for one reason: the launcher's
SessionStart table (``l9_hook_exec.sh`` ``l9_is_session_start_hook``) is keyed by hook name and
lets a SessionStart hook refresh the cloud governance clone. ``session_state_hook.py`` also
runs on Stop, SessionEnd and PostToolUse, where a refresh must never happen, so only this name
is in the table. Off when ``L9_SESSION_STATE`` is unset (the governed Claude settings set it to
``1``, FO-16); off, it prints nothing.
"""

from __future__ import annotations

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("session_state_hook.py")), run_name="__main__")
