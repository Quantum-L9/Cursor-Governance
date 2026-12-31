"""``GET /metrics`` of the running governance MCP: what the metrics store recognises it by."""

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
BEARER = secrets.token_urlsafe(24)
REQUESTS = "constellation_node_requests_total"


@pytest.fixture
def mcp() -> Iterator[tuple[int, Any]]:
    spec = importlib.util.spec_from_file_location("manus_mcp_metrics", ADAPTER / "mcp_server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    service = module.GovernanceMcpService(REPOSITORY)
    server = module.GovernanceMcpHttpServer(("127.0.0.1", 0), service, BEARER)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], service
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _ask(port: int, method: str, path: str, *, token: str | None = None) -> tuple[int, str, str]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    message = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request(method, path, json.dumps(message) if method == "POST" else None, headers)
    response = connection.getresponse()
    text = response.read().decode("utf-8")
    connection.close()
    return response.status, response.headers["Content-Type"], text


def _counted(port: int) -> dict[str, float]:
    text = _ask(port, "GET", "/metrics")[2]
    pattern = rf'^{REQUESTS}{{result="(\w+)",service="cursor-governance"}} (\S+)$'
    return {result: float(value) for result, value in re.findall(pattern, text, re.M)}


def _grown(port: int, before: dict[str, float]) -> dict[str, float]:
    after = _counted(port)
    return {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0)}


def test_the_metrics_store_reads_it_without_a_token(mcp: tuple[int, Any]) -> None:
    port, _service = mcp
    assert _ask(port, "POST", "/mcp", token=BEARER)[0] == 200
    status, content_type, text = _ask(port, "GET", "/metrics")
    assert status == 200 and content_type.startswith("text/plain; version=")
    assert f'{REQUESTS}{{result="accepted",service="cursor-governance"}}' in text
    assert 'constellation_node_ready{service="cursor-governance"} 1.0' in text
    assert "constellation_node_execution_seconds_bucket" in text
    assert BEARER not in text
    # The store judges a service by whether this read succeeds, so it must parse as a whole.
    for line in text.splitlines():
        assert line.startswith("#") or re.fullmatch(r"[a-z_]+(\{[^{}]*\})? \S+", line)


def test_each_request_counts_once_and_probes_never(
    mcp: tuple[int, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    port, service = mcp
    before = _counted(port)
    assert _ask(port, "GET", "/health")[0] == 200
    assert _grown(port, before) == {}
    assert _ask(port, "POST", "/mcp", token=BEARER)[0] == 200
    assert _ask(port, "POST", "/mcp")[0] == 401
    assert _ask(port, "GET", "/private-name?token=private-value")[0] == 404
    assert _grown(port, before) == {"accepted": 1, "rejected": 2}
    assert "private" not in _ask(port, "GET", "/metrics")[2]

    def broken(*_args: Any) -> None:
        raise RuntimeError("no answer")

    monkeypatch.setattr(service, "handle_rpc", broken)
    with pytest.raises(http.client.HTTPException):
        _ask(port, "POST", "/mcp", token=BEARER)
    assert _grown(port, before)["failed"] == 1


def test_the_service_name_is_the_deployment_project() -> None:
    contract = (REPOSITORY / ".l9" / "deployment.yaml").read_text(encoding="utf-8")
    assert "\n  id: cursor-governance\n" in contract
