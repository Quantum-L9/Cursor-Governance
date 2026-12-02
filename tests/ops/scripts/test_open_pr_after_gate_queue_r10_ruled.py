"""R10 ruled contract (CTO ANSWER 2026-12-02, #1322 coupled to #1320): config and timeline unknowns.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

Ruling (recorded by the CTO under OC / MQC-1 / MQ-RULES):

- R10-MISSING: a missing ``ops/config/merge-queue.json`` is a named refusal that names the file and
  how to restore it, never a traceback; with the shipped empty file every non-queue repository
  publishes byte-identically (no GitHub read, one push).
- R10-NOEVENTS was superseded by the master's ruling of 2026-12-02 15:10Z (MQ-E-LIVE). Membership
  now needs positive evidence: a ``gh-readonly-queue`` ref for the PR, or a latest
  ``added_to_merge_queue`` event. Under a live ``merge_queue`` rule with neither, the PR is not
  queued and pushes. With no live rule the base is not a queue base now: it pushes with the drift
  warning. Under a live rule, any read that fails refuses the push (fail closed). Non-queue bases
  still never read GitHub.
- Same validator disposition as #1320's ``merge_gate.load_merge_queues`` (round-2 TEST_HANDOFF.md
  item 4): an unknown top-level key and a row with a key beyond ``repo``/``base`` are rejected.

Harness: ``test_open_pr_after_gate_queue.py``'s bare-origin ``_run``, loaded by path, unchanged.
Note for the CTO: that file's ``test_a_missing_queue_file_is_plain`` asserts the opposite of
R10-MISSING; it is an auditor-owned test and is not edited here.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_open_pr_after_gate_queue.py")
_spec = importlib.util.spec_from_file_location("_mqe_publish_harness_ruled", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)
_run = _harness._run

SHIPPED_EMPTY = {
    "$schema": "./merge-queue.schema.json",
    "schema": "l9.merge-queue.v1",
    "queues": [],
}
QUEUE_LIST = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "o/r", "base": "main"}]}


def _refused_before_push(result: dict) -> None:
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]
    assert "Traceback" not in result["out"], result["out"]


# --- R10-MISSING ----------------------------------------------------------------------------


def test_r10_missing_queue_file_is_a_named_refusal(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=None, events=None, remote="accept", present=False)
    _refused_before_push(result)
    assert "merge-queue.json" in result["out"], result["out"]
    assert result["gh_calls"] == [], result["gh_calls"]


def test_r10_shipped_empty_file_publishes_byte_identically(tmp_path: Path) -> None:  # control
    result = _run(
        tmp_path, queues=None, events=None, remote="accept", raw=json.dumps(SHIPPED_EMPTY)
    )
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["remote_moved"]
    assert result["gh_calls"] == []


# --- R10-NOEVENTS, superseded (MQ-E-LIVE, master ruling 2026-12-02 15:10Z) ------------------


@pytest.mark.parametrize(
    "events", [[], [{"event": "labeled"}]], ids=["empty-timeline", "no-queue-events"]
)
def test_r10_live_rule_with_no_ref_and_no_queue_event_pushes(tmp_path: Path, events) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=events, remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert result["remote_moved"]


def test_r10_no_live_rule_pushes_with_the_drift_warning(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=[], remote="accept", rules=[])
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert "warn" in result["out"].lower(), result["out"]


@pytest.mark.parametrize(
    "failing",
    [_harness.RULES_READ, _harness.REFS_READ, _harness.TIMELINE_READ],
    ids=["rule-read", "refs-read", "timeline-read"],
)
def test_r10_live_rule_and_a_failing_read_is_not_pushed(tmp_path: Path, failing: str) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=[], remote="accept", fail=(failing,))
    _refused_before_push(result)


def test_r10_plain_base_never_reads_the_timeline(tmp_path: Path) -> None:  # control
    result = _run(tmp_path, queues=SHIPPED_EMPTY, events=[], remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["gh_calls"] == []


# --- same disposition as merge_gate.load_merge_queues ---------------------------------------


def test_r10_unknown_top_level_key_refuses_before_push(tmp_path: Path) -> None:
    listed = {**SHIPPED_EMPTY, "queue": [{"repo": "o/r", "base": "main"}]}
    _refused_before_push(_run(tmp_path, queues=listed, events=None, remote="accept"))


def test_r10_row_with_an_extra_key_refuses_before_push(tmp_path: Path) -> None:
    listed = {
        "schema": "l9.merge-queue.v1",
        "queues": [{"repo": "x/y", "base": "main", "enabled": False}],
    }
    _refused_before_push(_run(tmp_path, queues=listed, events=None, remote="accept"))
