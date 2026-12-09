"""A ready line is void when the live head differs: tick emits READY_HEAD_MISMATCH.

Lane PROTO-SWARM (campaign FACTORY-RELIABILITY-01), item 4. A child's
``CTO-STATUS: ready-to-merge <pr> <head sha>`` binds that head only. When the PR's live
head has moved since, the line no longer stands, and every tick that reads the child's
events says so, so a master never drains READY on a stale line. A head that could not
be read is named (READY_HEAD_UNKNOWN), never taken as a match.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH = _fx.GH
SHA_A = _fx.SHA_A
SHA_B = _fx.SHA_B

T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def _open_campaign(ws: Path, gh: Any, pr: int, head: str) -> None:
    _fx._init(ws)
    gh.open(pr, head=head)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s", "--pr", str(pr)) == 0


def _events(*texts: str) -> dict[str, Any]:
    return {
        "session_builder01": {
            "data": [
                {"created_at": f"2026-12-08T09:{50 + i:02d}:00Z", "text": text}
                for i, text in enumerate(texts)
            ]
        }
    }


def _tick(ws: Path, events: Any) -> dict[str, Any]:
    return cto_campaign.tick(ws, events=events, now=T0)


def _mismatch(result: dict[str, Any]) -> list[str]:
    return [line for line in result["liveness"] if line.startswith("READY_HEAD_")]


def test_a_ready_line_for_a_moved_head_is_void(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}"))
    lines = _mismatch(result)
    assert len(lines) == 1, result["liveness"]
    assert lines[0].startswith(f"READY_HEAD_MISMATCH {GH}#7 ready@{SHA_A[:12]} live@{SHA_B[:12]}")


def test_a_ready_line_at_the_live_head_stands(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_A)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A[:8]}"))
    assert _mismatch(result) == []


def test_a_bare_pr_number_resolves_to_the_campaign_pr(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(ws, _events(f"CTO-STATUS: ready-to-merge #7 {SHA_A[:7]}"))
    assert [line.split()[0:2] for line in _mismatch(result)] == [
        ["READY_HEAD_MISMATCH", f"{GH}#7"]
    ]


def test_only_the_latest_ready_line_for_a_pr_is_judged(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_B)
    result = _tick(
        ws,
        _events(
            f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}",
            f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_B}",
        ),
    )
    assert _mismatch(result) == []


def test_an_unreadable_live_head_is_named_not_matched(ws: Path, gh: Any) -> None:
    _open_campaign(ws, gh, 7, SHA_A)
    result = cto_campaign.tick(
        ws,
        events=_events(f"CTO-STATUS: ready-to-merge {GH}#7 {SHA_A}"),
        now=T0,
        observer=lambda repo, pr: {"key": f"{repo}#{pr}", "state": "unknown", "error": "x"},
    )
    lines = _mismatch(result)
    assert len(lines) == 1 and lines[0].startswith(f"READY_HEAD_UNKNOWN {GH}#7"), lines
