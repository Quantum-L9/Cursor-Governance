"""MEM-CTO-SNAPSHOT: CTO ledger state is written as atomic agent-lane memory records.

``tick``, ``decide answer``, ``pool set`` and ``send record`` write each changed fact
(lane, PR, decision, blocker, send) as one ``memory.write_agent`` record built by
``ops.memory.agent_write`` (l9.agent_memory_write.v2): namespace = the campaign's primary
lane repo, tags agent:<id> / campaign:<id> / cto-state, key ``<campaign>:<topic>:<UTC ts>``,
``references`` to the prior record of the topic and never ``supersedes``. Unchanged state
writes nothing; a failed write is reported and never blocks the ledger command.

With ``L9_CTO_STATE_BACKEND`` on, State is the record and every one of those four commands
writes nothing to memory (MEM-COMPLEMENTS-STATE; founder, 2026-12-21: "Memory should
complement state not be a backup of state"). The snapshot tests below pin the switch off;
the State-on tests at the end pin it on with the in-process State double.

Every writer here is a fake; nothing reaches the memory service.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_memory_snapshot as snapshot_mod  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures_snapshot", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
gh = _fx.gh
GH = _fx.GH
STATE_SWITCH = "L9_CTO_STATE_BACKEND"

_state_spec = importlib.util.spec_from_file_location(
    "_cto_state_backend_double_snapshot", Path(__file__).with_name("test_cto_state_backend.py")
)
assert _state_spec and _state_spec.loader
_state_fx = importlib.util.module_from_spec(_state_spec)
_state_spec.loader.exec_module(_state_fx)
SHA_B = "b" * 40
KEY_RE = re.compile(r"^c1:(?P<topic>.+):\d{8}T\d{12}Z$")


class FakeWriter:
    """Records every payload; answers like the hosted service (or fails on demand)."""

    def __init__(self, mode: str = "admit") -> None:
        self.mode = mode
        self.payloads: list[dict[str, Any]] = []

    def __call__(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(payload)
        if self.mode == "raise":
            raise ConnectionError("connection reset by peer")
        if self.mode == "unavailable":
            return {"status": "unavailable", "reason": "hosted door timed out"}
        if self.mode == "refuse":
            return {"status": "rejected", "reason": "namespace did not match any write grant"}
        return {"status": "admitted", "record_id": str(uuid.uuid4())}

    def topics(self) -> list[str]:
        out = []
        for payload in self.payloads:
            match = KEY_RE.match(payload["idempotency_key"])
            assert match, payload["idempotency_key"]
            out.append(match.group("topic"))
        return out

    def by_topic(self) -> dict[str, dict[str, Any]]:
        return {topic: p for topic, p in zip(self.topics(), self.payloads, strict=True)}


@pytest.fixture
def ws(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # A Claude Code cloud host: the derived agent identity is claude-code on every runner.
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    for name in ("CURSOR_AGENT", "CURSOR_TRACE_ID", "L9_MEMORY_AGENT_ID"):
        monkeypatch.delenv(name, raising=False)
    # The snapshot runs only with the State backend off; an ambient switch must not decide.
    monkeypatch.delenv(STATE_SWITCH, raising=False)
    return tmp_path


@pytest.fixture
def writer(monkeypatch: pytest.MonkeyPatch) -> FakeWriter:
    fake = FakeWriter()
    monkeypatch.setattr(cto_campaign, "MEMORY_WRITER", fake)
    return fake


def _campaign(ws: Path, gh: Any) -> None:
    """Lane L1 launched as a planned assignment (no published spec) for builder s_one on #7."""
    _fx._init(ws)
    argv = ("pool", "set", "--agent", "a", "--session", "s_one", "--lane", "L1")
    assert _fx._cli(ws, *argv, "--brief-sha256", "c" * 64, "--pr", "7") == 0
    gh.open(7)


