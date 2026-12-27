"""The named caller: its own bearer, a declared subset of tools, one host, its own evidence."""

from __future__ import annotations

import importlib.util
import json
import secrets
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import callers
import pytest

ADAPTER = Path(__file__).resolve().parents[1]
REPOSITORY = ADAPTER.parents[3]
PRIMARY, OPS = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
FORBIDDEN = {"governance_bootstrap", "governance_diff", "memory_lifecycle_start"}


def _module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


OPS_CALLER = callers.load_callers()["l9-ops-mcp"]


class Client:
    def __init__(self, port: int, token: str) -> None:
        self.port, self.token, self.session = port, token, None

    def post(self, method: str, params: dict[str, Any] | None = None) -> tuple[int, Any]:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.token}"}
        if self.session:
            headers["MCP-Session-Id"] = self.session
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/mcp", json.dumps(body).encode(), headers
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                self.session = response.headers.get("MCP-Session-Id") or self.session
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def tools(self) -> dict[str, dict[str, Any]]:
        return {tool["name"]: tool for tool in self.post("tools/list")[1]["result"]["tools"]}

    def call(self, name: str, **arguments: Any) -> dict[str, Any]:
        return self.post("tools/call", {"name": name, "arguments": arguments})[1]["result"]


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, Client, Client]]:
    module = _module("manus_mcp_server_callers", ADAPTER / "mcp_server.py")
    service = module.GovernanceMcpService(REPOSITORY, bootstrap_enabled=True)
    server = module.GovernanceMcpHttpServer(("127.0.0.1", 0), service, PRIMARY, {OPS: OPS_CALLER})
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    primary, ops = (Client(server.server_address[1], token) for token in (PRIMARY, OPS))
    for client in (primary, ops):
        assert client.post("initialize")[0] == 200
    try:
        yield service, primary, ops
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_the_caller_sees_exactly_its_declared_tools(served: tuple[Any, Client, Client]) -> None:
    _service, primary, ops = served
    everything = set(primary.tools())
    assert OPS_CALLER.tools <= everything, OPS_CALLER.tools - everything
    assert set(ops.tools()) == OPS_CALLER.tools
    assert not FORBIDDEN & OPS_CALLER.tools


@pytest.mark.parametrize("name", ["governance_bootstrap", "governance_diff", "governance_shell"])
def test_a_tool_outside_the_list_is_refused(served: tuple[Any, Client, Client], name: str) -> None:
    result = served[2].call(name)
    assert result["isError"] is True
    assert result["structuredContent"]["refused"] is True


def test_the_caller_cannot_choose_its_host_or_a_server_path(
    served: tuple[Any, Client, Client],
) -> None:
    _service, _primary, ops = served
    listed = ops.tools()
    for name, tool in listed.items():
        shown = set(tool["inputSchema"].get("properties", {}))
        assert not shown & {"host", "workspace"}, name
    assert "refresh" not in listed["governance_session_start"]["inputSchema"]["properties"]
    for name, arguments in (
        ("governance_binding", {"host": "manus"}),
        ("governance_session_start", {"refresh": True}),
        ("governance_status", {"workspace": "/"}),
    ):
        result = ops.call(name, **arguments)
        assert result["isError"] is True, name
        assert result["structuredContent"]["refused"] is True, name


def test_the_caller_speaks_only_for_its_own_host() -> None:
    tool = {"inputSchema": {"properties": {"host": {}, "refresh": {}}}}
    assert OPS_CALLER.arguments(tool, "governance_session_start", {}) == {
        "host": "chatgpt",
        "refresh": False,
    }
    assert OPS_CALLER.arguments(tool, "governance_binding", {"host": "chatgpt"})["host"] == (
        "chatgpt"
    )
    assert "host" not in OPS_CALLER.arguments(
        {"inputSchema": {"properties": {"query": {}}}}, "governance_search", {"query": "gar"}
    )


