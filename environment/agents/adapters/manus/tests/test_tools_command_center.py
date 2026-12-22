"""command_center_status / command_center_read: the hosted snapshot, read-only.

The handlers are exercised directly and through the real HTTP transport with bearer
authentication and session binding, against a stand-in for the hosted service.
"""

from __future__ import annotations

import http.client
import importlib.util
import json
import secrets
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from tools.base import RuntimeContext, ToolInputError

from tools import build_registry, command_center

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
if str(REPOSITORY) not in sys.path:
    sys.path.insert(0, str(REPOSITORY))

from ops import command_center_client as client  # noqa: E402

#: A fresh bearer per test run: no credential-shaped literal lives in the tree.
BEARER = secrets.token_urlsafe(24)
DIGEST = "sha256:" + "a" * 64


class Hosted:
    """The hosted Command Center, at the client's one network seam."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.failure: Exception | None = None
        self.answer: dict[str, Any] = {"available": True, "digest": DIGEST, "observations": []}

    def fetch(self, path: str, arguments: dict[str, Any]) -> bytes:
        self.calls.append((path, arguments))
        if self.failure is not None:
            raise self.failure
        return json.dumps(self.answer).encode()


@pytest.fixture
def hosted(monkeypatch: pytest.MonkeyPatch) -> Hosted:
    service = Hosted()
    monkeypatch.setattr(client, "fetch", service.fetch)
    return service


@pytest.fixture
def context() -> RuntimeContext:
    return RuntimeContext(REPOSITORY)


# --- handlers -----------------------------------------------------------------------------


def test_both_tools_are_registered_read_only(context: RuntimeContext) -> None:
    registry = build_registry(context)
    for name in ("command_center_status", "command_center_read"):
        assert registry[name].read_only is True
        assert registry[name].input_schema["additionalProperties"] is False


def test_the_published_arguments_did_not_change() -> None:
    assert set(command_center.STATUS_SCHEMA["properties"]) == {"window"}
    assert set(command_center.READ_SCHEMA["properties"]) == {
        "view",
        "window",
        "metric",
        "repository",
        "include_detail",
    }
    assert command_center.READ_SCHEMA["required"] == ["view"]
    assert command_center.WINDOWS == client.WINDOWS and command_center.VIEWS == client.VIEWS


def test_both_tools_return_what_the_hosted_service_answered(
    hosted: Hosted, context: RuntimeContext
) -> None:
    assert command_center.handle_status(context, {"window": "7d"}) == hosted.answer
    arguments = {"view": "ci", "metric": "ci.x", "repository": "o/r", "include_detail": False}
    assert command_center.handle_read(context, arguments) == hosted.answer
    assert hosted.calls == [
        ("/api/v1/status", {"window": "7d"}),
        ("/api/v1/read", arguments),
    ]


def test_an_unreachable_service_is_unknown_not_healthy(
    hosted: Hosted, context: RuntimeContext
) -> None:
    hosted.failure = client.Unavailable("Command Center is unreachable")
    status = command_center.handle_status(context, {})
    assert status["available"] is False and "unknown, not healthy" in status["reason"]
    read = command_center.handle_read(context, {"view": "executive"})
    assert read["available"] is False and "observations" not in read


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"view": "nope"},
        {"view": "ci", "window": "1y"},
        {"view": "ci", "repository": "../../outside/repo"},
        {"view": "ci", "metric": ""},
        {"view": "ci", "include_detail": "yes"},
        {"view": "ci", "path": "/outside/file"},
    ],
)
def test_invalid_filters_are_rejected_before_anything_is_sent(
    hosted: Hosted, context: RuntimeContext, arguments: dict[str, Any]
) -> None:
    with pytest.raises(ToolInputError):
        command_center.handle_read(context, arguments)
    assert hosted.calls == []


def test_a_filter_the_service_refuses_is_an_input_error(
    hosted: Hosted, context: RuntimeContext
) -> None:
    hosted.failure = client.RequestRefused("repository is not in this snapshot's scope: o/x")
    with pytest.raises(ToolInputError, match="not in this snapshot's scope"):
        command_center.handle_read(context, {"view": "ci", "repository": "o/x"})


def test_status_rejects_unknown_arguments(hosted: Hosted, context: RuntimeContext) -> None:
    with pytest.raises(ToolInputError):
        command_center.handle_status(context, {"window": "1h", "recollect": True})


def test_tool_module_holds_no_store_and_no_collect_path() -> None:
    source = (ADAPTER / "tools" / "command_center.py").read_text(encoding="utf-8")
    for forbidden in ("refresh(", "publish(", "write_text", "subprocess", "context.run"):
        assert forbidden not in source
    assert "ops.command_center " not in source and "L9_COMMAND_CENTER_STATE" not in source


# --- real HTTP transport ------------------------------------------------------------------


def _load_server_module() -> Any:
    spec = importlib.util.spec_from_file_location("manus_mcp_server_cc", ADAPTER / "mcp_server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mcp(hosted: Hosted) -> Iterator[tuple[int, Any]]:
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
    hosted: Hosted, mcp: tuple[int, Any]
) -> None:
    port, _server = mcp
    for token in (None, "wrong", ""):
        status, body, session = _post(
            port,
            _rpc("tools/call", {"name": "command_center_status", "arguments": {}}),
            token=token,
        )
        assert status == 401 and session is None
        assert DIGEST not in json.dumps(body)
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


def test_two_clients_and_every_surface_see_one_digest(hosted: Hosted, mcp: tuple[int, Any]) -> None:
    port, _server = mcp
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
    assert digests == {DIGEST}


def test_existing_tools_still_work_through_the_bound_session(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    session = _initialize(port)
    result = _call(port, session, "governance_list_skills", {})
    assert result.get("isError") is not True
    status, _body, echoed = _post(port, _rpc("notifications/initialized"), session=session)
    assert status == 202 and echoed == session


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
    hosted: Hosted, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("L9_COMMAND_CENTER_LOCAL_UNAUTHENTICATED", raising=False)
    module = _load_server_module()
    server = _unauthenticated_server(module, "127.0.0.1")
    try:
        for name in ("command_center_status", "command_center_read"):
            result = server.service.call_tool(name, {})
            assert result["isError"] is True
            assert "bearer-protected" in result["content"][0]["text"]
            assert DIGEST not in json.dumps(result)
    finally:
        server.server_close()


def test_local_opt_in_is_loopback_only(hosted: Hosted, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_COMMAND_CENTER_LOCAL_UNAUTHENTICATED", "1")
    module = _load_server_module()
    loopback = _unauthenticated_server(module, "127.0.0.1")
    wildcard = _unauthenticated_server(module, "0.0.0.0")
    try:
        assert loopback.service.call_tool("command_center_status", {}).get("isError") is not True
        assert wildcard.service.call_tool("command_center_status", {})["isError"] is True
    finally:
        loopback.server_close()
        wildcard.server_close()
