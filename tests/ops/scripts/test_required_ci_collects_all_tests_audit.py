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
from collections.abc import Callable, Iterable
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


def test_every_new_root_is_a_literal_selected_directory(
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    selection = _selection()
    roots = installed_only(NEW_ROOTS)
    assert {"autonomy/tests", "tests/environment"} <= set(roots)
    for root in roots:
        assert root in selection, root
        assert (REPO / root).is_dir(), root


def test_selection_stays_bounded() -> None:
    for entry in _selection():
        assert entry not in {".", "./", "tests", "tests/"}, entry
        assert not entry.startswith(("$", "@", "-")), entry
        assert "*" not in entry and "?" not in entry, entry
        assert (REPO / entry).exists(), entry


def test_campaign_lane_test_roots_are_selected(
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    selection = _selection()
    paths = installed_only(LANE_FILES)
    assert "autonomy/tests/test_lease_heartbeat_renewal.py" in paths
    for path in paths:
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


# --- Q13(c): the guard's allowlist is shrink-only ------------------------------------------
#
# The guard keeps its frozen list in the builder's own file, so editing both of its lists
# together would let the allowlist grow unseen. The ceiling lives here, in the auditor's file
# (which a builder never edits): the allowlist may lose entries, never gain one.

#: The 47 uncollected test directories at the audited head af21808 (Q13(c) allowlist).
ALLOWLIST_CEILING = frozenset(
    {
        "environment/program-execution/adapters/chatgpt/tests",
        "environment/program-execution/adapters/ci/generic-shell/tests",
        "environment/program-execution/adapters/ci/github-actions/tests",
        "environment/program-execution/adapters/claude-code/tests",
        "environment/program-execution/adapters/codex/tests",
        "environment/program-execution/adapters/cursor-background/tests",
        "environment/program-execution/adapters/cursor-foreground/tests",
        "environment/program-execution/adapters/deployment/target-specific/tests",
        "environment/program-execution/adapters/gemini/tests",
        "environment/program-execution/adapters/github/checks/tests",
        "environment/program-execution/adapters/github/common/tests",
        "environment/program-execution/adapters/github/deployments/tests",
        "environment/program-execution/adapters/github/remote-actions/tests",
        "environment/program-execution/adapters/manus/tests",
        "environment/program-execution/campaigns/scripts",
        "environment/program-execution/compiler/tests",
        "environment/program-execution/compiler/tests/conformance",
        "environment/program-execution/core/program-execution-controller-template/scripts/tests",
        "environment/program-execution/core/tests",
        "environment/program-execution/integrations/agent-identity/tests",
        "environment/program-execution/integrations/autonomy-control-plane/tests",
        "environment/program-execution/integrations/bootstrap/tests",
        "environment/program-execution/integrations/cursor-task-tools/tests",
        "environment/program-execution/integrations/graphiti/tests",
        "environment/program-execution/integrations/subagent-generated-data/tests",
        "environment/program-execution/mission/tests",
        "environment/program-execution/peer_execution/tests",
        "skills/l9-audit-plans/scripts",
        "skills/l9-code-maintenance/scripts",
        "skills/l9-dag-authoring/scripts",
        "skills/l9-idea-execute/scripts",
        "skills/l9-intelligence-harvest/scripts",
        "skills/l9-issue-remediation/scripts",
        "skills/l9-pipeline-audit/scripts",
        "skills/l9-plan-simple/scripts",
        "skills/l9-plan/scripts",
        "skills/l9-pr-audit/scripts",
        "skills/l9-pr-digest/scripts",
        "skills/l9-pr-remediation/scripts",
        "skills/l9-repo-sync/scripts",
        "skills/l9-repository-renovation/scripts",
        "skills/l9-structured-reasoning/scripts",
        "skills/l9-update-agent-docs/scripts",
        "skills/l9-wire-into-repo/scripts",
        "skills/l9-ynp/scripts",
        "tests/org_policy",
        "workflows/dags",
    }
)
#: Files on the coverage baseline at the audited head (221 before P-CI, 203 after).
BASELINE_CEILING = 203


def _guard():
    import importlib.util  # noqa: PLC0415

    path = REPO / "tests" / "ops" / "scripts" / "test_required_ci_collects_all_tests.py"
    spec = importlib.util.spec_from_file_location("p_ci_guard_audit", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_guard_allowlist_never_grows_past_the_audited_ceiling() -> None:
    guard = _guard()
    assert guard.FROZEN_ALLOWLIST <= ALLOWLIST_CEILING, guard.FROZEN_ALLOWLIST - ALLOWLIST_CEILING
    assert guard.ALLOWED_UNCOLLECTED <= ALLOWLIST_CEILING, (
        guard.ALLOWED_UNCOLLECTED - ALLOWLIST_CEILING
    )


def test_coverage_baseline_never_grows_past_the_audited_ceiling() -> None:
    files = json.loads(BASELINE.read_text(encoding="utf-8")).get("files", [])
    assert len(files) <= BASELINE_CEILING, len(files)
