"""The verified law reaches a session, and each native subagent, once, and only when verified."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import binding_law  # noqa: E402

HOOK = REPO / "environment/agents/adapters/claude-code/hooks/hook_timeout_posttool.py"
NOW = datetime(2027, 1, 2, 3, 0, 0, tzinfo=UTC).timestamp()


def _stamp(moment: float) -> str:
    return datetime.fromtimestamp(moment, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _result(home: Path, *, age: float = 60, now: float = NOW, **changes) -> dict:
    record = {
        "status": "BOUND",
        "recorded_at": _stamp(now - age),
        "governance_revision": subprocess.check_output(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True
        ).strip(),
        "authority_main": "5d390a219ad8abec7e9824e110fc28b5094cc183",
        "law": {
            "profile_ref": "l9.projection/x@3",
            "at": "work_boundary",
            "records": [{"id": "L9-AUTONOMY-001", "statement": "An agent\nmust decide."}],
            "absent": ["L9-SCU-001"],
        },
        **changes,
    }
    path = home / ".l9" / "claude" / "host-binding.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record))
    return record


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def test_delivered_once_a_session_and_once_a_subagent(home: Path) -> None:
    _result(home)
    first = binding_law.pending({"session_id": "s1"}, now=NOW)
    assert first is not None
    assert "- L9-AUTONOMY-001: An agent must decide." in first
    assert "5d390a219ad8" in first and "grants no permission" in first
    assert "not law here: L9-SCU-001." in first
    assert "not verified again" not in first
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    assert binding_law.pending({"session_id": "s1", "agent_id": "a"}, now=NOW) is not None
    assert binding_law.pending({"session_id": "s1", "agent_id": "a"}, now=NOW) is None
    assert binding_law.pending({"session_id": "s2"}, now=NOW) is not None
    receipts = [json.loads(p.read_text()) for p in binding_law.marker_dir().iterdir()]
    assert len(receipts) == 3
    assert all(r["records"] == ["L9-AUTONOMY-001"] for r in receipts)


def test_another_sessions_verification_repeats_nothing_and_a_restart_does(home: Path) -> None:
    _result(home, age=600)
    child = {"session_id": "s1", "agent_id": "a"}
    assert binding_law.pending({"session_id": "s1"}, now=NOW)
    assert binding_law.pending(child, now=NOW)
    _result(home, age=5)
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    binding_law.forget("s1")
    assert binding_law.pending({"session_id": "s1"}, now=NOW)
    assert binding_law.pending(child, now=NOW) is None


def test_another_governance_revision_delivers_no_text_and_says_so(home: Path) -> None:
    _result(home, governance_revision="0" * 40)
    said = str(binding_law.pending({"session_id": "s1"}, now=NOW))
    assert "was not delivered" in said and "must decide" not in said
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    _result(home)
    assert "must decide" in str(binding_law.pending({"session_id": "s1"}, now=NOW))


@pytest.mark.parametrize("status", ["RUNNING", "NOT_BOUND", "REJECTED"])
def test_nothing_is_delivered_before_or_without_verification(home: Path, status: str) -> None:
    _result(home, status=status)
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    assert not binding_law.marker_dir().exists()
    # The same session gets it once the verification ends.
    _result(home)
    assert binding_law.pending({"session_id": "s1"}, now=NOW)


def test_an_aged_result_says_so_and_an_undated_or_empty_one_is_nothing(home: Path) -> None:
    _result(home, age=binding_law.MAX_AGE_S + 1)
    aged = str(binding_law.pending({"session_id": "late", "agent_id": "a"}, now=NOW))
    assert "must decide" in aged and "not verified again" in aged
    _result(home, recorded_at="yesterday")
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    _result(home, law={"records": [], "absent": ["L9-SCU-001"]})
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None
    _result(home, law=None)
    assert binding_law.pending({"session_id": "s1"}, now=NOW) is None


def test_a_release_behind_is_named(home: Path) -> None:
    record = _result(home)
    law = {
        **record["law"],
        "rebind_pending": {"admitted_release": "v1", "newer_releases": ["v2"]},
    }
    _result(home, law=law)
    assert "Read at release v1; newer: v2." in str(
        binding_law.pending({"session_id": "s1"}, now=NOW)
    )


def _hook(home: Path, payload: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=payload,
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(home)},
        check=False,
    )


def test_the_posttool_observer_carries_it_and_never_fails(home: Path) -> None:
    _result(home, now=time.time())
    payload = json.dumps({"session_id": "s1", "tool_name": "Read", "tool_use_id": "t1"})
    done = _hook(home, payload)
    out = json.loads(done.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PostToolUse"
    assert "L9-AUTONOMY-001" in out["additionalContext"]
    again = _hook(home, payload)
    assert (again.returncode, again.stdout) == (0, "")
    (home / ".l9/claude/host-binding.json").write_text("{not json")
    for bad in ("", "[]", "{", json.dumps({"session_id": "s3", "tool_name": "Read"})):
        broken = _hook(home, bad)
        assert (broken.returncode, broken.stdout) == (0, "")
