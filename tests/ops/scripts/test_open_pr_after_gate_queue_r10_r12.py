"""R10-R12 (outside re-audit round 2, #1322 coupled to #1320): one queue config, one verdict.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

The MQ-c gate (#1320 @ e9ab0ec9, ``merge_gate.load_merge_queues``) rejects an
``ops/config/merge-queue.json`` whose ``schema`` is not ``l9.merge-queue.v1`` (R10), whose base is
not one exact branch name (``_QUEUE_BASE`` forbids ``* ? [ ]``, R11), or whose repo is not
``owner/name`` (``_QUEUE_REPO``, R12). The publisher (``_merge_queue_base_kind`` in
``open_pr_after_gate.sh`` @ 91da67c3) accepts the same files and pushes. Each case must refuse
before any push, as the existing malformed-file case does. Out of scope here (pending CTO
decision): the missing-file policy and the no-events timeline reading.

Harness: the existing bare-origin harness of ``test_open_pr_after_gate_queue.py``, loaded by path
and used unchanged. The listed entry names another repository, so an accepted file is ``plain``
and pushes; a rejected file must refuse with zero pushes.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_HARNESS = Path(__file__).with_name("test_open_pr_after_gate_queue.py")
_spec = importlib.util.spec_from_file_location("_mqe_publish_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)
_run = _harness._run


def _refused_before_push(result: dict) -> None:
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]
    assert result["gh_calls"] == [], result["gh_calls"]


def test_r10_wrong_schema_version_refuses_before_push(tmp_path: Path) -> None:
    listed = {"schema": "l9.merge-queue.v2", "queues": [{"repo": "x/y", "base": "main"}]}
    _refused_before_push(_run(tmp_path, queues=listed, events=None, remote="accept"))


def test_r11_wildcard_base_refuses_before_push(tmp_path: Path) -> None:
    listed = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "x/y", "base": "rel*"}]}
    _refused_before_push(_run(tmp_path, queues=listed, events=None, remote="accept"))


def test_r12_malformed_repo_refuses_before_push(tmp_path: Path) -> None:
    listed = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "x/y/z", "base": "main"}]}
    _refused_before_push(_run(tmp_path, queues=listed, events=None, remote="accept"))


def test_a_valid_v1_list_for_another_repo_stays_plain(tmp_path: Path) -> None:  # control
    listed = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "x/y", "base": "main"}]}
    result = _run(tmp_path, queues=listed, events=None, remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["gh_calls"] == []
