"""MQ-c audit round 2 (#1320 @ f355dbc6): launchers with option values, sudo and subshells.

Auditor-authored red tests (decisions TEST-FIRST / ONE-PR). Builders must not edit this file.

The fix for ``test_merge_gate_enqueue_cli_spellings_audit.py`` looks through a fixed set of
launchers but treats every launcher option as a bare flag, so an option that takes a value
(``timeout -s KILL 30``, ``nice -n 5``) hides the CLI merge; ``sudo`` is not a known launcher; a
``( ... )`` subshell is not unwrapped. With ``o/r@main`` listed each is allowed in disabled mode
(and denied in strict mode only for a non-queue reason). Spec (both modes): a CLI merge onto a
listed queue base is denied naming ``stack_safe_merge.py --queue``. A fail-closed design (any
executed segment that runs the gh binary with the ``pr`` + merge subcommand pair) would cover the
class rather than each spelling. Harness: ``test_merge_gate_enqueue.py``, loaded by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_merge_gate_enqueue.py")
_spec = importlib.util.spec_from_file_location("_mqc_enqueue_harness2", _HARNESS)
assert _spec is not None and _spec.loader is not None
_harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_harness)

_isolated = _harness._isolated  # autouse fixture: grant file, stack probe, clean env

REPO = _harness.REPO
PR = _harness.PR
_CLI = "gh pr " + "me" + "rge"
SPELLINGS = (
    f"sudo {_CLI} {PR} --repo {REPO} --merge",
    f"timeout -s KILL 30 {_CLI} {PR} --repo {REPO} --merge",
    f"nice -n 5 {_CLI} {PR} --repo {REPO} --merge",
    f"(GH_REPO={REPO} {_CLI} {PR} --merge)",
)


@pytest.mark.parametrize("mode", _harness.MODES)
@pytest.mark.parametrize("command", SPELLINGS)
def test_launcher_option_values_sudo_and_subshells_are_denied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, command: str
) -> None:
    _harness._queues(tmp_path, monkeypatch, _harness.QUEUE_LIST)
    reason = _harness._judge(monkeypatch, mode, command)
    assert _harness._names_the_sanctioned_route(reason), (mode, command, reason)
