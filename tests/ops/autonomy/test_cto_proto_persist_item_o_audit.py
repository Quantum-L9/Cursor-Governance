"""Auditor test for PROTO-PERSIST item o (#1681): audit_relay follows the wake pulse.

The CTO's item-o spec: a CTO wakes on an hourly floor plus a re-armed send_later pulse
(about 20 minutes, 7 while any head awaits audit), and ``audit_relay`` is aligned to that
cadence. The lane holds (c): ``operating_protocol.audit_relay.relay_due_after_min`` stays 60,
so a head an idle auditor has not picked up is reported RELAY-DUE only after three pulses.
The lane's stated reason (the shipped-value pin sits in an auditor-authored suite) does not
hold: that pin, ``tests/ops/autonomy/test_cto_relay_due.py`` lines 192-197, is builder-written,
outside the AUDITOR-SECTION at lines 201-220.
"""

from __future__ import annotations

from pathlib import Path

import yaml

MODE = Path(__file__).resolve().parents[3] / "governance" / "cto-mode" / "MODE.yaml"
#: The item-o pulse at the check-in cadence ("about every 20 minutes").
PULSE_MIN = 20


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1681 @e95fbd62)
def test_audit_relay_due_is_no_longer_than_the_wake_pulse() -> None:
    mode = yaml.safe_load(MODE.read_text(encoding="utf-8"))
    relay_due = mode["operating_protocol"]["audit_relay"]["relay_due_after_min"]
    assert relay_due <= PULSE_MIN, (
        f"audit_relay.relay_due_after_min is {relay_due}: an unrelayed head waits "
        f"{relay_due} min, longer than the {PULSE_MIN}-min wake pulse item o sets"
    )


# AUDITOR-SECTION-END
