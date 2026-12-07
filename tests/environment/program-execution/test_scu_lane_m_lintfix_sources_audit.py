"""Auditor test (scu-2026-12 lane M, PR #1553): lint-fix sources carry their semantic directive.

Each lint-fix campaign repairs one worker-written test file. "Pass ruff without
changing what a test asserts" admits fixes the lane rejected, so each source
must state the one fix it wants:

* activation: ISC004 resolved by explicit parentheses only (all seven sites are
  intended concatenation; no tuple-shape change);
* native: RUF059 resolved by asserting ``tool == "add_memory"``, not by an
  underscore name;
* intel: C408 resolved by rewriting ``dict(...)`` as a literal.

The task's write scope is exactly its one test file, and its validations run
ruff check, ruff format --check and pytest on that file.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
LANES = REPO / "docs/campaigns/12-05-26/scu-2026-12/lanes"

CASES = {
    "M-lintfix-activation": (
        "tests/unit/test_learning_loop_capture.py",
        ("ISC004", "parenthes"),
    ),
    "M-lintfix-native": (
        "tests/unit/test_transport_reference_time.py",
        ("RUF059", 'assert tool == "add_memory"'),
    ),
    "M-lintfix-intel": (
        "tests/unit/test_graph_discovery_recipes.py",
        ("C408", "literal"),
    ),
}


def _task(lane: str) -> dict:
    document = yaml.safe_load((LANES / lane / "CAMPAIGN_SOURCE.yaml").read_text(encoding="utf-8"))
    tasks = document["tasks"]
    assert len(tasks) == 1, lane
    return tasks[0]


@pytest.mark.parametrize("lane", sorted(CASES))
def test_scope_is_exactly_the_one_test_file_and_it_is_linted(lane: str) -> None:
    path, _ = CASES[lane]
    task = _task(lane)
    assert task["paths"] == [path]
    commands = {" ".join(v["command_or_inspection"].split()) for v in task["validation"]}
    assert f"ruff check --no-cache {path}" in commands
    assert f"ruff format --check --no-cache {path}" in commands
    assert any(c.startswith("python -m pytest") and path in c.split() for c in commands)


@pytest.mark.parametrize("lane", sorted(CASES))
def test_the_task_states_the_one_fix_the_lane_wants(lane: str) -> None:
    _, phrases = CASES[lane]
    task = _task(lane)
    text = " ".join(
        [str(task.get("objective") or "")]
        + [str(a.get("statement") or "") for a in task.get("acceptance") or []]
    )
    for phrase in phrases:
        assert phrase in text, f"{lane}: the task does not state {phrase!r}"
