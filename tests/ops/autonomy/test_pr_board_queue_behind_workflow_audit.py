"""MQ-e audit (#1322 @ ae030dac), D1: a queue BEHIND wait never hides an unresolvable workflow.

Auditor-authored failing test (decision AUDIT-FLOW). Builders must not edit this file.

Spec amendment item 5 (lanes/MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md): an unresolvable required
workflow is named ("cannot resolve required workflow:"), never pending, and "under a queue base it
refuses with the reason". ``pr_board.decide`` at the head takes the queue BEHIND -> ``wait``
branch (ops/autonomy/pr_board.py:842-850) before the unresolvable-workflow check (:874-883), so a
BEHIND PR on a queue base reports ``wait`` with the workflow unresolved, and the merge skill polls
it forever. The same family (draft, CHANGES_REQUESTED, unresolved thread) is encoded verbatim in
``test_pr_board_queue_precedence.py`` (lane-h acceptance revision 3, sha256 01ab1686…).
Harness: ``test_pr_board_queue.py``'s scripted ``board_for`` seam, loaded by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_pr_board_queue.py")
_spec = importlib.util.spec_from_file_location("_mqe_board_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_h)


@pytest.mark.parametrize("shape", sorted(_h.SHAPES))
def test_behind_with_an_unresolvable_workflow_under_a_queue_is_not_a_wait(
    monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    rules, contexts = _h.SHAPES[shape]
    repo = f"Quantum-L9/{shape}"
    _h._install(
        monkeypatch,
        repo,
        [*rules, _h.QUEUE_RULE],
        _h._view(contexts, "behind"),
        workflow_lookup_fails=True,
    )
    verdict = _h.board_for(repo, _h.PR)
    assert verdict["board"] not in ("wait", _h.MERGE), verdict
    assert _h.NAMED_STATE in verdict["reason"], verdict["reason"]
