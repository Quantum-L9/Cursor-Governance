"""Every test directory is collected by a required pull-request check (lane P-CI).

Finding (campaign pec-hardening-2026-12): no required check collected the
Program Execution, autonomy or environment test roots, so a lane's tests and
its auditor's tests never ran on the lane's own head. Repo.mk now adds them to
REPO_TEST_FAST_PATHS; this guard keeps the next new test directory from going
the same way.

Required checks that collect tests, named here (the repository ruleset's other
required checks run no pytest):

* ``Analyze (central Core)`` runs ``make repo-test-fast``: the literal paths of
  ``REPO_TEST_FAST_PATHS`` in ``Repo.mk``;
* ``governance-self-check`` runs pytest on the paths its workflow names in
  ``GOVERNANCE_SELF_CHECK_PATHS`` (read from the workflow, never assumed).

A test file is a tracked ``test_*.py`` / ``*_test.py`` outside the pytest
``norecursedirs``. A file pinned on the shrink-only
``ops/config/pr-test-coverage-baseline.json`` is already a recorded exception.
A directory is uncollected when it holds any other test file that no required
check collects.

Master ruling Q13 (c): the directories uncollected when this guard was taken
are a literal allowlist that only shrinks. The guard fails when a new
directory is uncollected, when a listed directory becomes collected but is
still listed, and when the list grows beyond the frozen copy.

CI-TEST-SCOPE amendment (2026-12-18, Founder direction): a directory also counts as
collected when the merge-queue check (Core's ``make test``) or the nightly full suite
collects its files: the registry suites of ``ops/config/python-contract.json``, read
through ``ops/scripts/fast_selection_nightly_coverage.py``. New test directories go to a
registry suite, never to ``REPO_TEST_FAST_PATHS``, which is frozen.

This module runs no suite and imports no test module; it reads files.
"""

from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))
import fast_selection_nightly_coverage as registry_model  # noqa: E402

BASELINE = Path("ops/config/pr-test-coverage-baseline.json")
GOVERNANCE_SELF_CHECK = Path(".github/workflows/governance-self-check.yml")
GOVERNANCE_SELF_CHECK_PATHS = ("environment/agents/adapters/claude-code/tests",)
TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")
_FAST_ASSIGN = re.compile(r"^REPO_TEST_FAST_PATHS\s*(?::=|\+=|=)\s*(.*)$")

# The directories no required check collected when this guard was taken
# (2026-12-03, branch of main @ e8c1bdc plus the P-CI Repo.mk hunk). Frozen:
# the live list below may only lose entries.
FROZEN_ALLOWLIST = frozenset(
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

# Live, shrink-only. Remove a directory once a required check collects it.
ALLOWED_UNCOLLECTED = frozenset(
    FROZEN_ALLOWLIST
    # CG-ARC-01 ARC-G: Repo.mk REPO_TEST_FAST_PATHS now collects tests/org_policy.
    - {"tests/org_policy"}
)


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


def required_collected_paths(root: Path = REPO) -> list[str]:
    return _fast_paths(root) + _governance_self_check_paths(root)


def _norecurse(root: Path) -> set[str]:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return set()
    ini = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    options = ini.get("tool", {}).get("pytest", {}).get("ini_options", {})
    return {str(item) for item in options.get("norecursedirs", [])}


def _baseline_files(root: Path) -> set[str]:
    baseline = root / BASELINE
    if not baseline.is_file():
        return set()
    return set(json.loads(baseline.read_text(encoding="utf-8")).get("files", []))


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/")
    return path == prefix or path.startswith(prefix + "/")


def merge_queue_or_nightly_files(root: Path, candidates: set[str]) -> set[str]:
    """The candidates the merge-queue check or the nightly full suite collects (CI-TEST-SCOPE).

    Core's merge-queue check runs ``make test`` and both nightlies run the registry suites
    of ``ops/config/python-contract.json``; ``fast_selection_nightly_coverage`` is the shared
    model of what they collect. A tree without that registry (a planted fixture) contributes
    nothing; an unreadable registry raises, so the guard fails closed.
    """
    if not (root / "ops" / "config" / "python-contract.json").is_file():
        return set()
    return set(registry_model.registry_coverage(root, candidates).owners)


def uncollected_directories(root: Path = REPO) -> set[str]:
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"], check=True, capture_output=True, text=True
    ).stdout.split()
    norecurse = _norecurse(root)
    collected = required_collected_paths(root)
    pinned = _baseline_files(root)
    candidates: set[str] = set()
    for path in tracked:
        parts = path.split("/")
        if not any(fnmatch.fnmatch(parts[-1], pattern) for pattern in TEST_FILE_PATTERNS):
            continue
        if any(fnmatch.fnmatch(part, pattern) for part in parts[:-1] for pattern in norecurse):
            continue
        if path in pinned or any(_under(path, target) for target in collected):
            continue
        candidates.add(path)
    candidates -= merge_queue_or_nightly_files(root, candidates)
    return {"/".join(path.split("/")[:-1]) or "." for path in candidates}


