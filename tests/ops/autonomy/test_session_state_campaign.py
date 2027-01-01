"""L9-STATE-CAMPAIGN-CONTINUITY-01: a session participates in a campaign, whatever its mode.

Preserve the campaign, not the agent. Three gaps are closed in ``ops/autonomy/session_state.py``
and each is witnessed here against an in-process State with revision fencing:

1. binding: only an explicit ``Campaign:`` line of the launch prompt, or the ``bind`` command,
   binds a session, and only to a campaign State holds;
2. hydration: the campaign's State is in the text the hook hands the agent, not only read;
3. progression: notes, pushes and stops are written to the campaign's work record while the
   session runs, and a replacement session starts from it.

Every test fails on the tree before this lane: there the hook prints one session line and
never reads a campaign scope.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402
import session_state  # noqa: E402

SCHEMA_PATH = REPO_ROOT / "governance/cto-mode/state/schemas/session-aggregate.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text())
#: The digest l9-state's catalog admits for this consumer (l9-state .l9/deployment.yaml).
ADMITTED_SESSION_SCHEMA = "540c9133b38f79be35b1ddaf9cde5b43edf04a091218c599937ab252f8adad4a"
#: A hook line of a session in no campaign: one line, about the session record only.
_SESSION_ONLY = re.compile(r"L9 session state: l9\.session/sess-1/session rev \d+ updated")
A, B = "CAMPAIGN-A", "CAMPAIGN-B"
LANE = "L1"


class FakePort:
    """An in-process State: get / create / transition with revision fencing, and claims."""

    def __init__(self) -> None:
        self.records: dict[tuple[str, str], dict[str, Any]] = {}
        self.calls: list[tuple[str, str, str]] = []
        self.claims: dict[tuple[str, str], dict[str, Any]] = {}
        self.down: set[str] = set()

    def seed(self, scope: str, object_id: str, payload: dict[str, Any]) -> None:
        self.records[(scope, object_id)] = {
            "ref": self._ref(scope, object_id, 0),
            "payload": payload,
        }

    @staticmethod
    def _ref(scope: str, object_id: str, revision: int) -> dict[str, Any]:
        return {
            "scope_ref": scope,
            "object_id": object_id,
            "revision": revision,
            "state_digest": hashlib.sha256(f"{scope}/{object_id}/{revision}".encode()).hexdigest(),
        }

    def _claim(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        """claim / renew / release; a claim lasts until it is released."""
        key = (request["scope_ref"], request["object_id"])
        held = self.claims.get(key)
        if action == "state.claim":
            if held is not None:
                return {"status": "conflict", "reason_codes": ["CLAIM_ACTIVE"]}
            held = {"claim_id": f"claim-{len(self.calls)}", "fencing_token": len(self.calls)}
            self.claims[key] = held
        elif held is None or not self._fenced(held, request):
            return {"status": "conflict", "reason_codes": ["CLAIM_STALE_FENCE"]}
        if action == "state.release":
            del self.claims[key]
            return {"status": "released", **held}
        until = datetime.now(tz=UTC) + timedelta(seconds=request["ttl_seconds"])
        status = "claimed" if action == "state.claim" else "renewed"
        return {"status": status, **held, "expires_at": until.isoformat()}

    @staticmethod
    def _fenced(held: dict[str, Any], request: dict[str, Any]) -> bool:
        return all(request.get(k) == held[k] for k in ("claim_id", "fencing_token"))

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        scope, object_id = request["scope_ref"], request["object_id"]
        self.calls.append((action, scope, object_id))
        if any(scope.startswith(prefix) for prefix in self.down):
            raise ConnectionError("state unreachable")
        found = self.records.get((scope, object_id))
        if action == "state.get":
            if found is None:
                return {"status": "failed", "code": "OBJECT_NOT_FOUND"}
            return {"status": "found", "state_ref": found["ref"], "payload": found["payload"]}
        if action in {"state.claim", "state.renew", "state.release"}:
            return self._claim(action, request)
        if action == "state.create":
            assert found is None
            assert request["schema_ref"] == backend.SCHEMAS["session"]
            jsonschema.validate(request["payload"], SCHEMA)
            ref = self._ref(scope, object_id, 0)
        else:
            assert action == "state.transition", action
            assert found is not None
            if request["expected_revision"] != found["ref"]["revision"]:
                return {"status": "conflict", "reason_codes": ["REVISION_CONFLICT"]}
            held = self.claims.get((scope, object_id))
            if held is not None and not self._fenced(held, request):
                return {"status": "conflict", "reason_codes": ["CLAIM_REQUIRED"]}
            jsonschema.validate(request["payload"], SCHEMA)
            ref = self._ref(scope, object_id, found["ref"]["revision"] + 1)
        self.records[(scope, object_id)] = {"ref": ref, "payload": request["payload"]}
        return {"status": "committed", "state_ref": ref}

    def work(self, campaign: str, lane: str = LANE) -> dict[str, Any] | None:
        found = self.records.get(
            (backend.campaign_scope(campaign), session_state.work_object(lane))
        )
        return found["payload"] if found else None

    def touched(self, campaign: str) -> list[tuple[str, str, str]]:
        return [c for c in self.calls if c[1] == backend.campaign_scope(campaign)]


def _campaign(
    port: FakePort, campaign: str, *, closed: bool = False, pool: list | None = None
) -> None:
    record: dict[str, Any] = {
        "cto_session": "session_owner",
        "repos": ["Quantum-L9/Example"],
        "pool": pool or [],
    }
    if closed:
        record["closed"] = {"at": "2026-12-26T00:00:00Z"}
    port.seed(
        backend.campaign_scope(campaign),
        "campaign",
        {
            "kind": "cto.campaign",
            "grants_permission": False,
            "campaign": campaign,
            "campaign_record": record,
            "decisions_record": {"decisions": []},
        },
    )


@pytest.fixture
def port() -> FakePort:
    made = FakePort()
    _campaign(made, A)
    _campaign(made, B)
    return made


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    return {
        "L9_SESSION_STATE": "1",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "HOME": str(tmp_path / "home"),
    }


def _brief(campaign: str | None = A, lane: str | None = LANE) -> str:
    head = [f"Lane {lane}"] if lane else []
    head += [f"Campaign: {campaign}"] if campaign else []
    return "\n\n".join([*head, "Brief-Kind: builder", "OBJECTIVE", "Make the widget durable."])


def _run(
    port: FakePort, env: dict[str, str], name: str, session: str = "sess-1", **extra: Any
) -> str | None:
    event = {"session_id": session, "hook_event_name": name, "cwd": env["HOME"], **extra}
    return session_state.handle(event, env=env, port_factory=lambda _t: port)


def _cli(port: FakePort, env: dict[str, str], *argv: str, session: str = "sess-1") -> int:
    return session_state.main([*argv, "--session", session], env=env, port_factory=lambda _t: port)


# --------------------------------------------------------------------------- the contract


def test_the_admitted_session_schema_is_not_changed_by_this_lane() -> None:
    """The work record reuses the admitted aggregate: State's catalog pins these exact bytes."""
    assert hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest() == ADMITTED_SESSION_SCHEMA


