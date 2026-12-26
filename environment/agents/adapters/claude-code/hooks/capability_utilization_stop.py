#!/usr/bin/env python3
"""Stop observer: record the turn's capability use; check a plain-text ask against it.

L9-SCU-OPERATIONAL-CONSUMPTION-01. Thin adapter over
``ops/autonomy/capability_evidence.py`` ``stop_decision``.

Every Stop it records, once each, the vault and Topology calls the session made and
what each one returned (``capability_invocation`` in ``~/.claude/l9/skill-usage.jsonl``).
It then reads the agent's closing text: a request for a declared credential, or a
claim that the vault or Topology is unavailable, with no such call in the session is
recorded as an unmet obligation.

It blocks the stop once per obligation and at most twice a session, with the exact
command to run. It does not block on a stop that follows a publication, where the
post-publish handoff hook blocks. ``L9_CAPABILITY_STOP_ENFORCE=0`` turns the block
off and leaves the recording. Witnessed on the host 2026-12-26 (Claude Code 2.1.358):
docs/campaigns/L9-SCU-OPERATIONAL-CONSUMPTION-01/EVIDENCE.md.

An observer: it exits 0 always, skips subagents and Program Execution workers, and
a missing or broken brain never holds a session's stop.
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
    # Fail-soft by design: an observer never blocks a stop on its own fault.
    # nosemgrep: l9.baseline.python.broad-except
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            return 0
        import capability_evidence as brain

        decision = brain.stop_decision(payload)
        if decision is not None:
            print(json.dumps(decision))
    except Exception as exc:  # noqa: BLE001
        print(
            f"capability utilization stop: not evaluated ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