def violations(uncollected: set[str], allowed: frozenset[str], frozen: frozenset[str]) -> list[str]:
    problems: list[str] = []
    new = sorted(uncollected - allowed)
    if new:
        problems.append(
            "test directories neither the merge-queue check nor the nightly full suite "
            "collects (make a registry suite in ops/config/python-contract.json collect them, "
            f"never add them to the allowlist): {new}"
        )
    stale = sorted(allowed - uncollected)
    if stale:
        problems.append(f"allowlisted directories are now collected (remove them): {stale}")
    grown = sorted(allowed - frozen)
    if grown:
        problems.append(f"the allowlist may only shrink; added: {grown}")
    return problems


# --------------------------------------------------------------------------- the guard


def test_every_test_directory_is_collected_by_a_required_check() -> None:
    problems = violations(uncollected_directories(), ALLOWED_UNCOLLECTED, FROZEN_ALLOWLIST)
    assert not problems, "\n".join(problems)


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


def test_fast_selection_stays_literal_and_bounded() -> None:
    for path in _fast_paths(REPO):
        assert path not in {".", "tests"}, path
        assert not path.startswith(("$", "@")), path
        assert (REPO / path).exists(), f"REPO_TEST_FAST_PATHS names a missing path: {path}"


# --------------------------------------------------------------------------- both directions


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


@pytest.fixture
def planted_repo(tmp_path: Path) -> Path:
    (tmp_path / "Repo.mk").write_text(
        "REPO_TEST_FAST_PATHS := \\\n\tcovered/tests\nREPO_TEST_FAST_PATHS += other/tests\n",
        encoding="utf-8",
    )
    for path in ("covered/tests/test_a.py", "other/tests/test_b.py"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("def test_x():\n    pass\n", encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "Repo.mk", "covered/tests/test_a.py", "other/tests/test_b.py")
    return tmp_path


def test_a_fully_collected_tree_passes(planted_repo: Path) -> None:
    assert uncollected_directories(planted_repo) == set()
    assert violations(set(), frozenset(), frozenset()) == []


def test_a_planted_uncollected_directory_fails(planted_repo: Path) -> None:
    planted = planted_repo / "planted/tests/test_new.py"
    planted.parent.mkdir(parents=True)
    planted.write_text("def test_x():\n    pass\n", encoding="utf-8")
    _git(planted_repo, "add", "planted/tests/test_new.py")
    uncollected = uncollected_directories(planted_repo)
    assert uncollected == {"planted/tests"}
    problems = violations(uncollected, frozenset(), frozenset())
    assert problems and "planted/tests" in problems[0]


def test_adding_an_allowlist_entry_fails() -> None:
    grown = ALLOWED_UNCOLLECTED | {"planted/tests"}
    problems = violations(uncollected_directories() | {"planted/tests"}, grown, FROZEN_ALLOWLIST)
    assert any("may only shrink" in problem and "planted/tests" in problem for problem in problems)


def test_a_collected_directory_left_on_the_allowlist_fails() -> None:
    allowed = ALLOWED_UNCOLLECTED | {"autonomy/tests"}
    problems = violations(uncollected_directories(), allowed, FROZEN_ALLOWLIST | {"autonomy/tests"})
    assert any("now collected" in problem and "autonomy/tests" in problem for problem in problems)