# --------------------------------------------------------------------------- binding


@pytest.mark.parametrize(
    "prompt, binding, problem",
    [
        (_brief(), {"campaign": A, "lane": LANE}, None),
        (f"CTO ASSIGN {LANE}\n\nCampaign: {A}\n\nbody", {"campaign": A, "lane": LANE}, None),
        (f"Campaign: {A}\n\nContinue the work.", {"campaign": A, "lane": ""}, None),
        ("Fix the flaky test in the campaign module.", None, None),
        ("x\n" * 60 + f"Campaign: {A}", None, None),
        (_brief(campaign=None), None, "no campaign"),
        (f"Campaign: {A}\nCampaign: {B}", None, "more than one campaign"),
        ("Campaign: ../other", None, "not a campaign id"),
        (f"Campaign: {A}\nLane L1\nLane L2", None, "more than one lane"),
    ],
)
def test_only_an_explicit_statement_binds(
    prompt: str, binding: dict[str, str] | None, problem: str | None
) -> None:
    found, why = session_state.binding_of(prompt)
    assert found == binding
    assert (why is None) if problem is None else (problem in str(why))


def test_an_ordinary_session_is_bound_by_its_launch_and_handed_the_campaign(
    port: FakePort, env: dict[str, str]
) -> None:
    """No mode, no role record: the launch prompt names the campaign and the hook's own output
    carries that campaign's State, which is what reaches the agent's context."""
    port.seed(
        backend.campaign_scope(A),
        backend.lane_object(LANE),
        {
            "kind": "cto.lane",
            "campaign": A,
            "lane": LANE,
            "builder": {"agent": "claude", "session": "session_old"},
            "state": "working",
            "prs": [{"number": 7, "state": "open", "head": "abc"}],
            "blocker": {"what": "waiting on the schema owner", "owner": "session_owner"},
            "grants_permission": False,
        },
    )
    out = _run(port, env, "UserPromptSubmit", prompt=_brief())
    assert out is not None
    session_line, hydration = out.split("\n", 1)
    assert session_line.endswith("rev 0 created")
    assert hydration.startswith(f"L9 campaign continuity: HYDRATED campaign {A} lane {LANE}")
    assert "grants no permission" in hydration
    assert f"l9.cto.campaign/{A}/campaign rev 0" in hydration
    assert "waiting on the schema owner" in hydration and "#7 open" in hydration
    assert session_state.bound("sess-1", env)["campaign"] == A
    receipt = session_state.read_marker("sess-1", env)["hydration"]
    assert receipt["delivered"] == "UserPromptSubmit"
    assert receipt["refs"]["campaign"]["revision"] == 0
    assert port.work(A)["session"] == "sess-1", "participation is attributed in the campaign"


