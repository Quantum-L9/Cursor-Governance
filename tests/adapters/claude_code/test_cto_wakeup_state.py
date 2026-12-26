"""FO-30: a CTO wake-up turn starts from State; the hook never blocks or rewrites.

Founder, 2026-12-21: "Make it mechanical" and "Just add the hook to get the desired
behavior don't block all other behavior. I might wanna add later."
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "environment/agents/adapters/claude-code/hooks/cto_wakeup_state.py"
TEMPLATE = ROOT / "environment/agents/adapters/claude-code/settings.template.json"
PROJECTED = ROOT / ".claude/settings.json"


def _module():
    spec = importlib.util.spec_from_file_location("cto_wakeup_state", HOOK)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


WAKE_PROMPT = "Hourly check. Fired by routine (trigger_id: trig_x)."


def test_wakeup_detection():
    m = _module()
    assert m.is_wakeup({"hook_event_name": "UserPromptSubmit", "prompt": WAKE_PROMPT})
    assert m.is_wakeup({"hook_event_name": "PostToolUse", "tool_name": "ReadNotifications"})
    assert not m.is_wakeup({"hook_event_name": "UserPromptSubmit", "prompt": "merge #12"})
    assert not m.is_wakeup({"hook_event_name": "PostToolUse", "tool_name": "Bash"})


def test_cto_wakeup_injects_state_context(monkeypatch):
    m = _module()
    monkeypatch.setattr(m, "cto_session", lambda event: "session_cto")
    calls: list[list[str]] = []

    def fake_run(args, timeout, workspace=None):
        calls.append(args)
        return f"out:{args[0]}"

    monkeypatch.setattr(m, "_run", fake_run)
    out = m.handle({"hook_event_name": "UserPromptSubmit", "prompt": WAKE_PROMPT})
    assert out is not None
    spec = out["hookSpecificOutput"]
    assert spec["hookEventName"] == "UserPromptSubmit"
    ctx = spec["additionalContext"]
    for section in ("inbox", "ledger pending", "decisions pending", "pool"):
        assert f"## {section}" in ctx
    assert ["inbox", "read", "--session", "session_cto"] in calls
    # Context only: no decision, no block, no rewritten prompt.
    assert set(out) == {"hookSpecificOutput"}
    assert set(spec) == {"hookEventName", "additionalContext"}


def test_not_a_cto_is_a_no_op(monkeypatch):
    m = _module()
    monkeypatch.setattr(m, "cto_session", lambda event: None)
    assert m.handle({"hook_event_name": "PostToolUse", "tool_name": "ReadNotifications"}) is None


def test_ordinary_prompt_is_a_no_op(monkeypatch):
    m = _module()
    monkeypatch.setattr(m, "cto_session", lambda event: (_ for _ in ()).throw(AssertionError))
    assert m.handle({"hook_event_name": "UserPromptSubmit", "prompt": "status?"}) is None


def test_failure_is_one_line_exit_zero():
    payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "not a wakeup"})
    done = subprocess.run(
        [sys.executable, str(HOOK)], input=payload, capture_output=True, text=True, timeout=30
    )
    assert done.returncode == 0
    assert done.stdout.strip() == ""
    bad = subprocess.run(
        [sys.executable, str(HOOK)], input="{not json", capture_output=True, text=True, timeout=30
    )
    assert bad.returncode == 0


def _commands(settings: dict, event: str, matcher: str | None) -> list[str]:
    out = []
    for entry in settings["hooks"][event]:
        if entry.get("matcher") == matcher:
            out += [h["command"] for h in entry["hooks"]]
    return out


def test_wired_as_observer_on_both_events():
    for path in (TEMPLATE, PROJECTED):
        settings = json.loads(path.read_text(encoding="utf-8"))
        ups = _commands(settings, "UserPromptSubmit", None)
        rn = _commands(settings, "PostToolUse", "ReadNotifications")
        for cmds in (ups, rn):
            hit = [c for c in cmds if "cto_wakeup_state.py" in c]
            assert hit, path
            assert all("--class observer" in c for c in hit)


# L9-CTO-OPERATIONAL-CONVERGENCE-01: the hook read the governance clone it is installed from,
# so a CTO working in any other workspace was not recognised and no campaign was read.


def _cto_workspace(tmp_path, monkeypatch, sid="session_wake"):
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
    import cto_mode

    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid)
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_REMOTE_SESSION_ID", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    ws = tmp_path / "workspace"
    ws.mkdir()
    cto_mode.request(ws, session_id=sid)
    return ws, sid


def test_the_cto_is_recognised_in_its_own_workspace(tmp_path, monkeypatch):
    m = _module()
    ws, sid = _cto_workspace(tmp_path, monkeypatch)
    assert ws != m.ROOT
    event = {"hook_event_name": "UserPromptSubmit", "prompt": WAKE_PROMPT, "session_id": sid}
    # Negative control: with no workspace on the event the hook can only look at the
    # governance clone, which does not hold this session's marker.
    assert m.workspace_of(event) == m.ROOT
    assert m.cto_session(event) is None
    assert m.workspace_of({**event, "cwd": str(ws)}) == ws
    assert m.cto_session({**event, "cwd": str(ws)}) == sid
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(ws))
    assert m.cto_session(event) == sid
    assert m.workspace_of({**event, "cwd": str(tmp_path / "gone")}) == ws


def test_state_is_read_from_the_cto_workspace(tmp_path, monkeypatch):
    m = _module()
    ws, sid = _cto_workspace(tmp_path, monkeypatch)
    seen = []

    class _Done:
        stdout, stderr = "ok", ""

    def fake_subprocess_run(cmd, **kwargs):
        seen.append(cmd)
        return _Done()

    monkeypatch.setattr(m.subprocess, "run", fake_subprocess_run)
    out = m.handle(
        {
            "hook_event_name": "PostToolUse",
            "tool_name": "ReadNotifications",
            "session_id": sid,
            "cwd": str(ws),
        }
    )
    assert out is not None
    assert len(seen) == 4
    for cmd in seen:
        assert cmd[1] == str(m.ROOT / "ops" / "autonomy" / "cto_campaign.py")
        assert cmd[cmd.index("--workspace") + 1] == str(ws)
