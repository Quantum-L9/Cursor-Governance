"""The bounded selection ``make test-fast`` stays literal, and its readers agree on it.

``Repo.mk`` ``REPO_TEST_FAST_PATHS`` is what a pull request into another base runs, and
what ops/autonomy/merge_policy.py takes the required collectors to be (a parity test
there reads this module). It no longer has to grow with every test file: that rule and
its directory allowlist were retired on 2026-12-23 for test_every_test_runs_nightly.py,
which says why.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GOVERNANCE_SELF_CHECK = Path(".github/workflows/governance-self-check.yml")
GOVERNANCE_SELF_CHECK_PATHS = ("environment/agents/adapters/claude-code/tests",)
TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")
_FAST_ASSIGN = re.compile(r"^REPO_TEST_FAST_PATHS\s*(?::=|\+=|=)\s*(.*)$")

# Retired with the rule they excepted (2026-12-23). Empty, not gone: the auditor's file
# test_required_ci_collects_all_tests_audit.py holds them to its ceiling.
FROZEN_ALLOWLIST: frozenset[str] = frozenset()
ALLOWED_UNCOLLECTED: frozenset[str] = frozenset()


def _fast_paths(root: Path) -> list[str]:
    """The literal paths of every REPO_TEST_FAST_PATHS assignment in Repo.mk."""
    lines = (root / "Repo.mk").read_text(encoding="utf-8").splitlines()
    paths: list[str] = []
    index = 0
    while index < len(lines):
        match = _FAST_ASSIGN.match(lines[index])
        index += 1
        if not match:
            continue
        chunk = match.group(1)
        while chunk.rstrip().endswith("\\") and index < len(lines):
            chunk = chunk.rstrip()[:-1] + " " + lines[index]
            index += 1
        paths += chunk.rstrip("\\").split()
    return paths


def _governance_self_check_paths(root: Path) -> list[str]:
    """The named paths governance-self-check's workflow actually runs pytest on."""
    workflow = root / GOVERNANCE_SELF_CHECK
    if not workflow.is_file():
        return []
    text = workflow.read_text(encoding="utf-8")
    return [
        path
        for path in GOVERNANCE_SELF_CHECK_PATHS
        if re.search(rf"pytest\b[^\n]*{re.escape(path)}", text)
    ]


def test_the_named_required_collectors_still_collect() -> None:
    fast = _fast_paths(REPO)
    for root in (
        "environment/program-execution/scripts/tests",
        "environment/program-execution/tests",
        "environment/program-execution/conformance",
        "autonomy/tests",
        "tests/environment",
    ):
        assert root in fast, f"{root} left REPO_TEST_FAST_PATHS"
    assert _governance_self_check_paths(REPO) == list(GOVERNANCE_SELF_CHECK_PATHS)


def test_fast_selection_stays_literal_and_bounded(
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    for path in _fast_paths(REPO):
        assert path not in {".", "tests"}, path
        assert not path.startswith(("$", "@")), path
    for path in installed_only(_fast_paths(REPO)):
        assert (REPO / path).exists(), f"REPO_TEST_FAST_PATHS names a missing path: {path}"
