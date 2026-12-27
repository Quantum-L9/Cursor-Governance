"""MemoryControlPlaneClient: one CLI call per operation, exit code + receipt = verdict."""

from __future__ import annotations

import json

import pytest
from memory_boundary_fixtures import (
    EXPECTED_VERSION,
    FakeMemoryCli,
    close_payload,
    error_stderr,
    health_payload,
    hydration_payload,
    search_payload,
)

from ops.memory.control_plane_client import (
    FAULT_CANONICAL,
    FAULT_ENVIRONMENT,
    FAULT_NONE,
    MemoryControlPlaneClient,
    OutcomeStatus,
)
from ops.memory.runtime_binding import STATUS_UNBOUND, RuntimeBinding

WS = "/tmp/workspace"


def client(bound: RuntimeBinding, cli: FakeMemoryCli) -> MemoryControlPlaneClient:
    return MemoryControlPlaneClient(bound, runner=cli.run, session_id="session-9")


# ---------------------------------------------------------------------------
# Hydration (S-07 failure taxonomy)
# ---------------------------------------------------------------------------


def test_hydrate_hit_requests_fan_in_and_reports_ok(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 0, hydration_payload("r1"))
    outcome = client(bound, fake_cli).hydrate(
        "resume task",
        workspace=WS,
        write_namespace_hint="cursor-governance",
        read_namespace_hints=("cursor-governance", "l9-workspace"),
        task_signature="sig",
    )
    assert outcome.status is OutcomeStatus.OK
    assert outcome.receipt.record_ids == ("r1",)
    argv = fake_cli.last("hydrate")
    assert argv[2] == "resume task"
    assert argv[argv.index("--group-id") + 1] == "cursor-governance"
    assert argv.count("--namespace") == 2
    assert fake_cli.calls[-1][1] == WS
    evidence = outcome.integration_receipt
    assert evidence["operation"] == "hydrate"
    assert evidence["transport"] == "cli"
    assert evidence["requested_namespaces"] == ["cursor-governance", "l9-workspace"]
    assert evidence["canonical_receipt_id"] == "11111111-1111-1111-1111-111111111111"
    assert evidence["task_signature"] == "sig"
    assert "content" not in json.dumps(evidence)


def test_hydrate_no_hits_is_not_an_error(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 0, hydration_payload())
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.NO_HITS
    assert outcome.error is None


def test_hydrate_unauthorized_namespace_is_explicit(bound, fake_cli) -> None:
    fake_cli.reply(
        "hydrate", 1, None, error_stderr("AuthorizationError", "not authorized to read 'x'")
    )
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns", "x")
    )
    assert outcome.status is OutcomeStatus.UNAUTHORIZED_NAMESPACE
    assert "not authorized" in (outcome.error or "")


def test_hydrate_store_failure_is_canonical_unavailable_not_empty(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 1, None, error_stderr("StoreError", "database locked"))
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE


def test_hydrate_failed_receipt_is_canonical_unavailable(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 1, hydration_payload(status="failed"))
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE


def test_hydrate_timeout_is_timeout(bound, fake_cli) -> None:
    fake_cli.timeout_on.add("hydrate")
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.TIMEOUT


def test_hydrate_garbage_is_invalid_receipt(bound, fake_cli) -> None:
    fake_cli.on("hydrate", lambda _a, _s: (0, {"unexpected": True}, ""))
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.INVALID_RECEIPT


# ---------------------------------------------------------------------------
# Health (INV-04 / INV-05)
# ---------------------------------------------------------------------------


def test_health_projection_down_does_not_erase_canonical_truth(bound, fake_cli) -> None:
    fake_cli.reply("health", 1, health_payload(projection="http", projection_healthy=False))
    outcome = client(bound, fake_cli).health()
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert outcome.receipt.canonical_ready is True
    assert outcome.integration_receipt["projection_status"] == "unhealthy"


def test_health_store_down_is_unavailable_whatever_projection_says(bound, fake_cli) -> None:
    fake_cli.reply(
        "health", 1, health_payload(store_healthy=False, projection="http", projection_healthy=True)
    )
    outcome = client(bound, fake_cli).health()
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE


