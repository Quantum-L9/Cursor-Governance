"""STATE-SESSION-HOOKS: every session's l9-state record, kept by the Claude Code hooks.

Founder: "Launch coding agent to fix the hooks don't touch make pr", "I don't wanna break
make pr if agents aren't using state it cannot depend on state", "Memory should complement
state not be a backup of state", "Pushes need to be recorded in state ... HIGH blast radius".

Covered: switch off is a no-op; on with a fake StatePort a session record is created, then
updated; State unavailable, erroring or hanging is one line and returns within the budget;
a make pr push and a git push each record once and a failed push records nothing; nothing
writes memory; and no publication-path file is changed by this lane.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_state_backend as backend  # noqa: E402
import session_state  # noqa: E402

HOOK = REPO_ROOT / "environment/agents/adapters/claude-code/hooks/session_state_hook.py"
SCHEMA = json.loads(
    (REPO_ROOT / "governance/cto-mode/state/schemas/session-aggregate.schema.json").read_text()
)
ON = {"L9_SESSION_STATE": "1", "CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"}


class FakePort:
    """An in-process State: get / create / transition with revision and digest fencing."""

    def __init__(self) -> None:
        self.records: dict[tuple[str, str], dict[str, Any]] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    @staticmethod
    def _digest(payload: dict[str, Any]) -> str:
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def _ref(self, key: tuple[str, str], revision: int, payload: dict[str, Any]) -> dict:
        return {
            "scope_ref": key[0],
            "object_id": key[1],
            "revision": revision,
            "state_digest": self._digest(payload),
        }

    def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((action, request))
        key = (request["scope_ref"], request["object_id"])
        found = self.records.get(key)
        if action == "state.get":
            if found is None:
                return {"status": "failed", "code": "OBJECT_NOT_FOUND"}
            return {"status": "found", "state_ref": found["ref"], "payload": found["payload"]}
        if action == "state.create":
            assert found is None
            assert request["schema_ref"] == backend.SCHEMAS["session"]
            ref = self._ref(key, 1, request["payload"])
            self.records[key] = {"ref": ref, "payload": request["payload"]}
            return {"status": "committed", "state_ref": ref}
        if action == "state.transition":
            assert found is not None
            if request["expected_revision"] != found["ref"]["revision"]:
                return {"status": "conflict", "reason_codes": ["REVISION_CONFLICT"]}
            ref = self._ref(key, found["ref"]["revision"] + 1, request["payload"])
            self.records[key] = {"ref": ref, "payload": request["payload"]}
            return {"status": "committed", "state_ref": ref}
        raise AssertionError(action)

    def payload(self, session_id: str) -> dict[str, Any]:
        return self.records[(session_state.scope(session_id), "session")]["payload"]


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    work = tmp_path / "work"
    work.mkdir()
    _git(work, "init", "-q", "-b", "feat")
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "a")
    _git(work, "remote", "add", "origin", str(remote))
    return work


def _event(name: str, cwd: Path, **extra: Any) -> dict[str, Any]:
    return {"session_id": "sess-1", "hook_event_name": name, "cwd": str(cwd), **extra}


def _receipt(work: Path, head: str, number: int = 42) -> None:
    path = work / ".l9" / "pr" / "pr-summary.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "repo": "Quantum-L9/Example",
                "number": number,
                "head": "feat",
                "base": "main",
                "head_sha": head,
            }
        )
    )


# --------------------------------------------------------------------------- switch off


def test_switch_off_is_a_no_op(repo: Path) -> None:
    port = FakePort()
    for name in ("SessionStart", "Stop", "SessionEnd", "PostToolUse"):
        line = session_state.handle(
            _event(name, repo, tool_input={"command": "git push"}),
            env={},
            port_factory=lambda _t: port,
        )
        assert line is None
    assert port.calls == []


@pytest.mark.parametrize("hook", [HOOK, HOOK.with_name("session_state_start.py")])
def test_the_hook_with_the_switch_off_prints_nothing_and_imports_nothing(
    repo: Path, hook: Path
) -> None:
    env = {k: v for k, v in os.environ.items() if k != "L9_SESSION_STATE"}
    done = subprocess.run(
        [sys.executable, "-X", "importtime", str(hook)],
        input=json.dumps(_event("SessionStart", repo)),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert done.returncode == 0
    assert done.stdout == ""
    assert "session_state" not in done.stderr
    assert "cto_state_backend" not in done.stderr


# --------------------------------------------------------------------------- switch on


def test_session_start_creates_then_stop_updates(repo: Path, tmp_path: Path) -> None:
    port = FakePort()
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(
        json.dumps({"type": "user", "message": {"content": "Fix the hooks\nmore"}}) + "\n"
    )
    first = session_state.handle(_event("SessionStart", repo), env=ON, port_factory=lambda _t: port)
    assert first == "L9 session state: l9.session/sess-1/session rev 1 created"
    created = port.payload("sess-1")
    jsonschema.validate(created, SCHEMA)
    assert created["session"] == "sess-1"
    assert created["owned_prs"] == [] and created["pushes"] == []
    assert created["holds"] == [] and created["blockers"] == []

    _receipt(repo, _git(repo, "rev-parse", "HEAD"))
    second = session_state.handle(
        _event("Stop", repo, transcript_path=str(transcript)),
        env=ON,
        port_factory=lambda _t: port,
    )
    assert second == "L9 session state: l9.session/sess-1/session rev 2 updated"
    updated = port.payload("sess-1")
    jsonschema.validate(updated, SCHEMA)
    assert updated["objective"] == "Fix the hooks"
    assert updated["owned_prs"] == [{"repo": "Quantum-L9/Example", "number": 42}]
    assert updated["started_at"] == created["started_at"]

    again = session_state.handle(
        _event("SessionStart", repo, source="resume"), env=ON, port_factory=lambda _t: port
    )
    assert again is not None and again.endswith("adopted")
    assert port.payload("sess-1")["objective"] == "Fix the hooks"


def test_session_end_records_the_close_and_adoption_reopens(repo: Path) -> None:
    """CC-43: SessionEnd sets ended_at and end_reason; Stop keeps them; SessionStart clears."""
    port = FakePort()

    def run(name: str, **extra: Any) -> dict[str, Any]:
        assert session_state.handle(
            _event(name, repo, **extra), env=ON, port_factory=lambda _t: port
        )
        payload = port.payload("sess-1")
        jsonschema.validate(payload, SCHEMA)
        return payload

    opened = run("SessionStart")
    assert opened["ended_at"] is None and opened["end_reason"] is None
    assert run("Stop")["ended_at"] is None

    closed = run("SessionEnd", reason="logout")
    assert closed["ended_at"] == closed["updated_at"]
    assert closed["end_reason"] == "logout"
    after = run("Stop")
    assert (after["ended_at"], after["end_reason"]) == (closed["ended_at"], "logout")

    reopened = run("SessionStart", source="resume")
    assert reopened["ended_at"] is None and reopened["end_reason"] is None
    assert run("SessionEnd")["end_reason"] == "other"


def test_continuation_content_is_carried_forward_never_invented(repo: Path) -> None:
    """CC-43: next_action, unfinished_work and decisions are optional and survive every hook."""
    fresh = session_state.build_record(_event("Stop", repo), None, env=ON)
    jsonschema.validate(fresh, SCHEMA)
    for key in session_state.CONTINUATION_KEYS:
        assert key not in fresh
    carried = {
        **fresh,
        "next_action": "publish the release-prep PR",
        "unfinished_work": ["rc.5 deploy"],
        "decisions": ["v1 schema amended before any admission"],
    }
    for name in ("Stop", "SessionEnd", "SessionStart"):
        record = session_state.build_record(_event(name, repo), carried, env=ON)
        jsonschema.validate(record, SCHEMA)
        for key in session_state.CONTINUATION_KEYS:
            assert record[key] == carried[key], (name, key)


def test_a_conflict_is_re_read_not_forced(repo: Path) -> None:
    port = FakePort()
    session_state.handle(_event("SessionStart", repo), env=ON, port_factory=lambda _t: port)
    real = port.call
    raced = {"done": False}

    def racing(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "state.transition" and not raced["done"]:
            raced["done"] = True
            key = (request["scope_ref"], request["object_id"])
            record = port.records[key]
            bumped = dict(record["payload"], holds=["someone else"])
            port.records[key] = {"ref": port._ref(key, 2, bumped), "payload": bumped}
        return real(action, request)

    port.call = racing  # type: ignore[method-assign]
    _receipt(repo, _git(repo, "rev-parse", "HEAD"))  # something for Stop to change
    line = session_state.handle(_event("Stop", repo), env=ON, port_factory=lambda _t: port)
    assert line is not None and "rev 3 updated" in line
    assert port.payload("sess-1")["holds"] == ["someone else"]


@pytest.mark.parametrize("failure", ["unavailable", "error", "refused"])
def test_state_unavailable_or_erroring_is_one_line(repo: Path, failure: str) -> None:
    def factory(_tenant: str) -> Any:
        if failure == "unavailable":
            raise backend.StateUnavailable("l9-state client not installed (l9_state)")
        port = FakePort()
        if failure == "error":
            port.call = lambda *_a: (_ for _ in ()).throw(ConnectionError("refused"))  # type: ignore[method-assign]
        else:
            port.call = lambda action, request: (  # type: ignore[method-assign]
                {"status": "failed", "code": "OBJECT_NOT_FOUND"}
                if action == "state.get"
                else {"status": "refused", "reason_codes": ["SCHEMA_NOT_ADMITTED"]}
            )
        return port

    started = time.monotonic()
    line = session_state.handle(_event("SessionStart", repo), env=ON, port_factory=factory)
    assert time.monotonic() - started < 5
    assert line is not None and line.startswith("L9 session state: skipped (")
    assert "\n" not in line


def test_a_hanging_state_returns_within_the_budget(repo: Path) -> None:
    class Hanging(FakePort):
        def call(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
            time.sleep(30)
            return {}

    started = time.monotonic()
    line = session_state.handle(
        _event("Stop", repo), env=ON, port_factory=lambda _t: Hanging(), budget=0.5
    )
    assert time.monotonic() - started < 2
    assert line == "L9 session state: skipped (State did not answer within 0.5s)"


def test_the_hook_with_state_unreachable_exits_0_with_one_line_in_time(repo: Path) -> None:
    env = dict(os.environ, L9_SESSION_STATE="1", GATE_URL="http://127.0.0.1:9")
    # The normal time budget is under test; a cloud session has a longer one on purpose.
    env.pop("CLAUDE_CODE_REMOTE", None)
    started = time.monotonic()
    done = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(_event("SessionStart", repo)),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert done.returncode == 0
    assert time.monotonic() - started < 15, "10 s State budget plus interpreter start"
    lines = done.stdout.splitlines()
    assert len(lines) == 1 and lines[0].startswith("L9 session state: skipped ("), done.stdout


def test_nothing_writes_memory(repo: Path) -> None:
    before = set(sys.modules)
    session_state.handle(_event("SessionStart", repo), env=ON, port_factory=lambda _t: FakePort())
    loaded = set(sys.modules) - before
    assert not [
        m for m in loaded if "memory" in m and m not in {"ops.memory", "ops.memory.agent_identity"}
    ], "only the read-only identity resolver may load; no memory client or writer"
    for path in (Path(session_state.__file__), HOOK):
        text = path.read_text()
        for word in ("write_agent", "memory_write", "MemoryControlPlaneClient", "ops.memory.cli"):
            assert word not in text, (path, word)


# --------------------------------------------------------------------------- registration
# L9-UNIVERSAL-AGENT-MEMORY-01 PR-1 (observed 2026-12-25): a cold cloud SessionStart found no
# client, the next one ran out of its 5 s, and the session had no record for 90 minutes.


def _cloud(home: Path) -> dict[str, str]:
    return {**ON, "CLAUDE_CODE_REMOTE": "true", "HOME": str(home)}


def _missing_client() -> backend.StateUnavailable:
    error = backend.StateUnavailable("l9-state client not installed (l9_state)")
    error.__cause__ = ImportError("l9_state")
    return error


def _factory_ready_after(port: FakePort, failures: int, error: Any = _missing_client) -> Any:
    seen = {"calls": 0}

    def factory(_tenant: str) -> Any:
        seen["calls"] += 1
        if seen["calls"] <= failures:
            raise error()
        return port

    factory.seen = seen  # type: ignore[attr-defined]
    return factory


@pytest.fixture
def fast_poll(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_state, "_CLIENT_POLL_SECONDS", 0.01)


def test_a_cloud_session_start_waits_for_the_client_being_installed(
    repo: Path, tmp_path: Path, fast_poll: None
) -> None:
    port = FakePort()
    line = session_state.handle(
        _event("SessionStart", repo),
        env=_cloud(tmp_path),
        port_factory=_factory_ready_after(port, 3),
    )
    assert line == "L9 session state: l9.session/sess-1/session rev 1 created"


def test_the_cold_wait_fits_under_the_registered_timeout() -> None:
    """The harness discards a hook's output at its registration timeout, so leave room to report."""
    root = Path(session_state.__file__).resolve().parents[2]
    template = root / "environment/agents/adapters/claude-code/settings.template.json"
    groups = json.loads(template.read_text(encoding="utf-8"))["hooks"]["SessionStart"]
    registered = [
        hook["timeout"]
        for group in groups
        for hook in group["hooks"]
        if "session_state_start.py" in hook["command"]
    ]
    assert len(registered) == 1
    assert session_state.COLD_START_BUDGET_SECONDS + 5 <= registered[0]
    # The client landed 18 s in on a real start; the wait must outlast that with margin.
    assert session_state.COLD_START_BUDGET_SECONDS - session_state.BUDGET_SECONDS >= 25


