"""Claude Code SessionEnd parity with Cursor's sessionEnd (session_end_close.py).

Every Claude session, published or not, parks what it authored on
``refs/l9/preserved/session/<sid>`` and closes its continuation under the
``claude-session-end`` envelope. Preserve runs against a real temporary git
repository; only the memory close is stubbed and counted.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

CLAUDE_DIR = Path(__file__).resolve().parent.parent
HOOKS = CLAUDE_DIR / "hooks"
REPO_ROOT = CLAUDE_DIR.parents[3]
TEMPLATE = CLAUDE_DIR / "settings.template.json"


def _load() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        "session_end_close", HOOKS / "session_end_close.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "--quiet", "-b", "main")
    _git(root, "config", "user.email", "t@example.invalid")
    _git(root, "config", "user.name", "t")
    (root / "kept.txt").write_text("base\n", encoding="utf-8")
    _git(root, "add", "kept.txt")
    _git(root, "commit", "--quiet", "-m", "base")
    return root.resolve()


def _record_write(repo: Path, ledger_home: Path, session: str, rel: str) -> None:
    sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
    from session_authored_ledger import record_event

    (repo / rel).write_text("authored by this session\n", encoding="utf-8")
    event = {
        "session_id": session,
        "cwd": str(repo),
        "hook_event_name": "PostToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(repo / rel), "content": "x"},
    }
    assert record_event(event, home=ledger_home)["paths"] == [rel]


def test_preserve_parks_only_this_sessions_paths_and_never_touches_the_tree(
    repo: Path, tmp_path: Path
) -> None:
    hook = _load()
    ledger_home = tmp_path / "ledger"
    _record_write(repo, ledger_home, "sess-1", "authored.txt")
    (repo / "foreign.txt").write_text("another chat's dirt\n", encoding="utf-8")
    status_before = _git(repo, "status", "--porcelain")
    head_before = _git(repo, "rev-parse", "HEAD")

    event = {"session_id": "sess-1", "cwd": str(repo), "reason": "prompt_input_exit"}
    receipt = hook.preserve(event, ledger_home=ledger_home)

    assert receipt["applied"] is True, receipt
    assert receipt["ref"] == "refs/l9/preserved/session/sess-1"
    parked = _git(repo, "ls-tree", "-r", "--name-only", receipt["ref"]).splitlines()
    assert "authored.txt" in parked and "foreign.txt" not in parked
    assert _git(repo, "status", "--porcelain") == status_before
    assert _git(repo, "rev-parse", "HEAD") == head_before
    assert _git(repo, "remote") == ""  # nothing to push to, and nothing pushed


def test_close_runs_every_root_under_claude_session_end_without_a_publication(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hook = _load()
    # Automatic SessionEnd writes are default off since MEM16 (§8.18); this
    # test pins the behaviour with the switch on, which is main's behaviour.
    monkeypatch.setenv("L9_MEMORY_SESSION_END_WRITES", "1")
    calls: list[dict] = []
    fake = types.ModuleType("ops.graphiti.hydration.close_session")
    fake.close_session = lambda **kw: calls.append(kw) or {"status": "closed_canonically"}
    monkeypatch.setitem(sys.modules, "ops.graphiti.hydration.close_session", fake)
    monkeypatch.setattr(hook.st, "bind_identity_env", lambda: "claude-code")
    monkeypatch.setattr(hook.mb, "ensure_importable", lambda: None)
    monkeypatch.setattr(hook, "close_roots", lambda _e, _s: [repo])

    statuses = hook.close(
        {"session_id": "sess-1", "cwd": str(repo), "reason": "clear", "transcript_path": "/t"},
        "sess-1",
    )

    assert statuses == [f"{repo.name}=closed_canonically"]
    (call,) = calls
    assert call["surface"] == "claude-session-end"
    assert call["reason"] == "session_end:clear"
    assert call["session_id"] == "sess-1" and call["agent_id"] == "claude-code"
    assert call["transcript_path"] == "/t"
    assert "publication" not in call and "handoff" not in call


def test_close_writes_nothing_without_a_derived_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    hook = _load()
    monkeypatch.setenv("L9_MEMORY_SESSION_END_WRITES", "1")
    monkeypatch.setattr(hook.st, "bind_identity_env", lambda: "")
    monkeypatch.setattr(hook.st, "unresolved_identity_reason", lambda: "no host markers")
    statuses = hook.close({"session_id": "s"}, "s")
    assert statuses == ["identity_unresolved (no host markers)"]


@pytest.mark.parametrize(
    "payload",
    [
        {"session_id": "s", "agent_type": "subagent", "cwd": "/x"},
        {"session_id": "s", "is_background_agent": True, "cwd": "/x"},
        {"cwd": "/x"},
    ],
)
def test_subagents_and_payloads_without_a_session_close_nothing(
    payload: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    hook = _load()
    touched: list[str] = []
    monkeypatch.setattr(hook, "preserve", lambda *_a, **_k: touched.append("preserve") or {})
    monkeypatch.setattr(hook, "close", lambda *_a, **_k: touched.append("close") or [])
    monkeypatch.setattr(hook, "_event", lambda: dict(payload))
    assert hook.main() == 0
    assert touched == []


def test_authored_paths_wrap_records_a_claude_write_into_the_session_ledger(
    repo: Path, tmp_path: Path
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (repo / "new.py").write_text("x = 1\n", encoding="utf-8")
    payload = {
        "session_id": "sess-wrap",
        "cwd": str(repo),
        "hook_event_name": "PostToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(repo / "new.py"), "content": "x = 1\n"},
    }
    proc = subprocess.run(
        [sys.executable, str(HOOKS / "session_authored_paths_wrap.py")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(home)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    ledger = json.loads(
        (home / ".cursor" / "l9" / "sessions" / "sess-wrap" / "authored.json").read_text("utf-8")
    )
    assert ledger["paths"] == ["new.py"]


def test_template_registers_session_end_and_authored_path_recording() -> None:
    hooks = json.loads(TEMPLATE.read_text(encoding="utf-8"))["hooks"]
    registered = [h for group in hooks["SessionEnd"] for h in group["hooks"]]
    # session_state_hook.py (STATE-SESSION-HOOKS, off by default) is the only other one.
    assert [h["command"].rsplit(" ", 1)[-1].rstrip("'") for h in registered] == [
        "session_end_close.py",
        "session_state_hook.py",
    ]
    end = registered[0]
    assert "--class observer session_end_close.py" in end["command"]
    # Claude Code caps the SessionEnd budget at 60 s; the default is 1.5 s.
    assert end["timeout"] == 60
    recorders = [
        group
        for group in hooks["PostToolUse"]
        for h in group["hooks"]
        if "session_authored_paths_wrap.py" in h["command"]
    ]
    assert len(recorders) == 1
    assert set(recorders[0]["matcher"].split("|")) >= {"Write", "Edit", "MultiEdit"}


# ---------------------------------------------------------------------------
# MEM-G11 / operator decision MEM16 (CANONICAL_LAW §8.18): automatic SessionEnd
# Memory writes are default off. Preserve still runs; Memory is never called;
# the relay queue is left exactly as it was.
# ---------------------------------------------------------------------------


def _forbid_memory(monkeypatch: pytest.MonkeyPatch, hook: types.ModuleType) -> list[str]:
    touched: list[str] = []

    def _boom(*_a: object, **_k: object) -> object:
        touched.append("memory")
        raise AssertionError("Memory touched while automatic writes are off")

    fake = types.ModuleType("ops.graphiti.hydration.close_session")
    fake.close_session = _boom
    monkeypatch.setitem(sys.modules, "ops.graphiti.hydration.close_session", fake)
    monkeypatch.setattr(hook.st, "bind_identity_env", _boom)
    monkeypatch.setattr(hook.mb, "ensure_importable", _boom)
    return touched


@pytest.mark.parametrize("value", ["0", " 0 "])
def test_session_end_explicit_zero_makes_no_memory_call(
    value: str, repo: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """CANONICAL_LAW MEMORY_ON_V1: only an explicit ``0`` turns the automatic close off."""
    hook = _load()
    monkeypatch.setenv("L9_MEMORY_SESSION_END_WRITES", value)
    touched = _forbid_memory(monkeypatch, hook)
    statuses = hook.close({"session_id": "s", "cwd": str(repo)}, "s")
    assert statuses == ["writes_off (L9_MEMORY_SESSION_END_WRITES=0)"]
    assert touched == []
    err = capsys.readouterr().err
    assert "L9_MEMORY_SESSION_END_WRITES" in err
    assert len([line for line in err.splitlines() if "Memory close off" in line]) == 1


@pytest.mark.parametrize("value", [None, "", "1", "true", "yes", " 2 "])
def test_session_end_writes_default_on_reach_memory(
    value: str | None, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unset, empty or any value but ``0`` is ON (M-DIR-CG-26, MEMORY_ON_V1 item 1)."""
    hook = _load()
    if value is None:
        monkeypatch.delenv("L9_MEMORY_SESSION_END_WRITES", raising=False)
    else:
        monkeypatch.setenv("L9_MEMORY_SESSION_END_WRITES", value)
    touched = _forbid_memory(monkeypatch, hook)
    with pytest.raises(AssertionError, match="Memory touched"):
        hook.close({"session_id": "s", "cwd": str(repo)}, "s")
    assert touched == ["memory"]


