"""CG-CAMPAIGN-BINDING-CLOSURE-01: a commissioned session is bound, or it is said that it is not.

Each test is a way a real session lost its campaign without anyone being told: commissioned by
hand with a bare heading, registered after the prompt that named it, bound late and then moved
to a new container, or replaced by a successor whose work it went on overwriting.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cto_campaign  # noqa: E402
import cto_state_backend as backend  # noqa: E402
import session_state  # noqa: E402
from session_state_fakes import FakeState  # noqa: E402

SCHEMA = json.loads(
    (REPO_ROOT / "governance/cto-mode/state/schemas/session-aggregate.schema.json").read_text()
)
CAMPAIGN = "SCE-EXAMPLE-REALIZATION-01"
OWNER = "session_owner"


@pytest.fixture
def state() -> FakeState:
    return FakeState()


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    return {
        "L9_SESSION_STATE": "1",
        "CLAUDECODE": "1",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
        "HOME": str(tmp_path / "home"),
    }


def register(state: FakeState, campaign: str = CAMPAIGN, **record: Any) -> None:
    state._commit(
        (backend.campaign_scope(campaign), "campaign"),
        {
            "kind": "cto.campaign",
            "grants_permission": False,
            "campaign": campaign,
            "campaign_record": {"cto_session": OWNER, "repos": [], "pool": [], **record},
            "decisions_record": {"decisions": []},
        },
    )


def hook(
    state: FakeState, env: dict[str, str], name: str, session: str = "s1", **extra: Any
) -> str:
    event = {"session_id": session, "hook_event_name": name, "cwd": env["HOME"], **extra}
    return str(session_state.handle(event, env=env, port_factory=lambda _t: state) or "")


def cli(state: FakeState, env: dict[str, str], *argv: str, session: str = "s1") -> int:
    return session_state.main([*argv, "--session", session], env=env, port_factory=lambda _t: state)


def ready(state: FakeState, env: dict[str, str], capsys: Any, session: str = "s1") -> dict:
    capsys.readouterr()
    code = cli(state, env, "ready", session=session)
    verdict = json.loads(capsys.readouterr().out)
    assert code == (0 if verdict["ready"] else 1)
    return verdict


def work(state: FakeState, lane: str = "", campaign: str = CAMPAIGN) -> dict[str, Any]:
    key = (backend.campaign_scope(campaign), session_state.work_object(lane))
    payload = state.records[key]["payload"]
    jsonschema.validate(payload, SCHEMA)
    return payload


def forget(env: dict[str, str]) -> None:
    """A replaced container: every local marker is gone, State is not."""
    for marker in (Path(env["HOME"]) / session_state.MARKER_REL).glob("*.json"):
        marker.unlink()


# --------------------------------------------------------------------------- D1, D2: launch


@pytest.mark.parametrize(
    "head",
    [
        f"Campaign: {CAMPAIGN}\nLane: L1",
        f"**Campaign:** `{CAMPAIGN}`\n**Lane:** `L1`",
        f"# Campaign: {CAMPAIGN}\n\nLane: L1",
        f"CAMPAIGN ID: {CAMPAIGN}\nLANE: L1",
    ],
)
def test_an_explicit_label_binds_whatever_its_decoration(head: str) -> None:
    found, problem = session_state.binding_of(f"{head}\n\nDo the work.")
    assert (found, problem) == ({"campaign": CAMPAIGN, "lane": "L1"}, None)


@pytest.mark.parametrize("text", ["my_campaign: x y", "The campaign: it is late", "lane keeping"])
def test_ordinary_words_are_not_a_label(text: str) -> None:
    assert session_state.binding_of(text) == (None, None)
    assert session_state.bare_commission(text) == ""


def test_a_bare_heading_binds_nothing_and_says_so(state, env, capsys) -> None:
    """How four live campaigns were commissioned on 2026-12-27, and stayed silently unbound."""
    register(state)
    prompt = f"{CAMPAIGN}\n\nRole: Claude Code coding agent\n\nRealize the product."
    out = hook(state, env, "UserPromptSubmit", prompt=prompt)
    assert "NOT BOUND" in out and f"bind --campaign {CAMPAIGN}" in out and "init" in out
    assert session_state.bound("s1", env) is None
    assert (backend.campaign_scope(CAMPAIGN), "work") not in state.records
    verdict = ready(state, env, capsys)
    assert verdict["state"] == "UNSTATED" and "bind --campaign" in verdict["remedy"]
    assert cli(state, env, "bind", "--campaign", CAMPAIGN, "--lane", "L1") == 0
    assert "ops.memory.state_task --session s1" in capsys.readouterr().out
    assert ready(state, env, capsys)["state"] == "READY"


def test_a_campaign_registered_after_its_prompt_binds_the_session(state, env, capsys) -> None:
    prompt = f"Campaign: {CAMPAIGN}\nLane: L1\n\nRealize the product."
    out = hook(state, env, "UserPromptSubmit", prompt=prompt)
    assert "REFUSED" in out and "This session is NOT bound" in out
    assert f"init --campaign {CAMPAIGN} --cto-session s1" in out
    verdict = ready(state, env, capsys)
    assert (verdict["state"], verdict["lane"]) == ("UNREGISTERED", "L1")
    # Not on every tool call: only registration changes State's answer.
    asked = len(state.calls)
    assert hook(state, env, "PostToolUse", tool_input={"command": "ls"}) == ""
    assert len(state.calls) == asked
    # A later prompt that says nothing about the campaign is still told.
    assert "REFUSED" in hook(state, env, "UserPromptSubmit", prompt="continue")
    register(state)
    command = f"python ops/autonomy/cto_campaign.py --workspace x init --campaign {CAMPAIGN}"
    out = hook(state, env, "PostToolUse", tool_input={"command": command})
    assert f"HYDRATED campaign {CAMPAIGN} lane L1" in out
    assert ready(state, env, capsys)["state"] == "READY"
    assert hook(state, env, "UserPromptSubmit", prompt="continue") == ""


def test_an_ordinary_session_is_unaffected(state, env, capsys) -> None:
    hook(state, env, "SessionStart")
    hook(state, env, "UserPromptSubmit", prompt="Fix the flaky test in l9-ci-core.")
    hook(state, env, "Stop")
    assert not [scope for scope, _ in state.records if scope.startswith("l9.cto.")]
    assert ("l9.session/s1", session_state.BINDING_OBJECT) not in state.records
    verdict = ready(state, env, capsys)
    assert (verdict["state"], verdict["ready"], verdict["remedy"]) == ("NOT_A_CAMPAIGN", True, "")


def test_unreachable_state_is_never_ready(state, env, capsys) -> None:
    state.down = True
    out = hook(state, env, "UserPromptSubmit", prompt=f"Campaign: {CAMPAIGN}\n\nWork.")
    assert "UNAVAILABLE" in out
    assert ready(state, env, capsys)["state"] == "PENDING"
    state.down = False
    register(state)
    assert "HYDRATED" in hook(state, env, "UserPromptSubmit", prompt="continue")
    assert ready(state, env, capsys)["state"] == "READY"
    state.down = True
    assert ready(state, env, capsys)["state"] == "UNAVAILABLE"


# --------------------------------------------------------------------------- D3: durability


def test_a_late_binding_survives_a_replaced_container(state, env, capsys, tmp_path) -> None:
    register(state)
    register(state, "OTHER-CAMPAIGN")
    hook(state, env, "UserPromptSubmit", prompt="Campaign: OTHER-CAMPAIGN\n\nStart here.")
    assert cli(state, env, "bind", "--campaign", CAMPAIGN, "--lane", "L1", "--rebind") == 0
    assert cli(state, env, "note", "--next", "run the witness") == 0
    for (scope, _object), record in state.records.items():
        if scope.startswith("l9.session/"):
            jsonschema.validate(record["payload"], SCHEMA)
    forget(env)
    # The transcript still opens with the first campaign: State knows about the move.
    transcript = tmp_path / "t.jsonl"
    first = {"type": "user", "message": {"content": "Campaign: OTHER-CAMPAIGN\n\nStart here."}}
    transcript.write_text(json.dumps(first) + "\n")
    out = hook(state, env, "SessionStart", transcript_path=str(transcript), source="resume")
    assert f"HYDRATED campaign {CAMPAIGN} lane L1" in out and "recovered from State" in out
    assert "next: run the witness" in out
    assert ready(state, env, capsys)["state"] == "READY"


def test_an_unreadable_binding_is_asked_for_again(state, env, capsys) -> None:
    register(state)
    hook(state, env, "SessionStart")
    cli(state, env, "bind", "--campaign", CAMPAIGN)
    forget(env)
    real = state.call

    def binding_down(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if request.get("object_id") == session_state.BINDING_OBJECT:
            raise ConnectionError("down")
        return real(action, request)

    state.call = binding_down
    assert "could not be read" in hook(state, env, "SessionStart")
    assert ready(state, env, capsys)["state"] == "PENDING"
    state.call = real
    assert "HYDRATED" in hook(state, env, "UserPromptSubmit", prompt="continue")


def test_a_replaced_session_does_not_overwrite_its_successor(state, env, capsys) -> None:
    """Seen live on the witness lanes: the first session's stop took the record back."""
    register(state)
    brief = f"Campaign: {CAMPAIGN}\nLane: L1\n\nRealize the product."
    hook(state, env, "UserPromptSubmit", prompt=brief)
    cli(state, env, "note", "--unfinished", "step two", "--next", "step one")
    assert cli(state, env, "handoff", "--to", "s2") == 0
    hook(state, env, "UserPromptSubmit", "s2", prompt=brief)
    cli(state, env, "note", "--next", "the successor's step", session="s2")
    held = work(state, "L1")
    assert (held["session"], held["unfinished_work"]) == ("s2", ["step two"])

    capsys.readouterr()
    assert cli(state, env, "note", "--next", "mine") == 1
    assert "s2" in capsys.readouterr().err
    assert "SUPERSEDED" in hook(state, env, "UserPromptSubmit", prompt="continue")
    assert "SUPERSEDED" in hook(state, env, "Stop", last_assistant_message="Still here.")
    assert "SUPERSEDED" in hook(state, env, "UserPromptSubmit", prompt="continue")
    forget(env)
    assert "SUPERSEDED" in hook(state, env, "SessionStart")
    assert work(state, "L1") == held
    assert ready(state, env, capsys)["state"] == "SUPERSEDED"

    hook(state, env, "SessionEnd", "s2", reason="other")
    assert cli(state, env, "bind", "--campaign", CAMPAIGN, "--lane", "L1") == 0
    assert work(state, "L1")["session"] == "s1"
    assert ready(state, env, capsys)["state"] == "READY"


