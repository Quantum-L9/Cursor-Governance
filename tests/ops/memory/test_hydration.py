"""Canonical hydration (plan §34 "Hydration tests") over a scripted memory CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from memory_boundary_fixtures import (
    OBJECTIVE,
    REPOSITORY,
    FakeMemoryCli,
    agent_lane_record,
    continuation_record,
    error_stderr,
    health_payload,
    hydration_payload,
    search_payload,
)

from ops.graphiti.hydration import compile_session_packet as comp
from ops.memory import hydration as hyd
from ops.memory import session_state as ss
from ops.memory.control_plane_client import MemoryControlPlaneClient, OutcomeStatus
from ops.memory.namespace_context import NamespaceContext
from ops.memory.session_contracts import task_signature_for

ROOT = Path(__file__).resolve().parents[3]
RECORD = "66666666-6666-6666-6666-666666666666"
HEAD = "c" * 40
#: The task the fixture capsule was written for; hydrating under it is a task match.
TASK = OBJECTIVE


def _context(
    *, write: str | None = "cursor-governance", read=("cursor-governance", "l9-workspace")
):
    return NamespaceContext(
        workspace=str(ROOT),
        git_root=str(ROOT),
        repository_identity="Quantum-L9/Cursor-Governance",
        write_namespace_hint=write,
        read_namespace_hints=tuple(read),
        method="registry" if write else "unresolved",
    )


def _hydrate(
    monkeypatch, fake: FakeMemoryCli, bound, *, context=None, head=HEAD, task=TASK, **kwargs
):
    monkeypatch.setattr(hyd, "resolve_namespace_context", lambda *_a, **_k: context or _context())
    monkeypatch.setattr(hyd, "repository_state_digest", lambda _p: head)
    client = MemoryControlPlaneClient(bound, runner=fake.run, session_id="sess")
    return hyd.canonical_hydrate(ROOT, task=task, client=client, session_id="sess", **kwargs)


def _healthy(fake: FakeMemoryCli) -> FakeMemoryCli:
    return fake.reply("health", 0, health_payload())


def test_canonical_hit_with_typed_continuation(monkeypatch, fake_cli, bound) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload(RECORD)).reply(
        "search", 0, search_payload(continuation_record())
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "OK" and result.ok
    assert result.record_ids == (RECORD,)
    assert result.continuation is not None
    assert result.continuation.record_id == RECORD
    assert result.continuation.capsule.next_action == "Wire runtime binding"
    assert result.continuation.stale is False
    assert result.calls == 4
    # The continuation search asked memory for typed records by tag, on the
    # primary namespace only. The 24h agent-lane search is a later call.
    tagged = [
        args
        for args, _c, _s in fake_cli.calls
        if len(args) > 1 and args[1] == "search" and "session_continuation" in args
    ]
    assert tagged, "continuation search must request the session_continuation tag"
    assert tagged[0].count("--namespace") == 1
    recent = fake_cli.last("search")
    assert "--recorded-after" in recent
    assert "session_continuation" not in recent
    # Hydrate requested the fan-in; memory authorized it.
    assert fake_cli.last("hydrate").count("--namespace") == 2
    assert result.requested_namespaces == ("cursor-governance", "l9-workspace")
    assert result.hydrate_receipt_digest


def test_canonical_no_hit_is_not_degraded(monkeypatch, fake_cli, bound) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply("search", 0, search_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "NO_HITS" and result.ok and not result.degraded
    assert result.continuation is None and result.record_ids == ()


def test_canonical_failure_is_named_not_empty(monkeypatch, fake_cli, bound) -> None:
    fake_cli.reply("health", 0, health_payload(store_healthy=False))
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "CANONICAL_UNAVAILABLE" and result.degraded
    assert not any(args[1] == "hydrate" for args, _c, _s in fake_cli.calls)


def test_hydrate_transport_failure_after_health(monkeypatch, fake_cli, bound) -> None:
    _healthy(fake_cli).reply("hydrate", 1, None, error_stderr("StoreError", "locked"))
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "CANONICAL_UNAVAILABLE"
    assert "locked" in (result.error or "")


def test_namespace_denied_fan_in_narrows_to_primary_and_stays_visible(
    monkeypatch, fake_cli, bound
) -> None:
    def hydrate(argv, _stdin):
        if argv.count("--namespace") > 1:
            return (
                1,
                None,
                error_stderr("AuthorizationError", "not authorized to read 'l9-workspace'"),
            )
        return 0, hydration_payload(RECORD), ""

    _healthy(fake_cli).on("hydrate", hydrate).reply("search", 0, search_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "OK"
    assert result.requested_namespaces == ("cursor-governance",)
    assert result.fan_in_denied and "l9-workspace" in result.fan_in_denied
    assert sum(1 for args, _c, _s in fake_cli.calls if args[1] == "hydrate") == 2


def test_unauthorized_primary_namespace_is_a_failure(monkeypatch, fake_cli, bound) -> None:
    _healthy(fake_cli).reply(
        "hydrate", 1, None, error_stderr("AuthorizationError", "not authorized to read 'x'")
    )
    result = _hydrate(monkeypatch, fake_cli, bound, context=_context(read=("cursor-governance",)))
    assert result.status == "UNAUTHORIZED_NAMESPACE" and result.degraded


def test_projection_failure_does_not_block_canonical_hydration(
    monkeypatch, fake_cli, bound
) -> None:
    fake_cli.reply(
        "health", 1, health_payload(projection="graphiti", projection_healthy=False)
    ).reply("hydrate", 0, hydration_payload(RECORD)).reply("search", 0, search_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "OK"
    assert result.projection_status == "unhealthy"
    assert any("projection degraded" in warning for warning in result.warnings)


def test_partial_canonical_result_keeps_hits_and_reports_status(
    monkeypatch, fake_cli, bound
) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload(RECORD, status="partial")).reply(
        "search", 0, search_payload()
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == "OK" and result.record_ids == (RECORD,)


def test_stale_continuation_versus_current_repository_state(monkeypatch, fake_cli, bound) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(continuation_record(repository_state_digest="b" * 40))
    )
    result = _hydrate(monkeypatch, fake_cli, bound, head=HEAD)
    assert result.continuation is not None and result.continuation.stale is True
    assert result.repository_state_digest == HEAD


def test_multiple_continuation_candidates_newest_wins(monkeypatch, fake_cli, bound) -> None:
    older = continuation_record(
        record_id="11111111-aaaa-aaaa-aaaa-111111111111",
        created_at="2026-09-01T00:00:00+00:00",
        next_action="older",
    )
    newer = continuation_record(
        record_id="22222222-bbbb-bbbb-bbbb-222222222222",
        created_at="2026-09-06T00:00:00+00:00",
        next_action="newer",
    )
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(older, newer)
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.continuation is not None
    assert result.continuation.capsule.next_action == "newer"
    assert result.continuation_candidates == 2


# ---------------------------------------------------------------------------
# Task-scoped selection (audit P1-02): a capsule resumes only its own task
# ---------------------------------------------------------------------------


def _two_tasks_same_repo_same_head() -> tuple[dict, dict]:
    task_a = continuation_record(
        record_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        session_id="session-A",
        objective="Task A: realign hydration",
        next_action="continue task A",
        created_at="2026-09-06T10:00:00+00:00",
    )
    task_b = continuation_record(
        record_id="bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        session_id="session-B",
        objective="Task B: rotate the release pin",
        next_action="continue task B",
        created_at="2026-09-06T11:00:00+00:00",  # closed later than A, same HEAD
    )
    return task_a, task_b


def test_resuming_task_a_selects_a_and_excludes_the_newer_task_b(
    monkeypatch, fake_cli, bound
) -> None:
    """Task A and Task B closed against the same repository at the same HEAD;
    resuming A must select A although B is newer."""
    task_a, task_b = _two_tasks_same_repo_same_head()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(task_a, task_b)
    )
    result = _hydrate(monkeypatch, fake_cli, bound, task="Task A: realign hydration")
    assert result.continuation is not None
    assert result.continuation.record_id == task_a["record_id"]
    assert result.continuation.capsule.next_action == "continue task A"
    assert result.continuation.selection == hyd.SELECTION_TASK_MATCH
    assert result.continuation.capsule.task_signature == result.task_signature
    assert result.continuation_candidates == 2 and result.continuation_excluded == 1
    assert result.continuation_policy == hyd.CONTINUATION_POLICY_TASK
    assert any(
        "1 continuation candidate(s) excluded: task signature mismatch" in w
        for w in result.warnings
    )
    # The integration receipt of the continuation search names the task signature
    # the selection was scoped to (evidence, never content).
    search_receipt = next(r for r in result.integration_receipts if r.get("operation") == "search")
    assert search_receipt["task_signature"] == result.task_signature


def test_resuming_task_b_selects_b(monkeypatch, fake_cli, bound) -> None:
    task_a, task_b = _two_tasks_same_repo_same_head()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(task_a, task_b)
    )
    result = _hydrate(monkeypatch, fake_cli, bound, task="Task B: rotate the release pin")
    assert result.continuation is not None
    assert result.continuation.record_id == task_b["record_id"]


def test_strict_policy_returns_nothing_for_an_unknown_task(monkeypatch, fake_cli, bound) -> None:
    """No capsule for this task: the default policy never substitutes the newest one."""
    task_a, task_b = _two_tasks_same_repo_same_head()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(task_a, task_b)
    )
    result = _hydrate(monkeypatch, fake_cli, bound, task="Task C: something new")
    assert result.continuation is None
    assert result.status == "NO_HITS"
    assert result.continuation_candidates == 2 and result.continuation_excluded == 2
    assert any("2 continuation candidate(s) excluded" in w for w in result.warnings)


def test_repository_fallback_is_explicit_and_receipted(monkeypatch, fake_cli, bound) -> None:
    """SessionStart has no task: the fallback takes the newest repository capsule
    and says so on the evidence, in the receipt, and in the warnings."""
    task_a, task_b = _two_tasks_same_repo_same_head()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(task_a, task_b)
    )
    result = _hydrate(
        monkeypatch,
        fake_cli,
        bound,
        task="Resume session in Cursor-Governance",
        continuation_policy=hyd.CONTINUATION_POLICY_REPOSITORY_FALLBACK,
    )
    assert result.continuation is not None
    assert result.continuation.record_id == task_b["record_id"]  # newest of the repository
    assert result.continuation.selection == hyd.SELECTION_REPOSITORY_FALLBACK
    assert result.continuation.fallback is True
    assert result.continuation_policy == hyd.CONTINUATION_POLICY_REPOSITORY_FALLBACK
    assert result.continuation_excluded == 0
    assert any("repository_fallback" in w for w in result.warnings)
    receipt = result.as_dict()
    assert receipt["continuation"]["selection"] == "repository_fallback"
    assert receipt["continuation_policy"] == "repository_fallback"


def test_fallback_still_prefers_a_task_match_when_one_exists(monkeypatch, fake_cli, bound) -> None:
    task_a, task_b = _two_tasks_same_repo_same_head()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(task_a, task_b)
    )
    result = _hydrate(
        monkeypatch,
        fake_cli,
        bound,
        task="Task A: realign hydration",
        continuation_policy=hyd.CONTINUATION_POLICY_REPOSITORY_FALLBACK,
    )
    assert result.continuation is not None
    assert result.continuation.record_id == task_a["record_id"]
    assert result.continuation.selection == hyd.SELECTION_TASK_MATCH


def test_another_repository_capsule_is_never_selected(monkeypatch, fake_cli, bound) -> None:
    foreign = continuation_record(
        record_id="ffffffff-ffff-ffff-ffff-ffffffffffff",
        repository_identity="Quantum-L9/Other-Repo",
        objective=TASK,  # same objective text, different repository
        created_at="2026-09-07T00:00:00+00:00",
    )
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(foreign)
    )
    strict = _hydrate(monkeypatch, fake_cli, bound)
    assert strict.continuation is None and strict.continuation_excluded == 1
    assert any("from another repository" in w for w in strict.warnings)
    fallback = _hydrate(
        monkeypatch,
        fake_cli,
        bound,
        continuation_policy=hyd.CONTINUATION_POLICY_REPOSITORY_FALLBACK,
    )
    assert fallback.continuation is None


def test_task_signature_is_objective_plus_repository_never_session(
    monkeypatch, fake_cli, bound
) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(continuation_record(session_id="a-different-session"))
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.task_signature == task_signature_for(TASK, REPOSITORY)
    assert result.continuation is not None  # the session id plays no part in the match


def test_unknown_continuation_policy_is_rejected(monkeypatch, fake_cli, bound) -> None:
    with pytest.raises(ValueError, match="continuation_policy"):
        _hydrate(monkeypatch, fake_cli, bound, continuation_policy="newest")
    assert fake_cli.calls == []


def test_malformed_continuation_is_skipped_and_named(monkeypatch, fake_cli, bound) -> None:
    broken = continuation_record(
        record_id="33333333-cccc-cccc-cccc-333333333333",
        created_at="2026-09-07T00:00:00+00:00",
        payload_override={"schema": "cursor.continuation/v2", "session_id": "only"},
    )
    good = continuation_record()
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(broken, good)
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.continuation is not None and result.continuation.record_id == RECORD
    assert any("33333333 malformed" in warning for warning in result.warnings)


def test_records_without_the_schema_are_never_treated_as_continuation(
    monkeypatch, fake_cli, bound
) -> None:
    plain = continuation_record()
    plain["metadata"] = {"producer": "someone"}
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload()).reply(
        "search", 0, search_payload(plain)
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.continuation is None and result.continuation_candidates == 0


def test_unresolved_namespace_never_calls_memory(monkeypatch, fake_cli, bound) -> None:
    result = _hydrate(monkeypatch, fake_cli, bound, context=_context(write=None, read=()))
    assert result.status == hyd.STATUS_NAMESPACE_UNRESOLVED and result.degraded
    assert fake_cli.calls == []


def test_no_write_hint_skips_continuation_but_hydrates_shared_read(
    monkeypatch, fake_cli, bound
) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload(RECORD))
    result = _hydrate(
        monkeypatch, fake_cli, bound, context=_context(write=None, read=("l9-workspace",))
    )
    assert result.status == "OK" and result.continuation is None
    assert not any(args[1] == "search" for args, _c, _s in fake_cli.calls)


def test_binding_failure_is_named(monkeypatch, fake_cli) -> None:
    from ops.memory.runtime_binding import STATUS_UNBOUND, RuntimeBinding

    unbound = RuntimeBinding(
        status=STATUS_UNBOUND,
        runtime_mode="pinned_environment",
        memory_package="l9-graphite-memory",
        expected_version="x",
        expected_contract_version="memory-control-plane/v1",
        manifest_path="m",
        reasons=("not importable",),
    )
    result = _hydrate(monkeypatch, fake_cli, unbound)
    assert result.status == OutcomeStatus.BINDING_FAILED.value
    assert "not importable" in (result.error or "")


def test_binding_failure_is_an_environment_fault_not_memory_degradation(
    monkeypatch, fake_cli
) -> None:
    """ADR-0032: an unbound runtime never reached memory, so memory is not degraded."""

    from ops.memory.control_plane_client import FAULT_ENVIRONMENT
    from ops.memory.runtime_binding import STATUS_UNBOUND, RuntimeBinding

    unbound = RuntimeBinding(
        status=STATUS_UNBOUND,
        runtime_mode="pinned_environment",
        memory_package="l9-graphite-memory",
        expected_version="x",
        expected_contract_version="memory-control-plane/v1",
        manifest_path="m",
        reasons=("package version 2.3.1 does not match expected 2.4.0",),
        environment_heal="skipped:ci",
    )
    result = _hydrate(monkeypatch, fake_cli, unbound)
    assert result.degraded is True  # coarse: not an answering status
    assert result.fault_class == FAULT_ENVIRONMENT
    assert result.environment_fault is True
    assert result.memory_degraded is False
    assert result.environment_heal == "skipped:ci"
    shape = result.as_dict()
    assert shape["fault_class"] == "environment"
    assert shape["environment_fault"] is True
    assert shape["memory_degraded"] is False
    assert shape["environment_heal"] == "skipped:ci"


def test_canonical_unavailable_is_memory_degradation(monkeypatch, fake_cli, bound) -> None:
    from ops.memory.control_plane_client import FAULT_CANONICAL

    fake_cli.reply("health", 1, health_payload(store_healthy=False))
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.status == OutcomeStatus.CANONICAL_UNAVAILABLE.value
    assert result.fault_class == FAULT_CANONICAL
    assert result.memory_degraded is True
    assert result.environment_fault is False


def test_answering_statuses_carry_no_fault(monkeypatch, fake_cli, bound) -> None:
    from ops.memory.control_plane_client import FAULT_NONE

    _healthy(fake_cli).reply("hydrate", 0, hydration_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)
    assert result.ok
    assert result.fault_class == FAULT_NONE
    assert result.memory_degraded is False and result.environment_fault is False


def test_session_state_is_local_and_non_authoritative(
    monkeypatch, fake_cli, bound, tmp_path
) -> None:
    _healthy(fake_cli).reply("hydrate", 0, hydration_payload(RECORD)).reply(
        "search", 0, search_payload(continuation_record())
    )
    result = _hydrate(monkeypatch, fake_cli, bound)
    path = ss.write_session_state("sess", result, directory=tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["authority"] == "none" and data["schema"] == ss.STATE_SCHEMA
    assert data["namespace_request"] == {
        "write": "cursor-governance",
        "read": ["cursor-governance", "l9-workspace"],
    }
    assert data["memory_status"] == "OK"
    assert "GRAPHITI" not in json.dumps(data).upper()
    assert ss.read_session_state("sess", directory=tmp_path) == data
    assert ss.read_session_state("other", directory=tmp_path) is None


def _many_sections_payload(count: int) -> dict:
    """A hydrate receipt with ``count`` ordinary sections."""
    payload = hydration_payload(RECORD)
    payload["sections"] = [
        {
            "memory_class": "semantic",
            "content": f"ordinary context {i}",
            "record_ids": [f"{i}" * 8 + "-0000-0000-0000-000000000000"],
            "tokens_estimated": 12,
            "highest_score": 0.9,
        }
        for i in range(count)
    ]
    return payload


def test_agent_lane_sections_survive_packet_truncation(monkeypatch, fake_cli, bound) -> None:
    """24h agent-lane facts must reach the packet, not sit behind the cut.

    ``compile_session_packet`` renders only the first few ``context_sections``.
    Appending the agent-lane sections put them past that boundary, so the
    search could report OK while exposing none of the agent-written content to
    the next session.
    """
    lane = [
        agent_lane_record(
            record_id=f"aaaaaaaa-0000-0000-0000-00000000000{i}",
            content=f"agent fact {i}",
        )
        for i in range(2)
    ]

    def _search(argv, _stdin):
        # The agent-lane search is the one bounded by --recorded-after.
        if "--recorded-after" in argv and "session_continuation" not in argv:
            return (0, search_payload(*lane), "")
        return (0, search_payload(), "")

    _healthy(fake_cli).reply("hydrate", 0, _many_sections_payload(7)).on("search", _search)
    result = _hydrate(monkeypatch, fake_cli, bound)

    assert result.status == "OK"
    assert result.agent_lane_record_ids, "the agent-lane search returned records"

    # The packet compiler's window is the property under test: agent-lane
    # content must be inside it, not merely present somewhere in the tuple.
    window = [content for _cls, content in result.context_sections[:6]]
    assert "agent fact 0" in window
    assert "agent fact 1" in window

    # Ordinary hydration is not evicted by the reservation.
    assert any(c.startswith("ordinary context") for c in window)

    # The reorder must not clobber the repository state digest it reports.
    assert result.repository_state_digest == HEAD

    # Each section carries its own record ids, so the reorder cannot detach
    # an id from its content (MEM-G2).
    for section in result.sections:
        if section.content.startswith("agent fact "):
            index = section.content.removeprefix("agent fact ")
            assert section.record_ids == (f"aaaaaaaa-0000-0000-0000-00000000000{index}",)
        else:
            index = section.content.removeprefix("ordinary context ")
            assert section.record_ids == (f"{index}" * 8 + "-0000-0000-0000-000000000000",)


# ---------------------------------------------------------------------------
# MEM-G2: hydration sections carry their own record ids. A section can hold
# several records, so the flat ``record_ids`` list is never paired with the
# sections by position (that zip attached the wrong id to a section's text).
# ---------------------------------------------------------------------------

_MULTI = (
    "a1" * 4 + "-0000-0000-0000-000000000001",
    "a2" * 4 + "-0000-0000-0000-000000000002",
    "a3" * 4 + "-0000-0000-0000-000000000003",
)
_SINGLE = "b1" * 4 + "-0000-0000-0000-000000000004"


def _section(content: str, record_ids=None) -> dict:
    section = {
        "memory_class": "semantic",
        "content": content,
        "tokens_estimated": 12,
        "highest_score": 0.9,
    }
    if record_ids is not None:
        section["record_ids"] = list(record_ids)
    return section


def _packet_for(monkeypatch, tmp_path, result) -> dict:
    monkeypatch.setenv("L9_MEMORY_SESSION_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(comp, "canonical_hydrate", lambda *a, **k: result)
    return comp.compile_session_packet(
        project_dir=tmp_path, conversation_id="sess-g2", agent_id="cursor"
    )


def test_multi_record_section_previews_carry_their_own_ids(
    monkeypatch, fake_cli, bound, tmp_path
) -> None:
    payload = hydration_payload(RECORD)
    payload["sections"] = [_section("three records", _MULTI), _section("one record", (_SINGLE,))]
    _healthy(fake_cli).reply("hydrate", 0, payload).reply("search", 0, search_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)

    assert [s.record_ids for s in result.sections] == [_MULTI, (_SINGLE,)]
    # The flat list keeps its meaning for counts and legacy keys.
    assert result.record_ids == (*_MULTI, _SINGLE)

    packet = _packet_for(monkeypatch, tmp_path, result)
    assert packet["hydrate_stats"]["facts_returned"] == 4
    previews = {p["text_head"]: p for p in packet["fact_previews"]}
    assert previews["three records"]["record_ids"] == list(_MULTI)
    assert previews["three records"]["uuid"] == _MULTI[0]
    assert previews["one record"]["record_ids"] == [_SINGLE]
    # The old zip handed the second section the first section's second id.
    assert previews["one record"]["uuid"] == _SINGLE


def test_section_without_reported_ids_never_borrows_one(
    monkeypatch, fake_cli, bound, tmp_path
) -> None:
    payload = hydration_payload(RECORD)
    payload["sections"] = [_section("no ids reported"), _section("one record", (_SINGLE,))]
    _healthy(fake_cli).reply("hydrate", 0, payload).reply("search", 0, search_payload())
    result = _hydrate(monkeypatch, fake_cli, bound)

    assert [s.record_ids for s in result.sections] == [(), (_SINGLE,)]
    packet = _packet_for(monkeypatch, tmp_path, result)
    previews = {p["text_head"]: p for p in packet["fact_previews"]}
    assert previews["no ids reported"]["uuid"] == ""
    assert previews["no ids reported"]["record_ids"] == []
    assert previews["one record"]["uuid"] == _SINGLE


def test_context_sections_only_caller_gets_no_positional_ids(monkeypatch, tmp_path) -> None:
    """A caller that supplies only ``context_sections`` never gets ids by position."""

    result = hyd.CanonicalHydration(
        status="OK",
        namespace_context=_context(),
        requested_namespaces=("cursor-governance",),
        repository_state_digest=HEAD,
        task_signature="sig",
        context_sections=(("semantic", "first"), ("decision", "second")),
        record_ids=(_SINGLE, RECORD),
    )
    assert [s.record_ids for s in result.sections] == [(), ()]
    packet = _packet_for(monkeypatch, tmp_path, result)
    assert [p["uuid"] for p in packet["fact_previews"]] == ["", ""]


def test_sections_only_caller_derives_context_sections() -> None:
    result = hyd.CanonicalHydration(
        status="OK",
        namespace_context=_context(),
        requested_namespaces=("cursor-governance",),
        repository_state_digest=HEAD,
        task_signature="sig",
        sections=(hyd.HydratedSection("semantic", "only", (_SINGLE,)),),
        record_ids=(_SINGLE,),
    )
    assert result.context_sections == (("semantic", "only"),)


def test_packet_compiler_never_zips_record_ids_with_sections() -> None:
    source = Path(comp.__file__).read_text(encoding="utf-8")
    assert "zip(" not in source


def test_audit_mem_g2_packet_with_many_sections_validates_against_declared_schema(
    monkeypatch, tmp_path
) -> None:
    """Auditor finding (MEM-G2): the rewritten ``fact_previews`` stays in contract.

    ``session_hydration_packet.schema.yaml`` declares ``fact_previews`` with
    ``maxItems: 3`` (and ``additionalProperties: false`` at the packet root).
    Hydration routinely returns more than three sections: ordinary classes plus
    the agent-lane extras. The packet compiled from such a result must still
    validate against the schema the packet declares, whatever the preview
    shape is.
    """

    import jsonschema
    import yaml

    sections = tuple(
        hyd.HydratedSection(
            "semantic", f"section {index}", (f"{index}" * 8 + "-0000-0000-0000-000000000000",)
        )
        for index in range(1, 6)
    )
    result = hyd.CanonicalHydration(
        status="OK",
        namespace_context=_context(),
        requested_namespaces=("cursor-governance",),
        repository_state_digest=HEAD,
        task_signature="sig",
        sections=sections,
        record_ids=tuple(s.record_ids[0] for s in sections),
    )
    packet = _packet_for(monkeypatch, tmp_path, result)
    hydration_dir = ROOT / "ops" / "graphiti" / "hydration"
    schema_path = hydration_dir / "session_hydration_packet.schema.yaml"
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(packet)
