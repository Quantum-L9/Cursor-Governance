"""FACTORY-RELIABILITY-01 SWARM-LAUNCH (stacked on #1726): liveness reads real host rows.

Spec: docs/campaigns/FACTORY-RELIABILITY-01/lanes/SWARM-LAUNCH.md (Added scope, liveness rows).
``cto_campaign.stalled_children`` reports a child created and never started, and reads the
host's own spellings of failed and idle.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# --- (5) liveness reads the host's real list_sessions rows ------------------------------------
# Shapes observed on 2026-12-09 from list_sessions(mine): the host wraps the page in "ccr",
# spells states SESSION_STATUS_BUCKET_* / SESSION_STATUS_*, and reports the run state in
# "session_status". A child created and never started has updated_at within moments of
# created_at and no task_summary or post_turn_summary.

_POOL = [
    {"session": "session_ns", "lane": "L-NS", "state": "assigned"},
    {"session": "session_fail", "lane": "L-F", "state": "working"},
    {"session": "session_idle", "lane": "L-I", "state": "working"},
    {"session": "session_live", "lane": "L-L", "state": "working"},
    {"session": "session_fresh", "lane": "L-FR", "state": "assigned"},
]
_NOW = "2026-12-09T00:30:00Z"


def _row(session: str, status: str, bucket: str, created: str, updated: str, **extra) -> dict:
    return {
        "id": session,
        "session_status": f"SESSION_STATUS_{status}",
        "status_bucket": f"SESSION_STATUS_BUCKET_{bucket}",
        "created_at": created,
        "updated_at": updated,
        **extra,
    }


def _host_dump() -> dict:
    return {
        "ccr": {
            "data": [
                _row(
                    "session_ns",
                    "IDLE",
                    "COMPLETED",
                    "2026-12-09T00:00:00.910816Z",
                    "2026-12-09T00:00:00.930811Z",
                ),
                _row(
                    "session_fail",
                    "IDLE",
                    "FAILED",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:20:00Z",
                    task_summary="ran",
                ),
                _row(
                    "session_idle",
                    "IDLE",
                    "REVIEW_READY",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:20:00Z",
                    task_summary="ran",
                ),
                _row(
                    "session_live",
                    "RUNNING",
                    "WORKING",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:29:00Z",
                    task_summary="working",
                ),
                _row(
                    "session_fresh",
                    "RUNNING",
                    "WORKING",
                    "2026-12-09T00:29:00Z",
                    "2026-12-09T00:29:00Z",
                ),
            ],
            "has_more": False,
        }
    }


def _liveness() -> list[str]:
    import importlib.util as util

    spec = util.spec_from_file_location(
        "_swarm_launch_cto_campaign", ROOT / "ops" / "autonomy" / "cto_campaign.py"
    )
    assert spec and spec.loader
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from datetime import datetime

    now = datetime.fromisoformat(_NOW.replace("Z", "+00:00"))
    return module.stalled_children(_host_dump(), _POOL, now=now)


def test_a_child_created_and_never_started_is_reported() -> None:
    lines = _liveness()
    assert any(line.startswith("NEVER-STARTED session_ns (lane L-NS)") for line in lines), lines


def test_a_just_created_child_is_not_yet_never_started() -> None:
    assert not any("session_fresh" in line for line in _liveness())


def test_host_spelled_failed_and_idle_states_are_stalled() -> None:
    lines = _liveness()
    assert "STALLED session_fail failed (lane L-F); wake it" in lines, lines
    assert any(line.startswith("STALLED session_idle idle with open work") for line in lines)
    assert not any("session_live" in line for line in lines)