def test_the_record_and_not_the_marker_says_who_takes_part(state, env, capsys) -> None:
    """Seen live: a session bound by the earlier hooks has no such marker, and was not ready."""
    register(state)
    hook(state, env, "UserPromptSubmit", prompt=f"Campaign: {CAMPAIGN}\n\nRealize the product.")
    session_state.write_marker("s1", env, **{session_state.JOINED_KEY: None})
    assert ready(state, env, capsys)["state"] == "READY"


def test_joining_late_keeps_the_lanes_open_work_and_your_own(state, env) -> None:
    register(state)
    brief = f"Campaign: {CAMPAIGN}\nLane: L1\n\nRealize the product."
    hook(state, env, "UserPromptSubmit", prompt=brief)
    cli(state, env, "note", "--unfinished", "theirs", "--blocker", "C2 disk; owner infra")
    cli(state, env, "note", "--next", "their next")
    hook(state, env, "SessionStart", "s2")
    cli(state, env, "note", "--unfinished", "mine", session="s2")
    hook(state, env, "Stop", "s2", last_assistant_message="Looking around.")
    assert cli(state, env, "handoff", "--to", "s2") == 0
    assert cli(state, env, "bind", "--campaign", CAMPAIGN, "--lane", "L1", session="s2") == 0
    held = work(state, "L1")
    assert held["unfinished_work"] == ["theirs", "mine"]
    assert held["next_action"] == "their next", "a derived last message displaces nothing"
    assert cli(state, env, "note", "--done", "C2 disk; owner infra", session="s2") == 0
    assert work(state, "L1")["blockers"] == [], "a cleared blocker stays cleared"


