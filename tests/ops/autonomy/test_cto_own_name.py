"""OWN-NAME: a session signs its State requests with the name of its surface.

The switch is the committed constant ``cto_state_backend.OWN_NAME``, and it is off. Every test
runs on an in-process double or an in-process HTTP handler; no request leaves the process.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

_spec = importlib.util.spec_from_file_location(
    "_cto_state_backend_double_own_name", Path(__file__).with_name("test_cto_state_backend.py")
)
assert _spec and _spec.loader
_double = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_double)
backend = _double.backend

BINDING = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))["gate_identity"]
NODE = BINDING["surfaces"]["claude-code"]["node"]
DIGEST = "a" * 64
_TARGET = {"contract_version": "1.0", "object_id": "o", "scope_ref": "s"}
_HELD = {**_TARGET, "claim_id": "c", "fencing_token": 1, "operation_id": "op-1"}
_READER = {"contract_version": "1.0", "scope_ref": "s", "consumer_ref": "r"}
_WRITE = {"payload": {"a": None}, "operation_id": "op-1"}
#: One request of every State action the port sends.
REQUESTS: dict[str, dict[str, Any]] = {
    "state.create": {
        **_TARGET,
        **_WRITE,
        "schema_ref": "f",
        "schema_digest": DIGEST,
        "retention_policy_ref": "p",
        "retention_policy_digest": DIGEST,
    },
    "state.get": {**_TARGET, "revision": 0},
    "state.transition": {
        **_TARGET,
        **_WRITE,
        "expected_revision": 0,
        "expected_state_digest": DIGEST,
        "expected_schema_ref": "f",
        "expected_schema_digest": DIGEST,
        "transition_label": "l",
    },
    "state.claim": {**_TARGET, "expected_revision": 0, "operation_id": "op-1", "ttl_seconds": 60},
    "state.renew": {**_HELD, "ttl_seconds": 60},
    "state.release": _HELD,
    "state.events": {**_READER, "limit": 5},
    "state.ack": {**_READER, "cursor": "c", "operation_id": "op-1"},
    "state.operation.inspect": {
        "contract_version": "1.0",
        "scope_ref": "s",
        "operation_id": "op-1",
    },
}
MUTATIONS = {"create", "transition", "claim", "renew", "release", "ack"}


def _port(monkeypatch: pytest.MonkeyPatch, overrides: dict[str, Any]) -> tuple[Any, list[Any]]:
    """A live port over the real Gate SDK, and the bodies it posts; no answer ever comes."""
    import constellation_node_sdk
    import httpx

    posted: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        posted.append(json.loads(request.content))
        return httpx.Response(400, json={})

    real = constellation_node_sdk.GateClient
    monkeypatch.setattr(
        constellation_node_sdk,
        "GateClient",
        lambda config: real(config, transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(backend, "gate_client_overrides", lambda: overrides)
    return backend.GateStatePort("quantum-l9"), posted


UNSIGNED = {"gate_url": "https://gate.invalid", "local_node": NODE, "require_signature": False}


def _post(port: Any, posted: list[Any], action: str) -> dict[str, Any]:
    from constellation_node_sdk.gate.errors import GateHTTPError

    with pytest.raises(GateHTTPError):
        port.call(action, REQUESTS[action])
    return dict(posted[-1])


def test_the_switch_is_off() -> None:
    assert backend.OWN_NAME is False


def test_every_action_of_the_port_has_a_request_here() -> None:
    assert set(REQUESTS) == set(backend._CLIENT_ACTIONS)


@pytest.mark.parametrize("action", list(REQUESTS))
def test_off_the_packet_arguments_are_those_of_before(
    monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    gate = _double._Gate(answer=RuntimeError("stop"))
    port = _double._live_port(monkeypatch, gate)
    with pytest.raises(RuntimeError, match="stop"):
        port.call(action, REQUESTS[action])
    mutation = action.removeprefix("state.") in MUTATIONS
    assert gate.sent == [
        {
            "action": action,
            "payload": REQUESTS[action],
            "tenant": "quantum-l9",
            "idempotency_key": "op-1" if mutation else None,
        }
    ]
    assert port.principal == "quantum-l9"


@pytest.mark.parametrize("own_name", [False, True])
@pytest.mark.parametrize("action", list(REQUESTS))
def test_the_packet_names_the_organization_and_the_caller(
    monkeypatch: pytest.MonkeyPatch, action: str, own_name: bool
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", own_name)
    port, posted = _port(monkeypatch, UNSIGNED)
    tenant = _post(port, posted, action)["tenant"]
    caller = NODE if own_name else "quantum-l9"
    assert {k: v for k, v in tenant.items() if v is not None} == {
        "org_id": "quantum-l9",
        "actor": caller,
        "on_behalf_of": caller,
        "originator": caller,
    }
    assert port.principal == backend.CtoStateStore(port).principal == caller


def test_on_the_name_is_the_one_the_binding_gives_the_signing_surface(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    signed = backend.gate_client_overrides(_double._CLAUDE_ENV, bind=_double._BOUND.get)
    assert signed["signing_key_id"] == BINDING["surfaces"]["claude-code"]["key_id"]
    port, _ = _port(monkeypatch, {**UNSIGNED, "local_node": signed["local_node"]})
    assert port.principal == NODE


def test_on_a_surface_without_a_node_name_stops_before_any_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    binding = json.loads(backend.STATE_BINDING.read_text(encoding="utf-8"))
    del binding["gate_identity"]["surfaces"]["claude-code"]["node"]
    path = tmp_path / "state-binding.json"
    path.write_text(json.dumps(binding), encoding="utf-8")
    monkeypatch.setattr(backend, "STATE_BINDING", path)
    bound: list[str] = []
    with pytest.raises(backend.StateUnavailable, match="no node name"):
        backend.gate_client_overrides(_double._CLAUDE_ENV, bind=bound.append)
    assert bound == []


def test_on_a_caller_outside_the_binding_stops_before_any_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(backend, "OWN_NAME", True)
    with pytest.raises(backend.StateUnavailable, match="no node name"):
        _port(monkeypatch, {})
