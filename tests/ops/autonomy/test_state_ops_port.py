"""The State port over L9-Ops-MCP (``ops/autonomy/state_ops_port.py``).

L9-Ops-MCP is stood in for by an opener that answers the two addresses the port speaks to: the
token endpoint and the MCP endpoint. Behind it is the same published-contract State double the
Gate SDK port is tested against, so both routes are held to one contract.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_state_backend as backend  # noqa: E402
import state_ops_port as ops_port  # noqa: E402
from test_cto_state_backend import PublishedContractState  # noqa: E402

URL = "https://ops.example.test/mcp"
TOKEN_URL = "https://issuer.example.test/oauth/token"
BINDING = {
    "agent_transport": {
        "route": "ops-mcp",
        "ops_mcp": {
            "url": URL,
            "audience": URL,
            "token_url": TOKEN_URL,
            "tenant": "quantum-l9",
            "surfaces": {
                "claude-code": {
                    "node": "claude-code",
                    "client_id_vault_name": "ID_NAME",
                    "client_secret_vault_name": "SECRET_NAME",
                }
            },
        },
    }
}
ENV = {"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"}
SECRETS = {"ID_NAME": "client-id", "SECRET_NAME": "client-secret"}


class Cache:
    def __init__(self) -> None:
        self.kept: str | None = None
        self.forgotten: list[str] = []

    def load(self, *_: str) -> str | None:
        return self.kept

    def store(self, _host: str, _cid: str, _secret: str, token: str, _lifetime: int) -> bool:
        self.kept = token
        return True

    def forget(self, token: str) -> None:
        self.forgotten.append(token)
        self.kept = None


class OpsMcp:
    """L9-Ops-MCP as this port sees it: one token endpoint, one ``tools/call`` endpoint."""

    def __init__(self, state: PublishedContractState | None = None) -> None:
        self.state = state
        self.logins: list[dict[str, list[str]]] = []
        self.calls: list[dict[str, Any]] = []
        self.accepted = {"token-1", "token-2"}
        self.scripted: list[Any] = []

    def __call__(self, request: urllib.request.Request, _timeout: float) -> tuple[int, bytes]:
        if request.full_url == TOKEN_URL:
            form = urllib.parse.parse_qs((request.data or b"").decode())
            self.logins.append(form)
            token = f"token-{len(self.logins)}"
            return 200, json.dumps({"access_token": token, "expires_in": 3600}).encode()
        assert request.full_url == URL
        assert "Origin" not in request.headers, "a CLI sends no Origin"
        bearer = request.get_header("Authorization", "").removeprefix("Bearer ")
        if bearer not in self.accepted:
            return 401, b""
        body = json.loads(request.data or b"{}")
        assert body["method"] == "tools/call" and body["params"]["name"] == "state_call"
        arguments = body["params"]["arguments"]
        self.calls.append(arguments)
        if self.scripted:
            answer = self.scripted.pop(0)
        else:
            answer = None
        if callable(answer):
            answer = answer(arguments["request"])
        if answer is not None:
            if isinstance(answer, BaseException):
                raise answer
            if isinstance(answer, int):
                return answer, b""
            return 200, _envelope(answer)
        assert self.state is not None
        payload = self.state.call(arguments["action"], arguments["request"])
        return 200, _envelope({"ok": True, "result": payload, "evidence": {}})


def _envelope(document: dict[str, Any]) -> bytes:
    return json.dumps(
        {"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": document}}
    ).encode()


def _error(code: str, *, retryable: bool = False, outcome: str = "not_applied") -> dict[str, Any]:
    return {
        "ok": False,
        "error": {"code": code, "message": code, "retryable": retryable, "outcome": outcome},
    }


@pytest.fixture
def state() -> PublishedContractState:
    return PublishedContractState()


def _port(server: OpsMcp, cache: Cache | None = None, **overrides: Any) -> ops_port.OpsMcpStatePort:
    options: dict[str, Any] = {
        "env": ENV,
        "binding": BINDING,
        "bind": SECRETS.get,
        "opener": server,
        "cache": cache or Cache(),
        "pause": lambda _seconds: None,
    }
    options.update(overrides)
    return ops_port.OpsMcpStatePort("quantum-l9", **options)


def test_the_store_runs_unchanged_over_the_ops_mcp_route(state: PublishedContractState) -> None:
    server = OpsMcp(state)
    port = _port(server)
    store = backend.CtoStateStore(port)
    scope = backend.campaign_scope("c1")

    assert store.read(scope, "campaign") is None
    assert store.put(scope, "campaign", "campaign", {"a": None}, label="one").committed
    assert store.put(scope, "campaign", "campaign", {"a": 2}, label="two").committed
    found = store.read(scope, "campaign")
    assert found is not None
    assert (found["payload"], found["state_ref"]["revision"]) == ({"a": 2}, 1)
    claim = store.claim(scope, "campaign")
    assert claim.committed and claim.detail["fencing_token"] == 1

    assert store.principal == "claude-code"
    assert len(server.logins) == 1, "one sign-in serves every call of the process"
    login = server.logins[0]
    assert login["grant_type"] == ["client_credentials"] and login["audience"] == [URL]
    create = next(call for call in server.calls if call["action"] == "state.create")
    assert create["request"]["payload"] == {"a": None}, "a null inside a record is kept"
    assert create["request"]["operation_id"], "a mutation carries its operation id"


def test_a_cached_token_is_used_and_a_rejected_one_is_replaced_once(
    state: PublishedContractState,
) -> None:
    server, cache = OpsMcp(state), Cache()
    cache.kept = "stale-token"
    store = backend.CtoStateStore(_port(server, cache))

    assert store.read(backend.campaign_scope("c1"), "campaign") is None
    assert cache.forgotten == ["stale-token"] and len(server.logins) == 1
    assert cache.kept == "token-1"

    server.accepted = set()
    with pytest.raises(backend.StateUnavailable, match="HTTP 401") as refused:
        store.read(backend.campaign_scope("c1"), "campaign")
    assert refused.value.unreachable is False


def test_a_refusal_before_sending_is_not_reconciled_or_sent_again(
    state: PublishedContractState,
) -> None:
    server = OpsMcp(state)
    port = _port(server)
    request = {
        "contract_version": "1.0",
        "scope_ref": backend.campaign_scope("c1"),
        "object_id": "campaign",
        "operation_id": "cg-test-operation",
        "expected_revision": 0,
        "ttl_seconds": 60,
    }
    server.scripted = [_error("SCOPE_NOT_WRITABLE")]

    with pytest.raises(backend.StateUnavailable, match="SCOPE_NOT_WRITABLE") as refused:
        backend.CtoStateStore(port)._mutate("state.claim", request)
    assert refused.value.unreachable is False
    assert [call["action"] for call in server.calls] == ["state.claim"]


def test_an_unknown_outcome_is_reconciled_by_operation_id(state: PublishedContractState) -> None:
    server = OpsMcp(state)
    store = backend.CtoStateStore(_port(server))
    scope = backend.campaign_scope("c1")
    assert store.read(scope, "campaign") is None
    # put reads first (passed through); then its create gets no answer in time.
    # State holds no receipt for it, so the same operation is sent once more.
    server.scripted = [
        None,
        _error("GATE_TIMEOUT", retryable=True, outcome="unknown"),
        lambda asked: {"ok": True, "result": {**asked, "status": "not_found"}, "evidence": {}},
    ]

    assert store.put(scope, "campaign", "campaign", {"a": 1}, label="one").committed
    actions = [call["action"] for call in server.calls]
    assert actions[-3:] == ["state.create", "state.operation.inspect", "state.create"]
    creates = [call["request"] for call in server.calls if call["action"] == "state.create"]
    sent = [request["operation_id"] for request in creates]
    assert len(set(sent)) == 1, "the same operation is sent again, never a new one"


def test_a_read_is_asked_once_more_after_a_passing_gate_failure(
    state: PublishedContractState,
) -> None:
    server = OpsMcp(state)
    store = backend.CtoStateStore(_port(server))
    server.scripted = [_error("GATE_ERROR", retryable=True, outcome="unknown")]

    assert store.read(backend.campaign_scope("c1"), "campaign") is None
    assert [call["action"] for call in server.calls] == ["state.get", "state.get"]


def test_no_answer_on_a_read_is_reported_as_unreachable(state: PublishedContractState) -> None:
    server = OpsMcp(state)
    store = backend.CtoStateStore(_port(server))
    for silent in (ConnectionError("down"), TimeoutError("slow"), 503):
        server.scripted = [silent]
        with pytest.raises(backend.StateUnavailable) as gone:
            store.read(backend.campaign_scope("c1"), "campaign")
        assert gone.value.unreachable is True, silent


def test_an_answer_outside_the_contract_is_never_read_as_no_record() -> None:
    server = OpsMcp()
    store = backend.CtoStateStore(_port(server))
    server.scripted = [{"ok": True, "result": {"status": "found"}, "evidence": {}}]
    with pytest.raises(backend.StateUnavailable) as bad:
        store.read(backend.campaign_scope("c1"), "campaign")
    assert bad.value.unreachable is False


def test_a_surface_without_a_sign_in_or_a_bound_secret_stops_before_any_call() -> None:
    server = OpsMcp()
    with pytest.raises(backend.StateUnavailable, match="no L9-Ops-MCP sign-in for surface"):
        _port(server, env={"CURSOR_AGENT": "1"})
    with pytest.raises(backend.StateUnavailable, match="SECRET_NAME") as unbound:
        _port(server, bind={"ID_NAME": "client-id"}.get)
    assert unbound.value.unreachable is True
    plain = json.loads(json.dumps(BINDING))
    plain["agent_transport"]["ops_mcp"]["url"] = "http://ops.example.test/mcp"
    with pytest.raises(backend.StateUnavailable, match="https"):
        _port(server, binding=plain)
    assert server.logins == [] and server.calls == []


def test_the_committed_route_and_the_selector(monkeypatch: pytest.MonkeyPatch) -> None:
    committed = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))
    # The flip to ops-mcp is one word, made only after live qualification on that route.
    assert ops_port.agent_route(committed) == ops_port.ROUTE_GATE_SDK
    assert ops_port.agent_route({}) == ops_port.ROUTE_GATE_SDK
    with pytest.raises(backend.StateUnavailable, match="agent_transport.route"):
        ops_port.agent_route({"agent_transport": {"route": "direct"}})
    surfaces = committed["agent_transport"]["ops_mcp"]["surfaces"]
    assert set(surfaces) == {"claude-code", "cursor", "manus"}
    assert all(name == entry["node"] for name, entry in surfaces.items())

    opened: list[str] = []
    monkeypatch.setattr(backend, "GateStatePort", lambda tenant: opened.append(f"gate:{tenant}"))
    monkeypatch.setattr(ops_port, "OpsMcpStatePort", lambda tenant: opened.append(f"ops:{tenant}"))
    backend.open_live_port("quantum-l9")
    monkeypatch.setattr(ops_port, "agent_route", lambda: ops_port.ROUTE_OPS_MCP)
    backend.open_live_port("quantum-l9")
    assert opened == ["gate:quantum-l9", "ops:quantum-l9"], "one route, never one after the other"


def test_the_planner_reads_a_refusal_of_authority_as_forbidden_on_this_route() -> None:
    import planner_state

    refused = ops_port._refusal({"code": "GATE_REFUSED", "message": "no"}, "state.get")
    assert planner_state.classify_failure(refused) == (
        planner_state.FORBIDDEN,
        "ops-mcp:GATE_REFUSED",
    )
    unset = ops_port._refusal({"code": "NOT_CONFIGURED", "message": "no key"}, "state.get")
    assert planner_state.classify_failure(unset)[0] == planner_state.STATE_UNAVAILABLE
