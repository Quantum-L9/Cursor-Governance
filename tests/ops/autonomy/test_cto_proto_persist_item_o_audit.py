"""Auditor test for PROTO-PERSIST item o (#1681): audit_relay follows the wake pulse.

The CTO's item-o spec: a CTO wakes on an hourly floor plus a re-armed send_later pulse
(about 20 minutes, 7 while any head awaits audit), and ``audit_relay`` is aligned to that
cadence. The CTO answered the alignment question with [M-81]/[M-126]: the approved
RELAY-DUE cadence is 7 minutes, the pulse while any head awaits audit, so
``operating_protocol.audit_relay.relay_due_after_min`` is pinned at 7 (it shipped at 60,
reporting an unpicked head RELAY-DUE only after several pulses). The shipped-value pin in
``tests/ops/autonomy/test_cto_relay_due.py`` lines 192-197 is builder-written, outside
the AUDITOR-SECTION at lines 201-220.
"""

from __future__ import annotations

from pathlib import Path

import yaml

MODE = Path(__file__).resolve().parents[3] / "governance" / "cto-mode" / "MODE.yaml"


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1681, CTO [M-81]/[M-126])
#: The approved item-o pulse while any head awaits audit ([M-81]).
AWAITING_AUDIT_PULSE_MIN = 7


def test_audit_relay_due_is_the_awaiting_audit_pulse() -> None:
    mode = yaml.safe_load(MODE.read_text(encoding="utf-8"))
    relay_due = mode["operating_protocol"]["audit_relay"]["relay_due_after_min"]
    assert relay_due == AWAITING_AUDIT_PULSE_MIN, (
        f"audit_relay.relay_due_after_min is {relay_due}: the approved RELAY-DUE cadence "
        f"is the {AWAITING_AUDIT_PULSE_MIN}-min pulse while any head awaits audit ([M-81])"
    )


# AUDITOR-SECTION-END