def test_parallel_lanes_do_not_mix(state, env) -> None:
    register(state)
    for session, lane in (("s1", "L1"), ("s2", "L2")):
        prompt = f"Campaign: {CAMPAIGN}\nLane: {lane}\n\nWork."
        hook(state, env, "UserPromptSubmit", session, prompt=prompt)
        cli(state, env, "note", "--next", f"only {lane}", session=session)
    hook(state, env, "Stop")
    assert [work(state, lane)["next_action"] for lane in ("L1", "L2")] == ["only L1", "only L2"]
    assert [work(state, lane)["session"] for lane in ("L1", "L2")] == ["s1", "s2"]


# --------------------------------------------------------------------------- D5: State has the PR


def _repo(path: Path) -> str:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null"}
    for command in (
        ["init", "-q", "-b", "agent/x"],
        ["remote", "add", "origin", "https://github.com/Quantum-L9/Example.git"],
        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "a"],
    ):
        subprocess.run(["git", "-C", str(path), *command], check=True, env=env)
    return subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


def test_a_background_publication_reaches_state_from_its_own_root(state, env, tmp_path) -> None:
    mine, theirs = tmp_path / "mine", tmp_path / "theirs"
    register(state)
    hook(state, env, "UserPromptSubmit", prompt=f"Campaign: {CAMPAIGN}\n\nWork.")
    heads = {}
    for root in (mine, theirs):
        (root / ".l9/pr").mkdir(parents=True)
        heads[root] = _repo(root)
    started = {"command": f"PR_REMEDIATE=0 make pr WS={mine}"}
    hook(state, env, "PostToolUse", tool_input=started, tool_response={"backgroundTaskId": "b1"})
    hook(state, env, "PostToolUse", cwd=str(theirs), tool_input={"command": "git log"})
    for number, root in enumerate((mine, theirs), start=7):
        receipt = {"repo": "Quantum-L9/Example", "number": number, "head": "agent/x"}
        receipt |= {"base": "main", "head_sha": heads[root]}
        (root / session_state.RECEIPT_REL).write_text(json.dumps(receipt))
    out = hook(state, env, "Stop")
    assert f"recorded make-pr {heads[mine][:12]}" in out
    held = work(state)
    assert held["owned_prs"] == [{"repo": "Quantum-L9/Example", "number": 7}]
    assert [p["pr"]["number"] for p in held["pushes"]] == [7], "another agent's PR is not ours"
    rev = state.records[(backend.campaign_scope(CAMPAIGN), "work")]["ref"]["revision"]
    hook(state, env, "Stop")
    assert state.records[(backend.campaign_scope(CAMPAIGN), "work")]["ref"]["revision"] == rev


