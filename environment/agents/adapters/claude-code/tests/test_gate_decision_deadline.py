#!/usr/bin/env python3
"""The Claude execution gate decides within its budget, or denies (lane GATE-TIMEOUT-FAIL-OPEN).

Claude Code cancels a PreToolUse hook that outlives its registered ``timeout``
and, unless the registration sets ``onFailure: "block"``, runs the tool call
unchecked (https://code.claude.com/docs/en/hooks, "On PreToolUse, a timed-out
command ... hook doesn't block the tool call"). Builder
session_017xwbxwzMNYdn1t8dmXrkGe saw two ``git push`` calls run that way at the
former 5 s limit; a push to a branch with an open PR measured 3.2-4.0 s of
serial GitHub/remote round trips in the gate.

These tests pin the two halves of the fix:

* the wrapper denies (exit 2) a gate that has not decided by
  ``DECISION_BUDGET_S``, kills the gate's whole process group, and does so in
  bounded time even when the gate's network calls hang;
* the registration (template and generated projection) blocks on failure and
  gives the wrapper's budget a margin below the host's cancel.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parents[5]
ADAPTER = REPO / "environment" / "agents" / "adapters" / "claude-code"
WRAP = ADAPTER / "hooks" / "local_execution_gate_wrap.py"
TEMPLATE = ADAPTER / "settings.template.json"
GENERATED = REPO / ".claude" / "settings.json"

#: Seconds the launcher, interpreter start and the kill/reap need between the
#: wrapper's own deadline and the host's cancel.
MIN_MARGIN_S = 3.0


def _load_wrap() -> ModuleType:
    spec = importlib.util.spec_from_file_location("local_execution_gate_wrap_under_test", WRAP)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_main(module: ModuleType, payload: bytes) -> int:
    stdin = mock.Mock()
    stdin.buffer = io.BytesIO(payload)
    with mock.patch.object(sys, "stdin", stdin):
        return int(module.main())


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # A reaped-later zombie is not running work.
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return True
    return stat.rsplit(")", 1)[-1].split()[0] != "Z"


def _fake_gate(tmp_path: Path, body: str) -> Path:
    gate = tmp_path / "fake_gate.py"
    gate.write_text(body, encoding="utf-8")
    return gate


def test_undecided_gate_is_denied_and_its_group_killed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pidfile = tmp_path / "grandchild.pid"
    gate = _fake_gate(
        tmp_path,
        "import subprocess, sys, time\n"
        "sys.stdin.buffer.read()\n"
        "child = subprocess.Popen(['sleep', '60'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(child.pid))\n"
        "time.sleep(60)\n",
    )
    module = _load_wrap()
    module.GATE = gate
    module.DECISION_BUDGET_S = 1.0

    started = time.monotonic()
    rc = _run_main(module, b'{"tool_name":"Bash","tool_input":{"command":"git push"}}')
    elapsed = time.monotonic() - started

    assert rc == 2, "an undecided gate must deny, never allow"
    assert elapsed < 1.0 + MIN_MARGIN_S
    assert "did not decide within 1s" in capsys.readouterr().err
    grandchild = int(pidfile.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 2
    while _alive(grandchild) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not _alive(grandchild), "the gate's own network children must not outlive it"


@pytest.mark.parametrize("verdict", [0, 2])
def test_deciding_gate_verdict_passes_through(tmp_path: Path, verdict: int) -> None:
    body = f"import sys\nsys.stdin.buffer.read()\nraise SystemExit({verdict})\n"
    gate = _fake_gate(tmp_path, body)
    module = _load_wrap()
    module.GATE = gate
    assert _run_main(module, b"{}") == verdict


def test_gate_receives_payload_byte_for_byte(tmp_path: Path) -> None:
    sink = tmp_path / "seen.bin"
    gate = _fake_gate(
        tmp_path,
        f"import sys\nopen({str(sink)!r}, 'wb').write(sys.stdin.buffer.read())\n",
    )
    module = _load_wrap()
    module.GATE = gate
    payload = json.dumps({"tool_input": {"command": "git push origin HEAD:x"}}).encode()
    assert _run_main(module, payload) == 0
    assert sink.read_bytes() == payload


def test_real_gate_push_with_hanging_github_is_denied_in_bounded_time(tmp_path: Path) -> None:
    """The push decision's cost is bounded even when every ``gh`` call hangs."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake_gh = bindir / "gh"
    fake_gh.write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")
    fake_gh.chmod(0o755)
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "remote", "add", "origin", "https://github.com/example/none.git"],
        check=True,
    )
    budget = 3.0
    script = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('w', {str(WRAP)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        f"m.DECISION_BUDGET_S = {budget}\n"
        "raise SystemExit(m.main())\n"
    )
    payload = json.dumps(
        {
            "session_id": "deadline-test",
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "cwd": str(repo),
            "tool_input": {"command": "git push origin HEAD:feature/x"},
        }
    )
    env = {
        **os.environ,
        "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
        "CLAUDE_PROJECT_DIR": str(repo),
        "GIT_TERMINAL_PROMPT": "0",
    }
    started = time.monotonic()
    proc = subprocess.run(
        [sys.executable, "-c", script],
        input=payload,
        capture_output=True,
        text=True,
        env=env,
        timeout=budget + 30,
        check=False,
    )
    elapsed = time.monotonic() - started
    assert proc.returncode == 2, proc.stderr
    assert elapsed < budget + MIN_MARGIN_S, f"push decision took {elapsed:.1f}s"
    assert "did not decide within 3s" in proc.stderr, proc.stderr


def _registration(settings: Path) -> dict[str, object]:
    data = json.loads(settings.read_text(encoding="utf-8"))
    hooks = [
        hook
        for group in data["hooks"]["PreToolUse"]
        for hook in group["hooks"]
        if "--class gate local_execution_gate_wrap.py" in hook.get("command", "")
    ]
    assert len(hooks) == 1, f"{settings}: expected one execution-gate registration"
    return hooks[0]


@pytest.mark.parametrize("settings", [TEMPLATE, GENERATED], ids=["template", "generated"])
def test_registration_blocks_on_timeout(settings: Path) -> None:
    assert _registration(settings).get("onFailure") == "block"


@pytest.mark.parametrize("settings", [TEMPLATE, GENERATED], ids=["template", "generated"])
def test_wrapper_budget_sits_below_registered_timeout(settings: Path) -> None:
    timeout = float(_registration(settings)["timeout"])  # type: ignore[arg-type]
    budget = float(_load_wrap().DECISION_BUDGET_S)
    assert budget + MIN_MARGIN_S <= timeout, (
        f"{settings}: budget {budget}s + margin {MIN_MARGIN_S}s exceeds host timeout {timeout}s"
    )