def test_session_end_off_still_preserves_and_leaves_the_relay_queue_untouched(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hook = _load()
    monkeypatch.setenv("L9_MEMORY_SESSION_END_WRITES", "0")
    touched = _forbid_memory(monkeypatch, hook)
    relay = repo / ".l9" / "memory" / "relay"
    relay.mkdir(parents=True)
    outbox = relay / "outbox.jsonl"
    outbox.write_text('{"id": "owed-1", "operation": "close"}\n', encoding="utf-8")
    before = {p.name: p.read_bytes() for p in relay.iterdir()}
    preserved: list[str] = []
    monkeypatch.setattr(hook, "preserve", lambda *_a, **_k: preserved.append("p") or {})
    monkeypatch.setattr(
        hook, "_event", lambda: {"session_id": "sess-off", "cwd": str(repo), "reason": "exit"}
    )

    monkeypatch.setattr(hook, "start_telemetry", lambda _sid: None)

    assert hook.main() == 0

    assert preserved == ["p"], "local preserve is not a Memory write and still runs"
    assert touched == []
    assert {p.name: p.read_bytes() for p in relay.iterdir()} == before


# The Cursor sessionEnd script carries the same switch. It runs here as a copy
# inside a temporary governance tree whose hydration CLI only records its argv,
# so the test proves which Memory operations the script would invoke.
CURSOR_HOOKS = REPO_ROOT / "ops" / "hooks"
_FAKE_CLI = """
import json, os, sys
with open(os.environ["FAKE_CLI_LOG"], "a", encoding="utf-8") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[1:2] == ["close"]:
    print(json.dumps({"status": "closed_canonically", "write_count": 1}))
"""


def _cursor_tree(tmp_path: Path) -> Path:
    gov = tmp_path / "gov"
    hooks = gov / "ops" / "hooks"
    hooks.mkdir(parents=True)
    for name in ("graphiti-session-end.sh", "graphiti_common.sh"):
        (hooks / name).write_bytes((CURSOR_HOOKS / name).read_bytes())
    hydration = gov / "ops" / "graphiti" / "hydration"
    hydration.mkdir(parents=True)
    for package in (gov / "ops", gov / "ops" / "graphiti", hydration):
        (package / "__init__.py").write_text("", encoding="utf-8")
    (hydration / "cli.py").write_text(_FAKE_CLI, encoding="utf-8")
    (hydration / "archive_transcript.py").write_text("", encoding="utf-8")
    return gov


def _run_cursor_session_end(tmp_path: Path, switch: str | None) -> list[str]:
    gov = _cursor_tree(tmp_path)
    repo = tmp_path / "cursor-repo"
    relay = repo / ".l9" / "memory" / "relay"
    relay.mkdir(parents=True)
    (relay / "outbox.jsonl").write_text('{"id": "owed-1"}\n', encoding="utf-8")
    before = (relay / "outbox.jsonl").read_bytes()
    log = tmp_path / "cli.log"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "CURSOR_PROJECT_DIR": str(repo),
        "CURSOR_CONVERSATION_ID": "conv-1",
        "FAKE_CLI_LOG": str(log),
        "TMPDIR": str(tmp_path),
    }
    if switch is not None:
        env["L9_MEMORY_SESSION_END_WRITES"] = switch
    subprocess.run(
        ["bash", str(gov / "ops" / "hooks" / "graphiti-session-end.sh")],
        input="",
        text=True,
        env=env,
        capture_output=True,
        check=True,
        timeout=60,
    )
    assert (relay / "outbox.jsonl").read_bytes() == before, "relay queue must stay owed"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


