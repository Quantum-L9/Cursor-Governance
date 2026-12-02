"""§6.2.17 at the switch boundary: Cursor-Governance main is a queue base while the switch is off.

Auditor-authored (CTO DIRECTIVE 11:14Z, #1366 re-audit). Builders must not edit this file.

``test_merge_authority_switch.py`` and ``test_merge_gate_swarm_child.py`` prove the §6.2.16
switch for a non-queue base under an empty queue list. This file proves the new law against the
real configuration: the shipped ``ops/config/merge-queue.json`` (no ``L9_MERGE_QUEUE_FILE``
override, so no conftest can exempt it) and the shipped ``ops/config/merge-authority.json``
(``disabled``, no ``L9_MERGE_AUTHORITY_MODE`` override). In that state, a CLI merge, a GraphQL
``enqueuePullRequest`` and a raw ``PUT .../ccr/auto_merge`` onto Cursor-Governance main are
denied (§6.2.17 item 2: denied in every enforcement mode, and they join §6.2.16 item 3's
never-waive set). ``stack_safe_merge.py --queue`` / ``--run`` is the one route allowed (item 1).

The synthetic-repository cases already live in ``test_merge_gate_enqueue.py`` (both modes); this
file adds the shipped-file, shipped-switch boundary and the hook process.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import merge_authority_switch as switch  # noqa: E402
import merge_gate  # noqa: E402

GATE = ROOT / "ops" / "autonomy" / "merge_gate.py"
REPO = "Quantum-L9/Cursor-Governance"
PR = 4242
SHA = "c" * 40
EVENT = {"session_id": "mq-d-switch-boundary-not-a-swarm-child"}
ENQUEUE = (
    'mutation{enqueuePullRequest(input:{pullRequestId:"PR_kwDOx",expectedHeadOid:"'
    + SHA
    + '"}){mergeQueueEntry{id}}}'
)
OUTSIDE_THE_TOOL = {
    "cli-merge": f"gh pr merge {PR} --repo {REPO} --merge --match-head-commit {SHA}",
    "cli-merge-auto": f"gh pr merge {PR} --repo {REPO} --auto --merge",
    "graphql-enqueue": f"gh api graphql -f query='{ENQUEUE}'",
    "rest-auto-merge-put": f"gh api -X PUT repos/{REPO}/pulls/{PR}/ccr/auto_merge",
}
THE_TOOL = {
    "queue": f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --queue {PR}@{SHA}",
    "run": (
        f"python3 ops/autonomy/stack_safe_merge.py --repo {REPO} --pr {PR} --head-sha {SHA} --run"
    ),
}


@pytest.fixture(autouse=True)
def _shipped_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The real switch and the real queue list: no override of either may be in force.
    for name in (switch.ENV_OVERRIDE, merge_gate.MERGE_QUEUE_FILE_ENV, "L9_MERGE_AUTHORIZED"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_OPERATOR_INSTRUCTION_FILE", str(tmp_path / "no-instructions.json"))
    monkeypatch.delenv("L9_STACK_CHECK_BYPASS", raising=False)
    probe = {f"{REPO}#{PR}": {"sha": SHA, "head": "feat/x", "base": "main", "children": []}}
    (tmp_path / "stack-probe.json").write_text(json.dumps(probe), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(tmp_path / "stack-probe.json"))


def test_the_boundary_is_the_shipped_state() -> None:
    assert switch.mode() == switch.DISABLED
    assert merge_gate.MERGE_QUEUE_FILE == ROOT / "ops" / "config" / "merge-queue.json"
    assert (REPO.lower(), "main") in merge_gate.load_merge_queues()


@pytest.mark.parametrize("command", OUTSIDE_THE_TOOL.values(), ids=OUTSIDE_THE_TOOL.keys())
def test_enqueue_outside_the_tool_is_denied_while_the_switch_is_disabled(command: str) -> None:
    reason = merge_gate.evaluate("Bash", {"command": command}, event=EVENT)
    assert reason and "stack_safe_merge.py" in reason and "--queue" in reason, reason


@pytest.mark.parametrize("command", THE_TOOL.values(), ids=THE_TOOL.keys())
def test_the_merge_tool_is_the_route_allowed_while_the_switch_is_disabled(command: str) -> None:
    assert merge_gate.evaluate("Bash", {"command": command}, event=EVENT) is None


@pytest.mark.parametrize(
    ("command", "denied"),
    [(OUTSIDE_THE_TOOL["cli-merge"], True), (THE_TOOL["queue"], False)],
    ids=["cli-merge-denied", "tool-allowed"],
)
def test_the_hook_process_agrees(command: str, denied: bool) -> None:
    env = {k: v for k, v in os.environ.items() if k != "L9_MERGE_AUTHORIZED"}
    event = {"tool_name": "Bash", "tool_input": {"command": command}, **EVENT}
    proc = subprocess.run(
        [sys.executable, str(GATE)],
        input=json.dumps(event),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    refused = proc.returncode != 0 or '"deny"' in proc.stdout
    assert refused is denied, (proc.returncode, proc.stdout, proc.stderr)
