"""Hook-lane capability envelopes (ADR-0033 B7, INV-03b).

Two properties, one per lane:

* **Hook lane** — an automatic caller runs ``MemoryControlPlaneClient`` under
  its surface's envelope. Anything outside it is ``REJECTED`` *before a
  process is spawned*, and every receipt is stamped ``principal.type=hook``.
* **Lane classification** — every caller in this repository that constructs
  the client, or reaches ``ops.memory.cli`` by subprocess, names a declared
  surface; the operator form stays unstamped; agent-lane readers never touch
  the client at all.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from memory_boundary_fixtures import FakeMemoryCli, close_payload, distill_payload

from ops.memory import cli, hook_envelope
from ops.memory.control_plane_client import (
    FAULT_CANONICAL,
    MemoryControlPlaneClient,
    OutcomeStatus,
)
from ops.memory.hook_envelope import (
    REJECTED_PREFIX,
    HookEnvelope,
    UnknownHookSurface,
    envelope_for,
    hook_surfaces,
    load_envelopes,
)

ROOT = Path(__file__).resolve().parents[3]
WS = "/tmp/workspace"

WRITE_OK = {
    "receipt_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
    "status": "admitted",
    "namespace": "cursor-governance",
    "record_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
    "idempotency_key": "k",
    "admission": {"reasons": ["ok"]},
    "warnings": [],
}


def _client(bound, fake_cli: FakeMemoryCli, surface: str | None) -> MemoryControlPlaneClient:
    return MemoryControlPlaneClient(bound, runner=fake_cli.run, session_id="s-1", surface=surface)


def _candidate(primary_class: str = "session_continuation") -> dict:
    return {
        "schema_version": "1.0",
        "kind": "MemoryCandidate",
        "candidate_id": "cursor-continuation:x",
        "source": {"repository": "Quantum-L9/Cursor-Governance", "namespace": "cursor-governance"},
        "knowledge": {"primary_class": primary_class, "statement": "x", "confidence": 1.0},
    }


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


def test_registry_declares_every_surface_the_pipeline_map_names() -> None:
    surfaces = set(hook_surfaces())
    assert surfaces == {
        "cursor-session-start",
        "claude-session-start",
        "manus-session-start",
        "cursor-session-end",
        "claude-session-end",
        "manus-session-end",
        "plan-prefetch",
        "pe-sgd-ingest",
        "claude-governance-handoff",
    }
    for envelope in load_envelopes().values():
        assert envelope.callers, f"{envelope.surface} names no caller"
        assert envelope.provenance_required is True


def test_read_only_surfaces_carry_no_write_capability() -> None:
    document = json.loads(hook_envelope.ENVELOPES_PATH.read_text(encoding="utf-8"))
    writes = set(document["write_operations"])
    for name in (
        "cursor-session-start",
        "claude-session-start",
        "manus-session-start",
        "manus-session-end",
        "plan-prefetch",
    ):
        envelope = envelope_for(name)
        assert not (envelope.allowed_operations & writes)
        assert envelope.max_records == 0 and envelope.max_bytes == 0
        assert not envelope.record_classes


def test_manus_session_end_envelope_grants_no_write_or_close() -> None:
    """The manus-session-end hook-lane envelope is read-only.

    Manus memory is carried by its hosted connector, not by this hook lane. An
    envelope granting close / distill / ingest here would be a standing write
    capability with no hook-lane caller, and would contradict CANONICAL_LAW
    §8.10 item 7 (no admin-distill emulation) and ADR-0055. The Manus adapter's
    own status values are its lane's and are deliberately not asserted here.
    """

    envelope = envelope_for("manus-session-end")
    assert envelope.allowed_operations == frozenset({"resolve", "health", "capabilities"})
    assert envelope.max_records == 0 and envelope.max_bytes == 0
    assert not envelope.record_classes


def test_write_surfaces_admit_only_classes_the_bound_release_accepts() -> None:
    """An envelope that admits a class ``l9-memory write`` refuses is a dead lane.

    ``session_continuation`` is the governed-candidate class (ingest_candidate /
    close judge ``knowledge.primary_class``); it is not a MemoryClass, so a
    surface whose *only* write operation is ``write`` must not list it.
    """

    from l9_graphite_memory.cli import _LEGACY_KIND_MAP  # noqa: PLC0415
    from l9_graphite_memory.contracts import MemoryClass  # noqa: PLC0415

    accepted = {item.value for item in MemoryClass} | set(_LEGACY_KIND_MAP)
    document = json.loads(hook_envelope.ENVELOPES_PATH.read_text(encoding="utf-8"))
    writes = set(document["write_operations"])
    for envelope in load_envelopes().values():
        ops = envelope.allowed_operations & writes
        if ops == {"write"}:
            bad = set(envelope.record_classes) - accepted
            assert not bad, f"{envelope.surface} admits {sorted(bad)}; l9-memory write refuses them"


def test_unknown_surface_fails_at_construction_not_first_call(bound, fake_cli) -> None:
    with pytest.raises(UnknownHookSurface):
        _client(bound, fake_cli, "not-a-surface")
    assert fake_cli.calls == []


def test_malformed_registry_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "env.json"
    bad.write_text(
        json.dumps(
            {
                "read_operations": ["hydrate"],
                "write_operations": ["write"],
                "surfaces": {"x": {"allowed_operations": ["write"], "max_records": 0}},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="max_records<=0"):
        load_envelopes(bad)
    bad.write_text(
        json.dumps(
            {
                "read_operations": ["hydrate"],
                "write_operations": ["write"],
                "surfaces": {"x": {"allowed_operations": ["merge"]}},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="does not declare"):
        load_envelopes(bad)


# ---------------------------------------------------------------------------
# Enforcement — before a process is spawned
# ---------------------------------------------------------------------------


def test_read_surface_cannot_write_and_nothing_is_spawned(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "cursor-session-start")
    outcome = client.write(
        "a fact", workspace=WS, namespace="cursor-governance", memory_class="insight"
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert outcome.error is not None and outcome.error.startswith(REJECTED_PREFIX)
    assert "cursor-session-start" in outcome.error and "'write'" in outcome.error
    assert fake_cli.calls == [], "an envelope refusal must never reach the memory CLI"
    assert outcome.fault_class == FAULT_CANONICAL
    assert outcome.environment_fault is False
    assert outcome.integration_receipt["principal"] == {
        "type": "hook",
        "surface": "cursor-session-start",
        "max_records": 0,
        "max_bytes": 0,
        "provenance_required": True,
    }


def test_record_class_outside_the_envelope_is_rejected(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "claude-governance-handoff")
    outcome = client.write(
        "PICKUP", workspace=WS, namespace="cursor-governance", memory_class="insight", source_id="k"
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert "record class 'insight'" in (outcome.error or "")
    assert fake_cli.calls == []


def test_provenance_is_mandatory_on_hook_writes(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "claude-governance-handoff")
    outcome = client.write(
        "PICKUP", workspace=WS, namespace="cursor-governance", memory_class="observation"
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert "requires provenance" in (outcome.error or "")


def test_max_bytes_bounds_one_payload(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "claude-governance-handoff")
    outcome = client.write(
        "x" * 17000,
        workspace=WS,
        namespace="cursor-governance",
        memory_class="observation",
        source_id="k",
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert "max_bytes=16384" in (outcome.error or "")


def test_max_records_is_a_running_tally_of_committed_records(bound, fake_cli) -> None:
    fake_cli.reply("write", 0, WRITE_OK)
    client = _client(bound, fake_cli, "claude-governance-handoff")
    first = client.write(
        "PICKUP one",
        workspace=WS,
        namespace="cursor-governance",
        memory_class="observation",
        source_id="k1",
    )
    assert first.status is OutcomeStatus.OK
    second = client.write(
        "PICKUP two",
        workspace=WS,
        namespace="cursor-governance",
        memory_class="observation",
        source_id="k2",
    )
    assert second.status is OutcomeStatus.REJECTED
    assert "max_records=1" in (second.error or "")
    assert len([c for c in fake_cli.calls if c[0][1] == "write"]) == 1


def test_a_refused_write_does_not_consume_the_tally(bound, fake_cli) -> None:
    fake_cli.reply("write", 0, {**WRITE_OK, "status": "rejected", "record_id": None})
    client = _client(bound, fake_cli, "claude-governance-handoff")
    refused = client.write(
        "PICKUP",
        workspace=WS,
        namespace="cursor-governance",
        memory_class="observation",
        source_id="k1",
    )
    assert refused.status is OutcomeStatus.REJECTED
    fake_cli.reply("write", 0, WRITE_OK)
    again = client.write(
        "PICKUP",
        workspace=WS,
        namespace="cursor-governance",
        memory_class="observation",
        source_id="k2",
    )
    assert again.status is OutcomeStatus.OK, "memory's refusal committed nothing"


def test_session_end_envelope_admits_the_close_path_end_to_end(bound, fake_cli, tmp_path) -> None:
    """MEM-G6: the session-end close path is ingest + close; distill is not part of it.

    memory's hook principal never performs distill (l9-graphiti-memory
    authz/hook_principal.py HOOK_FORBIDDEN_OPERATIONS), so the envelope
    refuses it as REJECTED:envelope before any spawn and charges nothing.
    """
    fake_cli.reply(
        "ingest-governed-candidate",
        0,
        {
            "status": "admitted",
            "candidate_id": "cursor-continuation:x",
            "namespace": "cursor-governance",
            "record_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
            "write_receipt_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
            "storage_committed": True,
            "memory_state": "active",
            "reason": None,
        },
    )
    fake_cli.reply("close", 0, close_payload())
    fake_cli.reply("distill", 0, distill_payload(written_count=2))
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = _client(bound, fake_cli, "claude-session-end")
    assert client.ingest_candidate(_candidate(), workspace=WS).status is OutcomeStatus.OK
    closed = client.close(
        workspace=WS, namespace="cursor-governance", summary="done", session_id="s-1"
    )
    assert closed.status is OutcomeStatus.OK
    distilled = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert distilled.status is OutcomeStatus.REJECTED
    assert (distilled.error or "").startswith(REJECTED_PREFIX)
    assert "'distill'" in (distilled.error or "")
    assert client._records_committed == 1 + 1
    for argv, _cwd, _stdin in fake_cli.calls:
        assert argv[1] in {"ingest-governed-candidate", "close"}


# ---------------------------------------------------------------------------
# Hook-lane distill record bound (audit F-604-DISTILL-CAP)
#
# The bound release's `distill` parses path, --group-id, --repository and
# --dry-run — no input record cap. The hook lane proves its max_records bound
# with memory's own cognition: the same deterministic distill under --dry-run
# counts the candidates the committing pass would write, and the commit is
# refused before any write when that count exceeds the remaining allowance.
# ---------------------------------------------------------------------------


def _scripted_distill(fake_cli: FakeMemoryCli, *, candidates: int, source_digest: str = "f" * 64):
    """Answer the dry-run pass with a count and the commit pass with records."""

    def handler(argv, _stdin):
        payload = distill_payload(
            candidate_count=candidates,
            record_ids=tuple(f"7777777{i}-7777-7777-7777-777777777777" for i in range(candidates)),
        )
        payload["source_digest"] = source_digest
        if "--dry-run" in argv:
            payload["written_count"] = 0
            payload["write_receipts"] = []
        return 0, payload, ""

    fake_cli.on("distill", handler)


def _distill_argvs(fake_cli: FakeMemoryCli) -> list[list[str]]:
    return [argv for argv, _cwd, _stdin in fake_cli.calls if argv[1] == "distill"]


def test_hook_distill_emits_only_options_the_bound_release_parses(
    bound, fake_cli, tmp_path
) -> None:
    """MEM-G6: a hook surface emits no distill argv at all; the one form that
    still spawns distill (the operator form) emits only parsed options."""
    from ops.memory.control_plane_client import DISTILL_CLI_OPTIONS

    _scripted_distill(fake_cli, candidates=2)
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = _client(bound, fake_cli, "cursor-session-end")
    outcome = client.distill(
        workspace=WS, namespace="cursor-governance", source_path=excerpt, repository="o/r"
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert _distill_argvs(fake_cli) == [], "a hook surface never reaches memory's distill"
    assert client._records_committed == 0
    operator = _client(bound, fake_cli, None)
    assert (
        operator.distill(
            workspace=WS, namespace="cursor-governance", source_path=excerpt, repository="o/r"
        ).status
        is OutcomeStatus.OK
    )
    for argv in _distill_argvs(fake_cli):
        options = {a for a in argv[2:] if a.startswith("--")}
        assert options <= DISTILL_CLI_OPTIONS, options
        assert "--max-records" not in argv
        assert argv[2] == str(excerpt) and argv[argv.index("--group-id") + 1] == "cursor-governance"
    # The declared contract and the client's mirror of it agree.
    binding = json.loads((ROOT / "ops/config/memory-binding.json").read_text(encoding="utf-8"))
    declared = binding["bounded_hook_cli_commands"]["distill"]
    assert set(declared["options"]) == DISTILL_CLI_OPTIONS
    assert declared["record_bound"] == "preflight-dry-run"


def test_hook_distill_refuses_before_write_when_candidates_exceed_remaining(
    bound, fake_cli, tmp_path
) -> None:
    """MEM-G6: distill is refused before any write — and before even the
    counting pass — whatever the candidate count."""
    fake_cli.reply("close", 0, close_payload())
    _scripted_distill(fake_cli, candidates=8)
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = _client(bound, fake_cli, "claude-session-end")  # max_records=8
    close_outcome = client.close(
        workspace=WS, namespace="cursor-governance", summary="done", session_id="s-1"
    )
    assert close_outcome.status is OutcomeStatus.OK
    outcome = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert outcome.status is OutcomeStatus.REJECTED
    assert outcome.fault_class == FAULT_CANONICAL
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert "'distill'" in (outcome.error or "")
    # Nothing crossed the boundary: no counting pass, no commit.
    assert _distill_argvs(fake_cli) == []
    assert client._records_committed == 1


def test_hook_distill_commits_when_the_count_fits_the_remaining_allowance(
    bound, fake_cli, tmp_path
) -> None:
    """MEM-G6: remaining allowance never admits a hook-lane distill; only the
    operator form commits a distill whose count would have fit."""
    fake_cli.reply("close", 0, close_payload())
    _scripted_distill(fake_cli, candidates=7)
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = _client(bound, fake_cli, "claude-session-end")  # max_records=8, 1 used by close
    client.close(workspace=WS, namespace="cursor-governance", summary="done", session_id="s-1")
    outcome = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert outcome.status is OutcomeStatus.REJECTED
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert client._records_committed == 1
    # A repeat is refused the same way, before spawn.
    fake_cli.calls.clear()
    again = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert again.status is OutcomeStatus.REJECTED and fake_cli.calls == []
    operator = _client(bound, fake_cli, None)
    assert (
        operator.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt).status
        is OutcomeStatus.OK
    )


def test_hook_distill_preflight_verdict_stands_when_there_is_nothing_to_commit(
    bound, fake_cli, tmp_path
) -> None:
    """MEM-G6: the envelope verdict stands before any preflight; whatever memory
    would have answered (nothing to distill, or a rejection), no pass is spawned."""
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = _client(bound, fake_cli, "cursor-session-end")
    _scripted_distill(fake_cli, candidates=0)
    first = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert first.status is OutcomeStatus.REJECTED
    assert (first.error or "").startswith(REJECTED_PREFIX)
    assert _distill_argvs(fake_cli) == [], "no preflight pass is spawned"
    fake_cli.calls.clear()
    fake_cli.reply(
        "distill", 2, distill_payload(status="failed", record_ids=(), rejected_items=("x",))
    )
    second = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert second.status is OutcomeStatus.REJECTED
    assert (second.error or "").startswith(REJECTED_PREFIX)
    assert _distill_argvs(fake_cli) == []
    assert client._records_committed == 0


def test_hook_distill_reports_a_source_that_moved_between_count_and_commit(
    bound, fake_cli, tmp_path
) -> None:
    """MEM-G6: a hook surface never reaches a counting pass, so a source that
    would have moved between count and commit is never read nor charged."""
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")

    def handler(argv, _stdin):
        payload = distill_payload(candidate_count=1)
        payload["source_digest"] = ("a" if "--dry-run" in argv else "b") * 64
        if "--dry-run" in argv:
            payload["written_count"], payload["write_receipts"] = 0, []
        return 0, payload, ""

    fake_cli.on("distill", handler)
    client = _client(bound, fake_cli, "cursor-session-end")
    outcome = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert outcome.status is OutcomeStatus.REJECTED
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert _distill_argvs(fake_cli) == []
    assert client._records_committed == 0, "nothing memory wrote is charged to the surface"


def test_operator_distill_has_no_preflight(bound, fake_cli, tmp_path) -> None:
    _scripted_distill(fake_cli, candidates=3)
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    outcome = _client(bound, fake_cli, None).distill(
        workspace=WS, namespace="cursor-governance", source_path=excerpt
    )
    assert outcome.status is OutcomeStatus.OK
    (only,) = _distill_argvs(fake_cli)
    assert "--dry-run" not in only and "--max-records" not in only


def test_claude_session_end_may_not_generic_write(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "claude-session-end")
    outcome = client.write(
        "a fact", workspace=WS, namespace="cursor-governance", memory_class="insight", source_id="k"
    )
    assert outcome.status is OutcomeStatus.REJECTED
    assert fake_cli.calls == []


def test_candidate_class_outside_the_envelope_is_rejected(bound, fake_cli) -> None:
    client = _client(bound, fake_cli, "claude-session-end")
    outcome = client.ingest_candidate(_candidate("procedural"), workspace=WS)
    assert outcome.status is OutcomeStatus.REJECTED
    assert "record class 'procedural'" in (outcome.error or "")
    assert fake_cli.calls == []


def test_operator_form_has_no_envelope_and_is_stamped_operator(bound, fake_cli) -> None:
    fake_cli.reply("write", 0, WRITE_OK)
    client = _client(bound, fake_cli, None)
    outcome = client.write(
        "a fact", workspace=WS, namespace="cursor-governance", memory_class="insight"
    )
    assert outcome.status is OutcomeStatus.OK
    assert outcome.integration_receipt["principal"] == {"type": "operator", "surface": None}


def test_unbound_runtime_still_wins_over_the_envelope(bound, fake_cli) -> None:
    from dataclasses import replace

    from ops.memory.runtime_binding import STATUS_UNBOUND

    unbound = replace(bound, status=STATUS_UNBOUND, memory_cli=None, reasons=("no interpreter",))
    client = MemoryControlPlaneClient(unbound, runner=fake_cli.run, surface="plan-prefetch")
    outcome = client.write("x", workspace=WS, namespace="n", memory_class="insight")
    assert outcome.status is OutcomeStatus.BINDING_FAILED
    assert outcome.environment_fault is True


def test_envelope_violation_reasons_are_specific() -> None:
    envelope = HookEnvelope(
        surface="t",
        allowed_operations=frozenset({"write"}),
        record_classes=frozenset({"insight"}),
        max_records=2,
        max_bytes=10,
        provenance_required=True,
    )
    assert envelope.violation("hydrate") is not None
    assert envelope.violation("write", memory_class="insight", records=1, provenance=True) is None
    assert "max_records" in (
        envelope.violation("write", memory_class="insight", records_used=2, records=1) or ""
    )
    assert "max_bytes" in (envelope.violation("write", memory_class="insight", byte_size=11) or "")
    assert envelope.violation("write", memory_class="insight", provenance=None) is None


# ---------------------------------------------------------------------------
# CLI: --surface is the subprocess form of the same envelope
# ---------------------------------------------------------------------------


def test_cli_surface_flag_binds_the_envelope(monkeypatch, bound, fake_cli, capsys) -> None:
    built: list[MemoryControlPlaneClient] = []
    real = cli.MemoryControlPlaneClient

    def capture(binding, **kwargs):
        client = real(binding, runner=fake_cli.run, **{k: v for k, v in kwargs.items()})
        built.append(client)
        return client

    monkeypatch.setattr(cli, "resolve_runtime_binding", lambda: bound)
    monkeypatch.setattr(cli, "MemoryControlPlaneClient", capture)
    code = cli.main(
        [
            "--surface",
            "plan-prefetch",
            "write",
            "a fact",
            "--kind",
            "insight",
            "--group-id",
            "cursor-governance",
            "--workspace",
            str(ROOT),
        ]
    )
    assert code == cli.EXIT_REFUSED
    assert built and built[0].surface == "plan-prefetch"
    document = json.loads(capsys.readouterr().out)
    assert document["status"] == "REJECTED"
    assert document["error"].startswith(REJECTED_PREFIX)
    assert fake_cli.calls == []


def test_cli_unknown_surface_is_refused_as_a_wiring_fault(monkeypatch, bound, capsys) -> None:
    monkeypatch.setattr(cli, "resolve_runtime_binding", lambda: bound)
    code = cli.main(["--surface", "nope", "health"])
    assert code == cli.EXIT_REFUSED
    document = json.loads(capsys.readouterr().out)
    assert document["status"] == "REJECTED" and "unknown hook surface" in document["error"]


# ---------------------------------------------------------------------------
# Lane classification of every caller in this repository
# ---------------------------------------------------------------------------

#: Every automatic caller and the surface it must name. A new constructor or
#: subprocess caller has to be placed here deliberately (ADR-0033 "Lane
#: classification of every caller").
HOOK_LANE_CALLERS: dict[str, str] = {
    "ops/graphiti/hydration/compile_session_packet.py": "cursor-session-start",
    "ops/graphiti/hydration/close_session.py": "cursor-session-end",
    "environment/agents/adapters/claude-code/hooks/memory_writeback.py": "claude-session-end",
    "environment/agents/adapters/claude-code/hooks/session_end_close.py": "claude-session-end",
    "environment/agents/adapters/claude-code/hooks/governance_handoff_writeback.py": (
        "claude-governance-handoff"
    ),
    "environment/agents/adapters/claude-code/memory/memory_bridge.py": "claude-session-start",
    "environment/agents/adapters/manus/memory_lifecycle.py": "manus-session-start",
    "ops/hooks/plan_memory_prefetch.py": "plan-prefetch",
    "ops/memory/state_task.py": "plan-prefetch",
    "environment/agents/generated-data/adapters/ingest_memory_candidate.py": "pe-sgd-ingest",
}

#: Constructs the client with no surface on purpose.
OPERATOR_FORM = {
    "ops/memory/cli.py",  # the human / deterministic-adapter form; --surface opts in
    "ops/memory/diagnostics.py",  # readiness probe run by make memory-readiness
    "ops/memory/hydration.py",  # factory; surface is threaded by the caller
    "ops/memory/legacy_reconciliation.py",  # human-run one-shot on a provider export
}

#: Agent-lane readers: public ``l9-memory`` only, never the hook client.
AGENT_LANE = {
    "environment/program-execution/integrations/graphiti/context_reader.py",
}

#: Names the operator module only to *recognise* it in someone else's argv
#: (the B8 gate exemption); never spawns it.
RECOGNIZERS = {
    "ops/autonomy/memory_lane_exemption.py",
}

_CONSTRUCTOR = re.compile(r"MemoryControlPlaneClient\(")
_SUBPROCESS = re.compile(r"[\"']ops\.memory\.cli[\"']")
_SPAWN_CALL = re.compile(r"subprocess\.|Popen\(|os\.exec|os\.system\(")


def _production_sources() -> list[Path]:
    out: list[Path] = []
    for base in ("ops", "environment"):
        for path in (ROOT / base).rglob("*.py"):
            rel = path.relative_to(ROOT).as_posix()
            if "/tests/" in f"/{rel}" or Path(rel).name.startswith("test_"):
                continue
            if "/_archived/" in f"/{rel}" or "/fixtures/" in f"/{rel}":
                continue
            out.append(path)
    return out


def test_every_hook_lane_caller_names_its_declared_surface() -> None:
    declared = set(hook_surfaces())
    for rel, surface in HOOK_LANE_CALLERS.items():
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert surface in declared, f"{rel}: {surface} is not in memory-hook-envelopes.json"
        assert f'"{surface}"' in text, f"{rel} does not name its surface {surface!r}"
        assert "graphiti_memory_client" not in text


def test_no_unclassified_caller_constructs_the_client_or_spawns_the_operator_cli() -> None:
    placed = set(HOOK_LANE_CALLERS) | OPERATOR_FORM | AGENT_LANE | RECOGNIZERS
    unplaced: list[str] = []
    for path in _production_sources():
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel == "ops/memory/control_plane_client.py":
            continue
        if _CONSTRUCTOR.search(text) or _SUBPROCESS.search(text):
            if rel not in placed:
                unplaced.append(rel)
    assert not unplaced, (
        "every caller of the hook-lane client must be classified in HOOK_LANE_CALLERS, "
        f"OPERATOR_FORM, AGENT_LANE or RECOGNIZERS (ADR-0033): {unplaced}"
    )
    for rel in RECOGNIZERS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not _CONSTRUCTOR.search(text), f"{rel} is a recognizer, not a client"
        assert not _SPAWN_CALL.search(text), f"{rel} is a recognizer, it must not spawn"


@pytest.mark.optional_consumer
def test_agent_lane_readers_never_touch_the_hook_client() -> None:
    """Every reader in the list is the optional consumer's own file."""
    for rel in AGENT_LANE:
        text = (ROOT / rel).read_text(encoding="utf-8")
        code = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith(("#", "``"))
        )
        assert "import" not in code or "control_plane_client" not in code
        assert "MemoryControlPlaneClient(" not in code
        assert "ops.memory.cli" not in code
        assert "--surface" not in code
        assert "resolve_runtime_binding" in text, "the binding locates the interpreter only"
        assert '"search"' in text


