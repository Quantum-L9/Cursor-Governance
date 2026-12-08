"""Lane AUD-PATCH-ROUTE: the auditor trailer is the auditor's alone, and an auditor-signed
commit reaches an unpublished lane through a verified ``git am``.

Witness (Memory CTO finding via master, 2026-12-08, CG#1643 and MEM-G6): the G13 lock lets a
builder write an auditor test only byte-identical to the newest auditor commit reachable from
HEAD, and ``session_role.auditor_commits`` treats any commit carrying
``L9-Session-Role: auditor`` as such a commit. So a builder-written trailer moved the baseline,
while the auditor's real fix had no sanctioned way onto an unpublished lane.

Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-PATCH-ROUTE.md.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

TRAILER = session_role.AUDITOR_TRAILER
BUILDERS = [session_role.ROLE_CHILD, session_role.ROLE_CTO, None]


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return proc.stdout.decode()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "tests").mkdir()
    (root / "tests" / "test_audit.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    _git(root, "add", "tests/test_audit.py", ".gitignore")
    _git(root, "commit", "-q", "-m", f"test: audit\n\n{TRAILER}")
    return root


def _bash(command: str, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


FORGED = {
    "message": f"git commit -m 'fix: x' -m '{TRAILER}'",
    "message_cluster": f"git commit -am $'fix: x\\n\\n{TRAILER}'",
    "message_attached": f"git commit '--message=fix\n\n{TRAILER}'",
    "trailer_option": f"git commit -m fix --trailer '{TRAILER}'",
    "trailer_equals": "git commit -m fix --trailer=L9-Session-Role=auditor",
    "file_stdin": f"git commit -F - <<'MSG'\nfix: x\n\n{TRAILER}\nMSG",
    "file_on_disk": "git commit -F .l9/msg.txt",
    "reuse_auditor_message": "git commit -C HEAD",
    "amend_keeps_auditor_message": "git commit --amend --no-edit",
    "commit_tree": f"git commit-tree HEAD^{{tree}} -m 'x' -m '{TRAILER}'",
    "fast_import_unseen": "git fast-import < .l9/stream",
}


@pytest.mark.parametrize("role", BUILDERS)
@pytest.mark.parametrize("name", sorted(FORGED))
def test_a_non_auditor_commit_carrying_the_auditor_trailer_is_refused(
    repo: Path, name: str, role: str | None
) -> None:
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    decision = _bash(FORGED[name], repo, role)
    assert not decision.allow, f"{name}: {decision.reason}"


ORDINARY = {
    "message": "git commit -m 'fix: x' -m 'Co-Authored-By: someone <a@b>'",
    "trailer_quoted_in_prose": f"git commit -m 'docs: explain {TRAILER} in prose' -m 'body'",
    "file_on_disk": "git commit -F .l9/plain.txt",
    "amend_with_new_message": "git commit --amend -m 'fix: y'",
    "other_trailer": "git commit -m fix --trailer 'Reviewed-by: x'",
    "log_reads": "git log --format=%B -1",
}


@pytest.mark.parametrize("role", BUILDERS)
@pytest.mark.parametrize("name", sorted(ORDINARY))
def test_an_ordinary_commit_is_not_refused_for_the_trailer(
    repo: Path, name: str, role: str | None
) -> None:
    (repo / ".l9" / "plain.txt").write_text("fix: x\n\nbody\n", encoding="utf-8")
    words = ORDINARY[name]
    assert gate.auditor_trailer_forge_decision(words, repo, role, session_role) is None


def test_an_unreadable_message_file_is_refused(repo: Path) -> None:
    decision = _bash("git commit -F .l9/missing.txt", repo, session_role.ROLE_CHILD)
    assert not decision.allow


def test_the_auditor_writes_its_own_trailer(repo: Path) -> None:
    command = f"git commit -m 'test: audit' -m '{TRAILER}'"
    assert gate.auditor_trailer_forge_decision(
        command, repo, session_role.ROLE_AUDITOR, session_role
    ) is None