# ---------------------------------------------------------------------------
# Candidate ingress (write taxonomy)
# ---------------------------------------------------------------------------


def candidate() -> dict[str, object]:
    return {"kind": "MemoryCandidate", "source": {"namespace": "cursor-governance"}}


def candidate_receipt(status: str, record_id: str | None = "r1") -> dict[str, object]:
    return {
        "status": status,
        "candidate_id": "c1",
        "namespace": "cursor-governance",
        "record_id": record_id,
        "write_receipt_id": "w1",
        "storage_committed": status != "rejected",
    }


def test_candidate_accepted_sends_payload_on_stdin(bound, fake_cli) -> None:
    fake_cli.reply("ingest-governed-candidate", 0, candidate_receipt("admitted"))
    outcome = client(bound, fake_cli).ingest_candidate(candidate(), workspace=WS)
    assert outcome.status is OutcomeStatus.OK
    _argv, _cwd, stdin = fake_cli.calls[-1]
    assert json.loads(stdin or "")["kind"] == "MemoryCandidate"
    assert outcome.integration_receipt["requested_namespaces"] == ["cursor-governance"]


def test_candidate_carries_its_namespace_request_to_the_local_runtime(bound, fake_cli) -> None:
    """The bound ``ingest-governed-candidate`` has no ``--group-id``.

    Without a request the local runtime grants only the working directory's registry
    namespace and refuses a candidate for the organization namespace (ADR-111). The
    candidate's own namespace reaches the runtime as its explicit-request variable, and
    no other command's environment carries it.
    """
    seen: list[tuple[str, str | None]] = []

    def run(argv, *, cwd=None, input_text=None, timeout=30.0, env=None):
        seen.append((argv[1], (env or {}).get("L9_MEMORY_NAMESPACE")))
        return fake_cli.run(argv, cwd=cwd, input_text=input_text, timeout=timeout, env=env)

    fake_cli.reply("ingest-governed-candidate", 0, candidate_receipt("admitted"))
    fake_cli.reply("close", 0, close_payload())
    scoped = MemoryControlPlaneClient(bound, runner=run, env={})
    org = candidate()
    org["source"] = {**org["source"], "namespace": "quantum-l9"}
    assert scoped.ingest_candidate(org, workspace=WS).status is OutcomeStatus.OK
    scoped.close(workspace=WS, namespace="quantum-l9", summary="done")
    assert ("ingest-governed-candidate", "quantum-l9") in seen
    assert [ns for command, ns in seen if command != "ingest-governed-candidate"] == [None] * (
        len(seen) - 1
    )


def test_candidate_duplicate_retry_is_ok_with_same_record(bound, fake_cli) -> None:
    fake_cli.reply("ingest-governed-candidate", 0, candidate_receipt("duplicate"))
    outcome = client(bound, fake_cli).ingest_candidate(candidate(), workspace=WS)
    assert outcome.status is OutcomeStatus.OK
    assert outcome.receipt.record_id == "r1"


def test_candidate_rejected_and_quarantined_stay_visible(bound, fake_cli) -> None:
    fake_cli.reply("ingest-governed-candidate", 7, candidate_receipt("rejected", None))
    assert (
        client(bound, fake_cli).ingest_candidate(candidate(), workspace=WS).status
        is OutcomeStatus.REJECTED
    )
    fake_cli.reply("ingest-governed-candidate", 0, candidate_receipt("quarantined"))
    assert (
        client(bound, fake_cli).ingest_candidate(candidate(), workspace=WS).status
        is OutcomeStatus.QUARANTINED
    )


def test_candidate_exit_zero_without_record_is_invalid(bound, fake_cli) -> None:
    fake_cli.reply("ingest-governed-candidate", 0, candidate_receipt("admitted", None))
    outcome = client(bound, fake_cli).ingest_candidate(candidate(), workspace=WS)
    assert outcome.status is OutcomeStatus.INVALID_RECEIPT


# ---------------------------------------------------------------------------
# Close (INV-06: only a canonical receipt closes)
# ---------------------------------------------------------------------------


