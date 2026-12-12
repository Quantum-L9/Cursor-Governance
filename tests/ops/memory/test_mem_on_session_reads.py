"""MEM-ON (CANONICAL_LAW MEMORY_ON_V1 item 2): bounded hook-lane reads at SessionStart.

What is proved, with fakes only (no network, no credential):

- the ``cursor-session-start`` envelope admits ``hydrate`` and ``search`` with
  a read bound (``max_read_records`` 40, ``max_token_budget`` 2000) and still
  admits no write;
- a larger hydrate or search is refused before any process or call;
- on the hosted carrier the SessionStart hydrate reads the hosted store through
  ``memory.hydrate`` (CG-HOOK-HOSTED-READ #2014) and never spawns the local
  CLI; a refusal is ``REJECTED`` and a transport failure is reported, never
  queued;
- off the hosted carrier hydrate keeps the local CLI path;
- the registry refuses a read bound on a surface that cannot read records.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from memory_boundary_fixtures import hydration_payload

from ops.memory import hosted_hook_transport as hht
from ops.memory.control_plane_client import MemoryControlPlaneClient, OutcomeStatus
from ops.memory.hook_carrier import CARRIER_ENV
from ops.memory.hook_envelope import REJECTED_PREFIX, _parse, envelope_for

NS = "cursor-governance"
#: The SessionStart surface that admits hydrate today. claude-session-start gets
#: the same bound once its envelope admits hydrate (held with the auditor-owned
#: MEM-G6 envelope test, AUD-PATCH-ROUTE).
SURFACE = "cursor-session-start"


class StubTransport:
    """Stands in for HostedHookTransport; records each read."""

    def __init__(self, result: hht.HostedResult) -> None:
        self.result = result
        self.reads: list[tuple[str, dict[str, Any]]] = []

    def read(self, operation: str, arguments: dict[str, Any]) -> hht.HostedResult:
        self.reads.append((operation, dict(arguments)))
        return self.result


def _ok() -> hht.HostedResult:
    return hht.HostedResult(hht.VERDICT_OK, "memory.hydrate", payload=hydration_payload("r1"))


def _client(bound, fake_cli, transport, surface: str | None = SURFACE):
    return MemoryControlPlaneClient(
        bound, runner=fake_cli.run, session_id="sess-1", surface=surface, hosted_transport=transport
    )


def _hydrate(client: MemoryControlPlaneClient, tmp_path: Path, **kw: Any):
    return client.hydrate(
        "session start",
        workspace=str(tmp_path),
        write_namespace_hint=NS,
        read_namespace_hints=[NS, "shared-ns"],
        token_budget=kw.pop("token_budget", 2000),
        max_records=kw.pop("max_records", 40),
    )


# --- envelope -----------------------------------------------------------------


def test_session_start_envelope_admits_bounded_reads_and_no_write() -> None:
    envelope = envelope_for(SURFACE)
    assert {"health", "hydrate", "search"} <= envelope.allowed_operations
    assert not envelope.allowed_operations & {"write", "ingest_candidate", "close"}
    assert envelope.max_read_records == 40
    assert envelope.max_token_budget == 2000
    assert envelope.max_records == 0 and envelope.max_bytes == 0


@pytest.mark.parametrize(
    ("kwargs", "named"),
    [({"read_records": 41}, "max_read_records=40"), ({"token_budget": 2001}, "max_token_budget")],
)
def test_a_read_past_the_bound_is_refused(kwargs: dict[str, int], named: str) -> None:
    reason = envelope_for(SURFACE).violation("hydrate", **kwargs)
    assert reason is not None and reason.startswith(REJECTED_PREFIX) and named in reason


def test_a_read_at_the_bound_is_admitted() -> None:
    assert envelope_for(SURFACE).violation("hydrate", read_records=40, token_budget=2000) is None


def test_a_read_bound_on_a_surface_that_cannot_read_records_is_refused() -> None:
    document = {
        "read_operations": ["health", "hydrate"],
        "write_operations": ["write"],
        "surfaces": {
            "x": {
                "allowed_operations": ["health"],
                "max_records": 0,
                "max_bytes": 0,
                "max_read_records": 5,
            }
        },
    }
    with pytest.raises(ValueError, match="permits no hydrate or search"):
        _parse(document)


def test_client_refuses_an_oversized_hydrate_before_any_call(
    bound, fake_cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(CARRIER_ENV, "hosted")
    transport = StubTransport(_ok())
    outcome = _hydrate(_client(bound, fake_cli, transport), tmp_path, max_records=41)
    assert outcome.status is OutcomeStatus.REJECTED
    assert transport.reads == [] and fake_cli.calls == []


# --- hosted read ----------------------------------------------------------------


def test_hosted_carrier_hydrate_reads_the_hosted_store(
    bound, fake_cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(CARRIER_ENV, "hosted")
    transport = StubTransport(_ok())
    outcome = _hydrate(_client(bound, fake_cli, transport), tmp_path)
    assert outcome.ok, outcome.error
    assert outcome.receipt.sections[0].content == "canonical context"
    assert fake_cli.calls == [], "the local CLI is container scratch on the hosted carrier"
    assert transport.reads == [
        (
            "hydrate",
            {
                "task": "session start",
                "namespaces": [NS, "shared-ns"],
                "token_budget": 2000,
                "max_records": 40,
            },
        )
    ]


def test_hosted_refusal_is_rejected(
    bound, fake_cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(CARRIER_ENV, "hosted")
    refused = hht.HostedResult(hht.VERDICT_REFUSED, "memory.hydrate", reason="forbidden")
    outcome = _hydrate(_client(bound, fake_cli, StubTransport(refused)), tmp_path)
    assert outcome.status is OutcomeStatus.REJECTED
    assert "hosted refusal" in (outcome.error or "")


def test_hosted_unavailable_is_reported_and_nothing_is_queued(
    bound, fake_cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(CARRIER_ENV, "hosted")
    down = hht.HostedResult(hht.VERDICT_UNAVAILABLE, "memory.hydrate", reason="URLError")
    outcome = _hydrate(_client(bound, fake_cli, StubTransport(down)), tmp_path)
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE
    assert not (tmp_path / ".l9" / "memory" / "relay").exists()


@pytest.mark.parametrize("carrier", ["local", "relay"])
def test_local_and_relay_carriers_keep_the_cli_path(
    bound, fake_cli, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, carrier: str
) -> None:
    monkeypatch.setenv(CARRIER_ENV, carrier)
    fake_cli.reply("hydrate", 0, hydration_payload("r1"))
    transport = StubTransport(_ok())
    _hydrate(_client(bound, fake_cli, transport), tmp_path)
    assert transport.reads == []
    assert fake_cli.last("hydrate"), "hydrate went through the local CLI"
