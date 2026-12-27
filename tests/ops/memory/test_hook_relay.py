"""Relay hook carrier (CANONICAL_LAW §8.11): hook records go to the shared store via the agent.

On a relay surface the hook lane must open no local store, queue each
envelope-admitted record with the exact account-connector arguments, report
``RELAYED`` (never ``OK``), and keep the envelope as the bound on what may be
queued. Local surfaces are unchanged.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from memory_boundary_fixtures import FakeMemoryCli

from ops.memory import relay
from ops.memory.control_plane_client import MemoryControlPlaneClient, OutcomeStatus
from ops.memory.hook_carrier import CARRIER_ENV, CarrierError, resolve_carrier
from ops.memory.runtime_binding import RuntimeBinding

NS = "cursor-governance"


@pytest.fixture(autouse=True)
def _repository_root(tmp_path: Path) -> None:
    """The relay places its outbox only in a repository root (relay_dir bound)."""
    (tmp_path / ".git").mkdir()


@pytest.fixture
def relay_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(CARRIER_ENV, "relay")


def _client(bound: RuntimeBinding, cli: FakeMemoryCli, surface: str | None = None):
    return MemoryControlPlaneClient(bound, runner=cli.run, session_id="sess-1", surface=surface)


# --- carrier decision --------------------------------------------------------


def _unbound(_name: str, _env: object) -> bool:
    """The hook credential does not bind (no host profile decides a test)."""
    return False


def test_carrier_defaults_to_relay_only_on_a_cloud_container() -> None:
    assert resolve_carrier({"CLAUDE_CODE_REMOTE": "true"}, binder=_unbound) == "relay"
    assert resolve_carrier({}, binder=_unbound) == "local"
    assert resolve_carrier({"CLAUDE_CODE_REMOTE": "false"}, binder=_unbound) == "local"


def test_explicit_carrier_wins_in_both_directions() -> None:
    assert resolve_carrier({CARRIER_ENV: "local", "CLAUDE_CODE_REMOTE": "true"}) == "local"
    assert resolve_carrier({CARRIER_ENV: "RELAY"}) == "relay"


def test_unknown_carrier_is_refused_not_guessed() -> None:
    with pytest.raises(CarrierError, match="names no hook carrier"):
        resolve_carrier({CARRIER_ENV: "remote"})


def test_unknown_carrier_fails_the_write_closed(bound, fake_cli, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(CARRIER_ENV, "remote")
    outcome = _client(bound, fake_cli).write(
        "fact", workspace=str(tmp_path), namespace=NS, memory_class="decision"
    )
    assert outcome.status is OutcomeStatus.BINDING_FAILED
    assert "names no hook carrier" in (outcome.error or "")
    assert fake_cli.calls == []
    assert not relay.relay_dir(tmp_path).exists()


# --- relay: nothing local, exact connector arguments -------------------------


@pytest.mark.usefixtures("relay_env")
def test_write_is_queued_for_write_agent_and_spawns_nothing(bound, fake_cli, tmp_path) -> None:
    outcome = _client(bound, fake_cli).write(
        "Hook lane writes reach the shared store through the relay.",
        workspace=str(tmp_path),
        namespace=NS,
        memory_class="decision",
        tags=("topic:memory",),
        idempotency_key="k-1",
        source_id="PR#1",
    )
    assert outcome.status is OutcomeStatus.RELAYED
    assert not outcome.ok, "a queued record is not a committed record"
    assert outcome.fault_class == "none"
    assert fake_cli.calls == [], "a relay surface must never spawn the local runtime"
    (entry,) = relay.pending(tmp_path)
    assert entry["tool"] == "memory.write_agent"
    assert entry["arguments"] == {
        "namespace": NS,
        "content": "Hook lane writes reach the shared store through the relay.",
        "memory_class": "decision",
        # No hook-surface: tag: the memory server stamps it (l9-graphite-memory 3.2.0).
        "tags": ["topic:memory", "carrier:relay"],
        "idempotency_key": "k-1",
        "source_id": "PR#1",
    }
    assert entry["id"] in (outcome.error or "")


@pytest.mark.usefixtures("relay_env")
def test_close_and_candidate_map_to_their_connector_tools(bound, fake_cli, tmp_path) -> None:
    client = _client(bound, fake_cli)
    closed = client.close(
        workspace=str(tmp_path),
        namespace=NS,
        summary="session closed",
        capsule_digest="d" * 64,
        idempotency_key="close:1",
    )
    candidate = {"source": {"namespace": NS, "repository": "Quantum-L9/X"}, "knowledge": {}}
    admitted = client.ingest_candidate(candidate, workspace=str(tmp_path))
    assert {closed.status, admitted.status} == {OutcomeStatus.RELAYED}
    tools = {row["operation"]: row for row in relay.pending(tmp_path)}
    assert tools["close"]["tool"] == "memory.close"
    assert tools["close"]["arguments"] == {
        "namespace": NS,
        "summary": "session closed",
        "session_id": "sess-1",
        "capsule_digest": "d" * 64,
        "idempotency_key": "close:1",
    }
    assert tools["ingest_candidate"]["tool"] == "memory.ingest_governed_candidate"
    assert tools["ingest_candidate"]["arguments"] == {"candidate": candidate}
    assert fake_cli.calls == []


@pytest.mark.usefixtures("relay_env")
def test_dry_run_and_distill_open_no_store_and_queue_nothing(bound, fake_cli, tmp_path) -> None:
    client = _client(bound, fake_cli)
    dry = client.write(
        "x", workspace=str(tmp_path), namespace=NS, memory_class="decision", dry_run=True
    )
    source = tmp_path / "excerpt.txt"
    source.write_text("redacted excerpt\n", encoding="utf-8")
    distilled = client.distill(workspace=str(tmp_path), namespace=NS, source_path=source)
    assert dry.status is OutcomeStatus.NOT_COMMITTED
    assert distilled.status is OutcomeStatus.NOT_COMMITTED
    assert "relay carrier" in (distilled.error or "")
    assert fake_cli.calls == []
    assert relay.pending(tmp_path) == []


@pytest.mark.usefixtures("relay_env")
def test_the_envelope_still_bounds_what_may_be_queued(bound, fake_cli, tmp_path) -> None:
    client = _client(bound, fake_cli, surface="claude-governance-handoff")  # max 1 record
    wrong_class = client.write(
        "x", workspace=str(tmp_path), namespace=NS, memory_class="decision", source_id="PR#1"
    )
    assert wrong_class.status is OutcomeStatus.REJECTED
    first = client.write(
        "published",
        workspace=str(tmp_path),
        namespace=NS,
        memory_class="observation",
        source_id="PR#1",
    )
    second = client.write(
        "again", workspace=str(tmp_path), namespace=NS, memory_class="observation", source_id="PR#1"
    )
    assert first.status is OutcomeStatus.RELAYED
    assert second.status is OutcomeStatus.REJECTED, "a queued record counts against max_records"
    assert len(relay.pending(tmp_path)) == 1
    assert relay.pending(tmp_path)[0]["surface"] == "claude-governance-handoff"


@pytest.mark.usefixtures("relay_env")
def test_the_same_record_queued_twice_is_one_obligation(bound, fake_cli, tmp_path) -> None:
    for _ in range(2):
        _client(bound, fake_cli).write(
            "same fact", workspace=str(tmp_path), namespace=NS, memory_class="insight"
        )
    assert len(relay.pending(tmp_path)) == 1


def test_local_surface_is_unchanged(bound, fake_cli, tmp_path) -> None:
    # The suite-wide conftest pins the local carrier; the CLI is spawned as before.
    fake_cli.reply("write", 1, None, "StoreError: down")
    outcome = _client(bound, fake_cli).write(
        "x", workspace=str(tmp_path), namespace=NS, memory_class="decision"
    )
    assert fake_cli.calls, "a local surface still uses the bound runtime"
    assert outcome.status is not OutcomeStatus.RELAYED
    assert not relay.relay_dir(tmp_path).exists()


# --- acknowledgements --------------------------------------------------------


def _queue(tmp_path: Path) -> str:
    entry = relay.enqueue(
        tmp_path,
        surface="claude-governance-handoff",
        operation="write",
        arguments={"namespace": NS, "content": "c"},
    )
    return str(entry["id"])


def test_ack_with_a_connector_receipt_clears_the_entry(tmp_path) -> None:
    ident = _queue(tmp_path)
    receipt = str(uuid.uuid4())
    row = relay.ack(tmp_path, ident, receipt, "admitted")
    assert row["receipt_id"] == receipt
    assert relay.pending(tmp_path) == []
    assert relay.ack(tmp_path, ident, str(uuid.uuid4()), "admitted")["receipt_id"] == receipt, (
        "first ack wins"
    )


@pytest.mark.parametrize("bad", ["", "done", "12345", "receipt-ok"])
def test_ack_refuses_anything_but_a_receipt_uuid(tmp_path, bad) -> None:
    ident = _queue(tmp_path)
    with pytest.raises(relay.RelayError, match="not a connector receipt id"):
        relay.ack(tmp_path, ident, bad, "admitted")
    assert len(relay.pending(tmp_path)) == 1


def test_ack_refuses_an_unknown_entry(tmp_path) -> None:
    _queue(tmp_path)
    with pytest.raises(relay.RelayError, match="no outbox entry"):
        relay.ack(tmp_path, "0" * 16, str(uuid.uuid4()), "admitted")


def test_unrelayed_operation_is_refused(tmp_path) -> None:
    with pytest.raises(relay.RelayError, match="is not relayed"):
        relay.enqueue(tmp_path, surface=None, operation="distill", arguments={})


def test_cli_ack_and_status(tmp_path, capsys) -> None:
    ident = _queue(tmp_path)
    assert (
        relay.main(
            [
                "--workspace",
                str(tmp_path),
                "ack",
                ident,
                "--receipt",
                "nope",
                "--status",
                "admitted",
            ]
        )
        == 1
    )
    assert "REFUSED" in capsys.readouterr().err
    receipt = str(uuid.uuid4())
    assert (
        relay.main(
            [
                "--workspace",
                str(tmp_path),
                "ack",
                ident,
                "--receipt",
                receipt,
                "--status",
                "admitted",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert relay.main(["--workspace", str(tmp_path), "status"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "total": 1,
        "acked": 1,
        "rejected": 0,
        "pending": 0,
    }


def test_instruction_names_the_tool_arguments_and_ack(tmp_path) -> None:
    ident = _queue(tmp_path)
    text = relay.instruction(tmp_path, relay.pending(tmp_path))
    assert "memory.write_agent" in text
    assert '"content": "c"' in text
    assert (
        f"python -m ops.memory.relay ack {ident} --receipt <receipt_id> --status <status>" in text
    )
    assert "no memory.ingest, no operator CLI write" in text


# --- review findings on #1008 -------------------------------------------------


def test_workspace_is_accepted_before_or_after_the_subcommand(tmp_path, capsys) -> None:
    ident = _queue(tmp_path)
    receipt = str(uuid.uuid4())
    # The order the Stop hook's instruction uses, and the order this module documents.
    assert (
        relay.main(
            [
                "ack",
                ident,
                "--receipt",
                receipt,
                "--status",
                "admitted",
                "--workspace",
                str(tmp_path),
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert relay.main(["--workspace", str(tmp_path), "status"]) == 0
    assert json.loads(capsys.readouterr().out)["pending"] == 0


def test_the_instruction_command_parses_as_printed(tmp_path, capsys) -> None:
    import shlex

    ident = _queue(tmp_path)
    text = relay.instruction(tmp_path, relay.pending(tmp_path))
    line = next(row for row in text.splitlines() if "ops.memory.relay" in row)
    argv = shlex.split(line.split("then:", 1)[1])[3:]  # drop "python -m ops.memory.relay"
    receipt = str(uuid.uuid4())
    argv = [receipt if part == "<receipt_id>" else part for part in argv]
    argv = ["admitted" if part == "<status>" else part for part in argv]
    assert relay.main(argv) == 0
    assert relay.pending(tmp_path) == []
    assert ident in capsys.readouterr().out


def _obligation(tmp_path: Path, *, key: str) -> None:
    from ops.graphiti.hydration import session_latches as latches

    latches.write_receipt(
        tmp_path,
        "sess-1",
        {
            "status": latches.STATUS_CLOSE_INCOMPLETE,
            "close_idempotency_key": key,
            "failure_class": "pending_close",
            "write_count": 0,
        },
    )


def test_acking_a_relayed_close_discharges_the_session_obligation(tmp_path) -> None:
    from ops.graphiti.hydration import session_latches as latches

    _obligation(tmp_path, key="close:1")
    entry = relay.enqueue(
        tmp_path,
        surface="claude-session-end",
        operation="close",
        arguments={
            "namespace": NS,
            "summary": "s",
            "session_id": "sess-1",
            "idempotency_key": "close:1",
        },
    )
    assert latches.receipt_is_close_gap(latches.load_close_receipt(tmp_path, "sess-1"))
    receipt = str(uuid.uuid4())
    relay.ack(tmp_path, str(entry["id"]), receipt, "complete")
    closed = latches.load_close_receipt(tmp_path, "sess-1")
    assert latches.receipt_is_successful_close(closed)
    assert closed["canonical_operation_id"] == receipt


def test_a_close_ack_for_another_key_leaves_the_obligation_open(tmp_path) -> None:
    from ops.graphiti.hydration import session_latches as latches

    _obligation(tmp_path, key="close:other")
    entry = relay.enqueue(
        tmp_path,
        surface="claude-session-end",
        operation="close",
        arguments={
            "namespace": NS,
            "summary": "s",
            "session_id": "sess-1",
            "idempotency_key": "close:1",
        },
    )
    relay.ack(tmp_path, str(entry["id"]), str(uuid.uuid4()), "complete")
    assert latches.receipt_is_close_gap(latches.load_close_receipt(tmp_path, "sess-1"))


# --- path bounds (SonarCloud S2083 / S8707 on #1008) --------------------------


def test_relay_dir_refuses_a_directory_that_is_not_a_repository(tmp_path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(relay.RelayError, match="not a repository root"):
        relay.relay_dir(plain)


def test_relay_dir_refuses_a_relay_path_that_escapes_the_repository(tmp_path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    (tmp_path / ".l9").mkdir()
    (tmp_path / ".l9" / "memory").symlink_to(outside, target_is_directory=True)
    with pytest.raises(relay.RelayError, match="escapes"):
        relay.relay_dir(tmp_path)


@pytest.mark.parametrize("name", ["../outbox.jsonl", "other.json", "/etc/passwd"])
def test_relay_file_opens_only_its_fixed_names(tmp_path, name) -> None:
    with pytest.raises(relay.RelayError):
        relay.relay_file(relay.relay_dir(tmp_path), name)


def test_cli_refuses_a_workspace_that_is_not_a_repository(tmp_path, capsys) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    assert relay.main(["--workspace", str(plain), "status"]) == 1
    assert "not a repository root" in capsys.readouterr().err


# --- refusals ----------------------------------------------------------------


def test_a_recorded_refusal_settles_the_entry_and_stays_visible(tmp_path, capsys) -> None:
    ident = _queue(tmp_path)
    reason = "supersession refused: superseded record does not exist: 273f1156"
    argv = ["--workspace", str(tmp_path), "reject", ident, "--refusal", reason]
    assert relay.main(argv) == 0
    capsys.readouterr()
    assert relay.pending(tmp_path) == []
    assert relay.rejects(tmp_path)[ident]["refusal"] == reason
    assert relay.main(["--workspace", str(tmp_path), "status"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "total": 1,
        "acked": 0,
        "rejected": 1,
        "pending": 0,
    }


def test_a_refusal_must_quote_a_reason(tmp_path) -> None:
    ident = _queue(tmp_path)
    with pytest.raises(relay.RelayError, match="must quote"):
        relay.reject(tmp_path, ident, "  ")
    assert len(relay.pending(tmp_path)) == 1


def test_an_acknowledged_entry_cannot_be_rejected(tmp_path) -> None:
    ident = _queue(tmp_path)
    relay.ack(tmp_path, ident, str(uuid.uuid4()), "admitted")
    with pytest.raises(relay.RelayError, match="already acknowledged"):
        relay.reject(tmp_path, ident, "late refusal")


def test_instruction_names_the_refusal_route(tmp_path) -> None:
    _queue(tmp_path)
    text = relay.instruction(tmp_path, relay.pending(tmp_path))
    assert "python -m ops.memory.relay reject" in text


# --- MEM-G3: an ack records the settled status, and only an allowed one -------


def test_ack_records_the_settled_status(tmp_path) -> None:
    ident = _queue(tmp_path)
    row = relay.ack(tmp_path, ident, str(uuid.uuid4()), "Duplicate")
    assert row["status"] == "duplicate"
    assert relay.acks(tmp_path)[ident]["status"] == "duplicate"


@pytest.mark.parametrize("status", ["", "committed", "quarantined", "rejected", "superseded"])
def test_an_ack_without_an_allowed_status_is_refused_and_stays_owed(tmp_path, status) -> None:
    ident = _queue(tmp_path)
    with pytest.raises(relay.RelayError, match="does not settle 'write'"):
        relay.ack(tmp_path, ident, str(uuid.uuid4()), status)
    assert relay.acks(tmp_path) == {}
    assert [row["id"] for row in relay.pending(tmp_path)] == [ident]


def test_cli_ack_refuses_a_status_that_does_not_settle(tmp_path, capsys) -> None:
    ident = _queue(tmp_path)
    receipt = str(uuid.uuid4())
    argv = ["--workspace", str(tmp_path), "ack", ident, "--receipt", receipt]
    assert relay.main([*argv, "--status", "pending"]) == 1
    assert "REFUSED" in capsys.readouterr().err
    assert len(relay.pending(tmp_path)) == 1
    with pytest.raises(SystemExit):
        relay.main(argv)  # --status is required
    capsys.readouterr()


def test_close_ack_requires_complete(tmp_path) -> None:
    entry = relay.enqueue(
        tmp_path,
        surface="claude-session-end",
        operation="close",
        arguments={"namespace": NS, "summary": "s"},
    )
    ident = str(entry["id"])
    for status in ("partial", "admitted", "superseded"):
        with pytest.raises(relay.RelayError, match="does not settle 'close'"):
            relay.ack(tmp_path, ident, str(uuid.uuid4()), status)
    assert relay.ack(tmp_path, ident, str(uuid.uuid4()), "complete")["status"] == "complete"


def test_superseded_settles_only_a_record_that_asked_for_supersession() -> None:
    plain = {"namespace": NS, "content": "c"}
    assert not relay.is_settled("write", plain, "superseded")
    assert relay.is_settled("write", {**plain, "supersedes": ["r"]}, "superseded")
    candidate = {"candidate": {"source": {}, "supersedes": ["prev"]}}
    assert relay.is_settled("ingest_candidate", candidate, "superseded")
    assert not relay.is_settled("ingest_candidate", {"candidate": {"source": {}}}, "superseded")
    assert not relay.is_settled("close", {"supersedes": ["prev"]}, "superseded")
    assert not relay.is_settled("distill", {}, "complete")


def test_a_legacy_ack_row_without_status_still_reads_as_acknowledged(tmp_path) -> None:
    ident = _queue(tmp_path)
    receipt = str(uuid.uuid4())
    acks_path = relay.relay_dir(tmp_path) / relay.ACKS_NAME
    acks_path.write_text(
        json.dumps({"id": ident, "receipt_id": receipt, "acked_at": "2026-12-01T00:00:00+00:00"})
        + "\n",
        encoding="utf-8",
    )
    assert relay.pending(tmp_path) == []
    assert relay.acks(tmp_path)[ident]["receipt_id"] == receipt
    assert "status" not in relay.acks(tmp_path)[ident]
    # A repeat ack returns the recorded row unchanged (first ack wins).
    assert relay.ack(tmp_path, ident, str(uuid.uuid4()), "admitted")["receipt_id"] == receipt