@pytest.mark.parametrize("name, env_of", [("Stop", _cloud), ("SessionStart", lambda _h: ON)])
def test_only_a_cloud_session_start_waits(
    repo: Path, tmp_path: Path, fast_poll: None, name: str, env_of: Any
) -> None:
    factory = _factory_ready_after(FakePort(), 1)
    line = session_state.handle(_event(name, repo), env=env_of(tmp_path), port_factory=factory)
    assert line is not None and "client not installed" in line
    assert factory.seen["calls"] == 1


def test_a_credential_failure_is_never_retried(repo: Path, tmp_path: Path, fast_poll: None) -> None:
    """Repeated logins lock the Infisical identity; waiting does not heal a credential."""
    factory = _factory_ready_after(
        FakePort(), 1, lambda: backend.StateUnavailable("Gate identity not bound: K")
    )
    line = session_state.handle(
        _event("SessionStart", repo), env=_cloud(tmp_path), port_factory=factory
    )
    assert line is not None and "not bound" in line
    assert factory.seen["calls"] == 1


def test_the_first_prompt_registers_what_session_start_could_not(
    repo: Path, tmp_path: Path
) -> None:
    port, env = FakePort(), _cloud(tmp_path)

    def prompt(text: str) -> str | None:
        return session_state.handle(
            _event("UserPromptSubmit", repo, prompt=text), env=env, port_factory=lambda _t: port
        )

    assert prompt("Fix the CI failure in Gate") == (
        "L9 session state: l9.session/sess-1/session rev 1 created"
    )
    record = port.payload("sess-1")
    jsonschema.validate(record, SCHEMA)
    assert record["objective"] == "Fix the CI failure in Gate"
    calls = len(port.calls)
    assert prompt("now something else") is None
    assert len(port.calls) == calls, "a registered session's prompt never contacts State"
    assert port.payload("sess-1")["objective"] == "Fix the CI failure in Gate"


