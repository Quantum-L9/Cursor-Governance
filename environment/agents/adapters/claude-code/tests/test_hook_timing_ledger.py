"""Hook timing ledger: the launcher records every hook run, and a timeout gets a name.

Claude Code kills a hook that outlives its ``timeout`` and says only "A hook didn't
answer in time". ``l9_hook_exec.sh`` now appends a start and an end record per run;
``ops/scripts/hook_timings.py`` names the run that was killed, never ended, or ran
past its limit; ``hook_timeout_posttool.py`` says so in the conversation.

Every launcher test runs the real launcher through bash against a fixture HOME whose
governance tree holds a fake shell hook (shell hooks dispatch without a .venv).
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
HOOKS = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
LAUNCHER = HOOKS / "l9_hook_exec.sh"
OBSERVER = HOOKS / "hook_timeout_posttool.py"
REPORT = ROOT / "ops" / "scripts" / "hook_timings.py"
TEMPLATE = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "settings.template.json"
SETTINGS = ROOT / ".claude" / "settings.json"

FAKE = "fake_timing_hook.sh"
FAKE_BODY = """#!/usr/bin/env bash
[ -n "${FAKE_PIDFILE:-}" ] && echo $$ > "$FAKE_PIDFILE"
cat
printf 'hook-said rc=%s\\n' "${FAKE_RC:-0}"
[ "${FAKE_SLEEP:-0}" = 0 ] || sleep "$FAKE_SLEEP"
exit "${FAKE_RC:-0}"
"""


def _payload(tool_use_id: str = "toolu_fix1", session: str = "sess-fix") -> str:
    return (
        json.dumps(
            {
                "session_id": session,
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "echo hi"},
                "tool_use_id": tool_use_id,
            }
        )
        + "\n\n"
    )


@pytest.fixture()
def env(tmp_path: Path) -> dict[str, str]:
    home = tmp_path / "home"
    gov = home / ".cursor-governance"
    hooks = gov / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    hooks.mkdir(parents=True)
    (gov / "CANONICAL_LAW.md").write_text("fixture\n", encoding="utf-8")
    (hooks / FAKE).write_text(FAKE_BODY, encoding="utf-8")
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    settings = {
        "hooks": {
            "PreToolUse": [
                {
                    "matcher": "Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"bash -c 'exec bash x --class gate {FAKE}'",
                            "timeout": 1,
                        }
                    ],
                }
            ]
        }
    }
    (project / ".claude" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    base = {k: v for k, v in os.environ.items() if not k.startswith(("L9_HOOK_TIMING", "FAKE_"))}
    base.update(
        HOME=str(home),
        CLAUDE_PROJECT_DIR=str(project),
        L9_HOOK_TIMING_LOG=str(tmp_path / "ledger" / "hook-timings.jsonl"),
    )
    return base


def _ledger(env: dict[str, str]) -> list[dict]:
    path = Path(env["L9_HOOK_TIMING_LOG"])
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _launch(env: dict[str, str], payload: str, **extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(LAUNCHER), "--class", "gate", FAKE],
        input=payload,
        env={**env, **extra},
        capture_output=True,
        text=True,
        timeout=30,
    )


def _report(env: dict[str, str], *args: str) -> dict:
    out = subprocess.run(
        [sys.executable, str(REPORT), "report", "--json", *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        cwd=env["CLAUDE_PROJECT_DIR"],
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _observe(env: dict[str, str], tool_use_id: str = "toolu_fix1") -> str:
    payload = {
        "session_id": "sess-fix",
        "hook_event_name": "PostToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": "echo hi"},
        "tool_response": {"stdout": "hi"},
        "tool_use_id": tool_use_id,
    }
    out = subprocess.run(
        [sys.executable, str(OBSERVER)],
        input=json.dumps(payload),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        cwd=env["CLAUDE_PROJECT_DIR"],
    )
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_fast_hook_writes_start_and_end_and_passes_bytes_through(env: dict[str, str]) -> None:
    payload = _payload()
    result = _launch(env, payload, FAKE_RC="3")
    assert result.returncode == 3
    # The hook received the payload byte for byte (trailing newlines included).
    assert result.stdout == payload + "hook-said rc=3\n"
    records = _ledger(env)
    assert [r["kind"] for r in records] == ["start", "end"]
    start, end = records
    assert start["run"] == end["run"]
    assert start["hook"] == FAKE and start["class"] == "gate"
    assert start["event"] == "PreToolUse" and start["tool"] == "Bash"
    assert start["session"] == "sess-fix" and start["tool_use_id"] == "toolu_fix1"
    assert start["ts"].endswith("Z") and isinstance(start["ts_ms"], int)
    assert end["exit"] == 3 and end["outcome"] == "exit"
    assert end["elapsed_ms"] >= 0


def test_sigterm_records_killed_and_forwards_to_hook(env: dict[str, str], tmp_path: Path) -> None:
    pidfile = tmp_path / "hook.pid"
    proc = subprocess.Popen(
        ["bash", str(LAUNCHER), "--class", "gate", FAKE],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**env, "FAKE_SLEEP": "30", "FAKE_PIDFILE": str(pidfile)},
        text=True,
    )
    assert proc.stdin is not None
    proc.stdin.write(_payload())
    proc.stdin.close()
    deadline = time.time() + 10
    while not pidfile.exists() and time.time() < deadline:
        time.sleep(0.05)
    assert pidfile.exists(), "fake hook never started"
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=10) == 143
    records = _ledger(env)
    assert [r["kind"] for r in records] == ["start", "end"]
    assert records[1]["outcome"] == "killed" and records[1]["exit"] == 143
    hook_pid = int(pidfile.read_text().strip())
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            os.kill(hook_pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        os.kill(hook_pid, signal.SIGKILL)
        pytest.fail("the hook outlived the launcher's kill")
    report = _report(env)
    assert [f["reason"] for f in report["findings"]] == ["killed"]
    assert "action NOT checked" in report["findings"][0]["line"]


def test_sigkill_leaves_start_without_end_and_report_names_it(env: dict[str, str]) -> None:
    proc = subprocess.Popen(
        ["bash", str(LAUNCHER), "--class", "gate", FAKE],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**env, "FAKE_SLEEP": "1.5"},
        text=True,
    )
    assert proc.stdin is not None
    proc.stdin.write(_payload())
    proc.stdin.close()
    deadline = time.time() + 10
    while not _ledger(env) and time.time() < deadline:
        time.sleep(0.05)
    proc.kill()
    proc.wait(timeout=10)
    time.sleep(1.6)  # let the orphaned fake hook finish; past the 1 s limit
    records = _ledger(env)
    assert [r["kind"] for r in records] == ["start"]
    finding = _report(env)["findings"][0]
    assert finding["reason"] == "no-end" and finding["hook"] == FAKE
    assert finding["timeout_s"] == 1


def test_hook_past_its_timeout_is_reported_not_checked(env: dict[str, str]) -> None:
    assert _launch(env, _payload(), FAKE_SLEEP="1.3").returncode == 0
    report = _report(env, "--since", "1h", "--session", "sess-fix")
    assert len(report["findings"]) == 1
    finding = report["findings"][0]
    assert finding["reason"] == "over-limit" and finding["timeout_s"] == 1
    assert finding["elapsed_s"] > 1
    assert f"PreToolUse {FAKE} on Bash:" in finding["line"]
    assert "> 1s (action NOT checked" in finding["line"]
    [row] = report["hooks"]
    assert row["hook"] == FAKE and row["count"] == 1 and row["margin_s"] < 0
    # Another session's view is empty.
    assert _report(env, "--session", "other")["findings"] == []
    text = subprocess.run(
        [sys.executable, str(REPORT), "report"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        cwd=env["CLAUDE_PROJECT_DIR"],
    ).stdout
    assert "did not answer in time" in text and "action NOT checked" in text


def test_observer_names_the_timed_out_hook_once(env: dict[str, str]) -> None:
    _launch(env, _payload(), FAKE_SLEEP="1.3")
    out = _observe(env)
    context = json.loads(out)["hookSpecificOutput"]
    assert context["hookEventName"] == "PostToolUse"
    line = context["additionalContext"]
    assert FAKE in line and "on Bash" in line and "toolu_fix1" in line
    assert "1s limit" in line and "NOT checked" in line
    assert _observe(env) == ""  # already named


def test_observer_still_names_a_timeout_after_the_ledger_rotates(env: dict[str, str]) -> None:
    """Review finding on #1493: rotation between the timed-out run and the
    observer moves its records to <ledger>.1; the observer must still see them."""
    rotate = {"L9_HOOK_TIMING_MAX_BYTES": "10", "L9_HOOK_TIMING_ROTATE_EVERY": "1"}
    _launch(env, _payload(), FAKE_SLEEP="1.3", **rotate)
    ledger = Path(env["L9_HOOK_TIMING_LOG"])
    assert Path(f"{ledger}.1").exists() and not ledger.exists()
    out = _observe(env)
    assert out, "the rotated timeout was not reported"
    line = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert FAKE in line and "toolu_fix1" in line and "NOT checked" in line


def test_observer_is_silent_for_a_normal_run(env: dict[str, str]) -> None:
    _launch(env, _payload("toolu_fast"))
    assert _observe(env, "toolu_fast") == ""
    # A slow run belonging to a different tool call is not this call's.
    _launch(env, _payload("toolu_slow"), FAKE_SLEEP="1.3")
    assert _observe(env, "toolu_fast") == ""


def test_unwritable_ledger_changes_nothing(env: dict[str, str], tmp_path: Path) -> None:
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file, not directory\n", encoding="utf-8")
    payload = _payload()
    baseline = _launch(env, payload, FAKE_RC="2", L9_HOOK_TIMING="0")
    broken = _launch(env, payload, FAKE_RC="2", L9_HOOK_TIMING_LOG=str(blocker / "x.jsonl"))
    assert (
        (broken.returncode, broken.stdout)
        == (baseline.returncode, baseline.stdout)
        == (
            2,
            payload + "hook-said rc=2\n",
        )
    )
    assert broken.stderr == baseline.stderr


def test_unwritable_ledger_with_forced_rotation_changes_nothing(
    env: dict[str, str], tmp_path: Path
) -> None:
    # Deterministic form of the case above: rotation is sampled 1 in
    # L9_HOOK_TIMING_ROTATE_EVERY, so forcing every end record through the size
    # probe makes an unreadable ledger hit it on every run, not 1 in 64.
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file, not directory\n", encoding="utf-8")
    payload = _payload()
    rotate = {"L9_HOOK_TIMING_ROTATE_EVERY": "1", "L9_HOOK_TIMING_MAX_BYTES": "0"}
    baseline = _launch(env, payload, FAKE_RC="2", L9_HOOK_TIMING="0")
    for _ in range(3):
        broken = _launch(
            env, payload, FAKE_RC="2", L9_HOOK_TIMING_LOG=str(blocker / "x.jsonl"), **rotate
        )
        assert (broken.returncode, broken.stdout) == (baseline.returncode, baseline.stdout)
        assert broken.stderr == baseline.stderr
    assert blocker.read_text(encoding="utf-8") == "file, not directory\n"
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("not-a-dir")) == [
        "not-a-dir"
    ]


def test_disabled_ledger_writes_nothing(env: dict[str, str]) -> None:
    assert _launch(env, _payload(), L9_HOOK_TIMING="0").returncode == 0
    assert _ledger(env) == []


def test_skip_and_fail_closed_paths_are_recorded(env: dict[str, str]) -> None:
    # A gate whose file is absent fails closed (exit 2); the run is still timed.
    result = subprocess.run(
        ["bash", str(LAUNCHER), "--class", "gate", "absent_gate.sh"],
        input=_payload(),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 2
    end = _ledger(env)[-1]
    assert end["kind"] == "end" and end["exit"] == 2 and end["hook"] == "absent_gate.sh"


def test_ledger_rotates_and_keeps_one_previous(env: dict[str, str]) -> None:
    extra = {"L9_HOOK_TIMING_MAX_BYTES": "10", "L9_HOOK_TIMING_ROTATE_EVERY": "1"}
    _launch(env, _payload(), **extra)
    _launch(env, _payload(), **extra)
    ledger = Path(env["L9_HOOK_TIMING_LOG"])
    rotated = Path(f"{ledger}.1")
    assert rotated.exists()
    # Each run's end pushed the over-size ledger to .1, replacing the previous
    # .1: the file stays bounded and holds only the latest complete run.
    assert not ledger.exists()
    kinds = [json.loads(line)["kind"] for line in rotated.read_text().splitlines()]
    assert kinds == ["start", "end"]
    assert _report(env)["runs"] == 1


@pytest.mark.parametrize("settings", [TEMPLATE, SETTINGS], ids=["template", "generated"])
def test_observer_registered_for_every_tool_with_5s_limit(settings: Path) -> None:
    data = json.loads(settings.read_text(encoding="utf-8"))
    entries = [
        (group.get("matcher"), hook)
        for group in data["hooks"]["PostToolUse"]
        for hook in group["hooks"]
        if "hook_timeout_posttool.py" in hook["command"]
    ]
    assert len(entries) == 1
    matcher, hook = entries[0]
    assert matcher in (None, "", "*")
    assert hook["timeout"] == 5
    assert "--class observer hook_timeout_posttool.py" in hook["command"]
