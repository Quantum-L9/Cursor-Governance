"""Auditor test for PROTO-PERSIST item m (#1670): a same-turn action is never VERDICT_UNACTED.

The directive is "after every audit verdict, act in the same turn". The tick dates a verdict
by the first tick that saw it (``verdict_since``), not by when it was posted, and counts only
sends after that moment. A CTO that obeys the rule acts before the next check-in observes the
verdict, so its action predates ``verdict_since`` and the verdict is reported unacted.

Sequence below: no verdict at the T0 tick; the auditor posts PASS at T0+1 (its CTO-STATUS line
is in the events dump); the CTO sends the PR to merge at T0+2, in the same turn; the T0+5 tick
first sees the verdict; one cadence later the tick must stay quiet.

It reuses the lane suite's fixtures by loading its module.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import timedelta
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "_cto_verdict_acted_lane_for_audit", Path(__file__).with_name("test_cto_verdict_acted.py")
)
assert _spec and _spec.loader
_LANE = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _LANE
_spec.loader.exec_module(_LANE)

ws = _LANE.ws
gh = _LANE.gh


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1670 @4725617c)
def test_audit_a_same_turn_action_before_the_tick_saw_the_verdict_is_not_unacted(ws, gh) -> None:
    t0, gh_repo = _LANE.T0, _LANE.GH
    _LANE._open_campaign(ws, gh)
    assert _LANE._tick(ws, t0, _LANE._reader("MISSING"))["verdict_unacted"] == []
    posted = t0 + timedelta(minutes=1)
    events = _LANE._events(
        ("auditor", posted, f"CTO-STATUS: audited {gh_repo}#7 {_LANE.HEAD} PASS")
    )
    _LANE._sends(
        ws, _LANE._send("R1", "master", "READY", posted + timedelta(minutes=1), pr=f"{gh_repo}#7")
    )
    seen = t0 + timedelta(minutes=5)
    assert _LANE._tick(ws, seen, _LANE._reader("PASS"), events=events)["verdict_unacted"] == []
    later = seen + timedelta(minutes=_LANE.CADENCE)
    result = _LANE._tick(ws, later, _LANE._reader("PASS"), events=events)
    assert result["verdict_unacted"] == [], (
        "the CTO sent the PR to merge one minute after the verdict, in the same turn"
    )


# AUDITOR-SECTION-END
