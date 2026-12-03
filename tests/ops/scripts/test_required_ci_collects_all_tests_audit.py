"""Auditor tests for lane P-CI (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-CI.md. The required pull-request
selection (Repo.mk REPO_TEST_FAST_PATHS, run by "Analyze (central Core)") gains the five
literal roots and stays BOUNDED; the coverage baseline only tightens. The guard-test
criterion is pending master decisions Q12/Q13 and is not judged here.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
REPO_MK = REPO / "Repo.mk"
BASELINE = REPO / "ops" / "config" / "pr-test-coverage-baseline.json"
NEW_ROOTS = (
    "environment/program-execution/scripts/tests",
    "environment/program-execution/tests",
    "environment/program-execution/conformance",
    "autonomy/tests",
    "tests/environment",
)
#: Lane test files of campaign pec-hardening-2026-12 that only run on a pull request once
#: these roots are collected.
LANE_FILES = (
    "environment/program-execution/scripts/tests/test_pec_path_anchoring.py",
    "environment/program-execution/scripts/tests/test_pec_budgets_and_timeouts.py",
    "autonomy/tests/test_lease_heartbeat_renewal.py",
    "tests/environment/program-execution/test_pec_container_entrypoint.py",
)


def _selection() -> list[str]:
    """REPO_TEST_FAST_PATHS as make expands it."""
    proc = subprocess.run(
        ["make", "--no-print-directory", "-f", str(REPO_MK), "-p", "-n", "-q", "."],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    for line in proc.stdout.splitlines():
        match = re.match(r"^REPO_TEST_FAST_PATHS\s*:?=\s*(.*)$", line)
        if match:
            return match.group(1).split()
    raise AssertionError("REPO_TEST_FAST_PATHS not found in make's database:\n" + proc.stderr)


def test_every_new_root_is_a_literal_selected_directory() -> None:
    selection = _selection()
    for root in NEW_ROOTS:
        assert root in selection, root
        assert (REPO / root).is_dir(), root


def test_selection_stays_bounded() -> None:
    for entry in _selection():
        assert entry not in {".", "./", "tests", "tests/"}, entry
        assert not entry.startswith(("$", "@", "-")), entry
        assert "*" not in entry and "?" not in entry, entry
        assert (REPO / entry).exists(), entry


def test_campaign_lane_test_roots_are_selected() -> None:
    selection = _selection()
    for path in LANE_FILES:
        assert any(path == s or path.startswith(s.rstrip("/") + "/") for s in selection), path


def test_coverage_threshold_does_not_drop() -> None:
    text = REPO_MK.read_text(encoding="utf-8")
    values = [
        int(v) for v in re.findall(r"^REPO_TEST_FAST_COV_FAIL_UNDER\s*:?=\s*(\d+)", text, re.M)
    ]
    assert values and values[-1] >= 55, values


def test_baseline_names_no_file_in_a_selected_root() -> None:
    """Tightening: a file now collected must not stay on the uncovered baseline."""
    raw = json.loads(BASELINE.read_text(encoding="utf-8"))
    names = [item for item in json.dumps(raw).split('"') if item.endswith(".py")]
    for name in names:
        for root in NEW_ROOTS:
            assert not name.startswith(root + "/"), name
