"""Auditor criteria for RELAY-DUE with two auditors (PR #2498).

Finding AUD-RELAY-1: a pull request keeps the auditor that audited it, so the check-in may name
another one only when it knows that auditor is gone, or knows there was none. Two unknowns are
read as knowledge: comments that could not be read, and a session list whose host says there are
more pages. In both, the head is handed to an auditor that may be the wrong one.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

AUTONOMY = Path(__file__).resolve().parents[3] / "ops" / "autonomy"
PR, HEAD = "o/r#7", "a" * 40
OTHER, EARLIER = "session_auditorA", "session_auditorB"
NOW = datetime(2030, 1, 1, 12, tzinfo=UTC)


@pytest.fixture(scope="module")
def campaign() -> ModuleType:
    if str(AUTONOMY) not in sys.path:
        sys.path.insert(0, str(AUTONOMY))
    name = "cto_campaign_relay_audit"
    spec = importlib.util.spec_from_file_location(name, AUTONOMY / "cto_campaign.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _idle(session: str) -> dict[str, Any]:
    return {
        "id": session,
        "session_status": "SESSION_STATUS_IDLE",
        "status_bucket": "SESSION_STATUS_BUCKET_COMPLETED",
        "connection_status": "connected",
        "tags": ["role:auditor"],
    }


def _due(campaign: ModuleType, dump: Any, known: list[str] | None) -> tuple[list[str], list[str]]:
    """(lines, auditors the head is to be sent to) for one head past the threshold."""
    since = (NOW - timedelta(hours=1)).isoformat()
    pending = [{"pr": PR, "head": HEAD, "since": since}]
    lines, entries = campaign.relay_due(pending, dump, [], 10, NOW, earlier={PR: known})
    return lines, [e["auditor"] for e in entries if "auditor_state" not in e and e.get("auditor")]


def test_an_unread_history_hands_the_head_to_nobody(campaign: ModuleType) -> None:
    lines, sent = _due(campaign, {"data": [_idle(OTHER), _idle(EARLIER)]}, None)
    assert lines, "the unknown must be said, not hidden"
    assert sent == [] and not any("re-send" in line for line in lines), lines


@pytest.mark.parametrize("wrapped", [False, True], ids=["page", "host-response"])
def test_an_auditor_missing_from_an_incomplete_list_is_not_gone(
    campaign: ModuleType, wrapped: bool
) -> None:
    page: dict[str, Any] = {"data": [_idle(OTHER)], "has_more": True}
    lines, sent = _due(campaign, {"ccr": page} if wrapped else page, [EARLIER])
    assert lines, "the unknown must be said, not hidden"
    assert sent == [] and not any("re-send" in line for line in lines), lines


@pytest.mark.parametrize("extra", [{}, {"has_more": False}], ids=["unsaid", "complete"])
def test_an_auditor_missing_from_a_complete_list_is_replaced(
    campaign: ModuleType, extra: dict[str, bool]
) -> None:
    _lines, sent = _due(campaign, {"data": [_idle(OTHER)], **extra}, [EARLIER])
    assert sent == [OTHER]


def test_an_incomplete_list_that_shows_the_earlier_auditor_is_enough(campaign: ModuleType) -> None:
    page = {"data": [_idle(OTHER), _idle(EARLIER)], "has_more": True}
    assert _due(campaign, page, [EARLIER])[1] == [EARLIER]


def test_a_pull_request_nobody_audited_still_goes_to_an_idle_auditor(campaign: ModuleType) -> None:
    assert _due(campaign, {"data": [_idle(OTHER), _idle(EARLIER)]}, [])[1] == [OTHER]