@pytest.mark.parametrize(
    "prompt, said",
    [
        (_brief(campaign="NO-SUCH-CAMPAIGN"), "REFUSED (State holds no campaign NO-SUCH-CAMPAIGN"),
        (
            _brief(campaign=None),
            "NOT BOUND by this prompt (the prompt names lane L1 and no campaign",
        ),
        (
            f"Campaign: {A}\nCampaign: {B}",
            "NOT BOUND by this prompt (the prompt names more than one",
        ),
    ],
)
def test_a_missing_unknown_or_ambiguous_binding_touches_no_campaign(
    port: FakePort, env: dict[str, str], prompt: str, said: str
) -> None:
    out = _run(port, env, "UserPromptSubmit", prompt=prompt)
    assert out is not None and said in out
    assert "HYDRATED" not in out
    assert session_state.bound("sess-1", env) is None
    assert not [c for c in port.calls if c[0] != "state.get" and c[1].startswith("l9.cto.")]
    assert port.work(A) is None and port.work(B) is None
    assert _SESSION_ONLY.fullmatch(str(_run(port, env, "Stop")))


def test_a_prompt_naming_another_campaign_does_not_move_the_session(
    port: FakePort, env: dict[str, str]
) -> None:
    _run(port, env, "UserPromptSubmit", prompt=_brief())
    before = len(port.touched(B))
    out = _run(port, env, "UserPromptSubmit", prompt=_brief(campaign=B))
    assert out is not None and f"CONFLICT: this session is bound to campaign {A}" in out
    assert "HYDRATED" not in out
    assert len(port.touched(B)) == before, "the other campaign is neither read nor written"
    assert session_state.bound("sess-1", env)["campaign"] == A
    assert _cli(port, env, "bind", "--campaign", B, "--lane", LANE, "--rebind") == 0
    assert session_state.bound("sess-1", env)["campaign"] == B


def test_an_independent_session_resumes_a_named_campaign_or_is_sent_to_registration(
    port: FakePort, env: dict[str, str], capsys: Any
) -> None:
    _run(port, env, "SessionStart")
    assert _cli(port, env, "bind", "--campaign", "NOT-REGISTERED") == 1
    refused = capsys.readouterr().err
    assert "State holds no campaign NOT-REGISTERED" in refused and "cto_campaign.py init" in refused
    assert not port.touched("NOT-REGISTERED")[1:], "one read, nothing created"
    assert _cli(port, env, "bind", "--campaign", A, "--lane", LANE) == 0
    printed = capsys.readouterr().out
    assert printed.startswith(f"L9 campaign continuity: HYDRATED campaign {A} lane {LANE}")
    assert "binding: explicit, the bind command" in printed
    assert _cli(port, env, "hydrate") == 0
    assert "HYDRATED" in capsys.readouterr().out
    assert _cli(port, env, "show") == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["campaign"]["campaign"] == A and shown["hydration"]["delivered"] == "command"


