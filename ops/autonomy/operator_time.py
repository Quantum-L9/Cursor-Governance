"""Operator-facing time: every timestamp a CTO shows the operator is America/New_York.

CTO protocol rule A2 (governance/cto-mode/MODE.yaml ``operating_protocol.operator_reporting.
time``). Status lines, reports, end-session briefs and wakeup notices
render time in America/New_York, labelled ``EST`` or, under daylight saving time,
``EDT``. UTC never appears in operator-facing text. Machine records and receipts keep
UTC internally. This module is only the rendering boundary between the two.

A naive datetime has no known instant, so it is refused rather than guessed. An ISO-8601
string must carry an offset or ``Z`` for the same reason.
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

OPERATOR_ZONE = ZoneInfo("America/New_York")
#: The only labels operator-facing text may carry.
OPERATOR_LABELS = frozenset({"EST", "EDT"})
OPERATOR_FORMAT = "%Y-%m-%d %H:%M"


def to_operator(moment: datetime | str) -> datetime:
    """The same instant in America/New_York. Refuses a moment with no known offset."""
    if isinstance(moment, str):
        moment = datetime.fromisoformat(moment.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("operator time needs an aware datetime; a naive one names no instant")
    return moment.astimezone(OPERATOR_ZONE)


def format_operator_time(moment: datetime | str) -> str:
    """``YYYY-MM-DD HH:MM EST`` or ``… EDT``: the one operator-facing timestamp form."""
    local = to_operator(moment)
    label = local.strftime("%Z")
    if label not in OPERATOR_LABELS:  # pragma: no cover - tzdata guarantees EST/EDT
        raise ValueError(f"unexpected America/New_York label {label!r}")
    return f"{local.strftime(OPERATOR_FORMAT)} {label}"


def operator_now() -> str:
    """The current time, rendered for the operator."""
    return format_operator_time(datetime.now(UTC))


# Qualification run; removed before this merges (see #2410).
