"""Reporting windows.

``today``/``7d``/``30d`` are anchored to the daily brief's 05:00 America/New_York
cutoff. ``1h`` is the last closed UTC hour: the hourly operational observation
window, which a fixed daily cutoff cannot provide.

Source timestamps stay UTC; the window carries its timezone label so a reader
can reconcile it with the brief (``docs/12-12-26/02-daily-executive-intelligence-brief.md``
states its window as 05:00 EST to 05:00 EST).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

BRIEF_TZ = "America/New_York"
BRIEF_CUTOFF = time(5, 0)
KINDS = {"today": 1, "7d": 7, "30d": 30}
HOURLY = "1h"
ALL_KINDS = (HOURLY, *KINDS)
BRIEF_ANCHOR = "05:00 America/New_York (daily brief cutoff)"
HOURLY_ANCHOR = "top of the hour UTC (last closed hour)"


@dataclass(frozen=True)
class Window:
    kind: str
    start: datetime
    end: datetime
    tz_label: str = BRIEF_TZ
    anchor: str = BRIEF_ANCHOR

    def contains(self, stamp: str | None) -> bool:
        moment = parse_utc(stamp)
        return moment is not None and self.start <= moment < self.end

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "start_utc": iso(self.start),
            "end_utc": iso(self.end),
            "tz_label": self.tz_label,
            "anchor": self.anchor,
        }


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(stamp: str | None) -> datetime | None:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def make_window(kind: str, now: datetime | None = None) -> Window:
    """Return the most recent closed-at-``now`` window ending at the last cutoff.

    ``today`` is the 24 hours that end at the latest 05:00 New York cutoff not
    after ``now`` (the window the morning brief reports). ``7d``/``30d`` end at
    the same cutoff.
    """
    if kind == HOURLY:
        end = (now or datetime.now(UTC)).astimezone(UTC).replace(minute=0, second=0, microsecond=0)
        return Window(kind, end - timedelta(hours=1), end, tz_label="UTC", anchor=HOURLY_ANCHOR)
    if kind not in KINDS:
        raise ValueError(f"window must be one of {sorted(ALL_KINDS)}")
    tz = ZoneInfo(BRIEF_TZ)
    local_now = (now or datetime.now(UTC)).astimezone(tz)
    end_local = datetime.combine(local_now.date(), BRIEF_CUTOFF, tzinfo=tz)
    if end_local > local_now:
        end_local -= timedelta(days=1)
    start_local = datetime.combine(
        (end_local - timedelta(days=KINDS[kind])).date(), BRIEF_CUTOFF, tzinfo=tz
    )
    return Window(kind, start_local.astimezone(UTC), end_local.astimezone(UTC))


def split(
    start: datetime, end: datetime
) -> tuple[tuple[datetime, datetime], tuple[datetime, datetime]]:
    middle = start + (end - start) / 2
    return (start, middle), (middle, end)