# --------------------------------------------------------------------------- progression


def test_progress_reaches_the_campaign_while_the_session_runs(
    port: FakePort, env: dict[str, str], capsys: Any
) -> None:
    """A note and a stop are checkpoints; the session ending is not the only one."""
    _run(port, env, "UserPromptSubmit", prompt=_brief())
    assert (
        _cli(port, env, "note", "--unfinished", "wire the reader", "--next", "write the test") == 0
    )
    assert f"{A}/work.{LANE} rev 1 checkpoint committed" in capsys.readouterr().out
    work = port.work(A)
    assert (
        work["unfinished_work"] == ["wire the reader"] and work["next_action"] == "write the test"
    )
    assert work.get("ended_at") is None, "written while the session is open"
    calls = len(port.touched(A))
    assert _SESSION_ONLY.fullmatch(str(_run(port, env, "Stop")))
    assert len(port.touched(A)) == calls, "nothing new to checkpoint costs no campaign call"
    port.records[(session_state.scope("sess-1"), "session")]["payload"]["owned_prs"] = [
        {"repo": "Quantum-L9/Example", "number": 9}
    ]
    out = _run(port, env, "Stop")
    assert out is not None and out.endswith(f"{A}/work.{LANE} rev 2 checkpoint committed")
    assert port.work(A)["owned_prs"] == [{"repo": "Quantum-L9/Example", "number": 9}]


def test_a_replacement_session_starts_from_the_committed_checkpoint(
    port: FakePort, env: dict[str, str], capsys: Any
) -> None:
    """The predecessor is interrupted (no SessionEnd). Its successor is handed the campaign's
    progression from State alone and continues it; nothing of the first transcript is read."""
    _run(port, env, "UserPromptSubmit", prompt=_brief(), session="child-1")
    _cli(
        port,
        env,
        "note",
        "--unfinished",
        "step two of three",
        "--next",
        "run the witness",
        "--decision",
        '"keep the schema" - no admission needed (source: operator brief, 2026-12-26)',
        session="child-1",
    )
    port.claims.clear()  # its hour is over
    capsys.readouterr()
    out = _run(port, env, "UserPromptSubmit", prompt=_brief(), session="child-2")
    assert out is not None
    assert "by session child-1" in out
    assert "next: run the witness" in out and "- step two of three" in out
    assert '"keep the schema"' in out
    assert f"work.{LANE} rev 1" in out, "the revision it resumed from is cited"
    assert port.work(A)["session"] == "child-2"
    assert port.work(A)["unfinished_work"] == ["step two of three"], "taking over loses nothing"
    assert (
        _cli(
            port, env, "note", "--done", "step two of three", "--next", "publish", session="child-2"
        )
        == 0
    )
    work = port.work(A)
    assert work["unfinished_work"] == [] and work["next_action"] == "publish"
    assert len(work["decisions"]) == 1
    first = port.records[(session_state.scope("child-1"), "session")]["payload"]
    assert first["unfinished_work"] == ["step two of three"], "each participant's own record stays"


def test_a_second_session_is_refused_a_live_lane_and_keeps_its_own_record(
    port: FakePort, env: dict[str, str]
) -> None:
    """The first session has not ended, handed over or lapsed: the second one may only read."""
    _run(port, env, "UserPromptSubmit", prompt=_brief(), session="child-1")
    _cli(port, env, "note", "--next", "run the witness", session="child-1")
    held = port.work(A)
    out = _run(port, env, "UserPromptSubmit", prompt=_brief(), session="child-2")
    assert out is not None and "next: run the witness" in out
    assert "SUPERSEDED (session child-1 holds" in out
    assert _cli(port, env, "note", "--next", "my own", session="child-2") == 1
    _run(port, env, "Stop", session="child-2")
    assert port.work(A) == held
    own = port.records[(session_state.scope("child-2"), "session")]["payload"]
    assert own["next_action"] == "my own"


def test_a_resumed_session_in_a_new_container_is_bound_again_from_its_launch_prompt(
    port: FakePort, env: dict[str, str], tmp_path: Path
) -> None:
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "user", "message": {"content": _brief()}}) + "\n")
    out = _run(port, env, "SessionStart", transcript_path=str(transcript))
    assert out is not None and f"HYDRATED campaign {A} lane {LANE}" in out
    assert session_state.bound("sess-1", env)["campaign"] == A


