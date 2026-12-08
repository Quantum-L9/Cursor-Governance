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

import json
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
    assert (
        gate.auditor_trailer_forge_decision(command, repo, session_role.ROLE_AUDITOR, session_role)
        is None
    )


# --- D2: the verified git am route -------------------------------------------------------------

CTO = "session_cto"
AUDITOR = "session_aud"
AUDITOR_AUTHOR = "Auditor <auditor@example.invalid>"
BUILDER_AUTHOR = "Builder <builder@example.invalid>"


def _commit_as(repo: Path, author: str, message: str, *paths: str) -> None:
    name, _, mail = author.partition(" <")
    _git(repo, "add", *paths)
    _git(
        repo,
        "-c",
        f"user.name={name}",
        "-c",
        f"user.email={mail.rstrip('>')}",
        "commit",
        "-q",
        "-m",
        message,
    )


def _registry(auditors: list[dict[str, str]], cto: str = CTO) -> str:
    return json.dumps(
        {"schema": gate.CTO_AUDITORS_SCHEMA, "cto_session": cto, "auditors": auditors}
    )


def _signed(session: str = AUDITOR) -> str:
    return f"test: auditor fix\n\n{TRAILER}\nClaude-Session: https://claude.ai/code/{session}"


@pytest.fixture
def lane(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An unpublished lane: origin/main carries the CTO's committed auditor registry."""
    campaign = repo / "docs" / "campaigns" / "c1"
    campaign.mkdir(parents=True)
    (campaign / gate.CTO_AUDITORS_FILE).write_text(
        _registry([{"session": AUDITOR, "author": AUDITOR_AUTHOR}]), encoding="utf-8"
    )
    _git(repo, "add", "docs")
    _git(repo, "commit", "-q", "-m", "docs: register the auditor")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    return repo


def _patch_from(lane: Path, author: str, message: str, files: dict[str, str]) -> str:
    """Make a commit on a side branch, export it as a format-patch, and leave HEAD on lane."""
    _git(lane, "checkout", "-q", "-b", "side")
    for rel, text in files.items():
        (lane / rel).parent.mkdir(parents=True, exist_ok=True)
        (lane / rel).write_text(text, encoding="utf-8")
    _commit_as(lane, author, message, *files)
    out = _git(lane, "format-patch", "-1", "HEAD", "-o", str(lane / ".l9")).strip()
    _git(lane, "checkout", "-q", "lane")
    return Path(out).name


NEW_TEST = "def test_x():\n    assert 1\n"


@pytest.mark.parametrize("role", [session_role.ROLE_CHILD, None])
def test_a_registered_auditor_commit_applied_with_git_am_is_accepted(
    lane: Path, role: str | None
) -> None:
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    decision = _bash(f"git am .l9/{patch}", lane, role)
    assert decision.allow, decision.reason


def test_the_accepted_commit_becomes_the_new_baseline(lane: Path) -> None:
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow
    _git(lane, "am", "-q", f".l9/{patch}")
    target = lane / "tests" / "test_audit.py"
    assert session_role.auditor_bytes(target) == NEW_TEST.encode()
    write = {"file_path": str(target), "content": NEW_TEST}
    old = {"file_path": str(target), "content": "def test_x():\n    pass\n"}
    common = {"cwd": lane, "env": {}, "session_id": "s", "is_child": lambda _s: False}
    assert gate.evaluate("Write", write, role_of=lambda _s: None, **common).allow
    assert not gate.evaluate("Write", old, role_of=lambda _s: None, **common).allow


REFUSED = {
    "builder_edit": (BUILDER_AUTHOR, "fix: builder edits the auditor test"),
    "forged_trailer_no_session": (AUDITOR_AUTHOR, f"test: x\n\n{TRAILER}"),
    "unregistered_auditor": (AUDITOR_AUTHOR, None),
    "author_trailer_mismatch": (BUILDER_AUTHOR, _signed()),
}


@pytest.mark.parametrize("name", sorted(REFUSED))
def test_an_unverified_commit_onto_auditor_tests_is_refused(lane: Path, name: str) -> None:
    author, message = REFUSED[name]
    message = message if message is not None else _signed("session_other")
    patch = _patch_from(lane, author, message, {"tests/test_audit.py": NEW_TEST})
    decision = _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD)
    assert not decision.allow, f"{name}: {decision.reason}"


def test_a_signed_commit_that_changes_code_is_refused(lane: Path) -> None:
    patch = _patch_from(
        lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST, "ops/x.py": "X = 1\n"}
    )
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_a_forged_signed_commit_adding_a_new_test_is_refused(lane: Path) -> None:
    patch = _patch_from(lane, BUILDER_AUTHOR, _signed(), {"tests/test_new.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_a_registry_only_on_the_lane_branch_does_not_count(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "lane")
    campaign = repo / "docs" / "campaigns" / "c1"
    campaign.mkdir(parents=True)
    (campaign / gate.CTO_AUDITORS_FILE).write_text(
        _registry([{"session": AUDITOR, "author": AUDITOR_AUTHOR}]), encoding="utf-8"
    )
    _git(repo, "add", "docs")
    _git(repo, "commit", "-q", "-m", "docs: self-registered auditor")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    patch = _patch_from(repo, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", repo, session_role.ROLE_CHILD).allow


def test_a_registry_of_another_cto_does_not_count(lane: Path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: "session_other_cto")
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_an_unreadable_patch_is_refused(lane: Path) -> None:
    assert not _bash("git am .l9/missing.patch", lane, session_role.ROLE_CHILD).allow


def test_a_verified_auditor_commit_can_be_cherry_picked(lane: Path) -> None:
    _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert _bash("git cherry-pick side", lane, session_role.ROLE_CHILD).allow


def test_a_builder_commit_on_auditor_tests_cannot_be_cherry_picked(lane: Path) -> None:
    _patch_from(lane, BUILDER_AUTHOR, "fix: edit", {"tests/test_audit.py": NEW_TEST})
    assert not _bash("git cherry-pick side", lane, session_role.ROLE_CHILD).allow


def test_an_ordinary_patch_of_builder_code_is_unaffected(lane: Path) -> None:
    patch = _patch_from(lane, BUILDER_AUTHOR, "feat: code", {"ops/y.py": "Y = 1\n"})
    assert _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow
