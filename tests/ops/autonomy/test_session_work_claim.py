"""WORK-CLAIM: one session at a time carries a campaign's lane on.

A session bound to a campaign and a lane holds State's claim on ``work.<lane>``, and every write
there carries the claim's fence. Each test is a way two sessions, or two containers of one
session, meet on a lane. The clock is the test's own, so an hour passes at once.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_state_backend as backend  # noqa: E402
import session_continuation  # noqa: E402
import session_state  # noqa: E402
import session_state_fakes  # noqa: E402

SCHEMA = json.loads(
    (REPO_ROOT / "governance/cto-mode/state/schemas/session-aggregate.schema.json").read_text()
)
CAMPAIGN = "CLAIM-EXAMPLE-01"
LANE = "L1"
BRIEF = f"Campaign: {CAMPAIGN}\nLane: {LANE}\n\nRealize the product."
SCOPE = backend.campaign_scope(CAMPAIGN)
WORK = (SCOPE, "work.L1")
MINUTE = 60


class Clock(datetime):
    """``datetime`` with a ``now`` that a test moves."""

    offset = timedelta()

    @classmethod
    def now(cls, tz: Any = None) -> Any:
        return datetime.now(tz=tz) + cls.offset


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> type[Clock]:
    monkeypatch.setattr(Clock, "offset", timedelta())
    monkeypatch.setattr(session_state, "datetime", Clock)
    monkeypatch.setattr(session_state_fakes, "datetime", Clock)
    return Clock


@pytest.fixture
def state(clock: type[Clock]) -> Any:
    made = session_state_fakes.FakeState()
    made._commit(
        (SCOPE, "campaign"),
        {
            "kind": "cto.campaign",
            "grants_permission": False,
            "campaign": CAMPAIGN,
            "campaign_record": {"cto_session": "session_owner", "repos": [], "pool": []},
            "decisions_record": {"decisions": []},
        },
    )
    return made


@pytest.fixture
def homes(tmp_path: Path) -> Any:
    """Each session's environment: its own container, whose markers are its own."""

    def of(session: str) -> dict[str, str]:
        return {
            "L9_SESSION_STATE": "1",
            "CLAUDECODE": "1",
            "CLAUDE_CODE_ENTRYPOINT": "cli",
            "HOME": str(tmp_path / session),
        }

    return of


class Sessions:
    """Hooks and commands of several sessions against one State."""

    def __init__(self, state: Any, homes: Any) -> None:
        self.state, self.env = state, homes

    def hook(self, session: str, name: str, **extra: Any) -> str:
        env = self.env(session)
        event = {"session_id": session, "hook_event_name": name, "cwd": env["HOME"], **extra}
        return str(session_state.handle(event, env=env, port_factory=lambda _t: self.state) or "")

    def prompt(self, session: str, text: str = "continue") -> str:
        return self.hook(session, "UserPromptSubmit", prompt=text)

    def stop(self, session: str, said: str = "Working.") -> str:
        return self.hook(session, "Stop", last_assistant_message=said)

    def bash(self, session: str) -> str:
        call = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
        return self.hook(session, "PostToolUse", **call)

    def cli(self, session: str, *argv: str) -> int:
        return session_state.main(
            [*argv, "--session", session],
            env=self.env(session),
            port_factory=lambda _t: self.state,
        )

    def replace_container(self, session: str) -> None:
        for marker in (Path(self.env(session)["HOME"]) / session_state.MARKER_REL).glob("*.json"):
            marker.unlink()

    def claim(self, session: str) -> dict[str, Any]:
        held = session_state.read_marker(session, self.env(session)).get(session_state.CLAIM_KEY)
        return held or {}

    def work(self, key: tuple[str, str] = WORK) -> dict[str, Any]:
        payload = self.state.records[key]["payload"]
        jsonschema.validate(payload, SCHEMA)
        return payload

    def kept(self, session: str) -> dict[str, Any]:
        """The session's own binding record in State, which keeps its claim."""
        return self.work((session_state.scope(session), session_state.BINDING_OBJECT))


@pytest.fixture
def run(state: Any, homes: Any) -> Sessions:
    return Sessions(state, homes)


def pass_time(clock: type[Clock], minutes: float) -> None:
    clock.offset += timedelta(minutes=minutes)