def test_concurrent_campaigns_in_one_repository_stay_apart(
    port: FakePort, env: dict[str, str], capsys: Any
) -> None:
    _run(port, env, "UserPromptSubmit", prompt=_brief(A), session="in-a")
    _run(port, env, "UserPromptSubmit", prompt=_brief(B), session="in-b")
    _cli(port, env, "note", "--next", "only for A", session="in-a")
    _cli(port, env, "note", "--next", "only for B", session="in-b")
    capsys.readouterr()
    assert (port.work(A)["session"], port.work(A)["next_action"]) == ("in-a", "only for A")
    assert (port.work(B)["session"], port.work(B)["next_action"]) == ("in-b", "only for B")
    out = _run(port, env, "SessionStart", session="in-b")
    assert out is not None and "only for B" in out and "only for A" not in out


def test_the_pool_assignment_is_reported_not_overridden(
    port: FakePort, env: dict[str, str]
) -> None:
    """The campaign's own pool says who holds the lane; the hook reads it and changes neither."""
    pool = [
        {"agent": "claude", "session": "session_child", "lane": LANE, "state": "working", "prs": []}
    ]
    _campaign(port, A, pool=pool)
    mine = {**env, "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_child"}
    assert "session session_child (this session)" in str(
        _run(port, mine, "UserPromptSubmit", prompt=_brief(), session="hook-1")
    )
    assert "session session_child (another session)" in str(
        _run(port, env, "UserPromptSubmit", prompt=_brief(), session="hook-2")
    )
    held = port.records[(backend.campaign_scope(A), "campaign")]
    assert held["ref"]["revision"] == 0 and held["payload"]["campaign_record"]["pool"] == pool


def test_a_closed_campaign_is_read_and_takes_no_checkpoint(
    port: FakePort, env: dict[str, str]
) -> None:
    _campaign(port, A, closed=True)
    out = _run(port, env, "UserPromptSubmit", prompt=_brief())
    assert out is not None and "campaign: closed" in out and "(closed)" in out
    assert port.work(A) is None


# --------------------------------------------------------------------------- degraded


def test_state_down_for_the_campaign_is_said_and_nothing_stands_in(
    port: FakePort, env: dict[str, str], capsys: Any
) -> None:
    port.down.add("l9.cto.campaign/")
    out = _run(port, env, "UserPromptSubmit", prompt=_brief())
    assert out is not None
    assert out.splitlines()[0].endswith("rev 0 created"), "the session record is still kept"
    assert "L9 campaign continuity: UNAVAILABLE (StateUnavailable" in out
    assert "no local file or Memory stands in for State" in out
    assert session_state.bound("sess-1", env) is None, "an unverified campaign is not a binding"
    port.down.clear()
    assert "HYDRATED" in str(_run(port, env, "UserPromptSubmit", prompt=_brief()))
    port.down.add("l9.cto.campaign/")
    assert _cli(port, env, "note", "--next", "x") == 1
    assert f"campaign {A} could not be read, so nothing was noted" in capsys.readouterr().err
    held = port.records[(session_state.scope("sess-1"), "session")]["payload"]
    assert "next_action" not in held
    assert port.work(A).get("next_action") is None, (
        "no checkpoint is claimed that State did not take"
    )


