"""Hourly operational window, named scope and refresh serialisation (development plan §2, §4.1)."""

from __future__ import annotations

import fcntl
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ops.command_center import collect, fleet
from ops.command_center import snapshot as store
from ops.command_center.window import iso, make_window
from tests.ops.command_center.test_cc_snapshot_store import fake_github

NOW = datetime(2026, 12, 16, 12, 20, tzinfo=UTC)
REGISTRY = """
repositories:
  - {id: cursor-governance, lifecycle: current,
     coordinate: {provider: github, organization: Quantum-L9, repository: Cursor-Governance}}
  - {id: l9-state, lifecycle: current,
     coordinate: {provider: github, organization: Quantum-L9, repository: l9-state}}
  - {id: l9-harness, lifecycle: retired,
     coordinate: {provider: github, organization: Quantum-L9, repository: l9-harness}}
"""


def reader(_owner: str, _path: str) -> Any:
    return SimpleNamespace(text=REGISTRY, sha="c" * 40, transport="test")


def hourly(root: Path, now: datetime, fail: bool = False) -> dict[str, Any]:
    return collect.refresh(
        "1h",
        repos=["o/r"],
        job_budget=5,
        fetch=fake_github(fail),
        now=now,
        root=root,
        log=lambda _line: None,
    )


def test_hourly_window_is_the_last_closed_utc_hour() -> None:
    window = make_window("1h", NOW)
    assert (iso(window.start), iso(window.end)) == ("2026-12-16T11:00:00Z", "2026-12-16T12:00:00Z")
    assert window.to_dict()["tz_label"] == "UTC"
    # The daily window keeps its brief cutoff: hourly collection did not move it.
    assert make_window("today", NOW).to_dict()["anchor"].startswith("05:00 America/New_York")


def test_hourly_refresh_publishes_its_own_pointer_and_leaves_daily_alone(tmp_path: Path) -> None:
    daily = collect.refresh(
        "today",
        repos=["o/r"],
        job_budget=5,
        fetch=fake_github(),
        now=NOW,
        root=tmp_path,
        log=lambda _line: None,
    )
    snap = hourly(tmp_path, NOW)
    assert snap["window"]["kind"] == "1h"
    assert store.load_current("1h", tmp_path)["digest"] == snap["digest"]
    assert store.load_current("today", tmp_path)["digest"] == daily["digest"]
    assert snap["collection"]["requests"] <= snap["collection"]["request_budget"]


def test_hourly_freshness_allows_one_refresh_interval_then_goes_stale(tmp_path: Path) -> None:
    snap = hourly(tmp_path, NOW)
    assert store.freshness(snap, tmp_path, now=NOW + timedelta(minutes=45))["stale"] is False
    late = store.freshness(snap, tmp_path, now=NOW + timedelta(hours=2))
    assert late["stale"] is True
    assert any(r.startswith("window superseded") for r in late["reasons"])


def test_failed_hourly_refresh_keeps_last_good_and_reports_it(tmp_path: Path) -> None:
    good = hourly(tmp_path, NOW)
    with pytest.raises(Exception, match="network down|readable"):
        hourly(tmp_path, NOW + timedelta(hours=1), fail=True)
    kept = store.load_current("1h", tmp_path)
    assert kept["digest"] == good["digest"]
    fresh = store.freshness(kept, tmp_path, now=NOW + timedelta(hours=1, minutes=1))
    assert fresh["stale"] is True and any("refresh failed" in r for r in fresh["reasons"])


def test_hourly_comparison_is_against_the_preceding_hourly_snapshot(tmp_path: Path) -> None:
    first = hourly(tmp_path, NOW)
    second = hourly(tmp_path, NOW + timedelta(hours=1))
    previous = second["comparison"]["previous_hour"]
    assert previous["state"] == "available" and previous["digest"] == first["digest"]
    assert second["comparison"]["previous_day"]["state"] == "unavailable"
    assert set(first["comparison"]) == {"previous_hour", "previous_day"}


def test_hourly_snapshots_are_pruned_after_48_hours_but_daily_are_kept(tmp_path: Path) -> None:
    old = NOW - timedelta(hours=60)
    collect.refresh(
        "today",
        repos=["o/r"],
        job_budget=5,
        fetch=fake_github(),
        now=old,
        root=tmp_path,
        log=lambda _line: None,
    )
    hourly(tmp_path, old)
    hourly(tmp_path, NOW)
    names = [p.name for p in (tmp_path / "snapshots").glob("*.json")]
    assert sum("-1h-" in n for n in names) == 1
    assert sum("-today-" in n for n in names) == 1


def test_overlapping_refresh_is_refused_without_marking_a_failure(tmp_path: Path) -> None:
    good = hourly(tmp_path, NOW)
    with (tmp_path / "refresh.lock").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        with pytest.raises(collect.RefreshBusy):
            hourly(tmp_path, NOW + timedelta(minutes=5))
    status = json.loads((tmp_path / "refresh-status.json").read_text())["1h"]
    assert status["outcome"] == "published" and status["digest"] == good["digest"]


def test_priority_scope_resolves_ids_and_lists_unknown_ones() -> None:
    scope = fleet.load_scope("priority", "2026-12-16T12:00:00Z", reader=reader)
    assert scope["kind"] == "operator_selected" and scope["scope_name"] == "priority"
    assert scope["in_scope"] == ["Quantum-L9/Cursor-Governance", "Quantum-L9/l9-state"]
    assert "l9-harness" in scope["unresolved_ids"] and "dot-github" in scope["unresolved_ids"]


def test_scope_name_cannot_escape_the_scopes_directory() -> None:
    with pytest.raises(ValueError, match="invalid scope name"):
        fleet.load_scope("../../outside/scope", "2026-12-16T12:00:00Z", reader=reader)


def test_unreadable_registry_never_invents_a_scope() -> None:
    def broken(_owner: str, _path: str) -> Any:
        raise OSError("offline")

    scope = fleet.load_scope("priority", "2026-12-16T12:00:00Z", reader=broken)
    assert scope["state"] == "unavailable" and scope["in_scope"] == []