def test_close_session_default_and_claude_surfaces_are_declared() -> None:
    from ops.graphiti.hydration import close_session

    assert close_session.DEFAULT_CLOSE_SURFACE in hook_surfaces()
    writeback = (
        ROOT / "environment/agents/adapters/claude-code/hooks/memory_writeback.py"
    ).read_text(encoding="utf-8")
    assert 'surface="claude-session-end"' in writeback


def test_governance_handoff_surface_writes_only_to_the_governance_namespace() -> None:
    """The governance handoff is routed to Cursor-Governance and nowhere else."""
    envelope = envelope_for("claude-governance-handoff")
    assert envelope.namespaces == frozenset({"cursor-governance"})
    assert envelope.record_classes == frozenset({"observation"})
    assert envelope.max_records == 1
    ok = envelope.violation(
        "write",
        memory_class="observation",
        records=1,
        byte_size=200,
        provenance=True,
        namespace="cursor-governance",
    )
    assert ok is None
    refused = envelope.violation(
        "write",
        memory_class="observation",
        records=1,
        byte_size=200,
        provenance=True,
        namespace="website-bot",
    )
    assert refused and "may write only to cursor-governance" in refused


def test_surfaces_without_a_namespace_list_stay_unrestricted() -> None:
    envelope = envelope_for("pe-sgd-ingest")
    assert envelope.namespaces == frozenset()
    assert (
        envelope.violation(
            "write",
            memory_class="observation",
            records=1,
            byte_size=10,
            provenance=True,
            namespace="any-repo",
        )
        is None
    )


