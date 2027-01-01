"""Daily capability counts written to State (L9-SCU-OPERATIONAL-CONSUMPTION-01, S8 step 2).

State is an in-process fake behind the real ``CtoStateStore``; nothing here reaches a network.
The backend's schema table does not list the new kind in this change, so the tests that write
add it for the test only. That is the one line a later change has to make for real.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import capability_counts_state as counts  # noqa: E402
import capability_evidence as ce  # noqa: E402
import cto_state_backend as backend  # noqa: E402
from session_state_fakes import FakeState  # noqa: E402

REPO = "Quantum-L9/Example"
DAY = "2027-01-01"
BEFORE = "2026-12-31"
NOON = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
#: When the seeded key started: before every seeded row, so each of them is the key's.
KEY_START = datetime(2026, 12, 31, 0, 0, tzinfo=UTC)
SESSION = "sess-private-7781"
WORKSPACE_MARK = "private-workspace-dir"
SUBJECT = "SECRET_SUBJECT_NAME"
OBLIGATION_KEY = "credential:SECRET_SUBJECT_NAME"
PROMPT = "please write the quarterly figures"
SCHEMA = json.loads((ROOT / counts.SCHEMA_REF).read_text(encoding="utf-8"))
HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/capability_utilization_stop.py"


class Refusing(FakeState):
    """A State that has not admitted the schema."""

    def _call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action in {"state.create", "state.transition"}:
            return {"status": "refused", "reason_codes": ["SCHEMA_NOT_ADMITTED"]}
        return super()._call(action, request)


class Racing(FakeState):
    """Another writer commits its slot between this writer's read and its first write."""

    def __init__(self, other_key: str, other_slot: dict[str, Any]) -> None:
        super().__init__()
        self.other = (other_key, other_slot)
        self.raced = False

    def _call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action in {"state.create", "state.transition"} and not self.raced:
            self.raced = True
            key = (request["scope_ref"], request["object_id"])
            held = self.records.get(key)
            payload = json.loads(json.dumps(held["payload"] if held else request["payload"]))
            payload["slots"] = {
                **(held["payload"]["slots"] if held else {}),
                self.other[0]: self.other[1],
            }
            self._commit(key, payload)
        return super()._call(action, request)


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for name in ("L9_PE_WORKER", "L9_PROGRAM_TASK_ID", "L9_HOOK_TIMING_LOG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("L9_CAPABILITY_STOP_ENFORCE", raising=False)
    monkeypatch.setattr(backend, "READ_RETRY_PAUSE_SECONDS", 0)
    return tmp_path


@pytest.fixture
def workspace(tmp_path) -> Path:
    path = tmp_path / WORKSPACE_MARK
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(
        ["git", "-C", str(path), "remote", "add", "origin", f"https://github.com/{REPO}.git"],
        check=True,
    )
    return path


@pytest.fixture
def on(monkeypatch) -> None:
    """The switch on and the kind in the backend's table: what a later change commits."""
    monkeypatch.setattr(counts, "ENABLED", True)
    monkeypatch.setitem(backend.SCHEMAS, counts.KIND, counts.SCHEMA_REF)


def _row(ts: str | None, **fields: Any) -> dict[str, Any]:
    row = {"session_id": SESSION, "workspace": f"/srv/{WORKSPACE_MARK}", **fields}
    if ts is not None:
        row["ts"] = ts
    return row


def _call(ts: str | None, capability: str = "vault", outcome: str = "succeeded", **extra: Any):
    return _row(
        ts,
        event="capability_invocation",
        capability=capability,
        action="check",
        subject=SUBJECT,
        outcome=outcome,
        **extra,
    )


def _deny(ts: str | None, obligation: str = "credential_request", decision: str = "deny"):
    return _row(
        ts,
        event="enforcement_decision",
        obligation=obligation,
        decision=decision,
        key=OBLIGATION_KEY,
    )


def _log(*rows: dict[str, Any]) -> None:
    path = ce.log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.writelines(json.dumps(row, sort_keys=True) + "\n" for row in rows)


def _timings(*rows: dict[str, Any]) -> None:
    path = counts.timings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.writelines(json.dumps(row) + "\n" for row in rows)


def _seed(*rows: dict[str, Any]) -> str:
    """A log and its key, as an earlier run of the writer left them."""
    key = counts.writer_key(KEY_START)
    assert key is not None
    _log(*rows)
    return key


def _record(workspace: Path, state: FakeState, now: datetime = NOON, **payload: Any) -> str:
    return counts.record(
        {"cwd": str(workspace), "session_id": SESSION, **payload},
        store_factory=lambda: backend.CtoStateStore(state),
        now=now,
    )


def _day(state: FakeState, day: str = DAY) -> dict[str, Any]:
    return state.records[(counts.scope(REPO), counts.object_id(day))]["payload"]


# --------------------------------------------------------------------------- counting


def test_only_rows_of_the_utc_day_are_counted_and_a_row_with_no_time_belongs_to_no_day() -> None:
    usage = [
        _call("2026-12-31T23:59:59Z"),
        _call("2027-01-01T00:00:00Z"),
        _call("2027-01-01T10:00:00Z", capability="graph", outcome="not_observed", source="reader"),
        _call("2027-01-02T00:00:00Z"),
        _call(None),
        _row("2027-01-01T09:00:00Z", event="router_outcome", status="no_route"),
        _row(None, event="router_outcome", status="routed"),
    ]
    _log(*usage)
    rows = counts.day_rows(ce.log_path(), (BEFORE, DAY))
    assert [len(rows[BEFORE]), len(rows[DAY])] == [1, 3]
    slot = counts.slot_for_day(rows[DAY], [], declared_skills=40)
    assert slot["capabilities"]["vault"] == {
        "declared": 1,
        "recommended": 0,
        "invoked": 1,
        "consumed": 1,
        "effective": 0,
    }
    assert slot["capabilities"]["graph"]["consumed"] == 1
    assert slot["capabilities"]["skills"]["declared"] == 40
    assert slot["capabilities"]["skills"]["consumed"] is None, "unknown stays unknown, not zero"
    assert slot["organization_reads"] == {"reader": 1, "transcript": 0, "other": 0}
    assert slot["router_outcomes"] == {
        "routed": 0,
        "no_route": 1,
        "disabled": 0,
        "degraded": 0,
        "other": 0,
    }
    before = counts.slot_for_day(rows[BEFORE], [])
    assert before["capabilities"]["vault"]["invoked"] == 1


def test_a_session_across_midnight_adds_to_each_day_only_that_days_rows(on, workspace) -> None:
    key = _seed(
        _call("2026-12-31T23:50:00Z"),
        _deny("2026-12-31T23:55:00Z"),
        _call("2027-01-01T00:05:00Z"),
        _call("2027-01-01T00:06:00Z", capability="topology"),
    )
    state = FakeState()
    assert _record(workspace, state, now=datetime(2027, 1, 1, 0, 10, tzinfo=UTC)) == "written"
    yesterday, today = _day(state, BEFORE)["slots"][key], _day(state, DAY)["slots"][key]
    assert yesterday["capabilities"]["vault"]["invoked"] == 1
    assert yesterday["capabilities"]["topology"]["invoked"] == 0
    assert yesterday["enforcement"]["credential_request"]["deny"] == 1
    assert today["capabilities"]["vault"]["invoked"] == 1
    assert today["capabilities"]["topology"]["invoked"] == 1
    assert today["enforcement"]["credential_request"]["deny"] == 0


def test_hook_runs_are_counted_per_time_range_for_the_two_hooks_only() -> None:
    stop, pretool = "capability_utilization_stop.py", "capability_utilization_pretool.py"
    timings = [
        {"kind": "end", "hook": pretool, "elapsed_ms": 0},
        {"kind": "end", "hook": pretool, "elapsed_ms": 99},
        {"kind": "end", "hook": pretool, "elapsed_ms": 100},
        {"kind": "end", "hook": pretool, "elapsed_ms": 499},
        {"kind": "end", "hook": stop, "elapsed_ms": 999},
        {"kind": "end", "hook": stop, "elapsed_ms": 1000},
        {"kind": "end", "hook": stop, "elapsed_ms": 61000},
        {"kind": "start", "hook": stop},
        {"kind": "end", "hook": "memory_gate.py", "elapsed_ms": 5},
    ]
    latency = counts.slot_for_day([], timings)["hook_latency"]
    assert latency == {
        pretool: {"lt_100ms": 2, "lt_250ms": 1, "lt_500ms": 1, "lt_1000ms": 0, "ge_1000ms": 0},
        stop: {"lt_100ms": 0, "lt_250ms": 0, "lt_500ms": 0, "lt_1000ms": 1, "ge_1000ms": 2},
    }


def test_nothing_that_names_a_session_a_place_a_subject_or_a_prompt_reaches_a_record(
    on, workspace
) -> None:
    key = _seed(
        _call("2027-01-01T10:00:00Z"),
        _call("2027-01-01T10:01:00Z", capability="graph", source=PROMPT),
        _deny("2027-01-01T10:02:00Z"),
        _deny("2027-01-01T10:03:00Z", obligation=PROMPT, decision=SUBJECT),
        _row("2027-01-01T10:04:00Z", event="router_outcome", status=PROMPT),
        _row(
            "2027-01-01T10:05:00Z",
            event="router_recommendation",
            primary="l9-secrets",
            prompt=PROMPT,
        ),
        _row("2027-01-01T10:06:00Z", event="skill_invocation", skill_name="l9-secrets"),
    )
    _timings(
        {"ts": "2027-01-01T10:00:00.000Z", "hook": PROMPT, "elapsed_ms": 5, "session": SESSION}
    )
    state = FakeState()
    assert _record(workspace, state) == "written"
    record = _day(state)
    text = json.dumps(record)
    for forbidden in (SESSION, WORKSPACE_MARK, str(workspace), SUBJECT, OBLIGATION_KEY, PROMPT):
        assert forbidden not in text
    assert "l9-secrets" not in text and "session" not in text and "workspace" not in text
    slot = record["slots"][key]
    assert slot["enforcement"]["other"]["other"] == 1, "an unknown name is counted, not stored"
    assert slot["router_outcomes"]["other"] == 1
    assert slot["organization_reads"]["other"] == 1
    assert slot["capabilities"]["skills"]["effective"] == 1

    def leaves(value: Any) -> list[Any]:
        if isinstance(value, dict):
            return [leaf for item in value.values() for leaf in leaves(item)]
        return [value]

    assert all(leaf is None or type(leaf) is int for leaf in leaves(slot)), "numbers only"


def test_the_hooks_that_write_router_and_skill_rows_stamp_them_so_a_day_can_count_them(
    on, workspace, tmp_path
) -> None:
    """Without a time these rows belong to no day and their counts would always be zero."""
    hooks = ROOT / "environment/agents/adapters/claude-code/hooks"
    env = {**os.environ, "HOME": str(Path.home()), "L9_GOVERNANCE_DIR": str(ROOT)}
    env["L9_PROACTIVE_SKILLS"] = "false"
    env["L9_SKILL_USAGE_LOGGING"] = "true"
    counts.writer_key(KEY_START)
    for hook, payload in (
        ("user_prompt_skill_router.py", {"session_id": SESSION, "prompt": PROMPT}),
        (
            "skill_usage_logger.py",
            {
                "session_id": SESSION,
                "hook_event_name": "PreToolUse",
                "tool_name": "Skill",
                "tool_input": {"skill": "l9-gap-analysis"},
            },
        ),
    ):
        done = subprocess.run(
            [sys.executable, str(hooks / hook)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )
        assert done.returncode == 0, done.stderr
    rows = [json.loads(line) for line in ce.log_path().read_text("utf-8").splitlines()]
    assert [row["event"] for row in rows] == ["router_outcome", "skill_invocation"]
    now = datetime.now(tz=UTC)
    for row in rows:
        assert row["ts"][:10] == now.strftime("%Y-%m-%d")
    state = FakeState()
    assert _record(workspace, state, now=now) == "written"
    slot = next(iter(_day(state, now.strftime("%Y-%m-%d"))["slots"].values()))
    assert slot["router_outcomes"]["disabled"] == 1
    assert slot["capabilities"]["skills"]["invoked"] == 1


# --------------------------------------------------------------------------- key and log


def test_a_log_with_no_key_keeps_its_rows_and_a_new_key_counts_only_what_comes_after(
    on, workspace
) -> None:
    """The first run on a machine, or a lost key: earlier rows may already be in State."""
    _log(_call("2027-01-01T10:00:00Z"), _call("2027-01-01T10:30:00Z"))
    before = ce.log_path().read_text(encoding="utf-8")
    state = FakeState()
    started = datetime(2027, 1, 1, 11, 0, tzinfo=UTC)
    assert _record(workspace, state, now=started) == "unchanged", "nothing is the new key's yet"
    key = counts.writer_key()
    assert key is not None and len(key) == 32
    assert counts.key_started() == "2027-01-01T11:00:00Z"
    assert ce.log_path().read_text(encoding="utf-8") == before, "the log is left as it is"
    assert list(ce.log_path().parent.glob("skill-usage.jsonl.*")) == [], "nothing is set aside"
    _log(_call("2027-01-01T11:00:00Z"), _call("2027-01-01T11:20:00Z"))
    assert _record(workspace, state) == "written"
    assert _day(state)["slots"][key]["capabilities"]["vault"]["invoked"] == 2
    assert counts.writer_key() == key, "a key and its log are then stable"


def test_a_key_file_that_is_not_a_key_and_a_start_is_replaced() -> None:
    _log(_call("2027-01-01T10:00:00Z"))
    counts.key_path().write_text("0123456789abcdef0123456789abcdef\n", encoding="utf-8")
    key = counts.writer_key(NOON)
    assert key is not None and key != "0123456789abcdef0123456789abcdef"
    assert counts.key_started() == "2027-01-01T12:00:00Z"


def test_a_key_with_no_log_is_replaced_so_the_old_slot_keeps_its_totals(on, workspace) -> None:
    first = _seed(_call("2027-01-01T10:00:00Z"), _call("2027-01-01T10:01:00Z"))
    state = FakeState()
    assert _record(workspace, state) == "written"
    ce.log_path().unlink()
    second = counts.writer_key(datetime(2027, 1, 1, 10, 30, tzinfo=UTC))
    assert second is not None and second != first
    assert ce.log_path().exists()
    _log(_call("2027-01-01T11:00:00Z"))
    assert _record(workspace, state) == "written"
    slots = _day(state)["slots"]
    assert slots[first]["capabilities"]["vault"]["invoked"] == 2, "the lost log's totals stay"
    assert slots[second]["capabilities"]["vault"]["invoked"] == 1


def test_neither_a_log_nor_a_key_starts_both() -> None:
    key = counts.writer_key()
    assert key is not None
    assert ce.log_path().exists() and counts.key_path().read_text().split()[0] == key
    assert counts.key_path().stat().st_mode & 0o077 == 0


# --------------------------------------------------------------------------- the State write


def test_the_switch_is_off_as_committed_and_then_nothing_is_read_or_called(workspace) -> None:
    assert counts.ENABLED is False
    _log(_call("2027-01-01T10:00:00Z"))
    before = ce.log_path().read_text(encoding="utf-8")
    state, made = FakeState(), []

    def factory() -> Any:
        made.append(1)
        return backend.CtoStateStore(state)

    assert counts.record({"cwd": str(workspace)}, store_factory=factory, now=NOON) == "off"
    assert (made, state.calls) == ([], [])
    assert ce.log_path().read_text(encoding="utf-8") == before
    assert not counts.key_path().exists() and not counts.counts_path().exists()


def test_the_backend_does_not_list_the_kind_in_this_change_so_the_writer_stays_off(
    workspace, monkeypatch
) -> None:
    assert counts.KIND not in backend.SCHEMAS
    monkeypatch.setattr(counts, "ENABLED", True)
    _log(_call("2027-01-01T10:00:00Z"))
    state = FakeState()
    assert _record(workspace, state).startswith("off:backend")
    assert state.calls == [] and not counts.key_path().exists()


def test_unchanged_numbers_make_no_state_call_and_a_changed_number_makes_one_write(
    on, workspace
) -> None:
    key = _seed(_call("2027-01-01T10:00:00Z"))
    state = FakeState()
    assert _record(workspace, state) == "written"
    assert state.calls == ["state.get", "state.create"]
    state.calls.clear()
    assert _record(workspace, state) == "unchanged"
    assert state.calls == []
    _log(_call("2027-01-01T11:00:00Z"))
    assert _record(workspace, state) == "written"
    assert state.calls == ["state.get", "state.transition"]
    assert _day(state)["slots"][key]["capabilities"]["vault"]["invoked"] == 2


def test_a_write_replaces_only_this_writers_slot(on, workspace) -> None:
    key = _seed(_call("2027-01-01T10:00:00Z"))
    other_key, other_slot = "ab" * 16, counts.slot_for_day([_call(None, capability="graph")], [])
    state = FakeState()
    state._commit(
        (counts.scope(REPO), counts.object_id(DAY)),
        {
            "kind": counts.RECORD_KIND,
            "grants_permission": False,
            "repository": REPO,
            "day": DAY,
            "slots": {other_key: other_slot},
        },
    )
    assert _record(workspace, state) == "written"
    slots = _day(state)["slots"]
    assert slots[other_key] == other_slot
    assert set(slots) == {other_key, key}
    assert slots[key]["capabilities"]["vault"]["invoked"] == 1


def test_a_stale_revision_is_read_again_and_the_retry_keeps_the_other_writers_slot(
    on, workspace
) -> None:
    key = _seed(_call("2027-01-01T10:00:00Z"))
    other_key, other_slot = "cd" * 16, counts.slot_for_day([], [])
    state = Racing(other_key, other_slot)
    assert _record(workspace, state) == "written"
    assert state.calls == ["state.get", "state.create", "state.get", "state.transition"]
    slots = _day(state)["slots"]
    assert slots[other_key] == other_slot
    assert slots[key]["capabilities"]["vault"]["invoked"] == 1


def test_a_record_that_stays_contended_is_left_for_the_next_stop(on, workspace) -> None:
    _seed(_call("2027-01-01T10:00:00Z"))

    class Contended(FakeState):
        def _call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
            if action in {"state.create", "state.transition"}:
                return {"status": "conflict", "reason_codes": ["REVISION_CONFLICT"]}
            return super()._call(action, request)

    state = Contended()
    assert _record(workspace, state) == "conflict"
    assert state.calls.count("state.create") == counts.ATTEMPTS
    state.calls.clear()
    assert _record(workspace, state) == "conflict", "not remembered as off: it is tried again"
    assert state.calls


@pytest.mark.parametrize("kind", ["not-admitted", "down", "no-client"])
def test_a_state_that_refuses_or_cannot_be_reached_is_silent_and_not_asked_again_today(
    on, workspace, capsys, kind
) -> None:
    _seed(_call("2027-01-01T10:00:00Z"))
    state: FakeState = Refusing() if kind == "not-admitted" else FakeState()
    state.down = kind == "down"
    made: list[int] = []

    def factory() -> Any:
        made.append(1)
        if kind == "no-client":
            raise backend.StateUnavailable("l9-state client not installed")
        return backend.CtoStateStore(state)

    payload = {"cwd": str(workspace), "session_id": SESSION}
    first = counts.record(payload, store_factory=factory, now=NOON)
    assert first.startswith("off:")
    assert ("SCHEMA_NOT_ADMITTED" in first) == (kind == "not-admitted")
    _log(_call("2027-01-01T11:00:00Z"))
    state.down = False
    state.calls.clear()
    again = counts.record(payload, store_factory=factory, now=NOON.replace(hour=23))
    assert again.startswith("off:") and made == [1] and state.calls == []
    assert capsys.readouterr() == ("", "")
    if kind != "not-admitted":
        tomorrow = datetime(2027, 1, 2, 0, 5, tzinfo=UTC)
        assert counts.record(payload, store_factory=factory, now=tomorrow) == (
            "written" if kind == "down" else first
        )


def test_a_slow_state_ends_inside_the_budget_and_is_not_asked_again_today(on, workspace) -> None:
    _seed(_call("2027-01-01T10:00:00Z"))
    release, made = threading.Event(), []

    def factory() -> Any:
        made.append(1)
        release.wait(10)
        raise backend.StateUnavailable("too late")

    payload = {"cwd": str(workspace)}
    started = datetime.now(tz=UTC)
    assert counts.record(payload, store_factory=factory, now=NOON, budget=0.2) == "slow"
    assert (datetime.now(tz=UTC) - started).total_seconds() < 3
    assert counts.record(payload, store_factory=factory, now=NOON, budget=0.2) == "off:slow"
    release.set()
    assert made == [1]


def test_a_subagent_a_worker_and_a_directory_with_no_origin_write_nothing(
    on, workspace, tmp_path, monkeypatch
) -> None:
    _seed(_call("2027-01-01T10:00:00Z"))
    state = FakeState()
    assert _record(workspace, state, agent_id="agent-1") == "exempt"
    bare = tmp_path / "no-repository"
    bare.mkdir()
    assert _record(bare, state) == "no-repository"
    monkeypatch.setenv("L9_PE_WORKER", "1")
    assert _record(workspace, state) == "exempt"
    assert state.calls == []


def test_a_full_record_and_a_foreign_record_are_not_written(on) -> None:
    slot = counts.slot_for_day([], [])
    state = FakeState()
    store = backend.CtoStateStore(state)
    full = {
        "kind": counts.RECORD_KIND,
        "grants_permission": False,
        "repository": REPO,
        "day": DAY,
        "slots": {f"{n:032x}": slot for n in range(counts.MAX_SLOTS)},
    }
    state._commit((counts.scope(REPO), counts.object_id(DAY)), full)
    assert counts.write_day(store, REPO, DAY, "ef" * 16, slot) == "refused:record-full"
    assert counts.write_day(store, REPO, DAY, f"{0:032x}", slot) == "written"
    state._commit((counts.scope(REPO), counts.object_id(BEFORE)), {"kind": "cto.session"})
    assert counts.write_day(store, REPO, BEFORE, "ef" * 16, slot).startswith("refused:not-a")
    assert _day(state, BEFORE) == {"kind": "cto.session"}


# --------------------------------------------------------------------------- the schema


def test_the_schema_is_one_state_can_admit_and_a_written_record_validates(on, workspace) -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["properties"]["grants_permission"] == {"const": False}
    assert backend.schema_digest(counts.KIND)
    _seed(
        _call("2027-01-01T10:00:00Z"),
        _deny("2027-01-01T10:01:00Z"),
        _deny("2027-01-01T10:02:00Z", obligation="reuse_discovery", decision="satisfied"),
        _row("2027-01-01T10:03:00Z", event="router_outcome", status="routed"),
    )
    _timings(
        {
            "kind": "end",
            "ts": "2027-01-01T10:00:00.000Z",
            "hook": "capability_utilization_stop.py",
            "elapsed_ms": 320,
        }
    )
    state = FakeState()
    assert _record(workspace, state) == "written"
    record = _day(state)
    validator = jsonschema.Draft202012Validator(SCHEMA)
    assert list(validator.iter_errors(record)) == []
    slot = next(iter(record["slots"].values()))
    assert slot["hook_latency"]["capability_utilization_stop.py"]["lt_500ms"] == 1
    assert slot["enforcement"]["reuse_discovery"]["satisfied"] == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda r, s: r.update(session_id=SESSION),
        lambda r, s: s.update(workspace="/srv/x"),
        lambda r, s: s["capabilities"]["vault"].update(subject="GITHUB_TOKEN"),
        lambda r, s: s["enforcement"]["credential_request"].update({"credential:X": 1}),
        lambda r, s: s["router_outcomes"].update(prompt=1),
        lambda r, s: s["capabilities"]["vault"].update(invoked=counts.MAX_COUNT + 1),
        lambda r, s: s["capabilities"]["vault"].update(invoked=-1),
        lambda r, s: r["slots"].update({SESSION: s}),
        lambda r, s: r["slots"].update({f"{n:032x}": s for n in range(counts.MAX_SLOTS + 1)}),
        lambda r, s: r.update(day="2027-01-01T10:00:00Z"),
        lambda r, s: r.update(grants_permission=True),
    ],
)
def test_the_schema_refuses_identifiers_unbounded_numbers_and_too_many_slots(change) -> None:
    slot = counts.slot_for_day([], [], declared_skills=3)
    record = {
        "kind": counts.RECORD_KIND,
        "grants_permission": False,
        "repository": REPO,
        "day": DAY,
        "slots": {"ab" * 16: slot},
    }
    validator = jsonschema.Draft202012Validator(SCHEMA)
    assert list(validator.iter_errors(record)) == []
    change(record, slot)
    assert list(validator.iter_errors(record)) != []


