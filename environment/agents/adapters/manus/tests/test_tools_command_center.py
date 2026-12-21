"""command_center_status / command_center_read: one verified snapshot, read-only, bounded.

The handlers are exercised directly and through the real HTTP transport with bearer
authentication and session binding, against a snapshot the collector itself published.
"""

from __future__ import annotations

import http.client
import importlib.util
import json
import secrets
import sys
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from tools.base import RuntimeContext, ToolInputError

from tools import build_registry, command_center

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
if str(REPOSITORY) not in sys.path:
    sys.path.insert(0, str(REPOSITORY))

from ops.command_center import collect, export_brief  # noqa: E402
from ops.command_center import server as dashboard  # noqa: E402
from ops.command_center import snapshot as store  # noqa: E402
from ops.command_center.github_source import Response  # noqa: E402

#: A fresh bearer per test run: no credential-shaped literal lives in the tree.
BEARER = secrets.token_urlsafe(24)


def _fetch(path: str, _headers: dict[str, str]) -> Response:
    routes: dict[str, Any] = {
        "rate_limit": {"resources": {"core": {"limit": 5000, "remaining": 4999, "reset": 1}}},
        "repos/o/r": {"default_branch": "main", "full_name": "o/r", "html_url": "https://x/o/r"},
        "repos/o/r/pulls": [
            {
                "number": 7,
                "state": "open",
                "created_at": "2026-12-16T11:30:00Z",
                "html_url": "https://github.com/o/r/pull/7",
            }
        ],
        "repos/o/r/commits": [],
        "repos/o/r/releases": [],
        "repos/o/r/actions/runs": {"workflow_runs": [], "total_count": 0},
    }
    base = path.split("?")[0]
    if base in routes:
        return Response(200, routes[base], {})
    return Response(403, {"message": "Resource not accessible by integration"}, {})


def _refresh(root: Path, window: str = "1h", now: datetime | None = None) -> dict[str, Any]:
    return collect.refresh(
        window,
        repos=["o/r"],
        job_budget=5,
        fetch=_fetch,
        now=now or datetime.now(UTC),
        root=root,
        log=lambda _line: None,
    )


@pytest.fixture
def state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "command-center"
    monkeypatch.setenv("L9_COMMAND_CENTER_STATE", str(root))
    return root


@pytest.fixture
def context() -> RuntimeContext:
    return RuntimeContext(REPOSITORY)


# --- handlers -----------------------------------------------------------------------------


def test_both_tools_are_registered_read_only(context: RuntimeContext) -> None:
    registry = build_registry(context)
    for name in ("command_center_status", "command_center_read"):
        assert registry[name].read_only is True
        assert registry[name].input_schema["additionalProperties"] is False


def test_no_snapshot_is_unknown_not_healthy(state: Path, context: RuntimeContext) -> None:
    status = command_center.handle_status(context, {})
    assert status["available"] is False and "unknown, not healthy" in status["reason"]
    assert set(status["windows_with_snapshot"].values()) == {False}
    read = command_center.handle_read(context, {"view": "executive"})
    assert read["available"] is False and "observations" not in read


def test_status_reports_identity_freshness_and_coverage(
    state: Path, context: RuntimeContext
) -> None:
    snapshot = _refresh(state)
    status = command_center.handle_status(context, {})
    assert status["digest"] == snapshot["digest"]
    assert status["generated_at"] == snapshot["generated_at"]
    assert status["stale"] is False and status["window"]["kind"] == "1h"
    assert status["scope"]["selected"] == 1 and status["scope"]["collected"] == 1
    assert status["last_refresh"]["outcome"] == "published"
    assert set(status["observation_states_by_view"]) == set(command_center.VIEWS)
    assert status["windows_with_snapshot"] == {
        "1h": True,
        "today": False,
        "7d": False,
        "30d": False,
    }


def test_read_never_recollects_and_keeps_provenance(
    state: Path, context: RuntimeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    snapshot = _refresh(state)

    def forbidden(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("a read tool must not collect")

    monkeypatch.setattr(collect, "refresh", forbidden)
    read = command_center.handle_read(context, {"view": "executive"})
    assert read["digest"] == snapshot["digest"]
    assert command_center.handle_read(context, {"view": "agents"})["truncated"] is False
    for observation in read["observations"]:
        assert {"metric_id", "state", "observed_at", "source_locator"} <= set(observation)
    unavailable = [o for o in read["observations"] if o["state"] == "unavailable"]
    assert unavailable and all(o.get("value") is None and o["reason"] for o in unavailable)


def test_read_filters_by_metric_and_repository(state: Path, context: RuntimeContext) -> None:
    _refresh(state)
    one = command_center.handle_read(
        context, {"view": "executive", "metric": "exec.prs.open_inventory", "repository": "o/r"}
    )
    assert [o["metric_id"] for o in one["observations"]] == ["exec.prs.open_inventory"]
    assert one["observations"][0]["detail"]["by_repository"] == {"o/r": 1}
    assert one["repository_collection"]["pulls"]["outcome"] == "ok"
    assert all("o/r" in link["label"] for link in one["observations"][0]["links"])


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"view": "nope"},
        {"view": "ci", "window": "1y"},
        {"view": "ci", "repository": "../../outside/repo"},
        {"view": "ci", "repository": "o/not-in-scope"},
        {"view": "ci", "metric": "does.not.exist"},
        {"view": "ci", "include_detail": "yes"},
        {"view": "ci", "path": "/outside/file"},
    ],
)
def test_read_rejects_invalid_filters(
    state: Path, context: RuntimeContext, arguments: dict[str, Any]
) -> None:
    _refresh(state)
    with pytest.raises(ToolInputError):
        command_center.handle_read(context, arguments)