def test_a_prompt_gives_an_objective_to_a_record_that_has_none(repo: Path, tmp_path: Path) -> None:
    port, env = FakePort(), _cloud(tmp_path)
    session_state.handle(_event("SessionStart", repo), env=env, port_factory=lambda _t: port)
    assert port.payload("sess-1")["objective"] == ""
    session_state.handle(
        _event("UserPromptSubmit", repo, prompt="Review PR 12 for races"),
        env=env,
        port_factory=lambda _t: port,
    )
    assert port.payload("sess-1")["objective"] == "Review PR 12 for races"


def test_two_sessions_register_independently(repo: Path, tmp_path: Path) -> None:
    port, env = FakePort(), _cloud(tmp_path)
    for sid in ("sess-1", "sess-2"):
        event = {
            **_event("UserPromptSubmit", repo, prompt=f"Work of {sid} here"),
            "session_id": sid,
        }
        assert session_state.handle(event, env=env, port_factory=lambda _t: port)
    assert port.payload("sess-1")["objective"] == "Work of sess-1 here"
    assert port.payload("sess-2")["objective"] == "Work of sess-2 here"


@pytest.mark.parametrize(
    "prompt, objective",
    [
        ("Fix the hooks\nmore", "Fix the hooks"),
        (
            "Context:\n\nCAMPAIGN-01\n\nMission\n\nMake State and Memory work.\n\nMore.",
            "CAMPAIGN-01 | Mission | Make State and Memory work.",
        ),
        ("<command-name>/lcto</command-name>\ngo", "go"),
        ("<only>\n\n", ""),
        ("Why does this fail:\ntrace", "Why does this fail:"),
        ("word " * 300, ("word " * 300).strip()[:500]),
    ],
)
def test_the_objective_says_what_the_work_is(prompt: str, objective: str) -> None:
    assert session_state.objective_of(prompt) == objective


