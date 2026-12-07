"""CP-2: operator-facing CTO timestamps are America/New_York, labelled EST or EDT."""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import operator_time  # noqa: E402

SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2} (EST|EDT)$")


def test_winter_instant_renders_est() -> None:
    assert operator_time.format_operator_time(datetime(2026, 12, 6, 17, 1, tzinfo=UTC)) == (
        "2026-12-06 12:01 EST"
    )


def test_summer_instant_renders_edt() -> None:
    assert operator_time.format_operator_time("2026-07-01T16:30:00Z") == "2026-07-01 12:30 EDT"


def test_dst_boundary_changes_label() -> None:
    # 2026-03-08 07:00Z is 02:00 EST -> clocks jump to 03:00 EDT.
    before = operator_time.format_operator_time("2026-03-08T06:59:00+00:00")
    after = operator_time.format_operator_time("2026-03-08T07:00:00+00:00")
    assert before == "2026-03-08 01:59 EST"
    assert after == "2026-03-08 03:00 EDT"


def test_output_never_names_utc() -> None:
    for raw in ("2026-01-15T00:00:00Z", "2026-08-15T23:59:00Z", "2026-11-01T06:30:00Z"):
        text = operator_time.format_operator_time(raw)
        assert SHAPE.match(text), text
        assert "UTC" not in text and "Z" not in text and "+00:00" not in text


def test_now_has_operator_shape() -> None:
    assert SHAPE.match(operator_time.operator_now())


@pytest.mark.parametrize("naive", [datetime(2026, 12, 6, 12, 0), "2026-12-06T12:00:00"])
def test_naive_moment_is_refused(naive: object) -> None:
    with pytest.raises(ValueError):
        operator_time.format_operator_time(naive)  # type: ignore[arg-type]
