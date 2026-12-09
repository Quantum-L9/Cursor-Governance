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


# --- real host records (CTO DIRECTIVE M-FR01-017) -------------------------------------------------
# Four rows copied unedited from the list_sessions response this lane's session received on
# 2026-12-09 (account sessions, page 1), in the host's own "ccr" wrapper. Nothing is
# re-spelled: the classifier must read them as the host sends them.
REAL_HOST_PAGE = "".join(
    (
        '\n{"ccr":{"data":[\n{"id":"session_0144YsS1fgjvynCncDeGZmR4","title":"auditor ',
        '— waiting for heads","session_status":"SESSION_STATUS_ARCHIVED","created_at"',
        ':"2026-12-02T22:19:00.910816Z","updated_at":"2026-12-02T22:19:00.930811Z","o',
        'rigin":"claude_code_mcp_seed","tags":["campaign:gov-swarm-friction-2026-12-0',
        '2","cto:session_0144YsS5RDi2yzQyLCEq5msc","lane:auditor"],"unread":true,"env',
        'ironment_kind":"anthropic_cloud","parent_session_id":"session_0144YsS5RDi2yz',
        'QyLCEq5msc","status_bucket":"SESSION_STATUS_BUCKET_COMPLETED"},\n{"id":"sessi',
        'on_0144YsS2abgvy16gKBQHuGFw","title":"command-centers-tighten — launching","',
        'session_status":"SESSION_STATUS_IDLE","created_at":"2026-12-02T22:08:02.5275',
        '68Z","updated_at":"2026-12-03T03:52:29.535268Z","origin":"claude_code_mcp_se',
        'ed","tags":["campaign:ib-odoo-nightly-runtime-fix-2026-12-02","cto:session_0',
        '144YsS1MS9XSVdPjSi11pAS","lane:command-centers-tighten"],"unread":true,"envi',
        'ronment_kind":"anthropic_cloud","parent_session_id":"session_0144YsS1MS9XSVd',
        'PjSi11pAS","status_bucket":"SESSION_STATUS_BUCKET_FAILED"},\n{"id":"session_0',
        '144YsS46vrUWiC4pvyampAd","title":"builder FINDINGS-STATE","session_status":"',
        'SESSION_STATUS_IDLE","created_at":"2026-12-08T23:50:46.423133Z","updated_at"',
        ':"2026-12-09T00:06:46.836085Z","origin":"claude_code_mcp_seed","tags":["cto:',
        'session_0144YsRzwidan5yND3hXgRHp"],"unread":true,"environment_kind":"anthrop',
        'ic_cloud","parent_session_id":"session_0144YsRzwidan5yND3hXgRHp","status_buc',
        'ket":"SESSION_STATUS_BUCKET_REVIEW_READY"},\n{"id":"session_0144YsS5SY5cZHThM',
        '6f6RoD2","title":"builder SWARM-LAUNCH","session_status":"SESSION_STATUS_RUN',
        'NING","created_at":"2026-12-08T23:50:30.473433Z","updated_at":"2026-12-09T00',
        ':04:10.436252Z","origin":"claude_code_mcp_seed","tags":["cto:session_0144YsR',
        'zwidan5yND3hXgRHp"],"task_summary":"writing killed-hook watchdog in main() f',
        'or #1726","unread":true,"environment_kind":"anthropic_cloud","parent_session',
        '_id":"session_0144YsRzwidan5yND3hXgRHp","status_bucket":"SESSION_STATUS_BUCK',
        'ET_WORKING"}\n],"has_more":true,"first_id":"session_0144YsS1KKQCQtD866FhZBFk"',
        ',"last_id":"session_0144YsS2cQapFg83QPXFgVKa"}}\n',
    )
)
REAL_POOL = [
    {"session": "session_0144YsS1fgjvynCncDeGZmR4", "lane": "auditor", "state": "assigned"},
    {"session": "session_0144YsS2abgvy16gKBQHuGFw", "lane": "cct", "state": "working"},
    {"session": "session_0144YsS46vrUWiC4pvyampAd", "lane": "FINDINGS-STATE", "state": "working"},
    {"session": "session_0144YsS5SY5cZHThM6f6RoD2", "lane": "SWARM-LAUNCH", "state": "working"},
]


def test_real_host_records_are_classified_as_the_host_sends_them() -> None:
    import importlib.util as util
    import json
    from datetime import datetime

    spec = util.spec_from_file_location(
        "_never_started_real_cto_campaign", ROOT / "ops" / "autonomy" / "cto_campaign.py"
    )
    assert spec and spec.loader
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    now = datetime.fromisoformat("2026-12-09T00:30:00+00:00")
    lines = module.stalled_children(json.loads(REAL_HOST_PAGE), REAL_POOL, now=now)
    # Created at 22:19:00.910816, last moved 20 ms later, no summary: never started.
    assert any(
        line.startswith("NEVER-STARTED session_0144YsS1fgjvynCncDeGZmR4 (lane auditor)")
        for line in lines
    ), lines
    # SESSION_STATUS_BUCKET_FAILED is a failed child.
    assert "STALLED session_0144YsS2abgvy16gKBQHuGFw failed (lane cct); wake it" in lines
    # SESSION_STATUS_IDLE with open pool work is stalled; it did start (16 min of activity).
    assert any(
        line.startswith("STALLED session_0144YsS46vrUWiC4pvyampAd idle with open work")
        for line in lines
    ), lines
    # A running child with a task summary is neither.
    assert not any("session_0144YsS5SY5cZHThM6f6RoD2" in line for line in lines), lines
    assert len(lines) == 3, lines