def test_a_multi_repository_root_records_the_repositories_worked_in(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The workspace root holding several checkouts is not itself a repository."""
    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    port, env = FakePort(), _cloud(tmp_path)
    session_state.handle(_event("SessionStart", root), env=env, port_factory=lambda _t: port)
    assert port.payload("sess-1")["repositories"] == []
    _git(repo, "remote", "set-url", "origin", "https://github.com/Quantum-L9/Example.git")
    for _ in range(2):
        assert (
            session_state.handle(_post(repo, "ls"), env=env, port_factory=lambda _t: port) is None
        )
    session_state.handle(_event("Stop", root), env=env, port_factory=lambda _t: port)
    assert port.payload("sess-1")["repositories"] == ["Quantum-L9/Example"]


def test_no_home_means_no_marker_and_nothing_fails(repo: Path) -> None:
    port = FakePort()
    line = session_state.handle(_event("SessionStart", repo), env=ON, port_factory=lambda _t: port)
    assert line is not None and line.endswith("created")
    assert session_state.read_marker("sess-1", ON) == {}


# --------------------------------------------------------------------------- pushes


def _post(cwd: Path, command: str, **response: Any) -> dict[str, Any]:
    return _event(
        "PostToolUse",
        cwd,
        tool_name="Bash",
        tool_input={"command": command},
        tool_response={"stdout": "", "stderr": "", "interrupted": False, **response},
    )


def test_a_make_pr_push_records_once(repo: Path) -> None:
    port = FakePort()
    head = _git(repo, "rev-parse", "HEAD")
    _receipt(repo, head)
    event = _post(Path("/"), f"PR_REMEDIATE=1 make -C /root/.cursor-governance pr WS={repo}")
    line = session_state.handle(event, env=ON, port_factory=lambda _t: port)
    assert line is not None and f"recorded make-pr {head[:12]}" in line
    record = port.payload("sess-1")
    jsonschema.validate(record, SCHEMA)
    (push,) = record["pushes"]
    assert push["kind"] == "make-pr"
    assert push["head_sha"] == head and push["branch"] == "feat" and push["base"] == "main"
    assert push["pr"] == {"repo": "Quantum-L9/Example", "number": 42}
    assert record["owned_prs"] == [{"repo": "Quantum-L9/Example", "number": 42}]
    again = session_state.handle(event, env=ON, port_factory=lambda _t: port)
    assert again is not None and "already recorded" in again
    assert len(port.payload("sess-1")["pushes"]) == 1


def test_a_git_push_records_once(repo: Path) -> None:
    port = FakePort()
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/feat")
    head = _git(repo, "rev-parse", "HEAD")
    line = session_state.handle(
        _post(repo, "git push origin feat"), env=ON, port_factory=lambda _t: port
    )
    assert line is not None and f"recorded git-push {head[:12]}" in line
    (push,) = port.payload("sess-1")["pushes"]
    jsonschema.validate(port.payload("sess-1"), SCHEMA)
    assert push["kind"] == "git-push" and push["branch"] == "feat" and push["head_sha"] == head
    session_state.handle(_post(repo, "git push origin feat"), env=ON, port_factory=lambda _t: port)
    assert len(port.payload("sess-1")["pushes"]) == 1


def test_a_failed_push_records_nothing(repo: Path) -> None:
    port = FakePort()
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/feat")
    # Reported failure.
    assert (
        session_state.handle(
            _post(repo, "git push origin feat", exit_code=1), env=ON, port_factory=lambda _t: port
        )
        is None
    )
    # Exit 0 claimed, but the remote does not hold the local head: not proven, not recorded.
    (repo / "b.txt").write_text("b\n")
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-q", "-m", "b")
    assert (
        session_state.handle(
            _post(repo, "git push origin feat"), env=ON, port_factory=lambda _t: port
        )
        is None
    )
    # make pr with no fresh receipt: nothing was published.
    assert (
        session_state.handle(
            _post(repo, f"make -C /gov pr WS={repo}"), env=ON, port_factory=lambda _t: port
        )
        is None
    )
    assert port.calls == []


def test_commands_that_are_not_pushes_record_nothing(repo: Path) -> None:
    port = FakePort()
    for command in ("git status", "make test", "echo push", "git log --oneline pr"):
        assert (
            session_state.handle(_post(repo, command), env=ON, port_factory=lambda _t: port) is None
        )
    assert port.calls == []


@pytest.mark.parametrize(
    ("command", "kind"),
    [
        ("make pr", "make-pr"),
        ("PR_REMEDIATE=1 make -C /gov pr WS=/w", "make-pr"),
        ("l9 pr", "make-pr"),
        ("cd /w && git push", "git-push"),
        ("git -C /w push origin HEAD:feat", "git-push"),
        ("make -C pr test", None),
        ("git status && echo push", None),
    ],
)
def test_push_classification(command: str, kind: str | None) -> None:
    found = session_state.classify_push(command, Path("/"))
    assert (found or {}).get("kind") == kind


# --------------------------------------------------------------------------- notes

DECISION = '"merged" - .github#461 is admitted (source: operator chat, 2026-12-25)'


@pytest.fixture
def held(repo: Path) -> FakePort:
    """A State holding the record a SessionStart hook created."""
    port = FakePort()
    session_state.handle(_event("SessionStart", repo), env=ON, port_factory=lambda _t: port)
    port.calls.clear()
    return port


def _cli(port: FakePort, *argv: str, env: dict[str, str] | None = None) -> int:
    source = {**ON, "CLAUDE_CODE_SESSION_ID": "sess-1"} if env is None else env
    return session_state.main(list(argv), env=source, port_factory=lambda _t: port)


def _writes(port: FakePort) -> list[str]:
    return [action for action, _ in port.calls if action != "state.get"]


def test_note_fills_only_the_continuation_fields(held: FakePort, capsys: Any) -> None:
    before = dict(held.payload("sess-1"))
    assert _cli(held, "note", "--decision", DECISION, "--unfinished", " a\n b ", "--next", "n") == 0
    assert capsys.readouterr().out == "L9 session state: l9.session/sess-1/session rev 2 noted\n"
    after = held.payload("sess-1")
    jsonschema.validate(after, SCHEMA)
    assert after == {
        **before,
        "decisions": [DECISION],
        "unfinished_work": ["a b"],
        "next_action": "n",
        "updated_at": after["updated_at"],
    }
    assert after["grants_permission"] is False

    assert _cli(held, "note", "--done", "a b", "--unfinished", "c", "--next", "m") == 0
    after = held.payload("sess-1")
    assert (after["unfinished_work"], after["next_action"]) == (["c"], "m")
    assert after["decisions"] == [DECISION]


def test_a_repeated_note_writes_nothing(held: FakePort, capsys: Any) -> None:
    for _ in range(2):
        assert _cli(held, "note", "--decision", DECISION, "--decision", DECISION) == 0
    assert held.payload("sess-1")["decisions"] == [DECISION]
    assert _writes(held) == ["state.transition"]
    assert "rev 2 already says this" in capsys.readouterr().out


def test_a_note_moves_the_records_time(
    held: FakePort, capsys: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A successor reads ``updated_at``; a note used to leave it at the last hook run."""
    monkeypatch.setattr(session_state, "_now", lambda: "2099-01-01T00:00:00Z")
    assert _cli(held, "note", "--next", "n") == 0
    assert held.payload("sess-1")["updated_at"] == "2099-01-01T00:00:00Z"
    monkeypatch.setattr(session_state, "_now", lambda: "2099-01-01T00:05:00Z")
    assert _cli(held, "note", "--next", "n") == 0
    assert held.payload("sess-1")["updated_at"] == "2099-01-01T00:00:00Z", "nothing changed"
    assert "rev 2 already says this" in capsys.readouterr().out


def test_the_oldest_entries_beyond_the_bound_are_dropped_and_named(
    held: FakePort, capsys: Any
) -> None:
    many = [arg for n in range(50) for arg in ("--unfinished", f"task {n}")]
    assert _cli(held, "note", *many) == 0
    assert "dropped" not in capsys.readouterr().out
    assert _cli(held, "note", "--unfinished", "task 50", "--unfinished", "task 51") == 0
    after = held.payload("sess-1")
    jsonschema.validate(after, SCHEMA)
    assert after["unfinished_work"] == [f"task {n}" for n in range(2, 52)]
    assert capsys.readouterr().out.splitlines()[1:] == [
        "dropped oldest unfinished_work: task 0",
        "dropped oldest unfinished_work: task 1",
    ]


def test_every_hook_keeps_what_was_noted(repo: Path, held: FakePort) -> None:
    assert _cli(held, "note", "--decision", DECISION, "--unfinished", "u", "--next", "n") == 0
    for name in ("UserPromptSubmit", "Stop", "SessionEnd", "SessionStart"):
        session_state.handle(_event(name, repo), env=ON, port_factory=lambda _t: held)
        after = held.payload("sess-1")
        jsonschema.validate(after, SCHEMA)
        assert after["decisions"] == [DECISION], name
        assert (after["unfinished_work"], after["next_action"]) == (["u"], "n"), name


@pytest.mark.parametrize("races", [1, 2])
def test_a_note_keeps_a_concurrent_hook_write_or_fails(
    held: FakePort, capsys: Any, races: int
) -> None:
    real = held.call
    left = {"races": races}

    def racing(action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "state.transition" and left["races"]:
            left["races"] -= 1
            key = (request["scope_ref"], request["object_id"])
            record = held.records[key]
            hooked = dict(record["payload"], holds=[f"hook {left['races']}"], decisions=["theirs"])
            ref = held._ref(key, record["ref"]["revision"] + 1, hooked)
            held.records[key] = {"ref": ref, "payload": hooked}
        return real(action, request)

    held.call = racing  # type: ignore[method-assign]
    code = _cli(held, "note", "--decision", DECISION)
    after = held.payload("sess-1")
    assert after["holds"] == ["hook 0"]
    if races == 1:
        assert code == 0 and after["decisions"] == ["theirs", DECISION]
    else:
        assert code == 1 and after["decisions"] == ["theirs"]
        assert "changed twice" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "reason"),
    [
        ([], "nothing to record"),
        (["--next", "  "], "--next is empty"),
        (["--next", "x" * 501], "501 characters"),
        (["--done", "never recorded"], "names no unfinished entry"),
        (["--decision", "ship it"], "(source: ...)"),
        (["--unfinished", "ok", "--next", "use ghp_" + "a" * 36], "credential"),
        (["--decision", "password" + "=hunter22 (source: chat)"], "credential"),
    ],
)
def test_a_refused_note_is_one_line_and_changes_nothing(
    held: FakePort, capsys: Any, argv: list[str], reason: str
) -> None:
    assert _cli(held, "note", *argv) == 1
    err = capsys.readouterr().err
    assert reason in err and len(err.splitlines()) == 1
    assert "hunter22" not in err and "ghp_" not in err
    assert _writes(held) == []