def test_close_committed_only_on_exit_zero_and_complete_receipt(bound, fake_cli) -> None:
    fake_cli.reply("close", 0, close_payload())
    outcome = client(bound, fake_cli).close(
        workspace=WS,
        namespace="cursor-governance",
        summary="done",
        capsule_digest="abc",
        idempotency_key="close:session-9",
    )
    assert outcome.status is OutcomeStatus.OK
    argv = fake_cli.last("close")
    assert argv[argv.index("--session-id") + 1] == "session-9"
    assert argv[argv.index("--idempotency-key") + 1] == "close:session-9"
    assert argv[argv.index("--capsule-digest") + 1] == "abc"


def test_close_replay_is_ok_and_marked(bound, fake_cli) -> None:
    fake_cli.reply("close", 0, close_payload(replayed=True))
    outcome = client(bound, fake_cli).close(
        workspace=WS, namespace="cursor-governance", summary="s"
    )
    assert outcome.ok and outcome.receipt.replayed is True


def test_close_dry_run_is_not_committed(bound, fake_cli) -> None:
    fake_cli.reply("close", 3, close_payload(status="partial", record_id=None))
    outcome = client(bound, fake_cli).close(
        workspace=WS, namespace="cursor-governance", summary="s", dry_run=True
    )
    assert outcome.status is OutcomeStatus.NOT_COMMITTED


def test_close_rejected_is_rejected(bound, fake_cli) -> None:
    fake_cli.reply("close", 2, close_payload(status="failed", record_id=None))
    outcome = client(bound, fake_cli).close(
        workspace=WS, namespace="cursor-governance", summary="s"
    )
    assert outcome.status is OutcomeStatus.REJECTED


def test_close_exit_zero_with_no_record_is_invalid_not_success(bound, fake_cli) -> None:
    fake_cli.reply("close", 0, close_payload(status="partial", record_id=None))
    outcome = client(bound, fake_cli).close(
        workspace=WS, namespace="cursor-governance", summary="s"
    )
    assert outcome.status is OutcomeStatus.INVALID_RECEIPT


def test_close_timeout_is_unknown_not_success(bound, fake_cli) -> None:
    fake_cli.timeout_on.add("close")
    outcome = client(bound, fake_cli).close(
        workspace=WS, namespace="cursor-governance", summary="s"
    )
    assert outcome.status is OutcomeStatus.TIMEOUT


# ---------------------------------------------------------------------------
# Conflicts / phase lock come from canonical receipts
# ---------------------------------------------------------------------------


def test_conflicts_and_phase_lock_are_canonical_receipts(bound, fake_cli) -> None:
    fake_cli.reply(
        "conflicts",
        2,
        {
            "namespace": "ns",
            "conflicts": [{"left_record_id": "a", "right_record_id": "b"}],
            "snapshot_digest": "f" * 64,
            "checked_record_count": 2,
        },
    )
    fake_cli.reply(
        "phase-lock",
        2,
        {
            "lock_id": "l",
            "namespace": "ns",
            "task_signature": "sig-0001",
            "granted": False,
            "expires_at": "2026-09-05T00:00:00+00:00",
            "snapshot_digest": "f" * 64,
        },
    )
    fake_cli.reply(
        "verify-phase-lock",
        0,
        {
            "namespace": "ns",
            "task_signature": "sig-0001",
            "valid": True,
            "reasons": ["phase lock is current and conflict-free"],
            "current_snapshot_digest": "f" * 64,
        },
    )
    c = client(bound, fake_cli)
    conflicts = c.conflicts(workspace=WS, namespace="ns")
    assert conflicts.ok and conflicts.receipt.has_conflicts is True
    lock = c.phase_lock(workspace=WS, namespace="ns", task_signature="sig-0001")
    assert lock.status is OutcomeStatus.REJECTED and lock.receipt.granted is False
    verify = c.verify_phase_lock(workspace=WS, namespace="ns", task_signature="sig-0001")
    assert verify.ok and verify.receipt.valid is True


# ---------------------------------------------------------------------------
# Binding guard and provider isolation
# ---------------------------------------------------------------------------