# ---------------------------------------------------------------------------
# Codex / Gemini: agent-driven lifecycle, context-only SessionStart hook
# ---------------------------------------------------------------------------

#: Hook templates the Codex and Gemini adapters ship. Each declares a
#: SessionStart hook that only prints fixed context; the memory lifecycle is
#: agent-driven on the hosted MCP door (CANONICAL_LAW §8.6 items 1-3).
HOST_HOOK_TEMPLATES = {
    "codex": "environment/agents/adapters/codex/hooks.json.example",
    "gemini": "environment/agents/adapters/gemini/settings.template.json",
}

#: Anything that would make a host hook a memory caller, a network client or a
#: credential consumer. A hook that needs one of these is a hook-lane surface
#: and needs a declared envelope and a placed caller module instead.
_HOST_HOOK_FORBIDDEN = (
    "ops.memory",
    "ops/memory",
    "ops.graphiti",
    "ops/graphiti",
    "MemoryControlPlaneClient",
    "close_session",
    "l9-memory ",
    "python",
    "curl",
    "wget",
    "http://",
    "https://",
    "TOKEN",
    "SECRET",
    "Authorization",
)


def _host_hook_commands(document: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for event, groups in document["hooks"].items():
        for group in groups:
            for hook in group["hooks"]:
                assert hook["type"] == "command"
                out.setdefault(event, []).append(hook["command"])
    return out


def test_codex_and_gemini_declare_no_hook_lane_surface() -> None:
    for surface in hook_surfaces():
        assert not surface.startswith(("codex", "gemini")), (
            f"{surface}: Codex / Gemini memory is agent-driven; a hook-lane surface "
            "needs proven hook evidence and a placed caller module first"
        )


@pytest.mark.parametrize("host", sorted(HOST_HOOK_TEMPLATES))
def test_host_session_start_hook_is_context_only(host: str) -> None:
    rel = HOST_HOOK_TEMPLATES[host]
    document = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    commands = _host_hook_commands(document)
    # Start only: SessionEnd fires after the model stops (Codex) or is not
    # awaited (Gemini), so the close is the agent's own write, never a hook.
    assert set(commands) == {"SessionStart"}, f"{rel}: {sorted(commands)}"
    for command in commands["SessionStart"]:
        for token in _HOST_HOOK_FORBIDDEN:
            assert token not in command, f"{rel}: SessionStart hook contains {token!r}"
        assert "ops/config/memory-auth0-onboarding.yaml" in command
        assert "memory.write_agent" in command


# ---------------------------------------------------------------------------
# MEM-G5: the namespace bound applies to candidate ingest
# ---------------------------------------------------------------------------

_CANDIDATE_ADMITTED = {
    "status": "admitted",
    "candidate_id": "cursor-continuation:x",
    "namespace": "cursor-governance",
    "record_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
    "write_receipt_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
    "storage_committed": True,
    "memory_state": "active",
    "reason": None,
}


def _bounded_client(bound, fake_cli: FakeMemoryCli) -> MemoryControlPlaneClient:
    """claude-session-end (admits ingest_candidate) bound to {cursor-governance}."""

    import dataclasses  # noqa: PLC0415

    client = _client(bound, fake_cli, "claude-session-end")
    assert client.envelope is not None
    client.envelope = dataclasses.replace(
        client.envelope, namespaces=frozenset({"cursor-governance"})
    )
    return client


def _in_namespace(namespace: str | None) -> dict:
    candidate = _candidate()
    source = dict(candidate["source"])
    if namespace is None:
        source.pop("namespace", None)
    else:
        source["namespace"] = namespace
    return {**candidate, "source": source}


@pytest.mark.parametrize("carrier", ["local", "relay"])
def test_candidate_outside_the_declared_namespaces_is_refused_before_spawn_or_relay(
    bound, fake_cli, tmp_path, monkeypatch, carrier
) -> None:
    from ops.memory import relay  # noqa: PLC0415
    from ops.memory.hook_carrier import CARRIER_ENV  # noqa: PLC0415

    (tmp_path / ".git").mkdir()
    monkeypatch.setenv(CARRIER_ENV, carrier)
    client = _bounded_client(bound, fake_cli)
    outcome = client.ingest_candidate(_in_namespace("website-bot"), workspace=str(tmp_path))
    assert outcome.status is OutcomeStatus.REJECTED
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert "may write only to cursor-governance" in (outcome.error or "")
    assert "'website-bot'" in (outcome.error or "")
    assert outcome.fault_class == FAULT_CANONICAL
    assert fake_cli.calls == [], "an envelope refusal must never reach the memory CLI"
    assert relay.pending(tmp_path) == [], "an envelope refusal must never be relayed"


def test_candidate_in_a_declared_namespace_reaches_the_next_stage(bound, fake_cli) -> None:
    fake_cli.reply("ingest-governed-candidate", 0, _CANDIDATE_ADMITTED)
    client = _bounded_client(bound, fake_cli)
    outcome = client.ingest_candidate(_in_namespace("cursor-governance"), workspace=WS)
    assert outcome.status is OutcomeStatus.OK, outcome.error
    assert any("ingest-governed-candidate" in args for args, _cwd, _stdin in fake_cli.calls)


@pytest.mark.parametrize("namespace", [None, ""])
def test_candidate_with_no_namespace_is_not_bound_by_the_namespace_list(
    bound, fake_cli, namespace
) -> None:
    """Unchanged from main: an unnamed candidate is not checked against namespaces."""

    fake_cli.reply("ingest-governed-candidate", 0, _CANDIDATE_ADMITTED)
    client = _bounded_client(bound, fake_cli)
    outcome = client.ingest_candidate(_in_namespace(namespace), workspace=WS)
    assert outcome.status is OutcomeStatus.OK, outcome.error
    assert any("ingest-governed-candidate" in args for args, _cwd, _stdin in fake_cli.calls)


def test_audit_mem_g5_candidate_with_a_non_mapping_source_is_refused_as_on_main(
    bound, fake_cli
) -> None:
    """Auditor finding (MEM-G5): a candidate naming no namespace behaves as on main.

    A candidate whose ``source`` is not a mapping names no namespace. On main the
    envelope guard runs first and refuses it on a provenance-required surface
    (``provenance`` is False when ``source`` is not a mapping), so the caller gets
    ``REJECTED:envelope`` and nothing reaches the memory CLI. Reading
    ``source.namespace`` before the guard must not turn that refusal into a crash.
    """

    client = _client(bound, fake_cli, "claude-session-end")
    assert client.envelope is not None and client.envelope.provenance_required
    candidate = {**_candidate(), "source": "not-a-mapping"}
    outcome = client.ingest_candidate(candidate, workspace=WS)
    assert outcome.status is OutcomeStatus.REJECTED
    assert (outcome.error or "").startswith(REJECTED_PREFIX)
    assert fake_cli.calls == [], "an envelope refusal must never reach the memory CLI"


# ---------------------------------------------------------------------------
# MEM-G6 locked tests (auditor-authored; campaign MEM-FR01, spec M-MEM-002,
# decision MEM-FR01-D2: A). distill and phase_lock are not hook-lane
# operations: memory's hook principal refuses both server-side
# (l9-graphiti-memory src/l9_graphite_memory/authz/hook_principal.py
# HOOK_FORBIDDEN_OPERATIONS), so the client-side envelope must refuse them
# too, before any spawn, relay or network call. Fakes only; no network.
# The builder never edits these tests.
# ---------------------------------------------------------------------------

_MEM_G6_FORBIDDEN = frozenset({"distill", "phase_lock"})

#: allowed_operations per surface as on origin/main @ 703a991 (blob 0669ee07
#: of this file, ops/config/memory-hook-envelopes.json at that commit).
_MEM_G6_MAIN_ALLOWED: dict[str, frozenset[str]] = {
    "cursor-session-start": frozenset(
        {"resolve", "health", "capabilities", "hydrate", "search", "conflicts"}
    ),
    # MEM-ON (CANONICAL_LAW MEMORY_ON_V1 item 2): SessionStart hydrates a bounded resume.
    "claude-session-start": frozenset({"resolve", "health", "capabilities", "hydrate", "search"}),
    "manus-session-start": frozenset({"resolve", "health", "capabilities"}),
    "cursor-session-end": frozenset(
        {
            "resolve",
            "health",
            "capabilities",
            "hydrate",
            "search",
            "ingest_candidate",
            "close",
            "distill",
            "write",
        }
    ),
    "claude-session-end": frozenset(
        {
            "resolve",
            "health",
            "capabilities",
            "hydrate",
            "search",
            "ingest_candidate",
            "close",
            "distill",
        }
    ),
    "manus-session-end": frozenset({"resolve", "health", "capabilities"}),
    "plan-prefetch": frozenset(
        {"resolve", "health", "capabilities", "hydrate", "search", "conflicts"}
    ),
    "pe-sgd-ingest": frozenset({"resolve", "health", "write"}),
    "claude-governance-handoff": frozenset({"resolve", "health", "write"}),
}
_MEM_G6_MAIN_READ_OPERATIONS = frozenset(
    {
        "resolve",
        "health",
        "capabilities",
        "hydrate",
        "search",
        "conflicts",
        "verify_phase_lock",
        "cursor_client_status",
        "cursor_client_verify",
    }
)
_MEM_G6_MAIN_WRITE_OPERATIONS = frozenset(
    {"write", "ingest_candidate", "close", "distill", "phase_lock", "write_probe"}
)
_MEM_G6_CARRIERS = ("local", "relay", "hosted")


def _mem_g6_document() -> dict:
    return json.loads(hook_envelope.ENVELOPES_PATH.read_text(encoding="utf-8"))


class _MemG6NoRemote:
    """Records every touch of a relay outbox, hosted transport or socket."""

    def __init__(self) -> None:
        self.touched: list[str] = []

    def hosted_transport(self) -> object:
        recorder = self

        class _Transport:
            def __getattr__(self, name: str) -> object:
                recorder.touched.append(f"hosted.{name}")
                raise AssertionError(f"hosted transport touched: {name}")

        return _Transport()

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import socket  # noqa: PLC0415

        from ops.memory import relay  # noqa: PLC0415

        def _relay(*_a: object, **_k: object) -> object:
            self.touched.append("relay.enqueue")
            raise AssertionError("relay outbox touched")

        def _connect(*_a: object, **_k: object) -> object:
            self.touched.append("socket.connect")
            raise AssertionError("network touched")

        monkeypatch.setattr(relay, "enqueue", _relay)
        monkeypatch.setattr(socket.socket, "connect", _connect)
        monkeypatch.setattr(socket, "create_connection", _connect)


def test_mem_g6_no_surface_allows_distill_or_phase_lock() -> None:
    """MEM-G6 (1): no surface lists distill or phase_lock in allowed_operations."""

    document = _mem_g6_document()
    offenders = {
        name: sorted(set(surface["allowed_operations"]) & _MEM_G6_FORBIDDEN)
        for name, surface in document["surfaces"].items()
        if set(surface["allowed_operations"]) & _MEM_G6_FORBIDDEN
    }
    assert offenders == {}, f"hook surfaces still admit forbidden operations: {offenders}"
    for envelope in load_envelopes().values():
        assert not (envelope.allowed_operations & _MEM_G6_FORBIDDEN), envelope.surface


def test_mem_g6_write_operations_list_neither_distill_nor_phase_lock() -> None:
    """MEM-G6 (2): write_operations lists neither distill nor phase_lock."""

    writes = set(_mem_g6_document()["write_operations"])
    assert not (writes & _MEM_G6_FORBIDDEN), sorted(writes & _MEM_G6_FORBIDDEN)


@pytest.mark.parametrize("carrier", _MEM_G6_CARRIERS)
@pytest.mark.parametrize("surface", sorted(_MEM_G6_MAIN_ALLOWED))
def test_mem_g6_hook_distill_is_rejected_by_the_envelope_before_any_effect(
    bound, fake_cli, tmp_path, monkeypatch, surface, carrier
) -> None:
    """MEM-G6 (3): every hook surface refuses distill as REJECTED:envelope
    before any spawn, relay or network call, on every carrier."""

    assert surface in hook_surfaces()
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", carrier)
    guard = _MemG6NoRemote()
    guard.install(monkeypatch)
    excerpt = tmp_path / "excerpt.md"
    excerpt.write_text("redacted\n", encoding="utf-8")
    client = MemoryControlPlaneClient(
        bound,
        runner=fake_cli.run,
        session_id="s-1",
        surface=surface,
        hosted_transport=guard.hosted_transport(),
    )
    outcome = client.distill(workspace=WS, namespace="cursor-governance", source_path=excerpt)
    assert outcome.status is OutcomeStatus.REJECTED, (surface, carrier, outcome.status)
    assert (outcome.error or "").startswith(REJECTED_PREFIX), outcome.error
    assert "'distill'" in (outcome.error or "")
    assert fake_cli.calls == [], "an envelope refusal must never reach the memory CLI"
    assert guard.touched == [], guard.touched
    assert client._records_committed == 0


@pytest.mark.parametrize("carrier", _MEM_G6_CARRIERS)
@pytest.mark.parametrize("surface", sorted(_MEM_G6_MAIN_ALLOWED))
def test_mem_g6_hook_phase_lock_is_rejected_by_the_envelope_before_any_effect(
    bound, fake_cli, monkeypatch, surface, carrier
) -> None:
    """MEM-G6 (4): every hook surface refuses phase_lock as REJECTED:envelope
    before any spawn, relay or network call, on every carrier."""

    assert surface in hook_surfaces()
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", carrier)
    guard = _MemG6NoRemote()
    guard.install(monkeypatch)
    client = MemoryControlPlaneClient(
        bound,
        runner=fake_cli.run,
        session_id="s-1",
        surface=surface,
        hosted_transport=guard.hosted_transport(),
    )
    outcome = client.phase_lock(
        workspace=WS, namespace="cursor-governance", task_signature="mem-g6"
    )
    assert outcome.status is OutcomeStatus.REJECTED, (surface, carrier, outcome.status)
    assert (outcome.error or "").startswith(REJECTED_PREFIX), outcome.error
    assert "'phase_lock'" in (outcome.error or "")
    assert fake_cli.calls == [], "an envelope refusal must never reach the memory CLI"
    assert guard.touched == [], guard.touched


@pytest.mark.parametrize("surface", ["cursor-session-end", "claude-session-end"])
def test_mem_g6_session_end_close_writes_the_close_and_reports_distill_skipped(
    bound, fake_cli, tmp_path, monkeypatch, surface
) -> None:
    """MEM-G6 (5): close_session still writes its close record and reports
    distill as skipped — not failed, and not ok."""

    from memory_boundary_fixtures import search_payload  # noqa: PLC0415

    from ops.graphiti.hydration import close_session as cs  # noqa: PLC0415
    from ops.graphiti.hydration.session_latches import (  # noqa: PLC0415
        STATUS_CLOSED_CANONICALLY,
    )
    from ops.memory.namespace_context import NamespaceContext  # noqa: PLC0415

    for name in (
        "CURSOR_AGENT",
        "CLAUDECODE",
        "CLAUDE_CODE_ENTRYPOINT",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_CODE_REMOTE",
        "L9_MEMORY_AGENT_ID",
        "L9_MEMORY_DISTILL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CURSOR_AGENT", "1")
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", "local")
    monkeypatch.setenv("L9_MEMORY_SESSION_STATE_DIR", str(tmp_path / "state"))
    project = tmp_path / "Cursor-Governance"
    project.mkdir()
    context = NamespaceContext(
        workspace=str(project),
        git_root=str(project),
        repository_identity="Quantum-L9/Cursor-Governance",
        write_namespace_hint="cursor-governance",
        read_namespace_hints=("cursor-governance", "l9-workspace"),
        method="registry",
    )
    monkeypatch.setattr(cs, "resolve_namespace_context", lambda *_a, **_k: context)
    monkeypatch.setattr(cs, "repository_state_digest", lambda _p: "c" * 40)
    monkeypatch.setattr(cs, "load_transcript_excerpt", lambda **_k: ("user: ship the PR", "test"))
    client = MemoryControlPlaneClient(
        bound, runner=fake_cli.run, session_id="sess", surface=surface
    )
    monkeypatch.setattr(cs, "memory_client", lambda *_a, **_k: client)
    fake_cli.reply("search", 0, search_payload())
    fake_cli.reply(
        "ingest-governed-candidate",
        0,
        {
            "status": "admitted",
            "candidate_id": "cursor-continuation:x",
            "namespace": "cursor-governance",
            "record_id": "66666666-6666-6666-6666-666666666666",
            "write_receipt_id": "55555555-5555-5555-5555-555555555555",
            "storage_committed": True,
            "memory_state": "active",
            "reason": None,
            "superseded_record_ids": [],
        },
    )
    fake_cli.reply("close", 0, close_payload())
    fake_cli.reply("distill", 0, distill_payload())

    report = cs.close_session(
        project_dir=project, session_id="sess", agent_id="cursor", surface=surface
    )

    # The close record is still written.
    assert report["status"] == STATUS_CLOSED_CANONICALLY, report
    assert report["close"] is not None and report["close"]["status"] == "OK", report["close"]
    assert any(argv[1] == "close" for argv, _cwd, _stdin in fake_cli.calls)
    assert [w["kind"] for w in report["writes"] if w["kind"] == "close"] == ["close"]
    # Distill never reaches memory from the hook lane ...
    assert not any(argv[1] == "distill" for argv, _cwd, _stdin in fake_cli.calls)
    # ... and is reported as skipped: not ok, and not failed.
    distill_writes = [w for w in report["writes"] if w["kind"] == "distill"]
    assert not any(w["status"] == "OK" for w in distill_writes), distill_writes
    distill = report.get("distill")
    if distill is not None:
        assert str(distill.get("status", "")).lower() == "skipped", distill
    assert any(w.startswith("distill skipped") for w in report["warnings"]), report["warnings"]
    failed = [
        w
        for w in report["warnings"]
        if w.startswith("distill") and not w.startswith("distill skipped")
    ]
    assert failed == [], f"distill reported as failed: {failed}"


def test_mem_g6_every_other_operation_and_surface_keeps_its_main_admission() -> None:
    """MEM-G6 (6): allowed_operations, minus distill and phase_lock, equals
    main's for every surface; no surface is added or removed, and the read and
    write operation lists change only by those two names."""

    document = _mem_g6_document()
    assert set(document["surfaces"]) == set(_MEM_G6_MAIN_ALLOWED)
    for name, main_allowed in _MEM_G6_MAIN_ALLOWED.items():
        current = frozenset(document["surfaces"][name]["allowed_operations"])
        assert current == main_allowed - _MEM_G6_FORBIDDEN, (name, sorted(current))
        assert envelope_for(name).allowed_operations == main_allowed - _MEM_G6_FORBIDDEN, name
    assert frozenset(document["read_operations"]) == _MEM_G6_MAIN_READ_OPERATIONS
    assert (
        frozenset(document["write_operations"]) == _MEM_G6_MAIN_WRITE_OPERATIONS - _MEM_G6_FORBIDDEN
    )