@pytest.mark.parametrize("switch", ["0", " 0"])
def test_cursor_session_end_explicit_zero_invokes_no_memory_operation(
    tmp_path: Path, switch: str
) -> None:
    calls = _run_cursor_session_end(tmp_path, switch)
    operations = [line.split()[0] for line in calls]
    assert "close" not in operations
    assert "fallback-write" not in operations
    assert "retry-close" not in operations
    # Only the local skip receipt is recorded; it is not a Memory operation.
    assert operations == ["record-skip"]
    assert "--status skipped_disabled" in calls[0]


@pytest.mark.parametrize("switch", [None, "", "1", "yes"])
def test_cursor_session_end_default_on_closes(tmp_path: Path, switch: str | None) -> None:
    """Cursor sessionEnd closes unless the switch is exactly ``0`` (MEMORY_ON_V1 item 1)."""
    calls = _run_cursor_session_end(tmp_path, switch)
    operations = [line.split()[0] for line in calls]
    assert operations == ["close"]
    assert "--project-dir" in calls[0] and "--session-id conv-1" in calls[0]


# --- the CI Debt LSP's queued events leave with the session ------------------


def test_a_session_end_sends_the_queued_events_beside_the_close(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    hook = _load()
    order: list[str] = []
    seen = tmp_path / "seen.json"
    stub = tmp_path / "pack.py"
    stub.write_text(
        "import json, os, sys\n"
        f"open({str(seen)!r}, 'w').write(json.dumps("
        "[sys.argv[1:], os.environ['CLAUDE_CODE_SESSION_ID']]))\n"
        "print('lsp-telemetry: 2 undelivered')\n"
    )
    real = hook.start_telemetry
    monkeypatch.setattr(hook, "DEFENSE_PACK", stub)
    monkeypatch.setattr(hook, "start_telemetry", lambda sid: order.append("telemetry") or real(sid))
    monkeypatch.setattr(hook, "preserve", lambda _e: order.append("preserve") or {})
    monkeypatch.setattr(hook, "close", lambda _e, _s: order.append("close") or ["r=ok"])
    monkeypatch.setattr(hook, "_event", lambda: {"session_id": "sess-9", "cwd": str(tmp_path)})
    assert hook.main() == 0
    assert order == ["preserve", "telemetry", "close"], "the network close never delays it"
    assert json.loads(seen.read_text()) == [["deliver", "--at-end"], "sess-9"]
    assert "2 undelivered" in capsys.readouterr().err


def test_a_missing_or_slow_delivery_never_fails_the_session_end(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    hook = _load()
    monkeypatch.setattr(hook, "DEFENSE_PACK", tmp_path / "absent.py")
    assert hook.start_telemetry("s") is None
    slow = tmp_path / "slow.py"
    slow.write_text("import time\ntime.sleep(20)\n")
    monkeypatch.setattr(hook, "DEFENSE_PACK", slow)
    worker = hook.start_telemetry("s")
    assert "still sending" in hook.telemetry_result(worker, 0.2)
    worker.kill()
    worker.wait()