def test_unbound_runtime_never_spawns_anything(fake_cli) -> None:
    unbound = RuntimeBinding(
        status=STATUS_UNBOUND,
        runtime_mode="pinned_environment",
        memory_package="l9-graphite-memory",
        expected_version=EXPECTED_VERSION,
        expected_contract_version="memory-control-plane/v1",
        manifest_path="m",
        reasons=(f"package version 2.1.0 does not match expected {EXPECTED_VERSION}",),
    )
    outcome = MemoryControlPlaneClient(unbound, runner=fake_cli.run).health()
    assert outcome.status is OutcomeStatus.BINDING_FAILED
    assert "2.1.0" in (outcome.error or "")
    assert fake_cli.calls == []


def test_binding_failed_is_an_environment_fault_not_memory_degradation(fake_cli) -> None:
    """ADR-0032: the binding is a bootstrap fact; canonical memory was never observed."""

    unbound = RuntimeBinding(
        status=STATUS_UNBOUND,
        runtime_mode="pinned_environment",
        memory_package="l9-graphite-memory",
        expected_version=EXPECTED_VERSION,
        expected_contract_version="memory-control-plane/v1",
        manifest_path="m",
        reasons=("package version 2.1.0 does not match expected " + EXPECTED_VERSION,),
        environment_heal="skipped:ci",
    )
    outcome = MemoryControlPlaneClient(unbound, runner=fake_cli.run).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.fault_class == FAULT_ENVIRONMENT
    assert outcome.environment_fault is True
    assert outcome.memory_degraded is False
    receipt = outcome.integration_receipt
    assert receipt["fault_class"] == FAULT_ENVIRONMENT
    assert receipt["environment_heal"] == "skipped:ci"


def test_canonical_failures_are_memory_degradation(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 1, hydration_payload(status="failed"))
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.status is OutcomeStatus.CANONICAL_UNAVAILABLE
    assert outcome.fault_class == FAULT_CANONICAL
    assert outcome.memory_degraded is True
    assert outcome.environment_fault is False


def test_ok_and_no_hits_carry_no_fault(bound, fake_cli) -> None:
    fake_cli.reply("hydrate", 0, hydration_payload())
    outcome = client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )
    assert outcome.fault_class == FAULT_NONE
    assert outcome.memory_degraded is False
    assert outcome.environment_fault is False


@pytest.mark.parametrize("variable", ["GRAPHITI_MCP_URL", "GRAPHITI_MCP_TOKEN"])
def test_client_ignores_provider_variables(bound, fake_cli, monkeypatch, variable) -> None:
    """Attack A: a fake provider in the environment changes nothing Cursor sends."""

    monkeypatch.setenv(variable, "http://fake-provider.invalid")
    fake_cli.reply("health", 0, health_payload())
    outcome = client(bound, fake_cli).health()
    assert outcome.ok
    assert "fake-provider" not in json.dumps(fake_cli.calls, default=str)


def test_cursor_client_lifecycle_is_memory_owned(bound, fake_cli) -> None:
    fake_cli.reply("client cursor status", 1, {"status": "unchanged", "reasons": ["not installed"]})
    fake_cli.reply("client cursor verify", 0, {"status": "complete", "tool_count": 30})
    c = client(bound, fake_cli)
    status = c.cursor_client_status(config_path="/tmp/mcp.json")
    assert status.status is OutcomeStatus.REJECTED and "not installed" in (status.error or "")
    assert c.cursor_client_verify(config_path="/tmp/mcp.json").ok
    argv = fake_cli.calls[-1][0]
    assert argv[1:4] == ["client", "cursor", "verify"] and "--path" in argv


# ---------------------------------------------------------------------------
# Namespace-restricted hook surface (post-publish governance handoff)
# ---------------------------------------------------------------------------


