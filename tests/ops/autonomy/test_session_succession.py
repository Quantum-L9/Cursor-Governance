"""An ordinary session leaves work a successor can find, and exactly one successor takes it.

L9-UNIVERSAL-AGENT-MEMORY-01 PR-3 and PR-4 (G8, G9, G11). In-process State only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_state_backend as backend  # noqa: E402
import session_continuation as continuation  # noqa: E402
import session_state  # noqa: E402
import session_succession as succession  # noqa: E402
from session_state_fakes import FakeState  # noqa: E402

SCHEMA = json.loads(
    (REPO_ROOT / "governance/cto-mode/state/schemas/session-aggregate.schema.json").read_text()
)
HOURS_AGO = (datetime.now(tz=UTC) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def state() -> FakeState:
    return FakeState()


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    return {
        "L9_SESSION_STATE": "1",
        "L9_CTO_STATE_BACKEND": "1",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "HOME": str(tmp_path / "home"),
    }


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


def _repo(root: Path, name: str) -> Path:
    path = root / name
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "t")
    _git(path, "commit", "-q", "--allow-empty", "-m", "a")
    _git(path, "remote", "add", "origin", f"https://github.com/Quantum-L9/{name}.git")
    return path


@pytest.fixture
def gate(tmp_path: Path) -> Path:
    return _repo(tmp_path / "ws", "Gate")


def _hook(state: FakeState, env: dict[str, str], session: str, name: str, cwd: Path, **more: Any):
    event = {"session_id": session, "hook_event_name": name, "cwd": str(cwd), **more}
    return session_state.handle(event, env=env, port_factory=lambda _t: state)


def _note(state: FakeState, env: dict[str, str], session: str, **said: Any) -> str:
    """What the agent states, through the one command that states it."""
    if (f"l9.session/{session}", "session") not in state.records:
        _hook(state, env, session, "SessionStart", Path(env["HOME"]).parent, source="resume")
    lines = session_state.note(session, env=env, port_factory=lambda _t: state, **said)
    return "\n".join(lines)


def _predecessor(
    state: FakeState, env: dict[str, str], cwd: Path, session: str = "aaaaaaaa-1", **request: Any
) -> None:
    """A session that did work, stated what is left, and has been quiet for three hours."""
    _hook(state, env, session, "UserPromptSubmit", cwd, prompt="Harden the Gate release path")
    said = request or {
        "next_action": "merge #178 once CI is green",
        "unfinished": ["deploy to C2"],
    }
    _note(state, env, session, **said)
    state.edit(session, updated_at=HOURS_AGO)


def _store(state: FakeState) -> backend.CtoStateStore:
    return backend.CtoStateStore(state)


def _resume(
    state: FakeState, env: dict[str, str], own: str, cwd: Path, match: str = "", take: bool = True
) -> tuple[int, str]:
    return succession.run(
        "resume",
        match,
        take,
        own=own,
        store=_store(state),
        env=env,
        cwd=str(cwd),
    )


# --------------------------------------------------------------------------- stated and derived


def test_a_note_states_blockers_and_holds_in_the_admitted_schema(state, env, gate) -> None:
    _note(
        state,
        env,
        "s1",
        next_action="open the PR",
        unfinished=["write the runbook", "tag the release"],
        blockers=["C2 disk is full; owner: infra"],
        holds=["Odoo rollout, until the founder decides"],
    )
    record = state.session("s1")
    jsonschema.validate(record, SCHEMA)
    assert record["blockers"] == ["C2 disk is full; owner: infra"]
    assert record["holds"] == ["Odoo rollout, until the founder decides"]
    _note(state, env, "s1", done=["write the runbook", "C2 disk is full; owner: infra"])
    record = state.session("s1")
    assert (record["unfinished_work"], record["blockers"]) == (["tag the release"], [])
    assert record["next_action"] == "open the PR", "what was not restated stands"
    assert len(record["holds"]) == 1


def test_a_stated_entry_replaces_the_derived_ones(state, env, gate) -> None:
    _note(state, env, "s1", next_action="x")
    state.edit("s1", unfinished_work=["[auto] finding 1: x", "[auto] finding 2: y"])
    _note(state, env, "s1", unfinished=["stated"])
    assert state.session("s1")["unfinished_work"] == ["stated"]


def test_a_campaign_session_leaves_its_facts_and_no_index(state, env, gate) -> None:
    """Its continuity is the campaign's work record (L9-STATE-CAMPAIGN-CONTINUITY-01): its
    successor is whoever is bound there, so it is never listed as an ordinary session. The
    marked facts are kept (CG-CAMPAIGN-BINDING-CLOSURE-01): most sessions note nothing."""
    prompt = "Campaign: SOME-CAMPAIGN\nHarden the Gate release path"
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt=prompt)
    binding = {"campaign": "SOME-CAMPAIGN", "lane": ""}
    session_state.write_marker("s1", env, **{session_state.BINDING_KEY: binding})
    _hook(state, env, "s1", "Stop", gate, last_assistant_message="Half done.")
    assert state.session("s1")["next_action"] == "[auto] last said: Half done."
    assert not [scope for scope, _ in state.records if "index" in scope]
    _predecessor(state, env, gate)
    code, text = _resume(state, env, "s1", gate)
    assert code == 4 and "SOME-CAMPAIGN" in text


def test_stop_derives_marked_entries_only_where_nothing_was_stated(state, env, gate) -> None:
    _note(state, env, "s1", next_action="open the PR")
    _git(gate, "checkout", "-q", "-b", "feat/x")
    _git(gate, "commit", "-q", "--allow-empty", "-m", "b")
    _git(gate, "remote", "set-url", "origin", str(gate.parent / "missing.git"))
    _hook(state, env, "s1", "Stop", gate, last_assistant_message="Tests pass.")
    record = state.session("s1")
    jsonschema.validate(record, SCHEMA)
    assert record["next_action"] == "open the PR"
    assert record["unfinished_work"][0].startswith("[auto] push feat/x in Gate")
    _note(state, env, "s1", unfinished=["tag"])
    _hook(state, env, "s1", "Stop", gate, last_assistant_message="Tests pass.")
    assert state.session("s1")["unfinished_work"] == ["tag"]


def test_without_a_statement_the_last_message_is_kept_as_derived(state, env, gate) -> None:
    _hook(state, env, "s1", "Stop", gate, last_assistant_message="Root cause is the lock.")
    assert state.session("s1")["next_action"] == "[auto] last said: Root cause is the lock."
    _hook(state, env, "s1", "SessionEnd", gate, reason="other")
    assert state.session("s1")["next_action"] == "[auto] last said: Root cause is the lock."


def test_nothing_left_stays_nothing_left_until_the_operator_types_again(state, env, gate) -> None:
    def stop(text: str) -> str:
        _hook(state, env, "s1", "Stop", gate, last_assistant_message=text)
        return state.session("s1")["next_action"]

    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="Fix the flaky Gate test")
    _note(state, env, "s1", next_action="none")
    assert stop("All merged.") == ""
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="<wake>CI finished</wake>")
    assert stop("CI is green.") == "", "a relayed event is not new work"
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="Now add a changelog entry")
    assert stop("Added; the PR is open.") == "[auto] last said: Added; the PR is open."


def test_a_relayed_message_never_becomes_the_objective(state, env, gate) -> None:
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="<wake>merge everything now</wake>")
    assert state.session("s1")["objective"] == ""
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="Audit the Gate signing keys")
    assert state.session("s1")["objective"] == "Audit the Gate signing keys"


# --------------------------------------------------------------------------- compaction


@pytest.mark.parametrize("source", ["compact", "resume"])
def test_a_session_gets_its_own_record_back(state, env, gate, source: str) -> None:
    _note(state, env, "s1", next_action="open the PR", unfinished=["tag the release"])
    after = _hook(state, env, "s1", "SessionStart", gate, source=source)
    assert "This session's own State record" in after and "tag the release" in after
    assert "authorizes nothing" in after


def test_with_nothing_open_or_state_down_nothing_is_shown(state, env, gate) -> None:
    _hook(state, env, "s1", "SessionStart", gate, source="startup")
    assert "own State record" not in _hook(state, env, "s1", "SessionStart", gate, source="compact")
    state.down = True
    text = _hook(state, env, "s1", "SessionStart", gate, source="compact")
    assert text.startswith("L9 session state: skipped") and "\n" not in text


# --------------------------------------------------------------------------- discovery


def test_a_fresh_session_is_shown_unfinished_work_of_its_repository_only(
    state, env, gate, tmp_path
) -> None:
    other = _repo(tmp_path / "ws", "Odoo")
    _predecessor(state, env, gate)
    _predecessor(state, env, other, "bbbbbbbb-1", next_action="fix the invoice view")
    _predecessor(state, env, gate, "cccccccc-1", next_action="none")
    text = _hook(state, env, "new", "SessionStart", gate, source="startup")
    assert "aaaaaaaa" in text and "merge #178" in text
    assert "None is yours unless the operator asks" in text and "authorizes nothing" in text
    assert "bbbbbbbb" not in text, "another repository's work"
    assert "cccccccc" not in text, "finished work"


def test_a_multi_repository_root_sees_its_checkouts_work(
    state, env, gate, tmp_path, monkeypatch
) -> None:
    _predecessor(state, env, gate)
    root = gate.parent
    monkeypatch.chdir(root)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    assert "aaaaaaaa" in _hook(state, env, "new", "SessionStart", root, source="startup")


def test_no_unfinished_work_prints_only_the_status_line(state, env, gate) -> None:
    text = _hook(state, env, "new", "SessionStart", gate, source="startup")
    assert text == "L9 session state: l9.session/new/session rev 0 created"


@pytest.mark.parametrize(
    "prompt, asks",
    [
        ("Continue where we left off", True),
        ("resume yesterday's work on Gate", True),
        ("pick up the previous session", True),
        ("Fix the CI failure in Gate", False),
        ("Build a job that can continue after a crash. " + "detail " * 80, False),
        ("", False),
    ],
)
def test_only_a_short_ask_for_earlier_work_is_a_continuation(prompt: str, asks: bool) -> None:
    assert continuation.asks_to_continue(prompt) is asks


def test_continue_where_we_left_off_recovers_the_one_predecessor(state, env, gate) -> None:
    _predecessor(state, env, gate)
    _hook(state, env, "new", "SessionStart", gate, source="startup")
    text = _hook(state, env, "new", "UserPromptSubmit", gate, prompt="Continue where we left off")
    assert "session aaaaaaaa-1" in text and "deploy to C2" in text
    assert "--adopt --match aaaaaaaa" in text
    later = _hook(state, env, "new", "UserPromptSubmit", gate, prompt="continue the last work")
    assert later is None or "aaaaaaaa" not in later, "only the first prompt looks back"


def test_several_predecessors_are_put_to_the_operator(state, env, gate) -> None:
    _predecessor(state, env, gate)
    _predecessor(state, env, gate, "bbbbbbbb-1", next_action="rotate the signing key")
    text = _hook(state, env, "new", "UserPromptSubmit", gate, prompt="Continue where we left off")
    assert "more than one session fits" in text and "do not pick the newest" in text
    code, listed = _resume(state, env, "new", gate)
    assert code == 3 and "Ask the operator which one" in listed
    assert "adopted by" not in json.dumps(
        [state.session("aaaaaaaa-1"), state.session("bbbbbbbb-1")]
    )
    code, text = _resume(state, env, "new", gate, match="signing key")
    assert code == 0 and "ADOPTED bbbbbbbb-1" in text


def test_stated_work_is_listed_before_a_newer_last_message(state, env, gate) -> None:
    _predecessor(state, env, gate)
    _hook(state, env, "bbbbbbbb-1", "Stop", gate, last_assistant_message="All tests pass.")
    found = succession.candidates(_store(state), own="new", repositories=set())
    assert [c.session for c in found] == ["aaaaaaaa-1", "bbbbbbbb-1"]


def test_nothing_to_continue_is_said(state, env, gate) -> None:
    text = _hook(state, env, "new", "UserPromptSubmit", gate, prompt="Continue where we left off")
    assert "no unfinished session" in text
    assert _resume(state, env, "new", gate)[0] == 1


# --------------------------------------------------------------------------- adoption


def test_adoption_moves_the_work_once_and_cites_its_source(state, env, gate) -> None:
    _predecessor(
        state,
        env,
        gate,
        next_action="merge #178 once CI is green",
        unfinished=["deploy to C2"],
        blockers=["waiting for the founder; owner: founder"],
        holds=["Odoo rollout"],
        decisions=['"merge #177" (source: operator chat, 12-24)'],
    )
    pr = {"repo": "Quantum-L9/Gate", "number": 178}
    state.edit("aaaaaaaa-1", owned_prs=[pr])
    code, text = _resume(state, env, "new", gate)
    assert code == 0, text
    mine, theirs = state.session("new"), state.session("aaaaaaaa-1")
    for record in (mine, theirs):
        jsonschema.validate(record, SCHEMA)
        assert record["grants_permission"] is False
    assert mine["objective"] == "Harden the Gate release path"
    assert mine["next_action"] == "merge #178 once CI is green"
    assert mine["unfinished_work"] == ["deploy to C2"] and mine["owned_prs"] == [pr]
    assert mine["blockers"] and mine["holds"] == ["Odoo rollout"]
    assert mine["decisions"][0].startswith("continues session aaaaaaaa-1 from state:l9.session/")
    assert theirs["end_reason"] == "adopted by new" and theirs["ended_at"] == HOURS_AGO
    assert theirs["unfinished_work"] == ["deploy to C2"], "the evidence stays"
    assert "history and authorizes nothing" in text
    assert state.claims == {}

    assert _resume(state, env, "third", gate)[0] in {1, 4}, "one successor"


def test_a_session_that_may_be_running_is_readable_not_adoptable(state, env, gate) -> None:
    _hook(state, env, "aaaaaaaa-1", "UserPromptSubmit", gate, prompt="Harden the release path")
    _note(state, env, "aaaaaaaa-1", next_action="still at it")
    code, text = _resume(state, env, "new", gate)
    assert code == 4 and "still at it" in text and "NOT ADOPTED" in text
    assert "adopted" not in str(state.session("aaaaaaaa-1").get("end_reason"))
    _hook(state, env, "aaaaaaaa-1", "SessionEnd", gate, reason="logout")
    assert _resume(state, env, "new", gate)[0] == 0, "a recorded end is an end"


def test_two_successors_at_once_one_wins(state, env, gate) -> None:
    _predecessor(state, env, gate)
    (chosen,) = succession.candidates(_store(state), own="x", repositories=set())
    state.claims[("l9.session/aaaaaaaa-1", "session")] = {"claim_id": "other", "fencing_token": 1}
    code, text = succession.adopt(_store(state), chosen, own="new", env=env)
    assert code == 4 and "CLAIM_ACTIVE" in text
    assert ("l9.session/new", "session") not in state.records, "the loser took nothing"


def test_a_stale_choice_is_checked_again_under_the_claim(state, env, gate) -> None:
    _predecessor(state, env, gate)
    (chosen,) = succession.candidates(_store(state), own="x", repositories=set())
    assert _resume(state, env, "first", gate)[0] == 0
    code, text = succession.adopt(_store(state), chosen, own="second", env=env)
    assert code == 4 and "adopted by first" in text


def test_an_adopted_session_that_comes_back_is_told_and_does_not_reopen(state, env, gate) -> None:
    _predecessor(state, env, gate)
    assert _resume(state, env, "new", gate)[0] == 0
    text = _hook(state, env, "aaaaaaaa-1", "SessionStart", gate, source="resume")
    assert "was adopted by new" in text and "Do not continue it here" in text
    assert state.session("aaaaaaaa-1")["end_reason"] == "adopted by new"
    assert "taken back" in _note(state, env, "aaaaaaaa-1", next_action="my own again")
    assert state.session("aaaaaaaa-1")["end_reason"] is None, "an explicit act takes it back"


def test_concurrent_sessions_never_write_each_others_records(state, env, gate) -> None:
    for sid in ("s1", "s2"):
        _hook(state, env, sid, "UserPromptSubmit", gate, prompt=f"Do the work of {sid} now")
        _note(state, env, sid, next_action=f"next of {sid}")
    for sid in ("s1", "s2", "s1"):
        _hook(state, env, sid, "Stop", gate, last_assistant_message=f"{sid} said")
    for sid, other in (("s1", "s2"), ("s2", "s1")):
        assert other not in json.dumps(state.session(sid)), sid


def test_old_sessions_leave_the_window(state, env, gate) -> None:
    _predecessor(state, env, gate)
    later = datetime.now(tz=UTC) + timedelta(days=succession.DAYS + 1)
    assert succession.candidates(_store(state), own="x", repositories=set(), now=later) == []


def test_an_index_entry_is_a_pointer_in_the_admitted_schema(state, env, gate) -> None:
    _predecessor(state, env, gate)
    entries = [r["payload"] for (scope, _), r in state.records.items() if "index" in scope]
    assert len(entries) == 1
    jsonschema.validate(entries[0], SCHEMA)
    assert "next_action" not in entries[0] and "unfinished_work" not in entries[0]


def test_an_unchanged_session_does_not_write_its_index_again(state, env, gate) -> None:
    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="Harden the release path")
    before = sum(len(v) for k, v in state.journal.items() if "index" in k)
    for _ in range(3):
        _hook(state, env, "s1", "Stop", gate, last_assistant_message="working")
    assert sum(len(v) for k, v in state.journal.items() if "index" in k) == before


def test_rendered_text_is_bounded() -> None:
    record = {"unfinished_work": ["x" * 5000] * 3, "decisions": [f"d{i}" for i in range(90)]}
    text = continuation.render(record)
    assert len(text) < 3 * continuation.MAX_TEXT + 500 and "d89" in text and "d1\n" not in text


# --------------------------------------------------------------------------- learning, measuring


def test_finishing_something_asks_for_the_lesson_and_blocks_nothing(
    state, env, gate, capsys
) -> None:
    _note(state, env, "s1", unfinished=["the root cause"])

    def run(*argv: str) -> str:
        args = ["note", "--session", "s1", *argv]
        assert session_state.main(args, env=env, port_factory=lambda _t: state) == 0
        return capsys.readouterr().out

    assert "memory_write_agent" in run("--done", "the root cause")
    assert "memory_write_agent" not in run("--next", "open the PR")


def test_coverage_counts_without_content(state, env, gate) -> None:
    _predecessor(state, env, gate)
    _hook(state, env, "bbbbbbbb-1", "UserPromptSubmit", gate, prompt="Audit the signing keys")
    assert _resume(state, env, "bbbbbbbb-1", gate)[0] == 0
    counts = succession.coverage(_store(state))
    assert (counts["indexed"], counts["read"], counts["adopted"]) == (2, 2, 1)
    assert counts["with_stated_continuation"] == 2
    assert counts["unregistered_sessions"].startswith("unknown")
    text = json.dumps(counts)
    assert "signing" not in text and "Harden" not in text


def test_the_machine_report_counts_what_the_hooks_left(state, env, gate) -> None:
    sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
    import hook_timings

    _hook(state, env, "s1", "UserPromptSubmit", gate, prompt="Audit the signing keys")
    home = Path(env["HOME"])
    ledger = home / ".l9" / "memory-retrieval" / "s1.json"
    ledger.parent.mkdir(parents=True)
    events = [
        {"state": "HIT", "latency_ms": 5000, "record_ids": ["a", "b"]},
        {"state": "DEGRADED", "latency_ms": 7000, "record_ids": []},
    ]
    ledger.write_text(json.dumps({"events": events}))
    report = hook_timings.build_continuity(home)
    assert report["sessions"]["held_by_state"] == 1
    retrieval = report["retrieval"]
    assert (retrieval["found"], retrieval["no_answer"], retrieval["records_shown"]) == (1, 1, 2)
    assert report["reuse"].startswith("unknown")
