"""Hosted hook reads (CG-HOOK-HOSTED-READ; CG#1929, CG#1957).

On the hosted carrier the hook lane's ``hydrate`` and ``search`` are answered
by the hosted ``MemoryService`` (``memory.hydrate`` / ``memory.search``) and
never by the local runtime. Every test runs against a fake endpoint: no live
network, no real credential.

What is proved:

- the hosted call names ``memory.hydrate`` / ``memory.search`` with arguments
  shaped to the bound release's ``mcp_tools`` schema, and the local runtime is
  never spawned;
- the receipt is parsed with the same canonical validation and read-status
  mapping as a local one, and the outcome carries the hosted receipt id;
- an undeclared argument is refused before any network call;
- a ``-32010`` (or any refusal) is non-OK with the server's message, and
  nothing falls back to local;
- a transport failure is non-OK and nothing falls back to local or is queued;
- the local carrier still reads through the CLI.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from l9_graphite_memory import mcp_tools
from memory_boundary_fixtures import agent_lane_record, hydration_payload, search_payload
from test_hosted_hook_carrier import (
    ACCESS_TOKEN,
    NS,
    RESOURCE,
    SECRETS,
    FakeHosted,
    _client,
    _transport,
)

from ops.memory import hosted_hook_transport as hht
from ops.memory import relay
from ops.memory.control_plane_client import OutcomeStatus
from ops.memory.hook_carrier import CARRIER_ENV

HYDRATE_RECEIPT_ID = "11111111-1111-1111-1111-111111111111"
SEARCH_RECEIPT_ID = "77777777-7777-7777-7777-777777777777"


@pytest.fixture(autouse=True)
def _repository_root(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir(exist_ok=True)


@pytest.fixture(autouse=True)
def _fresh_caches() -> None:
    hht.reset_caches()
    yield
    hht.reset_caches()


@pytest.fixture
def endpoint() -> FakeHosted:
    return FakeHosted()


@pytest.fixture
def hosted_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(CARRIER_ENV, "hosted")


@pytest.fixture
def local_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(CARRIER_ENV, "local")


def _hydrate(client, tmp_path: Path, **kw: Any):
    return client.hydrate(
        kw.pop("task", "plan the memory read path"),
        workspace=str(tmp_path),
        write_namespace_hint=kw.pop("write_namespace_hint", NS),
        read_namespace_hints=kw.pop("read_namespace_hints", (NS,)),
        **kw,
    )


def _search(client, tmp_path: Path, **kw: Any):
    return client.search(
        kw.pop("query", "plan the memory read path"),
        workspace=str(tmp_path),
        write_namespace_hint=kw.pop("write_namespace_hint", NS),
        read_namespace_hints=kw.pop("read_namespace_hints", (NS,)),
        **kw,
    )


def _tool_names(endpoint: FakeHosted) -> list[str]:
    return [str(call["name"]) for call in endpoint.tool_calls]


# --- the map and the schema --------------------------------------------------


def test_reads_map_to_the_hosted_read_tools() -> None:
    assert hht.HOSTED_TOOLS["hydrate"] == "memory.hydrate"
    assert hht.HOSTED_TOOLS["search"] == "memory.search"
    assert hht.READ_OPERATIONS == frozenset({"hydrate", "search"})


@pytest.mark.parametrize(
    ("operation", "tool"), [("hydrate", "memory.hydrate"), ("search", "memory.search")]
)
def test_read_fields_match_the_bound_release_schema(operation: str, tool: str) -> None:
    (definition,) = [t for t in mcp_tools.CANONICAL_TOOLS if t["name"] == tool]
    schema = definition["inputSchema"]
    declared, required = hht.READ_FIELDS[operation]
    assert set(schema["properties"]) == declared
    assert tuple(schema.get("required", ())) == required
    assert schema.get("additionalProperties") is False


@pytest.mark.parametrize(
    ("operation", "arguments"),
    [
        ("hydrate", {"task": "t", "namespaces": [NS], "group_id": NS}),
        ("search", {"query": "q", "namespaces": [NS], "token_budget": 10}),
    ],
)
def test_an_undeclared_read_field_is_refused_before_any_request(
    endpoint: FakeHosted, operation: str, arguments: dict[str, Any]
) -> None:
    result = _transport(endpoint).read(operation, arguments)
    assert result.refused
    assert "not declared by" in (result.reason or "")
    assert endpoint.calls == []


@pytest.mark.parametrize(
    ("operation", "arguments", "missing"),
    [
        # memory 3.4.10 requires only task / query (ADR-111 made namespaces optional).
        ("hydrate", {"namespaces": [NS]}, "task"),
        ("search", {"namespaces": [NS]}, "query"),
    ],
)
def test_a_read_missing_a_required_field_is_refused(
    endpoint: FakeHosted, operation: str, arguments: dict[str, Any], missing: str
) -> None:
    result = _transport(endpoint).read(operation, arguments)
    assert result.refused and missing in (result.reason or "")
    assert endpoint.calls == []


def test_call_never_carries_a_read(endpoint: FakeHosted) -> None:
    result = _transport(endpoint).call("hydrate", {"task": "t", "namespaces": [NS]})
    assert result.refused and "read()" in (result.reason or "")
    assert endpoint.calls == []


def test_read_never_carries_a_write(endpoint: FakeHosted) -> None:
    result = _transport(endpoint).read("write", {"namespace": NS, "content": "x"})
    assert result.refused
    assert endpoint.calls == []


# --- hosted hydrate / search -------------------------------------------------


@pytest.mark.usefixtures("hosted_env")
def test_hosted_hydrate_calls_memory_hydrate_and_never_spawns_local(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    endpoint.receipt = hydration_payload("r1")
    outcome = _hydrate(
        _client(bound, fake_cli, endpoint, surface="plan-prefetch"),
        tmp_path,
        topics=("memory",),
        token_budget=900,
        max_records=12,
    )
    assert outcome.status is OutcomeStatus.OK, outcome.error
    assert fake_cli.calls == []
    assert _tool_names(endpoint) == ["memory.hydrate"]
    assert endpoint.tool_calls[0]["arguments"] == {
        "task": "plan the memory read path",
        "namespaces": [NS],
        "token_budget": 900,
        "max_records": 12,
        "topics": ["memory"],
    }
    evidence = outcome.integration_receipt
    assert evidence["transport"] == hht.TRANSPORT
    assert evidence["canonical_receipt_id"] == HYDRATE_RECEIPT_ID
    assert evidence["principal"]["type"] == "hook"


@pytest.mark.usefixtures("hosted_env")
def test_hosted_hydrate_without_read_hints_names_the_write_namespace(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    endpoint.receipt = hydration_payload()
    _hydrate(_client(bound, fake_cli, endpoint), tmp_path, read_namespace_hints=())
    assert endpoint.tool_calls[0]["arguments"]["namespaces"] == [NS]
    assert fake_cli.calls == []


@pytest.mark.usefixtures("hosted_env")
def test_hosted_hydrate_empty_answer_uses_the_shared_read_status(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    payload = hydration_payload()
    payload["dropped_record_ids"] = []
    endpoint.receipt = payload
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.NO_HITS
    assert fake_cli.calls == []


@pytest.mark.usefixtures("hosted_env")
def test_hosted_hydrate_failed_receipt_is_not_ok(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    endpoint.receipt = hydration_payload(status="failed")
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE
    assert fake_cli.calls == []


@pytest.mark.usefixtures("hosted_env")
def test_hosted_hydrate_invalid_receipt_is_not_ok(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    endpoint.receipt = {"receipt_id": HYDRATE_RECEIPT_ID, "status": "complete"}
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.INVALID_RECEIPT
    assert outcome.integration_receipt["transport"] == hht.TRANSPORT
    assert fake_cli.calls == []


@pytest.mark.usefixtures("hosted_env")
def test_hosted_search_calls_memory_search_and_never_spawns_local(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    query = "plan the memory read path"
    payload = search_payload(agent_lane_record())
    payload["query"] = query
    endpoint.receipt = payload
    after = datetime(2026, 12, 1, 8, 30, 15, 999, tzinfo=UTC)
    outcome = _search(
        _client(bound, fake_cli, endpoint, surface="plan-prefetch"),
        tmp_path,
        query=query,
        limit=7,
        tags=("topic:memory",),
        memory_classes=("decision",),
        recorded_after=after,
    )
    assert fake_cli.calls == []
    assert _tool_names(endpoint) == ["memory.search"]
    assert endpoint.tool_calls[0]["arguments"] == {
        "query": query,
        "namespaces": [NS],
        "limit": 7,
        "memory_classes": ["decision"],
        "tags": ["topic:memory"],
        "recorded_after": "2026-12-01T08:30:15+00:00",
    }
    assert outcome.integration_receipt["transport"] == hht.TRANSPORT
    assert outcome.integration_receipt["canonical_receipt_id"] == SEARCH_RECEIPT_ID


@pytest.mark.usefixtures("hosted_env")
def test_hosted_search_hit_is_ok(bound, fake_cli, endpoint: FakeHosted, tmp_path: Path) -> None:
    query = "plan the memory read path"
    payload = search_payload(agent_lane_record())
    payload["query"] = query
    endpoint.receipt = payload
    outcome = _search(_client(bound, fake_cli, endpoint), tmp_path, query=query)
    assert outcome.status is OutcomeStatus.OK, outcome.error
    assert fake_cli.calls == []


@pytest.mark.usefixtures("hosted_env")
def test_hosted_search_receipt_for_another_query_is_invalid(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    payload = search_payload(agent_lane_record())
    payload["query"] = "some other question"
    endpoint.receipt = payload
    outcome = _search(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.INVALID_RECEIPT
    assert fake_cli.calls == []


# --- refusals and failures never fall back -----------------------------------


def _authorization_error(endpoint: FakeHosted) -> None:
    endpoint.tool_reply = {
        "jsonrpc": "2.0",
        "id": 2,
        "error": {
            "code": -32010,
            "message": "principal l9-memory-hooks may not read 'other-namespace'",
            "data": {"type": "AuthorizationError"},
        },
    }


@pytest.mark.usefixtures("hosted_env")
@pytest.mark.parametrize("operation", ["hydrate", "search"])
def test_a_minus_32010_is_unauthorized_namespace_with_the_server_message_and_no_fallback(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path, operation: str
) -> None:
    _authorization_error(endpoint)
    fake_cli.reply("hydrate", 0, hydration_payload("local-should-not-answer"))
    fake_cli.reply("search", 0, search_payload(agent_lane_record()))
    client = _client(bound, fake_cli, endpoint)
    reader = _hydrate if operation == "hydrate" else _search
    outcome = reader(client, tmp_path)
    assert not outcome.ok
    assert outcome.status is OutcomeStatus.UNAUTHORIZED_NAMESPACE
    assert "-32010" in (outcome.error or "")
    assert "may not read 'other-namespace'" in (outcome.error or "")
    assert outcome.integration_receipt["transport"] == hht.TRANSPORT
    assert fake_cli.calls == []
    assert relay.pending(tmp_path) == []


@pytest.mark.usefixtures("hosted_env")
def test_a_tool_error_is_rejected_with_its_text(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    body = {"error": "L9MemoryError", "message": "store closed", "failure": "tool_failure"}
    endpoint.tool_reply = {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {"isError": True, "content": [{"type": "text", "text": json.dumps(body)}]},
    }
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.REJECTED
    assert "store closed" in (outcome.error or "")
    assert fake_cli.calls == []


def _down(endpoint: FakeHosted) -> None:
    endpoint.network_down = True


def _server_error(endpoint: FakeHosted) -> None:
    endpoint.mcp_status = 503


def _token_refused(endpoint: FakeHosted) -> None:
    endpoint.token_status = 403


@pytest.mark.usefixtures("hosted_env")
@pytest.mark.parametrize("breakage", [_down, _server_error, _token_refused])
@pytest.mark.parametrize("operation", ["hydrate", "search"])
def test_a_transport_failure_is_not_ok_and_nothing_falls_back_or_queues(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path, breakage, operation: str
) -> None:
    breakage(endpoint)
    fake_cli.reply("hydrate", 0, hydration_payload("local-should-not-answer"))
    fake_cli.reply("search", 0, search_payload(agent_lane_record()))
    reader = _hydrate if operation == "hydrate" else _search
    outcome = reader(_client(bound, fake_cli, endpoint), tmp_path)
    assert not outcome.ok
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE
    assert (outcome.error or "").startswith("hosted read unavailable: ")
    assert fake_cli.calls == []
    assert relay.pending(tmp_path) == []


@pytest.mark.usefixtures("hosted_env")
def test_one_token_request_serves_both_reads(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    client = _client(bound, fake_cli, endpoint)
    endpoint.receipt = hydration_payload("r1")
    _hydrate(client, tmp_path)
    payload = search_payload(agent_lane_record())
    payload["query"] = "plan the memory read path"
    endpoint.receipt = payload
    _search(client, tmp_path)
    assert endpoint.count("https://issuer.example.test/oauth/token") == 1
    assert _tool_names(endpoint) == ["memory.hydrate", "memory.search"]


@pytest.mark.usefixtures("hosted_env")
def test_no_secret_reaches_a_read_outcome(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    endpoint.receipt = hydration_payload("r1")
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    rendered = json.dumps(outcome.integration_receipt, default=str) + str(outcome.error)
    for secret in (*SECRETS, ACCESS_TOKEN):
        assert secret not in rendered


def test_the_fake_endpoint_is_the_onboarding_resource() -> None:
    assert RESOURCE.startswith("https://")


# --- local carrier unchanged ---------------------------------------------------


@pytest.mark.usefixtures("local_env")
def test_local_carrier_still_reads_through_the_cli(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path
) -> None:
    fake_cli.reply("hydrate", 0, hydration_payload("r1"))
    fake_cli.reply("search", 0, search_payload(agent_lane_record()))
    client = _client(bound, fake_cli, endpoint)
    hydrated = _hydrate(client, tmp_path)
    searched = _search(client, tmp_path)
    assert hydrated.status is OutcomeStatus.OK
    assert searched.status is OutcomeStatus.OK
    assert hydrated.integration_receipt["transport"] == "cli"
    assert endpoint.calls == []
    assert [args[1] for args, _cwd, _stdin in fake_cli.calls] == ["hydrate", "search"]


@pytest.mark.usefixtures("local_env")
def test_relay_carrier_reads_are_unchanged(
    bound, fake_cli, endpoint: FakeHosted, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(CARRIER_ENV, "relay")
    fake_cli.reply("hydrate", 0, hydration_payload("r1"))
    outcome = _hydrate(_client(bound, fake_cli, endpoint), tmp_path)
    assert outcome.status is OutcomeStatus.OK
    assert endpoint.calls == []
    assert relay.pending(tmp_path) == []
