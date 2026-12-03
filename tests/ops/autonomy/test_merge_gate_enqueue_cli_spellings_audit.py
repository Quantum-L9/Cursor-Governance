"""MQ-c audit (#1320 @ e9ab0ec9): every ordinary spelling of the gh CLI merge onto a queue base.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

Spec (lanes/MQc_GATE_DENIES_OTHER_ENQUEUE.md, both modes): a gh CLI merge onto a listed queue base
is denied and the reason names ``stack_safe_merge.py --queue``. ``merge_gate`` at the head only
recognises a command that starts with ``gh pr merge`` and never reads ``GH_REPO``, so the
spellings below are allowed in disabled mode (and several in strict mode) while ``o/r@main`` is
listed. The plain ``--repo`` / ``-R`` forms after ``merge`` are already denied (existing tests).
Harness: ``test_merge_gate_enqueue.py`` (autouse isolation, grant and probe), loaded by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_merge_gate_enqueue.py")
_spec = importlib.util.spec_from_file_location("_mqc_enqueue_harness", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

_isolated = _harness._isolated  # autouse fixture: grant file, stack probe, clean env

REPO = _harness.REPO
PR = _harness.PR
SPELLINGS = (
    f"GH_REPO={REPO} gh pr merge {PR} --merge",
    f"export GH_REPO={REPO}; gh pr merge {PR} --merge",
    f"env gh pr merge {PR} --repo {REPO} --merge",
    f"timeout 30 gh pr merge {PR} --repo {REPO} --merge",
    f"/usr/bin/gh pr merge {PR} --repo {REPO} --merge",
    f"gh -R {REPO} pr merge {PR} --merge",
    f"gh --repo {REPO} pr merge {PR} --merge",
)


@pytest.mark.parametrize("mode", _harness.MODES)
@pytest.mark.parametrize("command", SPELLINGS)
def test_every_cli_merge_spelling_onto_a_queue_base_is_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _harness._queues(tmp_path, monkeypatch, _harness.QUEUE_LIST)
    reason = _harness._judge(monkeypatch, mode, command)
    assert _harness._names_the_sanctioned_route(reason), (mode, command, reason)


@pytest.mark.parametrize("mode", _harness.MODES)
def test_the_plain_spelling_is_denied(  # control
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    _harness._queues(tmp_path, monkeypatch, _harness.QUEUE_LIST)
    reason = _harness._judge(monkeypatch, mode, f"gh pr merge {PR} --repo {REPO} --merge")
    assert _harness._names_the_sanctioned_route(reason), (mode, reason)
