#!/usr/bin/env python3
"""PostToolUse observer: record an auditor's host-observed CTO assignment (A3, CA-Q3).

After ``mcp__claude-code-remote__get_session`` / ``get_event`` the host hands this hook the
real tool response. ``ops/autonomy/session_role.py`` ``observe_assignment`` records it only
when the call addressed this session's own id (the payload's ``session_id`` and the host's
remote id, never a tool argument) and, for ``get_event``, only the ``mcp_create_session``
seed of a registered auditor carrying ``Brief-Kind: auditor``, ``CTO ASSIGN`` and
``Lane-PR:``, whose host-observed parent is its registered CTO. Anything else is never
recorded. Readers re-check the receipt against the host transcript every time
(``session_role.assignment_decision``), so the file alone is not proof.

An observer: it never blocks and never prints a decision.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# The hook's own tree first: the reader this observer writes for lives beside it.
for _autonomy in (
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
):
    if _autonomy.is_dir() and str(_autonomy) not in sys.path:
        sys.path.insert(0, str(_autonomy))


def main() -> int:
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except (json.JSONDecodeError, ValueError):
        return 0
    if not isinstance(event, dict):
        return 0
    try:
        import session_role as roles
    except ImportError:
        return 0
    try:
        roles.observe_assignment(event)
    except Exception as exc:  # noqa: BLE001 - an observer never blocks a finished tool call
        print(
            f"session_assignment_posttool: not recorded ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