def test_a_stale_receipt_is_not_this_publication(env, tmp_path) -> None:
    root = tmp_path / "r"
    (root / ".l9/pr").mkdir(parents=True)
    head = _repo(root)
    receipt = root / session_state.RECEIPT_REL
    receipt.write_text(
        json.dumps({"number": 1, "head": "agent/x", "head_sha": head, "repo": "a/b"})
    )
    old = time.time() - 2 * session_state.RECEIPT_FRESH_SECONDS
    os.utime(receipt, (old, old))
    event = {"session_id": "s1", "cwd": str(root), "tool_input": {"command": "make pr"}}
    session_state.note_publishing(event, env)
    assert session_state.observe_published("s1", env) is None


# --------------------------------------------------------------------------- registration


def test_registering_a_campaign_state_holds_replaces_nothing(
    state, tmp_path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("L9_CTO_STATE_BACKEND", "1")
    monkeypatch.setattr(cto_campaign, "STATE_PORT_FACTORY", lambda _t: state)
    register(state, pool=[{"agent": "claude", "session": "x", "lane": "L1", "state": "working"}])
    before = dict(state.records)

    def init(name: str, owner: str, *more: str) -> int:
        argv = ["--workspace", str(tmp_path / name), "init", "--campaign", CAMPAIGN]
        (tmp_path / name).mkdir(exist_ok=True)
        return cto_campaign.main([*argv, "--cto-session", owner, "--repo", "a/b", *more])

    for owner, more in (("session_new", ()), ("session_new", ("--force",)), (OWNER, ())):
        assert init("w", owner, *more) != 0
        assert "CAMPAIGN_ALREADY_REGISTERED" in "".join(capsys.readouterr())
        assert not (tmp_path / "w/.l9/cto-mode/campaign.json").exists()
    assert state.records == before
    assert init("w", OWNER, "--force") == 0
