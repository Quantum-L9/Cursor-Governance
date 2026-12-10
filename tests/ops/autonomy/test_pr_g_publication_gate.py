"""Lane PR-G (B6): the ADR-0052 File-Scope rule versus the shared briefs PR, and pushes the
publication plane did not see.

Witnesses (master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, #1518 head 6d4dfe79):
- 02-governance-friction-handoff.md "Publication refusal": the push of c4389d6, three new
  ``docs/roadmap/end-session-briefs/<session-id>/`` files, to #1518
  (``docs/roadmap-l9-blue-sky-series``) was refused as scope-expanding, so the operator's
  "push straight to that branch" brief process could not be followed by any session;
- master push a501948 to #1518: a compound ``cd <dir> && …git push…`` command passed the
  publication plane. A push behind a launcher or inside a loop or ``if`` body yielded no
  publication form at all, so it was never judged.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
AUTONOMY = REPO_ROOT / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import first_publication_gate as fpg  # noqa: E402
import local_execution_gate as gate  # noqa: E402
import open_pr_probe  # noqa: E402

BRIEFS_BRANCH = "docs/roadmap-l9-blue-sky-series"
BRIEF = "docs/roadmap/end-session-briefs/session_01ABC/03-cto-protocol-brief.md"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "feat")
    return root


# --- a push behind a launcher or a shell keyword is still a push -----------------------------


@pytest.mark.parametrize(
    "template",
    [
        "cd {r} && timeout 60 git push origin feat",
        "cd {r} && for i in 1 2 3 4; do git push origin feat && break; sleep 2; done",
        "cd {r} && while true; do git push origin feat && break; done",
        "cd {r} && until git push origin feat; do sleep 1; done",
        "cd {r} && if true; then git push origin feat; fi",
        "cd {r} && nice -n5 git push origin feat",
        "cd {r} && env A=1 git push origin feat",
        "cd {r} && command git push origin feat",
        "cd {r} && time git push origin feat",
        "cd {r} && ! git push origin feat",
    ],
)
def test_a_wrapped_push_is_a_publication_in_the_cd_repository(repo: Path, template: str) -> None:
    forms = fpg.publication_forms(template.format(r=repo), root=Path("/"))
    pushes = [form for form in forms if form["form"] == "git push"]
    assert pushes, template
    assert all(form.get("named_root") == str(repo) for form in pushes), forms
    assert all(form.get("branch") == "feat" for form in pushes), forms


@pytest.mark.parametrize(
    "template",
    [
        "for i in 1; do cd {r}; git push origin feat; done",
        "if true; then cd {r}; fi; git push origin feat",
        "cd {r} && for i in 1; do cd /tmp; git push origin feat; done",
    ],
)
def test_a_cd_inside_a_keyword_body_leaves_the_repository_unresolved(
    repo: Path, template: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(fpg.PUSH_BREAKGLASS_ENV, raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    probed: list[str] = []
    monkeypatch.setattr(
        open_pr_probe,
        "open_pr_for_branch",
        lambda root, branch, remote="origin": probed.append(branch) or True,
    )
    reason = fpg.first_publication_verdict(template.format(r=repo), root=repo)
    assert reason is not None and "could not be resolved" in reason, template
    assert probed == []


@pytest.mark.parametrize(
    "command",
    [
        'echo "git push origin feat"',
        "git log --grep push",
        'git commit -m "retry the git push in a for loop"',
        "printf 'for i in 1; do git push; done\\n'",
    ],
)
def test_prose_that_names_a_push_is_not_a_publication(command: str) -> None:
    assert fpg.publication_forms(command, root=Path("/")) == []


def _pin(monkeypatch: pytest.MonkeyPatch, answer: bool | None, scope: list[str]) -> None:
    monkeypatch.delenv(fpg.PUSH_BREAKGLASS_ENV, raising=False)
    monkeypatch.delenv("L9_PUBLISH_PATH_RECEIPT", raising=False)
    monkeypatch.setattr(
        open_pr_probe, "open_pr_for_branch", lambda root, branch, remote="origin": answer
    )
    monkeypatch.setattr(
        fpg, "_scope_expanding_files", lambda root, branch, remote, source=None: list(scope)
    )


RETRIED = "cd {r} && for i in 1 2 3 4; do git push origin feat && break; sleep 2; done"


def test_a_retried_first_publication_is_denied(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _pin(monkeypatch, False, [])
    reason = gate.evaluate("Bash", {"command": RETRIED.format(r=repo)}, root=Path("/"))
    assert reason is not None and "no open pull request" in reason


def test_a_retried_scope_expanding_push_is_denied(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _pin(monkeypatch, True, ["outside.py"])
    reason = gate.evaluate("Bash", {"command": RETRIED.format(r=repo)}, root=Path("/"))
    assert reason is not None and "ADR-0052" in reason and "outside.py" in reason


def test_a_retried_in_scope_push_still_passes(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _pin(monkeypatch, True, [])
    assert fpg.first_publication_verdict(RETRIED.format(r=repo), root=Path("/")) is None


# --- ADR-0052: one session's briefs are in scope for the declared briefs PR -----------------


@pytest.mark.parametrize(
    ("branch", "path", "expected"),
    [
        (BRIEFS_BRANCH, BRIEF, True),
        (BRIEFS_BRANCH, "docs/roadmap/end-session-briefs/session_x/sub/note.md", True),
        (BRIEFS_BRANCH, "docs/roadmap/end-session-briefs/README.md", False),
        (BRIEFS_BRANCH, "docs/roadmap/end-session-briefs/session_x", False),
        (BRIEFS_BRANCH, "docs/roadmap/end-session-briefs/../../ops/x.py", False),
        (BRIEFS_BRANCH, "docs/roadmap/end-session-briefs/session_x/../../x.md", False),
        (BRIEFS_BRANCH, "ops/autonomy/local_execution_gate.py", False),
        ("feat/other", BRIEF, False),
        (None, BRIEF, False),
    ],
)
def test_declared_briefs_scope(branch: str | None, path: str, expected: bool) -> None:
    assert fpg.in_declared_briefs_scope(branch, path) is expected


@pytest.fixture
def briefs_clone(tmp_path: Path) -> Path:
    """A clone whose briefs branch is an open PR touching only one roadmap file."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "base.txt").write_text("base", encoding="utf-8")
    _git(work, "add", "base.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRIEFS_BRANCH)
    roadmap = work / "docs" / "roadmap" / "l9.md"
    roadmap.parent.mkdir(parents=True)
    roadmap.write_text("series", encoding="utf-8")
    _git(work, "add", "docs/roadmap/l9.md")
    _git(work, "commit", "-q", "-m", "series")
    _git(work, "push", "-q", "origin", BRIEFS_BRANCH)
    return work


def _add(work: Path, *paths: str) -> None:
    for rel in paths:
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("brief", encoding="utf-8")
        _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", "briefs")


def test_new_session_briefs_are_in_scope_for_the_briefs_pr(
    briefs_clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add(briefs_clone, BRIEF, "docs/roadmap/end-session-briefs/session_01ABC/02-friction.md")
    monkeypatch.setattr(
        fpg, "_open_pr_files", lambda root, branch, remote="origin": {"docs/roadmap/l9.md"}
    )
    assert fpg._scope_expanding_files(briefs_clone, BRIEFS_BRANCH, "origin") == []


def test_other_new_files_on_the_briefs_pr_are_still_scope_expanding(
    briefs_clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add(briefs_clone, BRIEF, "docs/roadmap/end-session-briefs/README.md", "ops/new.py")
    monkeypatch.setattr(
        fpg, "_open_pr_files", lambda root, branch, remote="origin": {"docs/roadmap/l9.md"}
    )
    assert fpg._scope_expanding_files(briefs_clone, BRIEFS_BRANCH, "origin") == [
        "docs/roadmap/end-session-briefs/README.md",
        "ops/new.py",
    ]


def test_briefs_on_any_other_pr_branch_are_still_scope_expanding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "base.txt").write_text("base", encoding="utf-8")
    _git(work, "add", "base.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", "feat/other")
    (work / "pr.py").write_text("x", encoding="utf-8")
    _git(work, "add", "pr.py")
    _git(work, "commit", "-q", "-m", "pr")
    _git(work, "push", "-q", "origin", "feat/other")
    _add(work, BRIEF)
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": {"pr.py"})
    assert fpg._scope_expanding_files(work, "feat/other", "origin") == [BRIEF]
