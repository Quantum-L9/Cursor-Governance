#!/usr/bin/env python3
"""Stop backstop for the CTO no-code rule (#1610, lane GATE-FX).

Thin adapter: when a Claude runtime is present (never Cursor), forward the Stop event to
``ops/autonomy/coding_agent_binding_gate.py`` ``stop_main``. For a session registered as a
CTO it compares the worktree's diff, untracked set and unpushed commits against the CTO's
write scope (``is_allowed_write``) and blocks the stop once for each new out-of-scope path,
then reports. Every other session gets no answer.

An observer: the PreToolUse binding gate is the control; this hook catches a write that no
PreToolUse rule saw. It exits 0 always and prints nothing it cannot evaluate, so a missing
or broken brain never blocks a session's stop.
"""

from __future__ import annotations

import sys
from pathlib import Path

for _autonomy in (
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
):
    if _autonomy.is_dir() and str(_autonomy) not in sys.path:
        sys.path.insert(0, str(_autonomy))


def main() -> int:
    try:
        from surface_detect import claude_runtime_present, cursor_host_present

        if cursor_host_present() or not claude_runtime_present():
            return 0
        import coding_agent_binding_gate as brain

        brain.stop_main()
    except Exception as exc:  # noqa: BLE001 - an observer never blocks a stop on its own fault
        print(
            f"coding-agent scope backstop: not evaluated ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
