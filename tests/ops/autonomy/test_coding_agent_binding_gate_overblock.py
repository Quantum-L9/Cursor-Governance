"""BINDING-GATE-OVERBLOCK: three write shapes judge only what they change.

Lane spec: docs/campaigns/CG-GOV-FRICTION-2026-12-03-v3/lanes/BINDING-GATE-OVERBLOCK.md. On
main after #1488 a write segment judged every argument, and a directory argument as its whole
contents, so a repository holding an auditor-authored test refused:

1. ``cp``/``mv``/``ln``/``install`` into a directory (``cp x .``, ``-t DIR``, ``-r``), which
   writes only ``DIR/<source name>``;
2. a ``find`` whose ``-delete`` / ``-exec rm`` is narrowed by ``-name`` / ``-path``, which
   touches only matching files;
3. ``git -C <repo> rm <path>``, where ``<repo>`` was scanned instead of resolving ``<path>``
   against it.

Every real write over the auditor file stays refused.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDIT = "tests/ops/test_audit.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A lane repository whose tests/ops/test_audit.py an auditor commit wrote."""
    root = tmp_path_factory.mktemp("overblock") / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n")
    (root / "tests" / "ops").mkdir(parents=True)
    (root / "tests" / "ops" / "test_builder.py").write_text("def test_b():\n    pass\n")
    (root / "tests" / "fixtures").mkdir()
    (root / "tests" / "fixtures" / "data.json").write_text("{}\n")
    _git(root, "add", "ops", "tests")
    _git(root, "commit", "-q", "-m", "builder code")
    (root / AUDIT).write_text("def test_contract():\n    assert 1 + 1 == 2\n")
    _git(root, "add", AUDIT)
    _git(root, "commit", "-q", "-m", f"test: red\n\n{session_role.AUDITOR_TRAILER}")
    return root


def _decide(command: str, cwd: Path) -> gate.Decision:
    return gate.bash_auditor_decision(command, cwd, "swarm_child", session_role)


# --- the nine commands main refused --------------------------------------------------

ALLOWED = [
    "cp ops/x.py .",
    "cp ops/x.py tests/ops/",
    "mv ops/x.py tests/",
    "cp -r ops tests/ops/",
    "cp -t tests/ops ops/x.py",
    "find . -name '*.pyc' -delete",
    "find . -type d -name __pycache__ -exec rm -rf {} +",
    "find tests -path '*/fixtures/*' -delete",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_a_copy_into_or_a_filtered_find_judges_only_what_it_writes(
    repo: Path, command: str
) -> None:
    assert _decide(command, repo).allow, command


def test_git_dash_c_resolves_paths_against_that_repository(repo: Path, tmp_path: Path) -> None:
    assert _decide(f"git -C {repo} rm ops/x.py", tmp_path).allow
    assert _decide(f"git -C {repo.parent} -C lane rm ops/x.py", tmp_path).allow


# --- refusals that must still hold ---------------------------------------------------

REFUSED = [
    "rm -rf .",
    f"cp ops/x.py {AUDIT}",
    "cp /tmp/test_audit.py tests/ops/",
    "cp -t tests/ops /tmp/test_audit.py",
    "cp /tmp/test_audit.py --target-directory=tests/ops",
    "cp -r /tmp/elsewhere/ops tests/",  # writes tests/ops/*, which holds the auditor file
    "mv elsewhere/test_audit.py tests/ops",
    f"mv {AUDIT} ops/",  # moving the auditor file away changes it
    f"ln -sf ops/x.py {AUDIT}",
    "find . -name 'test_audit.py' -delete",
    "find . -name tests -exec rm -rf {} +",
    "find . -iname 'TEST_*.PY' -delete",
    "find . -path './tests/*' -delete",
    "find tests -delete",
    "find . ! -name keep.py -delete",
    "find . -name '*.pyc' -o -name '*.py' -delete",
    "find tests -type f | xargs rm -f",
]


@pytest.mark.parametrize("command", REFUSED)
def test_real_writes_over_the_auditor_file_stay_refused(repo: Path, command: str) -> None:
    decision = _decide(command, repo)
    assert not decision.allow, command
    assert "auditor-authored" in decision.reason, decision.reason


def test_git_dash_c_still_refuses_the_auditor_file(repo: Path, tmp_path: Path) -> None:
    decision = _decide(f"git -C {repo} rm {AUDIT}", tmp_path)
    assert not decision.allow and "auditor-authored" in decision.reason
    assert not _decide(f"git -C {repo} rm -r tests", tmp_path).allow


@pytest.mark.parametrize(
    "command",
    [
        # Codex review on #1500, finding 1: contents copies and --parents.
        "cp -r ops/. tests/ops/",
        "cp -r ops/./ tests/ops",
        "cp -r . tests/",
        "cp --parents ops/x.py tests/",
        "cp -T ops tests/ops",
        # finding 3: the starting point itself matches the expression.
        "find tests -name tests -exec rm -rf {} +",
        "find tests/ -name tests -delete",
        "find tests -path tests -exec rm -rf {} +",
        "find tests/ops -name 'ops' -delete",
    ],
)
def test_review_findings_on_copies_and_find_roots_are_refused(repo: Path, command: str) -> None:
    decision = _decide(command, repo)
    assert not decision.allow, command
    assert "auditor-authored" in decision.reason, decision.reason


@pytest.mark.parametrize(
    "verb", ["checkout HEAD~1", "switch main", "reset --hard HEAD~1", "stash", "merge other"]
)
def test_git_dash_c_tree_rewrites_still_judge_the_repository(
    repo: Path, tmp_path: Path, verb: str
) -> None:
    # Codex review on #1500, finding 2: a whole-tree verb under -C names no path operand,
    # so the repository itself stays judged.
    decision = _decide(f"git -C {repo} {verb}", tmp_path)
    assert not decision.allow, verb


def test_git_dash_c_path_verbs_are_narrowed(repo: Path, tmp_path: Path) -> None:
    assert _decide(f"git -C {repo} restore ops/x.py", tmp_path).allow
    assert _decide(f"git -C {repo} checkout HEAD -- ops/x.py", tmp_path).allow
    assert not _decide(f"git -C {repo} checkout HEAD -- {AUDIT}", tmp_path).allow


def test_find_roots_that_do_not_match_still_narrow(repo: Path) -> None:
    assert _decide("find tests -name '*.pyc' -delete", repo).allow
    assert _decide("find tests -name fixtures -exec rm -rf {} +", repo).allow


def test_xargs_fed_transfers_are_not_narrowed(repo: Path) -> None:
    # The operands arrive on stdin; the directory named upstream is still judged.
    assert not _decide("find tests -name '*.py' | xargs mv -t /tmp", repo).allow