# --------------------------------------------------------------------------- one at a time


@pytest.mark.parametrize("record_exists", [False, True])
def test_two_sessions_claim_at_once_and_one_wins(run: Sessions, record_exists: bool) -> None:
    if record_exists:
        run.prompt("s0", BRIEF)
        run.hook("s0", "SessionEnd", reason="other")
    ready, said = threading.Barrier(2), {}

    def join(session: str) -> None:
        ready.wait()
        said[session] = run.prompt(session, BRIEF)

    threads = [threading.Thread(target=join, args=(s,)) for s in ("s1", "s2")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    (loser,) = [s for s, text in said.items() if "SUPERSEDED" in text]
    (winner,) = {"s1", "s2"} - {loser}
    assert "participation recorded" in said[winner]
    assert run.work()["session"] == winner
    assert run.claim(winner) and not run.claim(loser)


def test_a_write_with_a_stale_fence_is_refused(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    stale = run.claim("s1")
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    assert run.claim("s2")["fencing_token"] > stale["fencing_token"]
    store = backend.CtoStateStore(run.state)
    before = run.work()
    for claim, why in ((stale, "CLAIM_STALE_FENCE"), (None, "CLAIM_REQUIRED")):
        outcome = store.put(
            *WORK, "session", {**before, "next_action": "stale"}, label="x", claim=claim
        )
        assert (outcome.status, outcome.reason_codes) == ("conflict", (why,))
    assert run.work() == before


def test_the_second_session_is_told_who_and_until_when_and_works_on(run: Sessions, capsys) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--next", "the first one's step")
    held = run.work()
    out = run.prompt("s2", BRIEF)
    assert "next: the first one's step" in out, "it may read"
    assert f"SUPERSEDED (session s1 holds {CAMPAIGN}/work.L1 until" in out
    assert run.claim("s1")["expires_at"] in out
    capsys.readouterr()
    assert run.cli("s2", "note", "--next", "my own step") == 1, "the caller must know"
    (told,) = capsys.readouterr().err.splitlines()
    assert "session s1 holds" in told and "restart this session to claim" in told
    assert run.state.session("s2")["next_action"] == "my own step", "its own record is written"
    assert run.cli("s2", "bind", "--campaign", CAMPAIGN, "--lane", LANE) == 0
    assert "session s1 holds" in capsys.readouterr().out, "bind takes no live claim"
    assert run.cli("s2", "ready") == 1
    assert json.loads(capsys.readouterr().out)["state"] == "SUPERSEDED"
    run.stop("s2")
    run.hook("s2", "SessionEnd", reason="other")
    assert run.work() == held


def test_an_unfenced_writer_of_an_earlier_release_is_refused_by_state(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    held = run.work()
    with pytest.raises(session_state.ContinuityRefused):
        session_state.checkpoint(
            backend.CtoStateStore(run.state),
            {"campaign": CAMPAIGN, "lane": LANE},
            {**held, "session": "old"},
            label="work.Stop",
        )
    assert run.work() == held


# --------------------------------------------------------------------------- renewal


def test_a_claim_is_renewed_when_half_the_hour_is_used_and_costs_nothing_before(
    run: Sessions, clock: type[Clock]
) -> None:
    run.prompt("s1", BRIEF)
    run.stop("s1")
    first = run.claim("s1")
    for wake in (run.stop, run.prompt):
        run.state.calls.clear()
        wake("s1")
        assert "state.claim" not in run.state.calls and "state.renew" not in run.state.calls
        assert len(run.state.calls) <= 2, "the session's own record only"
    pass_time(clock, 35)
    run.state.calls.clear()
    run.stop("s1")
    assert run.state.calls.count("state.renew") == 1 and len(run.state.calls) == 5
    second = run.claim("s1")
    assert second["claim_id"] == first["claim_id"]
    assert second["expires_at"] > first["expires_at"]
    assert run.kept("s1")["holds"][0]["expires_at"] == second["expires_at"]
    pass_time(clock, 35)
    run.prompt("s1")
    assert run.claim("s1")["expires_at"] > second["expires_at"], "a wake-up renews it too"
    run.cli("s1", "note", "--next", "still mine")
    assert run.work()["next_action"] == "still mine"


def test_a_note_does_not_renew(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    until = run.claim("s1")["expires_at"]
    pass_time(clock, 40)
    run.cli("s1", "note", "--next", "x")
    assert run.claim("s1")["expires_at"] == until


def test_a_turn_longer_than_the_claim_keeps_its_lane(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    first = run.claim("s1")
    run.state.calls.clear()
    pass_time(clock, 25)
    assert run.bash("s1") == "" and run.state.calls == [], "before half the hour: no State call"
    for _ in range(5):
        pass_time(clock, 25)
        session_state.write_marker("s1", run.env("s1"), **{session_state.RENEW_TRIED_KEY: None})
        assert run.bash("s1") == ""
    assert run.state.calls.count("state.renew") >= 2 and "state.claim" not in run.state.calls
    assert run.claim("s1")["claim_id"] == first["claim_id"]
    assert run.kept("s1")["holds"][0]["expires_at"] == run.claim("s1")["expires_at"]
    assert "SUPERSEDED" in run.prompt("s2", BRIEF)


def test_a_slow_state_delays_a_bash_call_by_a_fixed_limit_and_once(
    run: Sessions, clock: type[Clock], monkeypatch: pytest.MonkeyPatch
) -> None:
    run.prompt("s1", BRIEF)
    pass_time(clock, 40)
    real, asked = run.state.call, threading.Event()

    def slow(action: str, request: dict[str, Any]) -> dict[str, Any]:
        asked.wait(5)
        return real(action, request)

    run.state.call = slow
    monkeypatch.setattr(session_state, "RENEW_LIMIT_SECONDS", 0.2)
    started = time.monotonic()
    assert "claim not renewed (no answer within 0.2s)" in run.bash("s1")
    assert run.bash("s1") == "", "the next call does not try again"
    assert time.monotonic() - started < 3
    asked.set()


def test_a_failed_renewal_is_said_and_not_repeated_by_every_call(
    run: Sessions, clock: type[Clock]
) -> None:
    run.prompt("s1", BRIEF)
    until = run.claim("s1")["expires_at"]
    pass_time(clock, 40)
    run.state.down = True
    out = run.bash("s1")
    assert out.startswith("L9 session state: claim not renewed") and len(out.splitlines()) == 1
    assert run.bash("s1") == ""
    assert run.claim("s1")["expires_at"] == until


def _faulty(state: Any, action: str) -> Any:
    """State answers ``action`` with a fault of its own database (``StateProblem``)."""
    real = state.call

    def call(asked: str, request: dict[str, Any]) -> dict[str, Any]:
        if asked != action:
            return real(asked, request)
        state.calls.append(asked)
        code = "STORE_UNAVAILABLE"
        return {"status": "failed", "code": code, "reason_codes": [code]}

    state.call = call
    return real


@pytest.mark.parametrize("wake", ["bash", "stop", "prompt"])
def test_a_fault_of_states_database_loses_no_claim(
    run: Sessions, clock: type[Clock], wake: str
) -> None:
    run.prompt("s1", BRIEF)
    run.stop("s1")
    first = run.claim("s1")
    pass_time(clock, 40)
    real = _faulty(run.state, "state.renew")
    out = getattr(run, wake)("s1")
    assert "not renewed" in out and f"stays this session's until {first['expires_at']}" in out
    assert "lapsed" not in out and "another session" not in out
    assert run.claim("s1") == first
    run.state.calls.clear()
    assert run.bash("s1") == "" and run.state.calls == [], "ten minutes pass before another try"
    run.state.call = real
    assert run.cli("s1", "note", "--next", "written with the same fence") == 0
    assert run.claim("s1") == first
    assert run.work()["next_action"] == "written with the same fence"


def test_a_release_state_refuses_is_said(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    until = run.claim("s1")["expires_at"]
    _faulty(run.state, "state.release")
    out = run.hook("s1", "SessionEnd", reason="other")
    (line,) = [line for line in out.splitlines() if "was not released" in line]
    assert "(STORE_UNAVAILABLE)" in line and f"it lapses at {until}" in line
    assert WORK in run.state.claims


@pytest.mark.parametrize("known", [True, False], ids=["it knows the lapse", "state says so"])
def test_a_bash_call_takes_back_no_lane(run: Sessions, clock: type[Clock], known: bool) -> None:
    run.prompt("s1", BRIEF)
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    held = run.work()
    if not known:
        claim = {**run.claim("s1"), "expires_at": run.claim("s2")["expires_at"]}
        claim["recovered"] = True
        session_state.write_marker("s1", run.env("s1"), **{session_state.CLAIM_KEY: claim})
    out = run.bash("s1")
    assert "REFUSED" in out and "lapsed or went to another session" in out
    assert len(out.splitlines()) == 1 and run.bash("s1") == ""
    assert run.work() == held and not run.claim("s1")
    out = run.stop("s1", "The long turn ends.")
    assert "session s2 holds" in out, "the turn's end says who has it"
    assert run.state.session("s1")["next_action"] == "[auto] last said: The long turn ends."
    assert run.work() == held


def test_a_push_under_a_lapsed_claim_waits_for_the_turns_end(
    run: Sessions, clock: type[Clock], monkeypatch: pytest.MonkeyPatch
) -> None:
    run.prompt("s1", BRIEF)
    push = {
        "kind": "git-push",
        "repository": "Quantum-L9/Example",
        "branch": "agent/x",
        "head_sha": "a" * 40,
        "base": "",
        "pr": None,
        "exit_status": 0,
        "at": "2027-01-01T00:00:00Z",
    }
    monkeypatch.setattr(session_state, "observe_push", lambda _event: push)
    pass_time(clock, 61)
    assert "REFUSED" in run.bash("s1")
    assert run.state.session("s1")["pushes"] == [push] and run.work()["pushes"] == []
    run.stop("s1")
    assert run.work()["pushes"] == [push]


def test_a_replaced_container_goes_on_when_a_renewal_could_not_be_noted(
    run: Sessions, clock: type[Clock]
) -> None:
    run.prompt("s1", BRIEF)
    pass_time(clock, 50)
    store = backend.CtoStateStore(run.state)
    assert store.renew(*WORK, run.claim("s1")).committed
    pass_time(clock, 20)
    run.replace_container("s1")
    assert "participation recorded" in run.hook("s1", "SessionStart", source="resume")
    assert run.claim("s1")


def test_a_replaced_container_renews_its_claim_and_writes(
    run: Sessions, clock: type[Clock]
) -> None:
    run.prompt("s1", BRIEF)
    first = run.claim("s1")
    run.replace_container("s1")
    pass_time(clock, 10)
    out = run.hook("s1", "SessionStart", source="resume")
    assert "recovered from State" in out and "participation recorded" in out
    again = run.claim("s1")
    assert (again["claim_id"], again["fencing_token"]) == (
        first["claim_id"],
        first["fencing_token"],
    )
    assert again["expires_at"] > first["expires_at"]
    assert run.cli("s1", "note", "--next", "go on") == 0
    assert run.work()["next_action"] == "go on"


# --------------------------------------------------------------------------- a lapse


@pytest.mark.parametrize("wake", ["prompt", "stop", "start"])
def test_a_lapsed_lane_goes_to_the_next_session_that_wakes(
    run: Sessions, clock: type[Clock], capsys, wake: str
) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--unfinished", "step two", "--next", "step one")
    assert "SUPERSEDED" in run.prompt("s2", BRIEF)
    pass_time(clock, 61)
    if wake == "stop":
        run.stop("s2")
        out = run.prompt("s2")
    else:
        out = run.prompt("s2") if wake == "prompt" else run.hook("s2", "SessionStart")
    assert "- step two" in out, "it is handed what it carries on"
    assert "SUPERSEDED" not in out
    held = run.work()
    assert (held["session"], held["unfinished_work"]) == ("s2", ["step two"])

    capsys.readouterr()
    assert run.cli("s1", "note", "--next", "mine") == 1
    assert "session s2 holds" in capsys.readouterr().err
    assert run.state.session("s1")["next_action"] == "mine"
    assert "session s2 holds" in run.prompt("s1")
    run.stop("s1", "Still here.")
    run.replace_container("s1")
    assert "session s2 holds" in run.hook("s1", "SessionStart")
    run.hook("s1", "SessionEnd", reason="other")
    assert run.work() == held


def test_the_first_session_takes_its_own_lapsed_lane_again(
    run: Sessions, clock: type[Clock]
) -> None:
    run.prompt("s1", BRIEF)
    first = run.claim("s1")
    pass_time(clock, 90)
    run.stop("s1", "A long turn ends.")
    assert run.claim("s1")["fencing_token"] > first["fencing_token"]
    assert run.work()["session"] == "s1"


@pytest.mark.parametrize("wake", ["prompt", "stop"])
@pytest.mark.parametrize("left, kept", [("step five", "step five"), ("none", "")])
def test_who_takes_a_lane_back_keeps_its_next_step(
    run: Sessions, clock: type[Clock], wake: str, left: str, kept: str
) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--next", "step two")
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    run.cli("s2", "note", "--next", left)
    run.hook("s2", "SessionEnd", reason="other")
    getattr(run, wake)("s1")
    assert (run.work()["session"], run.work()["next_action"]) == ("s1", kept)
    assert run.cli("s1", "note", "--next", "a new one") == 0
    assert run.work()["next_action"] == "a new one", "stated after the claim"


@pytest.mark.parametrize("container", ["the same", "replaced"])
def test_finished_work_stays_finished_and_unwritten_work_arrives(
    run: Sessions, clock: type[Clock], container: str
) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--unfinished", "write the test", "--unfinished", "ask for review")
    run.cli("s1", "note", "--blocker", "C2 disk; owner infra")
    run.stop("s1")
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    run.cli("s2", "note", "--done", "write the test", "--done", "C2 disk; owner infra")
    run.cli("s2", "note", "--unfinished", "from the second")
    assert run.cli("s1", "note", "--unfinished", "never reached the lane") == 1
    run.hook("s2", "SessionEnd", reason="other")
    if container == "replaced":
        run.replace_container("s1")
        run.hook("s1", "SessionStart", source="resume")
    else:
        run.prompt("s1")
    held = run.work()
    assert held["session"] == "s1"
    assert held["unfinished_work"] == [
        "ask for review",
        "from the second",
        "never reached the lane",
    ]
    assert held["blockers"] == []


def test_an_unknown_list_loses_no_entry(run: Sessions, clock: type[Clock]) -> None:
    """The list could not be kept before the container went away: added again, never lost."""
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--unfinished", "write the test")
    key = (session_state.scope("s1"), session_state.BINDING_OBJECT)
    record = run.state.records[key]["payload"]
    kept = [h for h in record["holds"] if "wrote" not in h]
    assert len(kept) < len(record["holds"])
    store = backend.CtoStateStore(run.state)
    assert store.put(*key, "session", {**record, "holds": kept}, label="x").committed
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    run.hook("s2", "SessionEnd", reason="other")
    run.replace_container("s1")
    run.hook("s1", "SessionStart", source="resume")
    assert run.work()["unfinished_work"] == ["write the test"]


def test_the_list_waits_when_the_hook_has_little_time(
    run: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--unfinished", "one")
    before = run.kept("s1")["holds"]
    run.state.calls.clear()
    monkeypatch.setattr(session_state, "CLAIM_ROOM_SECONDS", 60.0)
    run.stop("s1", "BLOCKER: the disk is full")
    assert run.work()["blockers"] == ["[auto] the disk is full"], "the lane itself is written"
    assert run.kept("s1")["holds"] == before
    monkeypatch.setattr(session_state, "CLAIM_ROOM_SECONDS", 2.0)
    run.stop("s1", "BLOCKER: the disk is full")
    assert run.kept("s1")["holds"] != before, "the next hook keeps it"
    run.state.calls.clear()
    run.stop("s1", "BLOCKER: the disk is full")
    assert len(run.state.calls) <= 2, "and then an unchanged session costs nothing more"


@pytest.mark.parametrize("waits_for", ["its own lapsed claim", "another session's claim"])
def test_a_silent_state_is_waited_for_once_by_a_prompt(
    run: Sessions, clock: type[Clock], monkeypatch: pytest.MonkeyPatch, waits_for: str
) -> None:
    who = "s1" if waits_for.startswith("its own") else "s2"
    run.prompt("s1", BRIEF)
    if who == "s2":
        run.prompt("s2", BRIEF)
    else:
        pass_time(clock, 61)
    monkeypatch.setattr(session_state, "HYDRATION_BUDGET_SECONDS", 0.3)
    real, asked, over = run.state.call, [], threading.Event()

    def silent(action: str, _request: dict[str, Any]) -> dict[str, Any]:
        asked.append(action)
        over.wait(20)
        raise ConnectionError("the test is over")

    run.state.call = silent
    assert "DEGRADED" in run.prompt(who)
    started = time.monotonic()
    told = run.prompt(who)
    assert len(asked) == 1 and time.monotonic() - started < 0.2
    assert ("session s1 holds" in told) == (who == "s2"), "what is known is still said"
    over.set()
    run.state.call = real
    run.stop(who)
    assert bool(run.claim(who)) == (who == "s1"), "the turn's end asks as always"


def test_a_prompt_without_a_lane_waits_no_longer_than_before(
    run: Sessions, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_state, "HYDRATION_BUDGET_SECONDS", 0.3)
    over = threading.Event()
    run.state.call = lambda *_a: over.wait(20)
    started = time.monotonic()
    assert "within 0.3s" in run.prompt("s1", f"Campaign: {CAMPAIGN}\n\nRun it.")
    assert time.monotonic() - started < 2
    over.set()


def test_a_lane_whose_holder_is_not_on_record_is_not_taken(run: Sessions) -> None:
    """The holder's container went away between its claim and its first write."""
    run.prompt("s1", BRIEF)
    run.hook("s1", "SessionEnd", reason="other")
    assert backend.CtoStateStore(run.state).claim(*WORK).committed
    held = run.work()
    assert "another session (the last one to write it was s1) holds" in run.prompt("s2", BRIEF)
    assert run.work() == held


# --------------------------------------------------------------------------- the end


def test_a_session_end_releases_the_lane(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    assert "SUPERSEDED" in run.prompt("s2", BRIEF)
    run.hook("s1", "SessionEnd", reason="logout")
    assert WORK not in run.state.claims
    assert run.kept("s1")["holds"] == []
    assert run.work()["end_reason"] == "logout"
    assert "SUPERSEDED" not in run.prompt("s2"), "nobody waits for the hour"
    assert (run.work()["session"], run.work()["ended_at"]) == ("s2", None)


def test_moving_to_another_lane_releases_the_first(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    run.prompt("s1", BRIEF.replace(LANE, "L2"))
    assert WORK not in run.state.claims and (SCOPE, "work.L2") in run.state.claims
    assert run.kept("s1")["holds"][0]["claim"] == f"{CAMPAIGN}/work.L2"
    assert "participation recorded" in run.prompt("s2", BRIEF)


def test_a_handoff_gives_the_named_session_the_lane_without_waiting(run: Sessions, capsys) -> None:
    for session in ("s1", "s2", "s3"):
        run.prompt(session, BRIEF)
    run.cli("s1", "note", "--unfinished", "step two", "--next", "step one")
    assert run.cli("s1", "handoff", "--to", "s2") == 0
    assert "handed to session s2" in capsys.readouterr().out
    assert run.work()["end_reason"] == "handed to s2"
    assert WORK not in run.state.claims
    assert "to whom it was handed over" in run.prompt("s3"), "it is kept for the named one"
    run.stop("s1", "Handed over.")
    assert "session s2 holds" in run.prompt("s1")
    assert run.work()["session"] == "s1", "and the giver does not take it back"
    assert "- step two" in run.prompt("s2")
    held = run.work()
    assert (held["session"], held["end_reason"]) == ("s2", None)
    assert run.claim("s2")


def test_a_handoff_nobody_comes_for_lapses(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    run.cli("s1", "handoff", "--to", "nobody")
    assert "nobody" in run.prompt("s2", BRIEF)
    pass_time(clock, 61)
    run.prompt("s2")
    assert run.work()["session"] == "s2"


def test_only_the_holder_hands_a_lane_over(run: Sessions, capsys) -> None:
    run.prompt("s1", BRIEF)
    run.prompt("s2", BRIEF)
    held = run.work()
    assert run.cli("s2", "handoff", "--to", "s3") == 1
    assert run.cli("s1", "handoff", "--to", "s1") == 1
    assert run.work() == held and WORK in run.state.claims


# --------------------------------------------------------------------------- no lane


def test_a_session_without_a_lane_claims_nothing(run: Sessions) -> None:
    brief = f"Campaign: {CAMPAIGN}\n\nRun it."
    run.prompt("s1", brief)
    run.cli("s1", "note", "--next", "step one")
    run.stop("s1")
    assert run.prompt("s1") == ""
    run.prompt("s2", brief)
    run.cli("s2", "note", "--next", "the successor's step")
    assert run.cli("s1", "note", "--next", "mine") == 1, "the last writer has it, as before"
    run.hook("s2", "SessionEnd", reason="other")
    run.prompt("s3", "Fix the flaky test.")
    run.stop("s3")
    asked = {"state.claim", "state.renew", "state.release"}
    assert not run.state.claims and not asked & set(run.state.calls)
    assert run.work((SCOPE, "work"))["next_action"] == "the successor's step"
    assert run.kept("s1")["holds"] == []
    assert run.cli("s1", "handoff", "--to", "s2") == 1


# --------------------------------------------------------------------------- blockers


@pytest.mark.parametrize(
    "said, blocked",
    [
        ("Done so far.\nCTO-BLOCKER: no access to the host\nEnding.", ["no access to the host"]),
        ("- **BLOCKER:** the disk is full", ["the disk is full"]),
        (
            "I found two ways.\n\nWhich one do you want?",
            ["open question to the operator: Which one do you want?"],
        ),
        ("Want it?\nCTO-STATUS: idle", ["open question to the operator: Want it?"]),
        ("Why did it fail? The cache was stale. Fixed.", []),
        ("There is no BLOCKER: here", []),
        ("CTO-QUESTION: may I?", []),
        ("", []),
    ],
)
def test_what_a_last_message_waits_for(said: str, blocked: list[str]) -> None:
    assert session_continuation.said_blockers(said) == [f"[auto] {text}" for text in blocked]


def test_a_said_blocker_is_recorded_and_goes_with_the_next_turn(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    run.stop("s1", "CTO-BLOCKER: the schema owner is away")
    assert run.work()["blockers"] == ["[auto] the schema owner is away"]
    run.hook("s1", "SessionEnd", reason="other")
    assert run.work()["blockers"] == ["[auto] the schema owner is away"], "no turn came after it"
    run.hook("s1", "SessionStart")
    run.stop("s1", "It is back. Going on.")
    assert run.work()["blockers"] == []
    run.cli("s1", "note", "--blocker", "C2 disk; owner infra")
    run.stop("s1", "BLOCKER: something else")
    assert run.work()["blockers"] == ["C2 disk; owner infra"], "a stated one stands"


# --------------------------------------------------------------------------- unreachable


def test_state_that_does_not_answer_gives_no_claim_and_stops_nothing(
    run: Sessions, clock: type[Clock]
) -> None:
    real = run.state.call

    def no_claims(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action in {"state.claim", "state.operation.inspect"}:
            raise ConnectionError("down")
        return real(action, request)

    run.state.call = no_claims
    out = run.prompt("s1", BRIEF)
    (line,) = [line for line in out.splitlines() if "UNAVAILABLE" in line]
    assert "no claim on" in line and "its other work goes on" in line
    assert "HYDRATED" in out and not run.claim("s1")
    run.state.call = real
    run.stop("s1")
    assert run.claim("s1"), "the next turn's end asks again"

    pass_time(clock, 40)
    until = run.claim("s1")["expires_at"]
    run.state.down = True
    out = run.stop("s1", "More.")
    assert "HYDRATED" not in out and len(out.splitlines()) == 2
    assert run.claim("s1")["expires_at"] == until, "a renewal State did not answer is not assumed"


def test_no_claim_is_asked_for_when_the_hook_has_no_time_left(run: Sessions) -> None:
    run.prompt("s1", BRIEF)
    run.hook("s1", "SessionEnd", reason="other")
    event = {"session_id": "s2", "hook_event_name": "UserPromptSubmit", "prompt": BRIEF}
    out = session_state.handle(
        event, env=run.env("s2"), port_factory=lambda _t: run.state, budget=1.5
    )
    assert "no time was left" in str(out)
    assert WORK not in run.state.claims, "a claim nobody waited for would lock the lane"


#: A State call from a cloud session, and opening the port (measured 2026-12-25,
#: ``session_state.BUDGET_SECONDS``).
CALL_SECONDS, OPEN_SECONDS = 0.7, 2.5


def test_the_longest_stop_fits_its_budget_at_the_measured_call_time(
    run: Sessions, clock: type[Clock]
) -> None:
    """Another session worked there meanwhile: claimed, taken over, written and kept."""
    run.prompt("s1", BRIEF)
    run.cli("s1", "note", "--unfinished", "one")
    pass_time(clock, 61)
    run.prompt("s2", BRIEF)
    run.cli("s2", "note", "--unfinished", "two")
    pass_time(clock, 61)
    run.state.calls.clear()
    run.stop("s1", "BLOCKER: the disk is full")
    assert run.work()["session"] == "s1" and run.work()["unfinished_work"] == ["one", "two"]
    spent = OPEN_SECONDS + len(run.state.calls) * CALL_SECONDS
    assert spent < session_state.HYDRATION_BUDGET_SECONDS, len(run.state.calls)


def _stop_after_a_lapse(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    run.stop("s1")
    pass_time(clock, 61)
    run.state.calls.clear()


def test_a_stop_after_a_lapse_fits_its_budget_at_the_measured_call_time(
    run: Sessions, clock: type[Clock]
) -> None:
    _stop_after_a_lapse(run, clock)
    run.stop("s1")
    assert run.claim("s1")["fencing_token"] == 2
    assert len(run.state.calls) == 9
    spent = OPEN_SECONDS + len(run.state.calls) * CALL_SECONDS
    assert spent < session_state.HYDRATION_BUDGET_SECONDS


@pytest.mark.parametrize("answered", range(9))
def test_a_stop_after_a_lapse_ends_in_time_whichever_call_is_slow(
    run: Sessions, clock: type[Clock], monkeypatch: pytest.MonkeyPatch, answered: int
) -> None:
    """State answers ``answered`` calls and then hangs: the hook leaves at its budget."""
    _stop_after_a_lapse(run, clock)
    monkeypatch.setattr(session_state, "HYDRATION_BUDGET_SECONDS", 1.0)
    monkeypatch.setattr(session_state, "CLAIM_ROOM_SECONDS", 0.1)
    real, hangs, over = run.state.call, threading.Event(), threading.Event()

    def slow(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if len(run.state.calls) >= answered:
            hangs.set()
            over.wait(20)
            raise ConnectionError("the test is over")
        return real(action, request)

    run.state.call = slow
    started = time.monotonic()
    out = run.stop("s1")
    assert hangs.is_set() and time.monotonic() - started < 3
    assert "DEGRADED (State did not answer within 1s" in out
    over.set()


def test_every_hook_budget_is_inside_its_registration() -> None:
    settings = json.loads(
        (REPO_ROOT / "environment/agents/adapters/claude-code/settings.template.json").read_text()
    )

    def registered(event: str) -> int:
        return min(
            hook["timeout"]
            for group in settings["hooks"][event]
            for hook in group["hooks"]
            if "session_state" in hook["command"]
        )

    assert session_state.RENEW_LIMIT_SECONDS <= registered("PostToolUse") / 2
    assert session_state.CONTINUE_BUDGET_SECONDS < registered("UserPromptSubmit")
    assert session_state.COLD_START_BUDGET_SECONDS < registered("SessionStart")
    for event in ("Stop", "SessionEnd", "PostToolUse"):
        assert session_state.HYDRATION_BUDGET_SECONDS < registered(event)


def test_every_record_keeps_the_admitted_schema(run: Sessions, clock: type[Clock]) -> None:
    run.prompt("s1", BRIEF)
    run.prompt("s2", BRIEF)
    pass_time(clock, 61)
    run.prompt("s2")
    assert datetime.fromisoformat(run.claim("s2")["expires_at"]).tzinfo == UTC
    for (scope, object_id), record in run.state.records.items():
        if object_id != "campaign" or scope.startswith("l9.session/"):
            jsonschema.validate(record["payload"], SCHEMA)
