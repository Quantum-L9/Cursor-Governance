"""Host subagent lifecycle must prefetch then close via existing Graphiti hooks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
START = ROOT / "ops" / "hooks" / "lifecycle-subagent-start.sh"
STOP = ROOT / "ops" / "hooks" / "lifecycle-subagent-stop.sh"
TEMPLATE = ROOT / "ops" / "hooks" / "hooks.json.template"
SETUP = ROOT / "ops" / "scripts" / "setup_workspace_symlinks.sh"
RECONCILE = ROOT / "ops" / "scripts" / "reconcile_hooks_registry.py"


def test_subagent_start_runs_prefetch_after_parent_gate() -> None:
    text = START.read_text(encoding="utf-8")
    assert "graphiti_gate_runner.sh" in text
    assert "graphiti-prefetch.sh" in text
    assert text.index("graphiti_gate_runner.sh") < text.index("graphiti-prefetch.sh")


def test_subagent_stop_runs_session_end_after_compose_stop() -> None:
    text = STOP.read_text(encoding="utf-8")
    assert "compose_stop" in text
    assert "graphiti-session-end.sh" in text
    assert text.index("compose_stop") < text.index("graphiti-session-end.sh")
    assert "printf '%s\\n' \"$REPORT\"" in text


def test_start_and_stop_derive_the_same_child_conversation_id() -> None:
    """The close has to find the receipt the prefetch wrote.

    Native ``subagentStart`` carries ``subagent_id`` / ``tool_call_id`` /
    ``parent_conversation_id``; native ``subagentStop`` carries only
    ``subagent_id``. Both hooks must therefore agree on ``subagent_id``, and
    neither may fall back to the parent.
    """
    sys.path.insert(0, str(ROOT / "ops" / "hooks"))
    import child_conversation  # noqa: PLC0415

    start_payload = {
        "subagent_id": "sub-9",
        "tool_call_id": "call-1",
        "parent_conversation_id": "parent-abc",
        "workspace_roots": ["/tmp/ws"],
    }
    stop_payload = {"subagent_id": "sub-9", "status": "completed", "output": "…"}

    start_id = child_conversation.child_conversation_id(start_payload)
    assert start_id == "sub-9"
    assert start_id == child_conversation.child_conversation_id(stop_payload)
    assert "parent-abc" not in start_id
    assert child_conversation.project_dir(start_payload) == "/tmp/ws"
    assert child_conversation.child_conversation_id({}) == ""


def test_both_hooks_stamp_the_child_conversation_and_use_the_selected_python() -> None:
    start = START.read_text(encoding="utf-8")
    stop = STOP.read_text(encoding="utf-8")
    for text in (start, stop):
        assert "child_conversation.py" in text
        assert 'export CURSOR_CONVERSATION_ID="$CHILD_CONV"' in text
    # $PY is selected on line 8/9 of each hook; every later parse uses it.
    for text in (start, stop):
        after_py = text.split('PY="$(command -v python3)"', 1)[1]
        assert "python3 -" not in after_py
        assert "python3 -c" not in after_py
    assert stop.index("child_conversation.py") < stop.index("graphiti-session-end.sh")


def test_stop_timeout_covers_session_end_budget() -> None:
    data = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    stop = data["hooks"]["subagentStop"][0]
    assert stop["command"] == "./hooks/lifecycle-subagent-stop.sh"
    assert stop["timeout"] == 45
    start = data["hooks"]["subagentStart"][0]
    assert start["timeout"] == 30
    # The registry writer stamps the same budgets. It is reconcile_hooks_registry.py,
    # which setup_workspace_symlinks.sh delegates to.
    reconcile = RECONCILE.read_text(encoding="utf-8")
    assert '"timeout": 45' in reconcile
    assert '"timeout": 30' in reconcile
    assert "reconcile_hooks_registry.py" in SETUP.read_text(encoding="utf-8")


# --- MEM-G10: the subagentStart prefetch is an opt-in automatic read ----------
# Operator decision MEM3 (2026-12-08): no automatic Memory retrieval runs by
# default. graphiti-prefetch.sh runs its hydration compile only under the
# GATES-002 opt-in (L9_MEMORY_WRITE_GATES=1, legacy GRAPHITI_WRITE_GATES=1).

PREFETCH = ROOT / "ops" / "hooks" / "graphiti-prefetch.sh"
COMMON = ROOT / "ops" / "hooks" / "graphiti_common.sh"
_SWITCHES = (
    "L9_MEMORY_WRITE_GATES",
    "GRAPHITI_WRITE_GATES",
    "L9_MEMORY_ENABLED",
    "GRAPHITI_MEMORY_ENABLED",
)


def _run_prefetch(tmp_path: Path, env_switches: dict[str, str]) -> list[str]:
    """Run the real hook in an isolated tree whose python records its argv.

    The hook resolves ROOT as ``ops/hooks/../..`` and prefers
    ``ROOT/.venv/bin/python3``; a recording stub there is the compile probe.
    HOME is the temp dir so no machine ``~/.cursor/graphiti.env`` leaks in.
    """
    import os  # noqa: PLC0415
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415

    tree = tmp_path / "gov"
    hooks = tree / "ops" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy2(PREFETCH, hooks / PREFETCH.name)
    shutil.copy2(COMMON, hooks / COMMON.name)
    cli = tree / "ops" / "graphiti" / "hydration" / "cli.py"
    cli.parent.mkdir(parents=True)
    cli.write_text("", encoding="utf-8")
    calls = tmp_path / "calls.log"
    stub = tree / ".venv" / "bin" / "python3"
    stub.parent.mkdir(parents=True)
    stub.write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "{calls}"\n', encoding="utf-8")
    stub.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in _SWITCHES}
    env.update({"HOME": str(home), "CURSOR_PROJECT_DIR": str(tmp_path), **env_switches})
    proc = subprocess.run(
        ["bash", str(hooks / PREFETCH.name)],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    if not calls.exists():
        return []
    return [line for line in calls.read_text(encoding="utf-8").splitlines() if line]


def test_prefetch_gates_unset_invokes_no_compile(tmp_path: Path) -> None:
    assert _run_prefetch(tmp_path, {}) == []


def test_prefetch_gates_zero_invokes_no_compile(tmp_path: Path) -> None:
    assert _run_prefetch(tmp_path, {"L9_MEMORY_WRITE_GATES": "0"}) == []


def test_prefetch_gates_on_invokes_compile_as_before(tmp_path: Path) -> None:
    calls = _run_prefetch(tmp_path, {"L9_MEMORY_WRITE_GATES": "1"})
    assert len(calls) == 1
    assert "-m ops.graphiti.hydration.cli compile" in calls[0]
    assert f"--project-dir {tmp_path}" in calls[0]


def test_prefetch_legacy_gates_alias_invokes_compile(tmp_path: Path) -> None:
    calls = _run_prefetch(tmp_path, {"GRAPHITI_WRITE_GATES": "1"})
    assert len(calls) == 1
    assert "-m ops.graphiti.hydration.cli compile" in calls[0]


def test_prefetch_memory_disabled_still_wins_over_gates(tmp_path: Path) -> None:
    calls = _run_prefetch(tmp_path, {"L9_MEMORY_WRITE_GATES": "1", "L9_MEMORY_ENABLED": "0"})
    assert calls == []