def test_a_sha_a_path_and_a_link_are_not_credentials(held: FakePort) -> None:
    text = f"admitted {'a1' * 20} per ops/x.py https://github.com/Quantum-L9/.github/pull/461"
    assert _cli(held, "note", "--unfinished", text) == 0


@pytest.mark.parametrize("command", [["note", "--next", "n"], ["show"]])
def test_no_record_no_session_or_switch_off_fails_and_creates_nothing(
    capsys: Any, command: list[str]
) -> None:
    port = FakePort()
    assert _cli(port, *command) == 1
    assert "State holds no record" in capsys.readouterr().err
    assert _writes(port) == [] and port.records == {}
    port.calls.clear()
    assert _cli(port, *command, env=ON) == 1
    assert "no session" in capsys.readouterr().err
    assert _cli(port, *command, "--session", "sess-1", env={}) == 1
    assert "L9_SESSION_STATE is off" in capsys.readouterr().err
    assert port.calls == []


def test_state_unavailable_fails_the_command(capsys: Any) -> None:
    def factory(_tenant: str) -> Any:
        raise backend.StateUnavailable("l9-state client not installed (l9_state)")

    argv = ["note", "--session", "sess-1", "--next", "n"]
    assert session_state.main(argv, env=ON, port_factory=factory) == 1
    err = capsys.readouterr().err
    assert "client not installed" in err and len(err.splitlines()) == 1


