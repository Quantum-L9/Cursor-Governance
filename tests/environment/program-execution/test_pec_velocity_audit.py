"""Auditor tests for PEC-VELOCITY (#1671): every runner exit releases its queue lane.

The lane's rule is "at every check-in AND every container exit the CTO computes the
READY set" and "Refill on each exit, not in waves" (governance/lcto-pec-mode/MODE.yaml
work_conserving). pec_fill.compute counts a lane in state ``running`` as an occupied
slot and as claimed write paths, so a run launched from a queue (``L9_PEC_QUEUE``)
that ends without recording its exit leaves its lane ``running`` for good: the slot
is never refilled, IDLE_CAPACITY never fires for it, and any lane whose paths overlap
it waits ``serial:`` indefinitely.

These tests drive the runner's own exit paths. They reuse the lane suite's modules
and queue fixture by loading its module.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _lane_module():
    path = HERE / "test_pec_velocity.py"
    spec = importlib.util.spec_from_file_location("pec_velocity_lane_tests_for_audit", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_LANE = _lane_module()


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1671 @767d72c6)
def _queued_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Lane A is ``running`` (launched by pec-fill); this runner is lane A's."""
    pec, pec_fill = _LANE.pec, _LANE.pec_fill
    queue = _LANE._queue(tmp_path)
    monkeypatch.setattr(pec_fill, "make_launcher", lambda lane, _q: {})
    monkeypatch.setattr(pec_fill, "docker_running_count", lambda: 0)
    monkeypatch.setattr(pec_fill, "container_cap", lambda: 8)
    monkeypatch.setattr(pec, "_pec_fill_module", lambda: pec_fill)
    monkeypatch.setenv("L9_PEC_QUEUE", str(queue))
    monkeypatch.setenv("L9_PEC_LANE", "A")
    return queue


def _lane_a(queue: Path) -> dict:
    lanes = json.loads(queue.read_text(encoding="utf-8"))["lanes"]
    return next(lane for lane in lanes if lane["lane"] == "A")


def test_audit_an_unreadable_runner_config_releases_the_queue_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    queue = _queued_run(tmp_path, monkeypatch)
    campaign = tmp_path / "c.md"
    campaign.write_text("# campaign\n", encoding="utf-8")
    code = _LANE.pec.main(
        [
            "run",
            "--campaign",
            str(campaign),
            "--workspace",
            str(tmp_path),
            "--config",
            str(tmp_path / "missing-pec-container.yaml"),
        ]
    )
    assert code == _LANE.pec.EXIT_BLOCKED
    lane = _lane_a(queue)
    assert lane["state"] != "running", "the run ended blocked but its lane still holds a slot"
    assert lane.get("exit_status"), lane


def test_audit_an_interrupted_run_releases_the_queue_lane(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    queue = _queued_run(tmp_path, monkeypatch)
    pec = _LANE.pec

    def interrupted(_cid, _timeout):
        raise KeyboardInterrupt

    monkeypatch.setattr(pec, "_follow", interrupted)
    monkeypatch.setattr(pec, "write_receipt", lambda ws, payload: tmp_path / "r.json")
    monkeypatch.setattr(pec, "_receipt", lambda _plan, **fields: fields)
    with pytest.raises(KeyboardInterrupt):
        pec._follow_and_record(
            _LANE._plan("pec-a-1"), "cid", 60, workspace=tmp_path, started="t", common={}
        )
    lane = _lane_a(queue)
    assert lane["state"] != "running", "the container stopped but its lane still holds a slot"
    assert lane.get("exit_status") == "interrupted", lane


# AUDITOR-SECTION-END
