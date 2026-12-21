"""run_audit.py status: a run is finished only when every finding has an open thread.

The failure this guards: an audit stopped after the lanes, with no close, no receipt and no
thread posted, and nothing in the run directory said so. ``status`` reads the run's files
and names the next step until the close's thread receipt is complete.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "l9-pr-audit" / "scripts"
_SPEC = importlib.util.spec_from_file_location("_l9_pr_audit_run_status", SCRIPTS / "run_audit.py")
assert _SPEC is not None and _SPEC.loader is not None
run_audit = importlib.util.module_from_spec(_SPEC)
# The pack self-test refuses bytecode in the skill tree: import without writing any.
_previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
try:
    _SPEC.loader.exec_module(run_audit)
finally:
    sys.dont_write_bytecode = _previous

ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

THREADS = Path("runs") / "threads"


def write(path: Path, doc: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc))


def receipt(*states: str) -> dict:
    return {
        "schema": "l9.pr-audit.finding-threads-posted/v1",
        "repository": "o/r",
        "audit_id": "a",
        "results": [
            {"finding_id": f"F-{i}", "pr": 1, "p": "P2", "state": s}
            for i, s in enumerate(states, start=1)
        ],
    }


@pytest.fixture(autouse=True)
def _no_bytecode(monkeypatch: pytest.MonkeyPatch) -> None:
    """run_status imports finding_threads; keep its bytecode out of the skill tree."""
    monkeypatch.setattr(sys, "dont_write_bytecode", True)


@pytest.fixture
def run(tmp_path: Path) -> Path:
    write(tmp_path / "lanes.plan.json", {"lanes": [{"lane": "pr-1"}, {"lane": "pr-2"}]})
    return tmp_path


def test_no_plan_owes_prepare(tmp_path: Path) -> None:
    assert run_audit.run_status(tmp_path)["next"] == "prepare"


def test_unfinished_lanes_are_named(run: Path) -> None:
    write(run / "lanes" / "pr-1.json", {})
    doc = run_audit.run_status(run)
    assert (doc["status"], doc["next"], doc["lanes"]) == ("INCOMPLETE", "lanes", ["pr-2"])


def test_a_finished_lane_without_threads_owes_post_lane(run: Path) -> None:
    for n in ("pr-1", "pr-2"):
        write(run / "lanes" / f"{n}.json", {})
    write(run / THREADS / "pr-1.posted.json", receipt("POSTED"))
    doc = run_audit.run_status(run)
    assert (doc["next"], doc["lanes"]) == ("post-lane", ["pr-2"])
    assert "post-lane --run-dir RUN --lane pr-2" in doc["command"]


def test_a_thread_plan_is_not_a_post(run: Path) -> None:
    for n in ("pr-1", "pr-2"):
        write(run / "lanes" / f"{n}.json", {})
        write(run / THREADS / f"{n}.plan.json", {"threads": []})
    assert run_audit.run_status(run)["next"] == "post-lane"
    assert run_audit.run_status(run, no_post=True)["next"] == "judgment"


def test_a_failed_lane_post_is_owed_again(run: Path) -> None:
    for n in ("pr-1", "pr-2"):
        write(run / "lanes" / f"{n}.json", {})
        write(run / THREADS / f"{n}.posted.json", receipt("POSTED"))
    write(run / THREADS / "pr-2.posted.json", receipt("POSTED", "ERROR"))
    assert run_audit.run_status(run)["lanes"] == ["pr-2"]


def test_judgment_then_close_are_owed(run: Path) -> None:
    for n in ("pr-1", "pr-2"):
        write(run / "lanes" / f"{n}.json", {})
        write(run / THREADS / f"{n}.posted.json", receipt("ALREADY_OPEN"))
    assert run_audit.run_status(run)["next"] == "judgment"
    write(run / "judgment.json", {})
    assert run_audit.run_status(run)["next"] == "close"
    write(run / "audit.json", {})
    write(run / THREADS / "posted.json", receipt("POSTED", "NOT_POSTED"))
    assert run_audit.run_status(run)["next"] == "close"


def test_a_complete_close_receipt_is_done(run: Path) -> None:
    write(run / "audit.json", {})
    write(run / THREADS / "posted.json", receipt("POSTED", "ALREADY_OPEN", "RECURRENCE_POSTED"))
    assert run_audit.run_status(run) == {"status": "DONE", "next": None, "command": None}


def cli(run: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "run_audit.py"), "status", "--run-dir", str(run), *extra],
        capture_output=True,
        text=True,
        check=False,
        env=ENV,
    )


def test_cli_exits_non_zero_until_done(run: Path) -> None:
    done = cli(run, "--json")
    assert done.returncode == run_audit.STATUS_INCOMPLETE, done.stderr
    assert json.loads(done.stdout)["next"] == "lanes"
    write(run / "audit.json", {})
    write(run / THREADS / "posted.json", receipt("POSTED"))
    done = cli(run)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("status: DONE")