def test_governance_surface_refuses_a_repository_namespace_before_spawning(bound, fake_cli) -> None:
    """The governance handoff can only ever land in cursor-governance."""
    friction = MemoryControlPlaneClient(
        bound, runner=fake_cli.run, surface="claude-governance-handoff"
    )
    outcome = friction.write(
        "friction",
        workspace=WS,
        namespace="website-bot",
        memory_class="observation",
        source="claude-post-publish-governance-handoff",
        source_id="k",
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert "may write only to cursor-governance" in (outcome.error or "")
    assert fake_cli.calls == [], "the refusal happens client-side, before any process"


def test_a_dry_run_gets_the_same_namespace_verdict_as_the_real_write(bound, fake_cli) -> None:
    """Regression: the namespace check was skipped when records=0 (dry_run=True)."""
    client = MemoryControlPlaneClient(
        bound, runner=fake_cli.run, surface="claude-governance-handoff"
    )
    outcome = client.write(
        "governance",
        workspace=WS,
        namespace="website-bot",
        memory_class="observation",
        source="claude-post-publish-governance-handoff",
        source_id="k",
        dry_run=True,
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert "may write only to cursor-governance" in (outcome.error or "")
    assert fake_cli.calls == []


# ---------------------------------------------------------------------------
# Caller-reserved provenance (l9-graphite-memory 3.2.0): the server stamps the
# hook surface; the client sends no hook-surface:/surface:/actor:/claimed-* tag
# on either remote carrier.
# ---------------------------------------------------------------------------

_RESERVED = ("surface:", "hook-surface:", "actor:", "claimed-")


@pytest.mark.parametrize("carrier", ["hosted", "relay"])
@pytest.mark.parametrize(
    ("surface", "memory_class"),
    # Each hook envelope admits its own classes (ops/config/memory-hook-envelopes.json).
    [
        (None, "decision"),
        ("cursor-session-end", "decision"),
        ("claude-governance-handoff", "observation"),
    ],
)
def test_no_carrier_sends_a_caller_reserved_provenance_tag(
    bound, fake_cli, monkeypatch, carrier: str, surface: str | None, memory_class: str
) -> None:
    from ops.memory.hook_carrier import CARRIER_ENV  # noqa: PLC0415

    monkeypatch.setenv(CARRIER_ENV, carrier)
    sent: list[tuple[str, dict]] = []
    sentinel = object()

    def capture(operation: str, *, arguments: dict, **_: object) -> object:
        sent.append((operation, arguments))
        return sentinel

    c = MemoryControlPlaneClient(bound, runner=fake_cli.run, session_id="s", surface=surface)
    monkeypatch.setattr(c, "_batches_hosted", lambda: False)
    monkeypatch.setattr(c, "_hosted", capture)
    monkeypatch.setattr(c, "_enqueue", capture)
    outcome = c.write(
        "Hook lane writes carry no caller-reserved provenance tag.",
        workspace=WS,
        namespace="cursor-governance",
        memory_class=memory_class,
        tags=("topic:memory",),
        idempotency_key="k-1",
        source_id="PR#1",
    )
    assert outcome is sentinel
    assert fake_cli.calls == [], "a remote carrier never spawns the local runtime"
    ((operation, arguments),) = sent
    assert operation == "write"
    assert arguments["tags"] == ["topic:memory", f"carrier:{carrier}"]
    assert not any(t.startswith(_RESERVED) for t in arguments["tags"])


# ---------------------------------------------------------------------------
# MEM-G1: retrieval truth. A receipt that served nothing says "no memory
# exists" (NO_HITS) only when it proves it: complete, and nothing dropped or
# cut off. Every other empty answer is degraded or timed out, never absence.
# ---------------------------------------------------------------------------


def _empty_hydration(status: str = "complete", *, dropped: list[str] | None = None) -> dict:
    payload = hydration_payload(status=status)
    payload["sections"] = [
        {
            "memory_class": "semantic",
            "content": "",
            "record_ids": [],
            "tokens_estimated": 0,
            "highest_score": 0.0,
            **({} if dropped is None else {"dropped_record_ids": dropped}),
        }
    ]
    return payload


def _hydrate(bound, fake_cli, payload):
    fake_cli.reply("hydrate", 0, payload)
    return client(bound, fake_cli).hydrate(
        "t", workspace=WS, write_namespace_hint="ns", read_namespace_hints=("ns",)
    )


def _search(bound, fake_cli, payload):
    fake_cli.reply("search", 0, payload)
    return client(bound, fake_cli).search(
        "task",
        workspace=WS,
        write_namespace_hint="cursor-governance",
        read_namespace_hints=("cursor-governance",),
    )


def test_hydrate_complete_zero_hits_zero_dropped_is_no_hits(bound, fake_cli) -> None:
    outcome = _hydrate(bound, fake_cli, _empty_hydration(dropped=[]))
    assert outcome.status is OutcomeStatus.NO_HITS
    assert outcome.error is None


def test_hydrate_partial_zero_hits_is_degraded_not_no_hits(bound, fake_cli) -> None:
    outcome = _hydrate(bound, fake_cli, _empty_hydration("partial", dropped=[]))
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert "status=partial" in (outcome.error or "")
    assert outcome.fault_class == FAULT_NONE


def test_hydrate_dropped_records_are_never_no_hits(bound, fake_cli) -> None:
    """A budget-truncated complete receipt served nothing but memory exists."""

    outcome = _hydrate(bound, fake_cli, _empty_hydration(dropped=["r8", "r9"]))
    assert outcome.status is not OutcomeStatus.NO_HITS
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert "2 matching record(s) dropped" in (outcome.error or "")


def test_hydrate_unreported_dropped_is_unknown_not_no_hits(bound, fake_cli) -> None:
    outcome = _hydrate(bound, fake_cli, _empty_hydration())
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert "dropped_record_ids not reported" in (outcome.error or "")


def test_hydrate_deadline_hit_is_timeout(bound, fake_cli) -> None:
    payload = _empty_hydration("deferred", dropped=["r7"])
    payload["deadline_ms"] = 250
    outcome = _hydrate(bound, fake_cli, payload)
    assert outcome.status is OutcomeStatus.TIMEOUT
    assert outcome.fault_class == FAULT_CANONICAL
    assert "deadline" in (outcome.error or "")


def test_hydrate_hits_stay_ok_whatever_was_dropped(bound, fake_cli) -> None:
    payload = hydration_payload("r1")
    payload["sections"][0]["dropped_record_ids"] = ["r2"]
    assert _hydrate(bound, fake_cli, payload).status is OutcomeStatus.OK


def test_search_complete_zero_hits_untruncated_is_no_hits(bound, fake_cli) -> None:
    payload = dict(search_payload(), candidate_window_truncated=False)
    outcome = _search(bound, fake_cli, payload)
    assert outcome.status is OutcomeStatus.NO_HITS
    assert outcome.error is None


def test_search_partial_zero_hits_is_degraded_not_no_hits(bound, fake_cli) -> None:
    payload = dict(search_payload(status="partial"), candidate_window_truncated=False)
    outcome = _search(bound, fake_cli, payload)
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED


def test_search_truncated_window_is_never_no_hits(bound, fake_cli) -> None:
    payload = dict(search_payload(), candidate_window_truncated=True)
    outcome = _search(bound, fake_cli, payload)
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert "candidate window truncated" in (outcome.error or "")


def test_search_unreported_truncation_is_unknown_not_no_hits(bound, fake_cli) -> None:
    payload = search_payload()
    payload.pop("candidate_window_truncated", None)
    outcome = _search(bound, fake_cli, payload)
    assert outcome.status is OutcomeStatus.PARTIAL_PROJECTION_DEGRADED
    assert "candidate_window_truncated not reported" in (outcome.error or "")


def test_search_deadline_hit_is_timeout(bound, fake_cli) -> None:
    payload = dict(search_payload(status="deferred"), candidate_window_truncated=False)
    assert _search(bound, fake_cli, payload).status is OutcomeStatus.TIMEOUT


def test_outcome_status_enum_is_unchanged() -> None:
    """MEM-G1 maps onto existing statuses; it adds none."""

    assert {member.value for member in OutcomeStatus} == {
        "OK",
        "NO_HITS",
        "CANONICAL_UNAVAILABLE",
        "UNAUTHORIZED_NAMESPACE",
        "PARTIAL_PROJECTION_DEGRADED",
        "TIMEOUT",
        "INVALID_RECEIPT",
        "REJECTED",
        "QUARANTINED",
        "NOT_COMMITTED",
        "BINDING_FAILED",
        "IDEMPOTENCY_CONFLICT",
        "VALIDATION_UNAVAILABLE",
        "REQUEST_IDENTITY_UNPROVEN",
        "RELAYED",
    }
