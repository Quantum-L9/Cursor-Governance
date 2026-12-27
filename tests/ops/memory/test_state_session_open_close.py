"""A publication's close while State owns the session (L9-UNIVERSAL-AGENT-MEMORY-01 PR-5).

The session is still open when its pull request is published. The close neither waits for an
end that is not coming nor owes one, and what the operator reads says so.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from ops.graphiti.hydration import close_session as cs

ROOT = Path(__file__).resolve().parents[3]
HOOKS = ROOT / "environment/agents/adapters/claude-code/hooks"
SWITCHES = ("L9_CTO_STATE_BACKEND", "L9_SESSION_STATE")


@pytest.fixture
def state_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SWITCHES:
        monkeypatch.setenv(name, "1")


def _close(workspace: Path, **kwargs: Any) -> dict[str, Any]:
    return cs.close_session(
        project_dir=workspace,
        session_id="sess",
        reason="published",
        agent_id="claude-code",
        surface="claude-session-end",
        **kwargs,
    )


@pytest.mark.usefixtures("state_scope")
def test_a_publication_close_asks_nothing_and_owes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The session that publishes is an agent's. On a host with no agent markers (a CI
    # runner, a release build) the close is refused for want of an identity instead.
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", "cli")

    def never(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("State was asked whether a running session ended")

    monkeypatch.setattr(cs, "read_close", never)
    monkeypatch.setattr(cs, "_persist_obligation", never)
    report = _close(tmp_path, publication="Quantum-L9/Gate#1@abc")
    assert report["status"] == cs.STATUS_STATE_SESSION_OPEN
    assert report["warnings"] == [] and not report.get("writes")


def test_the_announcement_does_not_call_it_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(HOOKS))
    spec = importlib.util.spec_from_file_location("writeback_state", HOOKS / "memory_writeback.py")
    assert spec is not None and spec.loader is not None
    hook = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = hook
    spec.loader.exec_module(hook)
    assert hook.STATE_SESSION_OPEN_STATUS == cs.STATUS_STATE_SESSION_OPEN
    monkeypatch.setattr(hook, "_repo_block", lambda *_a, **_k: [])
    text = hook.compose_handoff_announcement(
        "sess",
        ROOT,
        {"label": "Quantum-L9/Gate#1", "url": ""},
        {"status": cs.STATUS_STATE_SESSION_OPEN, "writes": []},
        None,
        "",
    )
    assert "KEPT IN STATE" in text and "FAILED" not in text
    assert "noted in State" in text


def test_the_governed_settings_give_the_close_to_state() -> None:
    for path in (HOOKS.parent / "settings.template.json", ROOT / ".claude" / "settings.json"):
        env = json.loads(path.read_text(encoding="utf-8"))["env"]
        assert all(env.get(name) == "1" for name in SWITCHES), path


def test_a_session_state_keeps_has_no_second_close(monkeypatch: pytest.MonkeyPatch) -> None:
    """CG-CAMPAIGN-BINDING-CLOSURE-01: one owner per session, and no switch that picks another."""
    retired = "L9_MEMORY_STATE" + "_SESSION_CLOSE"
    for name in SWITCHES:
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv(retired, "0")
    assert cs.state_owns_close()
    monkeypatch.delenv(SWITCHES[1])
    assert not cs.state_owns_close(), "a host with no State session writer keeps its own close"
    for path in (HOOKS.parent / "settings.template.json", ROOT / ".claude" / "settings.json"):
        assert retired not in path.read_text(encoding="utf-8")


def test_a_publication_writes_nothing_to_memory() -> None:
    """Its facts are operational: the session's State record has them (pushes, owned_prs)."""
    writer = "pr_publish_memory" + "_write.py"
    assert not (ROOT / "ops/hooks" / writer).exists()
    publisher = (ROOT / "ops/scripts/open_pr_after_gate.sh").read_text(encoding="utf-8")
    assert "write_pr_summary.py" in publisher, "the receipt State reads is still written"
    assert 'if [[ -f "$_pr_mem_py" ]]; then' in publisher, "an absent writer is skipped"
    envelopes = json.loads((ROOT / "ops/config/memory-hook-envelopes.json").read_text("utf-8"))
    assert "pr-publish" not in envelopes["surfaces"]
