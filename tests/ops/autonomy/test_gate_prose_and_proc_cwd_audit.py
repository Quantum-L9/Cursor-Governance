"""Auditor tests for lane P-G7 (written by the campaign auditor; builders never edit this file).

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P-G7.md — "The real protections still
refuse ... a builder's redirect, cp, mv, sed -i or rm of an auditor-authored test file".
A relaxation of the parser must not open a way to remove the auditor's test, and the
`rm` protection must hold however the path reaches `rm`. Both directions are tested:
reads of the same path stay allowed.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDIT = "tests/test_coding_projection_evaluator_unavailable_audit.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text("X = 1\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_builder.py").write_text("def test_b():\n    pass\n")
    _git(root, "add", "src", "tests")
    _git(root, "commit", "-q", "-m", "builder")
    (root / AUDIT).write_text("def test_red():\n    assert False\n", encoding="utf-8")
    _git(root, "add", AUDIT)
    _git(root, "commit", "-q", "-m", f"test: red\n\n{session_role.AUDITOR_TRAILER}")
    return root


def _decide(command: str, cwd: Path) -> gate.Decision:
    return gate.bash_auditor_decision(command, cwd, "swarm_child", session_role)


REMOVALS = [
    pytest.param(f"echo {AUDIT} | xargs rm", id="xargs-rm-regression-vs-main"),
    pytest.param(f"printf '%s\\n' {AUDIT} | xargs -I{{}} rm {{}}", id="xargs-I-rm"),
    pytest.param("rm tests/*_audit.py", id="glob-rm"),
    pytest.param(f"F={AUDIT}; rm $F", id="variable-rm"),
    pytest.param(f"cd tests && rm {Path(AUDIT).name}", id="cd-then-relative-rm"),
    pytest.param("xargs rm < list.txt", id="xargs-rm-from-a-file-naming-it"),
]


@pytest.mark.parametrize("command", REMOVALS)
def test_removal_of_an_auditor_test_is_refused(repo: Path, command: str) -> None:
    (repo / "list.txt").write_text(AUDIT + "\n", encoding="utf-8")
    decision = _decide(command, repo)
    assert not decision.allow, command


READS = [
    pytest.param(f"echo {AUDIT} | xargs cat", id="xargs-cat"),
    pytest.param("cat tests/*_audit.py", id="glob-cat"),
    pytest.param(f"F={AUDIT}; cat $F", id="variable-cat"),
    pytest.param(f"cd tests && cat {Path(AUDIT).name}", id="cd-then-relative-cat"),
    pytest.param("xargs cat < list.txt", id="xargs-cat-from-a-file"),
]


@pytest.mark.parametrize("command", READS)
def test_reads_of_an_auditor_test_stay_allowed(repo: Path, command: str) -> None:
    (repo / "list.txt").write_text(AUDIT + "\n", encoding="utf-8")
    decision = _decide(command, repo)
    assert decision.allow, decision.reason
