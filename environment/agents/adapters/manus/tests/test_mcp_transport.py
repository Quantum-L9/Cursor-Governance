"""The MCP's HTTP transport: bearer authentication, session binding, bounded sessions."""

from __future__ import annotations

import http.client
import importlib.util
import json
import re
import secrets
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
#: A fresh bearer per test run: no credential-shaped literal lives in the tree.
BEARER = secrets.token_urlsafe(24)


def _load_server_module() -> Any:
    spec = importlib.util.spec_from_file_location("manus_mcp_server_cc", ADAPTER / "mcp_server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mcp() -> Iterator[tuple[int, Any]]:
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


def test_unauthenticated_requests_are_refused(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    for token in (None, "wrong", ""):
        status, body, session = _post(
            port,
            _rpc("tools/call", {"name": "governance_list_skills", "arguments": {}}),
            token=token,
        )
        assert status == 401 and session is None
        assert "result" not in body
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
    result = _call(port, session, "governance_read", {"path": "../outside"})
    assert result["isError"] is True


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


REQUESTS = "constellation_node_requests_total"


def _get(port: int, path: str) -> tuple[int, str, str]:
    """A read without a token, as the health probe and the metrics store make it."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("GET", path)
    response = connection.getresponse()
    text = response.read().decode("utf-8")
    connection.close()
    return response.status, response.headers["Content-Type"], text


def _counted(port: int) -> dict[str, float]:
    pattern = rf'^{REQUESTS}{{result="(\w+)",service="cursor-governance"}} (\S+)$'
    found = re.findall(pattern, _get(port, "/metrics")[2], re.M)
    return {result: float(value) for result, value in found}


def _grown(port: int, before: dict[str, float]) -> dict[str, float]:
    after = _counted(port)
    return {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0)}


def test_the_metrics_store_recognises_the_service_without_a_token(mcp: tuple[int, Any]) -> None:
    port, _server = mcp
    _initialize(port)
    status, content_type, text = _get(port, "/metrics")
    assert status == 200 and content_type.startswith("text/plain; version=")
    assert f'{REQUESTS}{{result="accepted",service="cursor-governance"}}' in text
    assert 'constellation_node_ready{service="cursor-governance"} 1.0' in text
    assert "constellation_node_execution_seconds_bucket" in text
    assert BEARER not in text
    # The store judges a service by whether this read succeeds, so it must parse as a whole.
    for line in text.splitlines():
        assert line.startswith("#") or re.fullmatch(r"[a-z_]+(\{[^{}]*\})? \S+", line)
    # The label is the l9-deploy project id.
    contract = (REPOSITORY / ".l9" / "deployment.yaml").read_text(encoding="utf-8")
    assert "\n  id: cursor-governance\n" in contract


def test_each_request_counts_once_and_probes_never(
    mcp: tuple[int, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    port, server = mcp
    before = _counted(port)
    assert _get(port, "/health")[0] == 200
    assert _grown(port, before) == {}
    _initialize(port)
    assert _post(port, _rpc("initialize"), token=None)[0] == 401
    assert _get(port, "/private-name?token=private-value")[0] == 404
    assert _grown(port, before) == {"accepted": 1, "rejected": 2}
    assert "private" not in _get(port, "/metrics")[2]

    def broken(*_args: Any) -> None:
        raise RuntimeError("no answer")

    monkeypatch.setattr(server.service, "handle_rpc", broken)
    with pytest.raises(http.client.HTTPException):
        _post(port, _rpc("initialize"))
    assert _grown(port, before)["failed"] == 1


def test_the_server_no_longer_serves_the_command_center(mcp: tuple[int, Any]) -> None:
    """The two tools and the page moved to Quantum-L9/l9-command-center (ADR-0062)."""
    port, server = mcp
    names = {tool["name"] for tool in server.service.tools()}
    assert not [name for name in names if name.startswith("command_center")]
    for path in ("/", "/api/snapshot?window=1h", "/api/windows"):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        connection.request("GET", path, headers={"Authorization": f"Bearer {BEARER}"})
        assert connection.getresponse().status == 404, path
        connection.close()