def test_one_callers_receipt_is_never_shown_to_another(served: tuple[Any, Client, Client]) -> None:
    service, primary, ops = served
    service.session_receipts[None] = {"host": "manus", "bound": True}
    assert "session_receipt" not in ops.call("governance_status")["structuredContent"]
    service.session_receipts["l9-ops-mcp"] = {"host": "chatgpt", "bound": False}
    seen = ops.call("governance_status")["structuredContent"]
    assert seen["caller"] == "l9-ops-mcp"
    assert seen["session_receipt"]["host"] == "chatgpt"
    seen = primary.call("governance_status")["structuredContent"]
    assert seen["caller"] is None
    assert seen["session_receipt"]["host"] == "manus"


def test_a_session_belongs_to_the_caller_that_opened_it(
    served: tuple[Any, Client, Client],
) -> None:
    _service, primary, ops = served
    ops.session = primary.session
    assert ops.post("tools/list")[0] == 404


def test_every_result_says_what_it_was_served_from(
    served: tuple[Any, Client, Client], monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _primary, ops = served
    monkeypatch.setattr(service, "_source_revision", "d" * 40)
    for name, arguments in (("governance_list_skills", {}), ("governance_diff", {})):
        meta = ops.call(name, **arguments)["_meta"]["l9.governance/provenance"]
        assert set(meta) == {"governance_version", "governance_revision", "authority_revision"}
        assert meta["governance_revision"] == "d" * 40


def test_the_gar_validators_run_through_the_served_tool(
    served: tuple[Any, Client, Client],
) -> None:
    """Through the service's own command runner, with a report longer than the text bound."""
    document = {"run_state": {"machine": {"state": "CONVERGED"}}, "evaluations": []}
    result = served[2].call(
        "governance_command",
        command="/architect",
        action="run",
        operation="run_state",
        documents={"run": document},
    )
    assert result.get("isError") is not True
    seen = result["structuredContent"]
    assert seen["passed"] is False
    assert seen["report"]["kind"] == "gar_run_state_conformance"
    assert seen["host"] == "chatgpt"


def test_the_primary_bearer_cannot_open_a_named_callers_host(
    served: tuple[Any, Client, Client],
) -> None:
    result = served[1].call(
        "governance_command", command="/architect", action="status", host="chatgpt"
    )
    assert result["isError"] is True
    assert result["structuredContent"]["refused"] is True


def test_an_unknown_bearer_is_refused(served: tuple[Any, Client, Client]) -> None:
    _service, primary, _ops = served
    assert Client(primary.port, "nobody").post("initialize")[0] == 401


def _files(tmp_path: Path, **tokens: str) -> list[str]:
    pairs = []
    for name, token in tokens.items():
        path = tmp_path / name
        path.write_text(token, encoding="utf-8")
        pairs.append(f"l9-ops-mcp={path}")
    return pairs


@pytest.mark.parametrize(
    ("tokens", "primary", "message"),
    [
        ({"a": "same"}, "same", "credential of its own"),
        ({"a": ""}, "main", "empty"),
        ({"a": "one"}, "", "requires --auth-token-file"),
        ({"a": "one", "b": "two"}, "main", "bound twice"),
        ({"a": "one", "b": "one"}, "main", "credential of its own"),
    ],
)
def test_a_doubtful_credential_stops_the_server(
    tmp_path: Path, tokens: dict[str, str], primary: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        callers.bind_tokens(
            _files(tmp_path, **tokens), primary=primary, callers=callers.load_callers()
        )


@pytest.mark.parametrize("pair", ["nobody=/tmp/x", "l9-ops-mcp", "l9-ops-mcp=/does/not/exist"])
def test_an_undeclared_or_unreadable_caller_stops_the_server(pair: str) -> None:
    with pytest.raises(ValueError):
        callers.bind_tokens([pair], primary="main", callers=callers.load_callers())


def test_the_container_binds_the_credential_the_contract_names() -> None:
    entrypoint = (REPOSITORY / "ops/container/entrypoint.sh").read_text(encoding="utf-8")
    assert f"${{{OPS_CALLER.credential}:-}}" in entrypoint
    assert f"unset {OPS_CALLER.credential}\n" in entrypoint
    assert OPS_CALLER.name in entrypoint