def _tick(ws: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    capsys.readouterr()
    assert _fx._cli(ws, "tick", "--json") == 0
    return json.loads(capsys.readouterr().out)["memory_snapshot"]


def test_a_tick_with_changes_writes_one_record_per_fact(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _campaign(ws, gh)
    assert writer.topics() == ["lane:L1"]  # pool set wrote the lane it launched
    report = _tick(ws, capsys)
    records = writer.by_topic()
    assert set(records) == {"lane:L1", f"pr:{GH}#7"}
    assert [w["topic"] for w in report["written"]] == [f"pr:{GH}#7"]  # the tick's new fact
    assert report["unchanged"] == 1  # the lane, already written
    lane, pr = records["lane:L1"], records[f"pr:{GH}#7"]
    assert "lane L1" in lane["content"] and "session s_one" in lane["content"]
    assert f"PR {GH}#7: state open, head aaaaaaaaaaaa" in pr["content"]
    for payload in records.values():
        assert payload["namespace"] == "quantum-l9"
        assert payload["repository"] == GH
        assert payload["tags"] == ["agent:claude-code", "campaign:c1", "cto-state"]
        assert payload["memory_class"] == "episodic"
        assert "supersedes" not in payload
        assert "references" not in payload  # first record of its topic
    assert report["backend"] == "hosted-memory" and report["failed"] == []


def test_an_unchanged_tick_writes_nothing(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _campaign(ws, gh)
    _tick(ws, capsys)
    writer.payloads.clear()
    report = _tick(ws, capsys)
    assert writer.payloads == []
    assert report["written"] == [] and report["unchanged"] == 2


def test_a_changed_fact_references_its_prior_record_and_never_supersedes(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _campaign(ws, gh)
    first = {w["topic"]: w["record_id"] for w in _tick(ws, capsys)["written"]}
    writer.payloads.clear()
    gh.open(7, head=SHA_B)
    _tick(ws, capsys)
    (payload,) = writer.payloads
    assert writer.topics() == [f"pr:{GH}#7"]
    assert "head bbbbbbbbbbbb" in payload["content"]
    assert payload["references"] == [first[f"pr:{GH}#7"]]
    assert "supersedes" not in payload


def test_decide_answer_writes_the_decision_with_its_quote(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _fx._init(ws)
    argv = ("decide", "ask", "--id", "D1", "--question", "Ship it?", "--option", "A:yes")
    assert _fx._cli(ws, *argv) == 0
    writer.payloads.clear()
    note = "ship it, the master audits"
    assert _fx._cli(ws, "decide", "answer", "--id", "D1", "--answer", "A", "--note", note) == 0
    records = writer.by_topic()
    assert list(records) == ["decision:D1"]
    decision = records["decision:D1"]
    assert decision["memory_class"] == "decision"
    assert "decision D1 = A (yes)" in decision["content"]
    assert f'operator answer "{note}"' in decision["content"]
    assert 'question "Ship it?"' in decision["content"]


def test_a_blocker_carries_its_owner(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _campaign(ws, gh)
    writer.payloads.clear()
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--state", "blocked") == 0
    records = writer.by_topic()
    assert "owner s_one" in records["blocker:L1"]["content"]
    assert "state blocked" in records["lane:L1"]["content"]
    # A pending decision is a blocker owned by the operator (tick re-derives every topic).
    assert _fx._cli(ws, "decide", "ask", "--id", "D2", "--question", "Go?", "--option", "A:y") == 0
    writer.payloads.clear()
    _tick(ws, capsys)
    assert "owner operator" in writer.by_topic()["blocker:D2"]["content"]


def test_send_record_writes_the_send(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _campaign(ws, gh)
    writer.payloads.clear()
    argv = ("send", "record", "--id", "M-1", "--to", "s_one", "--kind", "DIRECTIVE")
    assert _fx._cli(ws, *argv) == 0
    records = writer.by_topic()
    assert list(records) == ["send:M-1"]
    assert "DIRECTIVE to s_one, not yet acknowledged" in records["send:M-1"]["content"]


@pytest.mark.parametrize("mode", ["unavailable", "raise", "refuse"])
def test_a_failed_write_surfaces_and_never_blocks_the_command(
    ws: Path,
    gh: Any,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    _fx._init(ws)
    failing = FakeWriter(mode)
    monkeypatch.setattr(cto_campaign, "MEMORY_WRITER", failing)
    capsys.readouterr()
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s_one", "--pr", "7") == 0
    captured = capsys.readouterr()
    json.loads(captured.out)  # stdout is unchanged: the pool entry alone
    assert "MEMORY_SNAPSHOT_FAILED pool:s_one" in captured.err
    assert "failed 1" in captured.err
    # Nothing was recorded as written, so the next snapshot retries the same fact.
    assert not snapshot_mod.cache_path(cto_campaign.state_dir(ws)).exists()
    working = FakeWriter()
    monkeypatch.setattr(cto_campaign, "MEMORY_WRITER", working)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s_one", "--pr", "7") == 0
    assert working.topics() == ["pool:s_one"]


def test_a_failure_carries_the_arguments_for_memory_write_agent(
    ws: Path, gh: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fx._init(ws)
    monkeypatch.setattr(cto_campaign, "MEMORY_WRITER", FakeWriter("unavailable"))
    capsys.readouterr()
    argv = ("pool", "set", "--agent", "a", "--session", "s_one", "--pr", "7", "--json")
    assert _fx._cli(ws, *argv) == 0
    (failed,) = json.loads(capsys.readouterr().out)["memory_snapshot"]["failed"]
    assert failed["reason"] == "hosted door timed out"
    arguments = failed["arguments"]
    snapshot_mod._memory_module("agent_write").validate(arguments)


def test_the_default_writer_without_a_hosted_door_is_unavailable_never_local(
    ws: Path, gh: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """conftest unsets L9_MEMORY_REMOTE_URL: nothing is written anywhere, and it says so."""
    _fx._init(ws)
    capsys.readouterr()
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--session", "s_one", "--pr", "7") == 0
    err = capsys.readouterr().err
    assert "backend unavailable" in err
    assert "L9_MEMORY_REMOTE_URL unset" in err
    assert not snapshot_mod.cache_path(cto_campaign.state_dir(ws)).exists()


def test_no_identity_is_reported_not_written(
    ws: Path, gh: Any, writer: FakeWriter, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fx._init(ws)
    report = snapshot_mod.snapshot(
        state_dir=cto_campaign.state_dir(ws),
        campaign=cto_campaign.load_campaign(ws),
        decisions=[],
        sends=[],
        writer=writer,
        agent_id="",
    )
    assert writer.payloads == []
    assert report["backend"] == "unavailable"
    assert "no derivable agent identity" in report["failed"][0]["reason"]


def test_resume_takes_the_newest_record_per_topic() -> None:
    records = [
        {"idempotency_key": "c1:lane:L1:20261211T100000Z", "content": "old"},
        {"idempotency_key": "c1:lane:L1:20261211T120000Z", "content": "new"},
        {"idempotency_key": f"c1:pr:{GH}#7:20261211T110000Z", "content": "pr"},
        {"idempotency_key": "c2:lane:L1:20261212T000000Z", "content": "other campaign"},
        {"idempotency_key": "agent:cursor-governance:abc123", "content": "not a snapshot"},
    ]
    newest = snapshot_mod.newest_per_topic("c1", records)
    assert {topic: r["content"] for topic, r in newest.items()} == {
        "lane:L1": "new",
        f"pr:{GH}#7": "pr",
    }


def test_topic_keys_round_trip() -> None:
    from datetime import UTC, datetime

    key = snapshot_mod.topic_key("c1", f"pr:{GH}#7", datetime(2026, 12, 12, 1, 2, 3, tzinfo=UTC))
    assert key == f"c1:pr:{GH}#7:20261212T010203000000Z"
    assert snapshot_mod.topic_of("c1", key) == f"pr:{GH}#7"


class _FakeRemote:
    """Stands in for l9_graphite_memory.remote_client.RemoteMemoryClient."""

    def __init__(self, fail: Exception | None = None) -> None:
        self.fail = fail
        self.agent_writes: list[dict[str, Any]] = []

    def write_agent(self, arguments: dict[str, Any]) -> Any:
        if self.fail is not None:
            raise self.fail
        self.agent_writes.append(arguments)
        return type("Receipt", (), {"status": "admitted", "record_id": uuid.UUID(int=7)})()

    def ingest(self, arguments: dict[str, Any]) -> Any:  # pragma: no cover - must not be called
        raise AssertionError("cto-state records go through write_agent, never ingest")


def test_the_default_writer_calls_the_hosted_write_agent_door(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from l9_graphite_memory import remote_client

    fake = _FakeRemote()
    monkeypatch.setattr(
        remote_client.RemoteMemoryClient, "from_environment", classmethod(lambda cls, **_: fake)
    )
    write = snapshot_mod.hosted_agent_writer({"L9_MEMORY_REMOTE_URL": "https://memory.invalid"})
    receipt = write({"namespace": "cursor-governance", "content": "x" * 20})
    assert receipt == {"status": "admitted", "record_id": str(uuid.UUID(int=7))}
    assert fake.agent_writes == [{"namespace": "cursor-governance", "content": "x" * 20}]


def test_a_service_refusal_is_refused_not_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    from l9_graphite_memory import remote_client

    refusal = remote_client.RemoteMemoryError(
        remote_client.RemoteFailureKind.TOOL_FAILURE, "namespace did not match any write grant"
    )
    fake = _FakeRemote(fail=refusal)
    monkeypatch.setattr(
        remote_client.RemoteMemoryClient, "from_environment", classmethod(lambda cls, **_: fake)
    )
    write = snapshot_mod.hosted_agent_writer({"L9_MEMORY_REMOTE_URL": "https://memory.invalid"})
    receipt = write({"namespace": "cursor-governance"})
    assert receipt["status"] == "refused"
    assert "write grant" in receipt["reason"]


# ---------------------------------------------------------------- review findings (#2039)


def test_a_topic_that_stops_applying_gets_a_cleared_record(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    """Codex P2: a cleared blocker must not stay the newest record of its topic."""
    _campaign(ws, gh)
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--state", "blocked") == 0
    _tick(ws, capsys)
    first_blocker = writer.by_topic()["blocker:L1"]
    assert "owner s_one" in first_blocker["content"]
    writer.payloads.clear()
    assert _fx._cli(ws, "pool", "set", "--agent", "a", "--state", "working") == 0
    records = writer.by_topic()
    cleared = records["blocker:L1"]
    assert cleared["content"] == "campaign c1 blocker:L1 cleared: no longer current state"
    assert "supersedes" not in cleared and len(cleared["references"]) == 1
    assert "state working" in records["lane:L1"]["content"]
    # Written once: an unchanged snapshot does not clear it again.
    writer.payloads.clear()
    _tick(ws, capsys)
    assert "blocker:L1" not in writer.topics()


def test_a_retracted_decision_gets_a_cleared_record(
    ws: Path, gh: Any, writer: FakeWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    _fx._init(ws)
    assert _fx._cli(ws, "decide", "ask", "--id", "D1", "--question", "Go?", "--option", "A:y") == 0
    assert _fx._cli(ws, "decide", "answer", "--id", "D1", "--answer", "A") == 0
    assert "decision:D1" in writer.topics()
    assert _fx._cli(ws, "decide", "retract", "--id", "D1", "--reason", "wrong question") == 0
    writer.payloads.clear()
    _tick(ws, capsys)
    assert writer.by_topic()["decision:D1"]["content"].endswith("cleared: no longer current state")


def test_two_changes_of_a_topic_in_one_second_get_distinct_keys(
    ws: Path, gh: Any, writer: FakeWriter
) -> None:
    """Codex P2: second-precision keys made the second change a duplicate of the first."""
    from datetime import UTC, datetime

    _fx._init(ws)
    base = dict(
        state_dir=cto_campaign.state_dir(ws), decisions=[], sends=[], writer=writer, agent_id="x9"
    )
    campaign = cto_campaign.load_campaign(ws)
    first = {
        **campaign,
        "pool": [{"agent": "a", "session": "s1", "lane": None, "state": "working", "prs": []}],
    }
    second = {
        **campaign,
        "pool": [{"agent": "a", "session": "s1", "lane": None, "state": "idle", "prs": []}],
    }
    at = datetime(2026, 12, 12, 1, 2, 3, 100, tzinfo=UTC)
    snapshot_mod.snapshot(campaign=first, now=at, scope="pool-set", **base)
    snapshot_mod.snapshot(
        campaign=second, now=at.replace(microsecond=900), scope="pool-set", **base
    )
    keys = [p["idempotency_key"] for p in writer.payloads]
    assert len(keys) == 2 and keys[0] != keys[1]
    newest = snapshot_mod.newest_per_topic("c1", writer.payloads)
    assert "state idle" in newest["pool:s1"]["content"]


def test_resume_orders_second_and_microsecond_keys_together() -> None:
    records = [
        {"idempotency_key": "c1:lane:L1:20261211T120000500000Z", "content": "later"},
        {"idempotency_key": "c1:lane:L1:20261211T120000Z", "content": "earlier"},
    ]
    assert snapshot_mod.newest_per_topic("c1", records)["lane:L1"]["content"] == "later"


# ------------------------------------------------- MEM-COMPLEMENTS-STATE: State is the record


@pytest.fixture
def state_on(ws: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """The State backend on, served by the in-process State double (pinned v1.0 semantics)."""
    state = _state_fx.PublishedContractState()
    monkeypatch.setenv(STATE_SWITCH, "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda tenant: state)
    return state


def _assert_skipped(report: dict[str, Any], scope: str) -> None:
    assert report == snapshot_mod.skipped_for_state(scope)
    assert report["lines"] == [
        "MEMORY_SNAPSHOT skipped: State is the record "
        "(memory complements State, founder 2026-12-21)"
    ]
    assert report["backend"] == "state" and report["written"] == []


def _state_campaign(ws: Path, gh: Any) -> None:
    _fx._init(ws)
    argv = ("pool", "set", "--agent", "a", "--session", "s_one", "--lane", "L1")
    assert _fx._cli(ws, *argv, "--brief-sha256", "c" * 64, "--pr", "7") == 0
    gh.open(7)


def test_state_on_pool_set_writes_no_memory_record(
    ws: Path, gh: Any, writer: FakeWriter, state_on: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _fx._init(ws)
    capsys.readouterr()
    argv = ("pool", "set", "--agent", "a", "--session", "s_one", "--lane", "L1")
    assert _fx._cli(ws, *argv, "--brief-sha256", "c" * 64, "--pr", "7", "--json") == 0
    _assert_skipped(json.loads(capsys.readouterr().out)["memory_snapshot"], "pool-set")
    assert writer.payloads == []
    assert not (cto_campaign.state_dir(ws) / snapshot_mod.SNAPSHOT_FILE).exists()


def test_state_on_tick_writes_no_memory_record(
    ws: Path, gh: Any, writer: FakeWriter, state_on: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _state_campaign(ws, gh)
    writer.payloads.clear()
    capsys.readouterr()
    assert _fx._cli(ws, "tick", "--json") == 0
    result = json.loads(capsys.readouterr().out)
    _assert_skipped(result["memory_snapshot"], "tick")
    assert result["state_backend"]["backend"] == "state"  # State still took the records
    assert writer.payloads == []
    # Text mode prints the one skip line and no snapshot record line.
    assert _fx._cli(ws, "tick") == 0
    err = capsys.readouterr().err
    assert "MEMORY_SNAPSHOT skipped: State is the record" in err
    assert "MEMORY_SNAPSHOT_FAILED" not in err
    assert writer.payloads == []


def test_state_on_decide_answer_writes_no_memory_record(
    ws: Path, gh: Any, writer: FakeWriter, state_on: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _fx._init(ws)
    argv = ("decide", "ask", "--id", "D1", "--question", "Ship it?", "--option", "A:yes")
    assert _fx._cli(ws, *argv) == 0
    capsys.readouterr()
    answer = ("decide", "answer", "--id", "D1", "--answer", "A", "--note", "ship it")
    assert _fx._cli(ws, *answer, "--json") == 0
    _assert_skipped(json.loads(capsys.readouterr().out)["memory_snapshot"], "decide-answer")
    assert writer.payloads == []


def test_state_on_send_record_writes_no_memory_record(
    ws: Path, gh: Any, writer: FakeWriter, state_on: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    _state_campaign(ws, gh)
    writer.payloads.clear()
    capsys.readouterr()
    argv = ("send", "record", "--id", "M-1", "--to", "s_one", "--kind", "DIRECTIVE", "--json")
    assert _fx._cli(ws, *argv) == 0
    _assert_skipped(json.loads(capsys.readouterr().out)["memory_snapshot"], "send-record")
    assert writer.payloads == []
    inbox = state_on.objects[(_state_fx.backend.inbox_scope("s_one"), "inbox")][-1]["payload"]
    assert [m["id"] for m in inbox["messages"]] == ["M-1"]  # the record lives in State