def test_a_slow_campaign_read_is_reported_within_the_budget(
    port: FakePort, env: dict[str, str]
) -> None:
    import time

    real = port.call

    def slow(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if request["scope_ref"].startswith("l9.cto.campaign/"):
            time.sleep(5)
        return real(action, request)

    port.call = slow  # type: ignore[method-assign]
    started = time.monotonic()
    out = session_state.handle(
        {"session_id": "sess-1", "hook_event_name": "UserPromptSubmit", "prompt": _brief()},
        env=env,
        port_factory=lambda _t: port,
        budget=0.5,
    )
    assert time.monotonic() - started < 3
    assert out is not None and out.splitlines()[0].endswith("rev 0 created")
    assert "L9 campaign continuity: DEGRADED (State did not answer within 0.5s" in out


def test_a_cold_start_that_could_not_ask_state_hydrates_on_the_next_tool_call(
    port: FakePort, env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Observed 2026-12-26 in a spawned session: the State client was still being installed
    at the first and only prompt. The stated campaign is remembered as stated, not as a
    binding, and the first tool call after State answers verifies it and delivers it."""
    port.down.add("l9.")
    out = _run(port, env, "UserPromptSubmit", prompt=_brief())
    assert out is not None and "L9 campaign continuity: UNAVAILABLE" in out
    assert f"session_state.py bind --campaign {A} --lane {LANE}" in out
    assert session_state.bound("sess-1", env) is None
    tool: dict[str, Any] = {"tool_input": {"command": "ls"}, "tool_response": {"exit_code": 0}}
    asked = len(port.calls)
    assert _run(port, env, "PostToolUse", **tool) is None, "not retried on every tool call"
    assert len(port.calls) == asked
    monkeypatch.setattr(session_state, "PENDING_RETRY_SECONDS", 0.0)
    assert "UNAVAILABLE" in str(_run(port, env, "PostToolUse", **tool))
    port.down.clear()
    out = _run(port, env, "PostToolUse", **tool)
    assert out is not None and f"HYDRATED campaign {A} lane {LANE}" in out
    assert session_state.bound("sess-1", env)["campaign"] == A
    assert session_state.read_marker("sess-1", env)["pending"] is None
    calls = len(port.calls)
    assert _run(port, env, "PostToolUse", **tool) is None
    assert len(port.calls) == calls, "once delivered, a tool call costs nothing again"


def test_a_container_without_the_state_client_is_told_how_to_get_one(
    port: FakePort, env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Observed in spawned sessions: no client, so nothing could hydrate and nothing said why."""
    port.down.add("l9.")
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "l9_state_absent_for_this_test")
    out = str(_run(port, env, "UserPromptSubmit", prompt=_brief()))
    assert "The State client is not installed in this container" in out
    assert 'make -C "$HOME/.cursor-governance" venv' in out
    assert "retried on the next tool call after the client" in out
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "json")
    out = str(_run(port, env, "UserPromptSubmit", prompt=_brief(), session="has-client"))
    assert "UNAVAILABLE" in out and "not installed" not in out


REMEDY = "The State client is not installed in this container"


@pytest.mark.parametrize(
    "module, error, told",
    [
        ("l9_state_absent_for_this_test", "l9-state client not installed (l9_state)", 1),
        ("l9_state_absent_for_this_test", "Gate identity not bound: K", 0),
        ("json", "l9-state client not installed (l9_state)", 0),
    ],
    ids=["no-client", "another-reason", "client-landed-since"],
)
@pytest.mark.parametrize("campaign", [None, A], ids=["ordinary", "campaign"])
def test_the_skipped_line_names_the_remedy_once_when_the_client_is_missing(
    env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    module: str,
    error: str,
    told: int,
    campaign: str | None,
) -> None:
    """#2487: an ordinary session was told that the client is missing, and not what to do."""
    monkeypatch.setattr(session_state, "CLIENT_MODULE", module)

    def factory(_tenant: str) -> Any:
        raise backend.StateUnavailable(error)

    prompt = _brief(campaign) if campaign else "Make the widget durable."
    event = {"session_id": "s", "hook_event_name": "UserPromptSubmit", "cwd": env["HOME"]}
    out = session_state.handle({**event, "prompt": prompt}, env=env, port_factory=factory)
    skipped, *rest = str(out).splitlines()
    assert skipped.startswith(f"L9 session state: skipped (StateUnavailable: {error})")
    assert bool(rest) == bool(campaign)
    if campaign and error.startswith("Gate"):
        return  # the campaign line asks only whether the client is there, as before
    assert str(out).count(REMEDY) == told
    assert skipped.count(REMEDY) == told
    if not told:
        assert skipped == f"L9 session state: skipped (StateUnavailable: {error})"


def test_with_the_client_present_no_remedy_is_named(
    port: FakePort, env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "json")
    for session, prompt in (("ordinary", "Make the widget durable."), ("bound", _brief())):
        out = str(_run(port, env, "UserPromptSubmit", session=session, prompt=prompt))
        assert out.startswith("L9 session state: l9.session/") and REMEDY not in out


