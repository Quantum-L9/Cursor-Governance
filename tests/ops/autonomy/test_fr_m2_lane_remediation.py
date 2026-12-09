"""Ruling FR-M2 (campaign FACTORY-RELIABILITY-01): a lane's own remediation stays in its PR.

The ADR-0052 footprint check refused the auditor's test-file pushes onto the lane PR it
audits (#1732, #1727, #1716, #1695: "the auditor test file is outside the PR's existing
file scope"), deadlocking the audit loop. A file outside the PR's footprint is now
admitted when the Acceptance section of the PR's lane spec (as published before the push)
names it. The auditor trailer alone admits nothing: the A3b contribution decision (CA-Q3)
still governs a test file the spec does not name. Unrelated scope expansion is refused.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import first_publication_gate as fpg  # noqa: E402
import session_role  # noqa: E402

BRANCH = "agent/x/lane"
PR_FILES = {"src/pr_file.py", "docs/campaigns/c1/lanes/LANE.md"}
SPEC = "docs/campaigns/c1/lanes/LANE.md"
SPEC_TEXT = (
    "# LANE\n\n## Fix\n\nTouches `src/elsewhere.py` in passing.\n\n"
    "## Acceptance\n\n- The auditor's tests in `tests/ops/test_lane_audit.py` green.\n"
    "- Builder tests: `tests/ops/test_lane_builder.py`.\n"
    "- `src/required_by_spec.py` exports the helper.\n\n## Notes\n\n`src/noted.py`\n"
)
AUDITOR = f"test: audit\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: session_aud"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _commit(work: Path, rel: str, text: str, message: str) -> None:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", message)


@pytest.fixture
def clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clone whose branch is an open PR carrying src/pr_file.py and its lane spec."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.invalid")
    _git(work, "config", "user.name", "t")
    _commit(work, "base.txt", "base\n", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    _commit(work, "src/pr_file.py", "X = 1\n", "the PR")
    _commit(work, SPEC, SPEC_TEXT, "docs: lane spec")
    _git(work, "push", "-q", "origin", BRANCH)
    _git(work, "fetch", "-q", "origin")
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)
    return work


def _decision(work: Path) -> dict:
    return fpg.open_pr_update_decision(work, BRANCH)


# --- admitted: the lane's own remediation ---------------------------------------------------


def test_an_auditor_test_file_the_acceptance_names_is_admitted(clone: Path) -> None:
    _commit(clone, "tests/ops/test_lane_audit.py", "def test_x():\n    assert 1\n", AUDITOR)
    decision = _decision(clone)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


def test_a_file_the_lane_spec_acceptance_names_is_admitted(clone: Path) -> None:
    _commit(clone, "src/required_by_spec.py", "def helper():\n    return 1\n", "feat: helper")
    _commit(clone, "tests/ops/test_lane_builder.py", "def test_y():\n    assert 1\n", "test")
    assert _decision(clone)["allowed"] is True


# --- still refused: unrelated scope expansion -----------------------------------------------


def test_an_unrelated_non_test_file_is_still_scope_expansion(clone: Path) -> None:
    _commit(clone, "src/unrelated.py", "Y = 1\n", "feat: unrelated")
    decision = _decision(clone)
    assert decision["kind"] == "scope_expansion" and decision["expanded"] == ["src/unrelated.py"]


def test_an_unrelated_file_beside_an_admitted_one_is_still_refused(clone: Path) -> None:
    _commit(clone, "tests/ops/test_lane_audit.py", "def test_x():\n    assert 1\n", AUDITOR)
    _commit(clone, "src/unrelated.py", "Y = 1\n", "feat: unrelated")
    assert _decision(clone)["expanded"] == ["src/unrelated.py"]


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("tests/ops/test_other.py", "test: builder-written, no trailer"),
        ("tests/ops/test_other_audit.py", AUDITOR),  # the trailer alone admits nothing (CA-Q3)
        ("src/audited.py", AUDITOR),
        ("src/elsewhere.py", "feat: named outside Acceptance"),
        ("src/noted.py", "feat: named in a later section"),
    ],
)
def test_files_outside_the_remediation_rule_are_still_refused(
    clone: Path, path: str, message: str
) -> None:
    _commit(clone, path, "Z = 1\n", message)
    assert _decision(clone)["expanded"] == [path]


def test_a_push_cannot_name_its_own_files_in_the_spec(clone: Path) -> None:
    _commit(clone, SPEC, SPEC_TEXT + "\n## Acceptance (more)\n\n- `src/sneaky.py`\n", "docs")
    _commit(clone, "src/sneaky.py", "S = 1\n", "feat: sneaky")
    assert _decision(clone)["expanded"] == ["src/sneaky.py"]


def test_acceptance_paths_reads_only_the_acceptance_section() -> None:
    assert fpg._acceptance_paths(SPEC_TEXT) == {
        "tests/ops/test_lane_audit.py",
        "tests/ops/test_lane_builder.py",
        "src/required_by_spec.py",
    }