def test_show_prints_the_record_and_what_it_authorizes(held: FakePort, capsys: Any) -> None:
    assert _cli(held, "show") == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["record"] == held.payload("sess-1") and shown["revision"] == 1
    assert shown["authorizes"].startswith("nothing")
    assert _writes(held) == []


def test_no_gate_reads_the_session_record() -> None:
    """A recorded decision is not authority: nothing that permits an action can see it."""
    hooks = REPO_ROOT / "environment/agents/adapters/claude-code/hooks"
    autonomy = REPO_ROOT / "ops/autonomy"
    gates = {
        *autonomy.glob("*gate*.py"),
        *(REPO_ROOT / "ops/hooks").glob("*gate*"),
        *hooks.glob("*gate*"),
        *(REPO_ROOT / "ops/make").glob("*.mk"),
        hooks / "operator_merge_instruction_wrap.py",
        *(
            autonomy / name
            for name in (
                "authorize_merge.py",
                "stack_safe_merge.py",
                "operator_merge_instruction.py",
                "l4_local.py",
            )
        ),
        REPO_ROOT / "ops/scripts/open_pr_after_gate.sh",
        REPO_ROOT / "ops/scripts/run_pr_gate.sh",
    }
    assert {autonomy / "merge_gate.py", autonomy / "first_publication_gate.py"} <= gates
    record = re.compile(
        r"l9\.session\b|session-aggregate|\bunfinished_work\b|\bnext_action\b"
        r"|(?:from|import) (?:ops\.autonomy\.)?session_state\b|autonomy/session_state\.py"
    )
    for path in sorted(p for p in gates if p.is_file()):
        assert not record.search(path.read_text(encoding="utf-8")), path
    for path in gates:
        assert path.is_file() or path.is_dir(), f"{path} moved; name its successor here"