def test_an_installed_client_is_used_on_the_very_next_tool_call(
    port: FakePort, env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Observed 2026-12-30 in a replaced container: the client was installed seconds after the
    prompt, and the calls that followed were still inside the wait meant for a silent State."""
    tool: dict[str, Any] = {"tool_input": {"command": "ls"}, "tool_response": {"exit_code": 0}}
    port.down.add("l9.")
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "l9_state_absent_for_this_test")
    _run(port, env, "UserPromptSubmit", prompt=_brief())
    asked = len(port.calls)
    assert _run(port, env, "PostToolUse", **tool) is None, "still no client: the wait applies"
    assert len(port.calls) == asked
    monkeypatch.setattr(session_state, "CLIENT_MODULE", "json")
    assert "UNAVAILABLE" in str(_run(port, env, "PostToolUse", **tool)), "asked at once"
    asked = len(port.calls)
    assert _run(port, env, "PostToolUse", **tool) is None, "a silent State is waited for again"
    assert len(port.calls) == asked
    port.down.clear()
    monkeypatch.setattr(session_state, "PENDING_RETRY_SECONDS", 0.0)
    out = str(_run(port, env, "PostToolUse", **tool))
    assert f"HYDRATED campaign {A} lane {LANE}" in out


def test_the_hook_hands_a_tool_call_hydration_to_the_agent_as_context(tmp_path: Path) -> None:
    """Plain output of a PostToolUse hook is not shown to the agent; additionalContext is."""
    hook = REPO_ROOT / "environment/agents/adapters/claude-code/hooks/session_state_hook.py"
    driver = (
        "import importlib.util, io, json, sys\n"
        f"sys.path.insert(0, {str(REPO_ROOT / 'ops' / 'autonomy')!r})\n"
        "import session_state\n"
        "session_state.handle = lambda event: sys.argv[1]\n"
        f"spec = importlib.util.spec_from_file_location('hook', {str(hook)!r})\n"
        "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)\n"
        "sys.stdin = io.StringIO(json.dumps({'hook_event_name': sys.argv[2]}))\n"
        "module.main()\n"
    )

    def printed(line: str, event: str) -> str:
        return subprocess.run(
            [sys.executable, "-c", driver, line, event],
            capture_output=True,
            text=True,
            check=True,
            env={"L9_SESSION_STATE": "1", "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
        ).stdout.strip()

    hydrated = "L9 session state: x\nL9 campaign continuity: HYDRATED campaign A from State"
    sent = json.loads(printed(hydrated, "PostToolUse"))["hookSpecificOutput"]
    assert sent == {"hookEventName": "PostToolUse", "additionalContext": hydrated}
    assert printed(hydrated, "UserPromptSubmit") == hydrated, "a prompt's plain output is shown"
    push = "L9 session state: x rev 3 recorded git-push abc"
    assert printed(push, "PostToolUse") == push


# --------------------------------------------------------------------------- unchanged


def test_a_session_in_no_campaign_behaves_as_before(port: FakePort, env: dict[str, str]) -> None:
    assert (
        _run(port, env, "SessionStart")
        == "L9 session state: l9.session/sess-1/session rev 0 created"
    )
    assert _run(port, env, "UserPromptSubmit", prompt="Fix the flaky test.") is not None
    assert _run(port, env, "UserPromptSubmit", prompt="And the other one.") is None
    assert _SESSION_ONLY.fullmatch(str(_run(port, env, "Stop")))
    assert not [c for c in port.calls if c[1].startswith("l9.cto.")]
    assert session_state.handle({"session_id": "s", "hook_event_name": "Stop"}, env={}) is None


def test_no_publication_or_gate_file_knows_about_campaign_continuity() -> None:
    """make pr stays independent of State: nothing on its path names this lane's code."""
    # The publication scripts are found by shape, not listed by name: a test that names one is
    # selected for every change to it (ops/scripts/select_pr_pytest_paths.py), and this guard
    # is about this lane's code, not about those scripts.
    gate_scripts = sorted((REPO_ROOT / "ops/scripts").glob("*gate*.sh"))
    assert len(gate_scripts) >= 2, gate_scripts
    paths = [
        REPO_ROOT / "Makefile",
        *gate_scripts,
        *(REPO_ROOT / "ops/make").glob("*.mk"),
        *(REPO_ROOT / "ops/autonomy").glob("*gate*.py"),
    ]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert "session_state" not in text and "campaign continuity" not in text, path