def test_a_count_past_the_schemas_bound_is_held_at_the_bound() -> None:
    usage = [_row("2027-01-01T10:00:00Z", event="router_outcome", status="routed")]
    built = counts._report().build(usage, [])
    built["router_outcomes"]["routed"] = counts.MAX_COUNT + 5
    assert counts._named(built["router_outcomes"], counts.ROUTER_OUTCOMES)["routed"] == (
        counts.MAX_COUNT
    )


# --------------------------------------------------------------------------- the Stop hook


def _hook_main() -> Any:
    spec = importlib.util.spec_from_file_location("capability_utilization_stop_under_test", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


def _stop(tmp_path: Path, workspace: Path, monkeypatch, capsys, name: str) -> tuple[str, str]:
    home = tmp_path / name
    monkeypatch.setenv("HOME", str(home))
    transcript = home / "transcript.jsonl"
    transcript.parent.mkdir(parents=True, exist_ok=True)
    text = {"type": "text", "text": "Please provide the SONAR_TOKEN so I can continue."}
    lines = [
        {"type": "user", "sessionId": SESSION, "message": {"content": "go"}},
        {"type": "assistant", "sessionId": SESSION, "message": {"content": [text]}},
    ]
    transcript.write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
    payload = {
        "hook_event_name": "Stop",
        "session_id": SESSION,
        "transcript_path": str(transcript),
        "cwd": str(workspace),
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert _hook_main()() == 0
    captured = capsys.readouterr()
    return captured.out, captured.err


def test_the_stop_hooks_output_is_the_same_bytes_with_the_writer_on_and_off(
    tmp_path, workspace, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ce, "inventory", lambda root=None: (frozenset({"SONAR_TOKEN"}), {}))
    state = FakeState()
    monkeypatch.setattr(counts, "_live_store", lambda: backend.CtoStateStore(state))
    off = _stop(tmp_path, workspace, monkeypatch, capsys, "home-off")
    assert state.calls == []
    monkeypatch.setattr(counts, "ENABLED", True)
    monkeypatch.setitem(backend.SCHEMAS, counts.KIND, counts.SCHEMA_REF)
    # A key and its log are there already, so this stop counts its own block and writes it.
    monkeypatch.setenv("HOME", str(tmp_path / "home-on"))
    assert counts.writer_key() is not None
    written = _stop(tmp_path, workspace, monkeypatch, capsys, "home-on")
    assert state.calls == ["state.get", "state.create"]
    assert off == written
    assert json.loads(off[0])["decision"] == "block" and off[1] == ""


def test_the_stop_hook_writes_counts_when_on_and_says_one_line_when_state_is_slow(
    tmp_path, workspace, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ce, "inventory", lambda root=None: (frozenset({"SONAR_TOKEN"}), {}))
    monkeypatch.setattr(counts, "ENABLED", True)
    monkeypatch.setitem(backend.SCHEMAS, counts.KIND, counts.SCHEMA_REF)
    state = FakeState()
    monkeypatch.setattr(counts, "_live_store", lambda: backend.CtoStateStore(state))
    monkeypatch.setenv("HOME", str(tmp_path / "home-live"))
    assert counts.writer_key() is not None
    out, err = _stop(tmp_path, workspace, monkeypatch, capsys, "home-live")
    assert json.loads(out)["decision"] == "block" and err == ""
    assert state.calls[:2] == ["state.get", "state.create"]
    today = datetime.now(tz=UTC).strftime("%Y-%m-%d")
    slots = state.records[(counts.scope(REPO), counts.object_id(today))]["payload"]["slots"]
    blocked = next(iter(slots.values()))["enforcement"]["credential_request"]["blocked"]
    assert blocked == 1

    exits: list[int] = []
    monkeypatch.setattr(counts, "record", lambda payload: "slow")
    monkeypatch.setattr("os._exit", lambda code: exits.append(code))
    out, err = _stop(tmp_path, workspace, monkeypatch, capsys, "home-slow")
    assert json.loads(out)["decision"] == "block"
    assert err.count("\n") == 1 and err.startswith("capability counts: not written")
    assert exits == [0]