def test_status_rejects_unknown_arguments(state: Path, context: RuntimeContext) -> None:
    with pytest.raises(ToolInputError):
        command_center.handle_status(context, {"window": "1h", "recollect": True})


def test_read_is_bounded_and_says_what_it_dropped(
    state: Path, context: RuntimeContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    _refresh(state)
    monkeypatch.setattr(command_center, "RESULT_BUDGET", 2500)
    read = command_center.handle_read(context, {"view": "executive"})
    assert read["truncated"] is True
    assert read["detail_dropped_for"] or read["observations_omitted"]
    assert len(json.dumps(read, indent=2, sort_keys=True)) <= 2500
    full = command_center.handle_read(context, {"view": "executive"})
    assert full["digest"] == read["digest"]


def test_stale_and_failed_refresh_are_reported(state: Path, context: RuntimeContext) -> None:
    old = datetime.now(UTC) - timedelta(hours=5)
    good = _refresh(state, now=old)
    store.record_status("failed", "RuntimeError: network down", "1h", state)
    status = command_center.handle_status(context, {})
    assert status["digest"] == good["digest"] and status["stale"] is True
    reasons = " ".join(status["stale_reasons"])
    assert "window superseded" in reasons and "refresh failed" in reasons
    assert status["last_refresh"]["outcome"] == "failed"
    assert command_center.handle_read(context, {"view": "ci"})["stale"] is True


def test_corrupted_snapshot_is_never_served(state: Path, context: RuntimeContext) -> None:
    _refresh(state)
    pointer = json.loads((state / "current-1h.json").read_text())
    path = state / pointer["snapshot"]
    document = json.loads(path.read_text())
    document["views"]["executive"][0]["value"] = 999_999
    path.write_text(json.dumps(document))
    assert command_center.handle_status(context, {})["available"] is False
    assert command_center.handle_read(context, {"view": "executive"})["available"] is False


def test_tool_module_exposes_no_write_or_collect_path() -> None:
    source = (ADAPTER / "tools" / "command_center.py").read_text(encoding="utf-8")
    for forbidden in ("refresh(", "publish(", "write_text", "subprocess", "context.run", "urllib"):
        assert forbidden not in source


# --- real HTTP transport ------------------------------------------------------------------


def _load_server_module() -> Any:
    spec = importlib.util.spec_from_file_location("manus_mcp_server_cc", ADAPTER / "mcp_server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mcp(state: Path) -> Iterator[tuple[int, Any]]:
    module = _load_server_module()
    server = module.GovernanceMcpHttpServer(
        ("127.0.0.1", 0), module.GovernanceMcpService(REPOSITORY), BEARER
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _post(
    port: int,
    body: Any,
    *,
    token: str | None = BEARER,
    session: str | None = None,
    raw: bytes | None = None,
) -> tuple[int, dict[str, Any], str | None]:
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if session is not None:
        headers["MCP-Session-Id"] = session
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("POST", "/mcp", body=raw or json.dumps(body).encode(), headers=headers)
    response = connection.getresponse()
    text = response.read().decode("utf-8")
    return response.status, (json.loads(text) if text else {}), response.getheader("MCP-Session-Id")


def _rpc(method: str, params: dict[str, Any] | None = None, ident: int = 1) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}}


def _initialize(port: int) -> str:
    status, _body, session = _post(port, _rpc("initialize", {"protocolVersion": "2025-03-26"}))
    assert status == 200 and session
    return session


def _call(port: int, session: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    status, body, _ = _post(
        port, _rpc("tools/call", {"name": name, "arguments": arguments}), session=session
    )
    assert status == 200
    return body["result"]


def test_unauthenticated_requests_get_no_operational_intelligence(
    state: Path, mcp: tuple[int, Any]
) -> None:
    port, _server = mcp
    snapshot = _refresh(state)
    for token in (None, "wrong", ""):
        status, body, session = _post(
            port,
            _rpc("tools/call", {"name": "command_center_status", "arguments": {}}),
            token=token,
        )
        assert status == 401 and session is None
        assert snapshot["digest"] not in json.dumps(body)
    status, _body, _ = _post(port, _rpc("initialize"), token=None)
    assert status == 401


def test_requests_without_a_known_session_are_rejected(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    status, body, _ = _post(port, _rpc("tools/list"))
    assert status == 400 and "MCP-Session-Id" in body["error"]
    status, _body, _ = _post(
        port, _rpc("tools/list"), session="00000000-0000-0000-0000-000000000000"
    )
    assert status == 404
    session = _initialize(port)
    assert _post(port, _rpc("tools/list"), session=session)[0] == 200
    other = _initialize(port)
    assert other != session
    assert _post(port, _rpc("tools/list"), session=other)[0] == 200


def test_sessions_are_bounded(mcp: tuple[int, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    port, server = mcp
    monkeypatch.setattr(sys.modules["manus_mcp_server_cc"], "MAX_SESSIONS", 2)
    first = server.open_session()
    server.open_session()
    server.open_session()
    assert server.known_session(first) is False
    assert _post(port, _rpc("tools/list"), session=first)[0] == 404


def test_malformed_requests_are_rejected(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    session = _initialize(port)
    assert _post(port, None, session=session, raw=b"{not json")[0] == 400
    status, body, _ = _post(port, ["not", "an", "object"], session=session)
    assert status == 200 and body["error"]["code"] == -32600
    result = _call(port, session, "command_center_read", {"view": "bogus"})
    assert result["isError"] is True


def test_two_clients_and_every_surface_see_one_digest(state: Path, mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    snapshot = _refresh(state)
    first, second = _initialize(port), _initialize(port)
    status, listed, _ = _post(port, _rpc("tools/list"), session=first)
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert status == 200 and {"command_center_status", "command_center_read"} <= names
    digests = set()
    for session in (first, second):
        result = _call(port, session, "command_center_status", {})
        assert result.get("isError") is not True
        digests.add(json.loads(result["content"][0]["text"])["digest"])
        read = _call(port, session, "command_center_read", {"view": "infrastructure"})
        digests.add(json.loads(read["content"][0]["text"])["digest"])
    _code, api = dashboard.api_payload("1h")
    exported, fresh = export_brief.load("1h")
    digests |= {api["snapshot"]["digest"], export_brief.export_json(exported, fresh)["digest"]}
    assert digests == {snapshot["digest"]}


def test_existing_tools_still_work_through_the_bound_session(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    session = _initialize(port)
    result = _call(port, session, "governance_list_skills", {})
    assert result.get("isError") is not True
    status, _body, echoed = _post(port, _rpc("notifications/initialized"), session=session)
    assert status == 202 and echoed == session


def test_every_view_fits_the_transport_cap_as_the_transport_serialises_it(
    state: Path, context: RuntimeContext
) -> None:
    """The transport indents the result and cuts it at 16000 characters; never reach the cut."""
    _refresh(state)
    for view in command_center.VIEWS:
        read = command_center.handle_read(context, {"view": view})
        text = json.dumps(read, indent=2, sort_keys=True)
        assert len(text) <= 16_000, view
        json.loads(text)


def test_a_crafted_session_header_is_never_reflected(mcp: tuple[int, Any]) -> None:
    """A response carries only an id this server issued, never the bytes a client sent."""
    port, server = mcp
    for crafted in ("abc\tX-Injected: 1", "not-an-issued-id", "x" * 5000):
        status, _body, echoed = _post(port, _rpc("tools/list"), session=crafted)
        assert status == 404 and echoed is None
    session = _initialize(port)
    assert server.issued_session(session) == session
    assert server.issued_session(session + " ") is None
    assert server.issued_session("\u00e9") is None


def _unauthenticated_server(module: Any, host: str) -> Any:
    return module.GovernanceMcpHttpServer((host, 0), module.GovernanceMcpService(REPOSITORY), "")


def test_tokenless_deployment_refuses_operational_intelligence(
    state: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("L9_COMMAND_CENTER_LOCAL_UNAUTHENTICATED", raising=False)
    module = _load_server_module()
    snapshot = _refresh(state)
    server = _unauthenticated_server(module, "127.0.0.1")
    try:
        for name in ("command_center_status", "command_center_read"):
            result = server.service.call_tool(name, {})
            assert result["isError"] is True
            assert "bearer-protected" in result["content"][0]["text"]
            assert snapshot["digest"] not in json.dumps(result)
    finally:
        server.server_close()


def test_local_opt_in_is_loopback_only(state: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_COMMAND_CENTER_LOCAL_UNAUTHENTICATED", "1")
    module = _load_server_module()
    _refresh(state)
    loopback = _unauthenticated_server(module, "127.0.0.1")
    wildcard = _unauthenticated_server(module, "0.0.0.0")
    try:
        assert loopback.service.call_tool("command_center_status", {}).get("isError") is not True
        assert wildcard.service.call_tool("command_center_status", {})["isError"] is True
    finally:
        loopback.server_close()
        wildcard.server_close()