# --------------------------------------------------------------------------- publication guard

PUBLICATION_PATHS = (
    "Makefile",
    "ops/scripts/open_pr_after_gate.sh",
    "ops/scripts/run_pr_gate.sh",
    "ops/scripts/write_pr_summary.py",
    "environment/agents/adapters/claude-code/hooks/pr_summary_posttool.py",
)


def test_governed_claude_settings_turn_the_state_switches_on() -> None:
    """FO-16 (2026-12-21): the governed env sets both State switches; unset stays off."""
    for path in (
        REPO_ROOT
        / "environment"
        / "agents"
        / "adapters"
        / "claude-code"
        / "settings.template.json",
        REPO_ROOT / ".claude" / "settings.json",
    ):
        env = json.loads(path.read_text(encoding="utf-8"))["env"]
        assert env.get("L9_SESSION_STATE") == "1", path
        assert env.get("L9_CTO_STATE_BACKEND") == "1", path
    assert not session_state.switch_on({})


def test_no_publication_path_file_is_touched_by_this_lane() -> None:
    """The lane's code names no publication-path file; with origin/main, none is in the diff."""
    for path in (Path(session_state.__file__), HOOK):
        text = path.read_text()
        for name in ("scripts/open_pr_after_gate", "scripts/run_pr_gate", "ops/make/"):
            assert name not in text, (path, name)
    base = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "merge-base", "HEAD", "origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    if base.returncode != 0:
        return  # a shallow CI checkout has no merge base; the static check above still ran
    changed = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "diff", "--name-only", base.stdout.strip(), "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    lane = {
        "ops/autonomy/session_state.py",
        "environment/agents/adapters/claude-code/hooks/session_state_hook.py",
    }
    if not lane & set(changed):
        return  # HEAD is not this lane's branch (e.g. after merge); nothing to compare
    touched = [p for p in changed if p in PUBLICATION_PATHS or p.startswith("ops/make/")]
    assert touched == [], touched


@pytest.mark.parametrize("said", ["refused (HTTP 403)", "no node (HTTP 503)", "deadline elapsed"])
@pytest.mark.parametrize("prompt", ["Make it durable.", "Campaign: C-1\nLane: L-1\nGo."])
def test_with_the_locked_client_present_a_failing_state_never_says_rebuild(
    repo: Path, said: str, prompt: str
) -> None:
    """Only a missing client is cured by the environment; any other failure names itself."""
    port = FakePort()
    port.call = lambda *_a: (_ for _ in ()).throw(RuntimeError(said))  # type: ignore[method-assign]
    event = {**_event("UserPromptSubmit", repo), "prompt": prompt}
    out = str(session_state.handle(event, env=ON, port_factory=lambda _t: port))
    assert said in out
    assert "not installed" not in out and "venv" not in out and "make -C" not in out
