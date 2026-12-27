#!/usr/bin/env python3
"""PreToolUse check: use the capability before asking for it or rebuilding it.

L9-SCU-OPERATIONAL-CONSUMPTION-01. Thin adapter over
``ops/autonomy/capability_evidence.py`` ``pretool_decision``:

* ``AskUserQuestion`` that asks the operator for a credential the vault declares is
  denied until the session has run the bind check for that name or its host;
* the first ``Write`` of a new source file in a repository is denied once until the
  session has run a Topology ``find``.

Each denial names the exact command, is bounded per session, and is recorded. It
runs for every mode and inside native subagents, which SessionStart text does not
reach. Program Execution workers are exempt.

Registered ``--class observer`` on purpose: when it runs it can deny, and when it
cannot run (no governance tree, no interpreter yet) the tool call proceeds. This is
a utilization check, not a security gate, so it must never add a way for a session
to be unable to ask a question or write a file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

for _autonomy in (
    Path(__file__).resolve().parents[5] / "ops" / "autonomy",
    Path.home() / ".cursor-governance" / "ops" / "autonomy",
):
    if _autonomy.is_dir() and str(_autonomy) not in sys.path:
        sys.path.insert(0, str(_autonomy))


def main() -> int:
    # Fail-soft by design: an unevaluated utilization check allows the call.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            return 0
        import capability_evidence as brain

        decision = brain.pretool_decision(payload)
        if decision is None:
            return 0
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": decision[0],
                        "permissionDecisionReason": decision[1],
                    }
                }
            )
        )
    except Exception as exc:  # noqa: BLE001
        print(
            f"capability utilization check: not evaluated ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
