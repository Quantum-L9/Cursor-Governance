"""The Slack result notification is fail-soft and never silent (CICV-D1)."""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
import structlog

TOOLS = Path(__file__).resolve().parents[3] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from l9_agent_ui_control import runner  # noqa: E402

TASK = {"task_id": "t-1"}
RESULT = {"status": "completed"}


def _notify_failures(logs: list[dict[str, object]]) -> list[dict[str, object]]:
    return [entry for entry in logs if entry["event"] == "agent_ui_control.notify_failed"]


def test_an_absent_slack_client_sends_nothing_and_logs_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "api", None)  # import of api.* raises ImportError
    with structlog.testing.capture_logs() as logs:
        runner._soft_post_result("C1", TASK, RESULT)
    assert _notify_failures(logs) == []


def test_a_notification_fault_is_logged_and_does_not_raise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = types.ModuleType("api")
    client = types.ModuleType("api.slack_client")

    async def post_result_async(*args: object) -> None:
        return None

    client.post_result_async = post_result_async  # type: ignore[attr-defined]
    api.slack_client = client  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "api", api)
    monkeypatch.setitem(sys.modules, "api.slack_client", client)

    def no_loop() -> None:
        raise RuntimeError("no current event loop")

    monkeypatch.setattr(runner.asyncio, "get_event_loop", no_loop)
    with structlog.testing.capture_logs() as logs:
        runner._soft_post_result("C1", TASK, RESULT)
    failures = _notify_failures(logs)
    assert len(failures) == 1
    assert failures[0]["log_level"] == "warning"
    assert failures[0]["task_id"] == "t-1"
    assert failures[0]["error_type"] == "RuntimeError"
