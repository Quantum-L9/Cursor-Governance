"""Lane TRAILER-PARSE (CG-ARC-01): the auditor trailer counts only as a real git trailer.

`session_role.auditor_commits` and `session_role._auditor_touched` decide whether a
test path is auditor-authored. They used to accept ANY body line equal to
``L9-Session-Role: auditor``, so a builder commit that quoted the trailer as prose
would protect its own tests from later builders. Both sites now share
``_carries_auditor_trailer``, which reads only the final trailer block the way git
does (``git interpret-trailers --parse``), and still fails closed when git cannot
answer.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import pytest

from ops.autonomy import session_role

TRAILER = session_role.AUDITOR_TRAILER
FIXTURES = Path(__file__).parent / "fixtures"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.invalid")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    (tmp_path / "tests").mkdir()
    return tmp_path


def _commit(repo: Path, rel: str, message: str) -> Path:
    path = repo / rel
    path.write_text(f"# {message[:20]!r}\nassert True\n", encoding="utf-8")
    _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", message)
    return path


# --- the parser ----------------------------------------------------------------


def test_real_final_trailer_is_auditor_authored() -> None:
    body = f"test: red tests\n\nWhy the tests fail.\n\n{TRAILER}\nClaude-Session: x\n"
    assert session_role._carries_auditor_trailer(body)


def test_trailer_quoted_mid_body_is_not_auditor_authored() -> None:
    body = f"feat: gate\n\nA path touched by an\n{TRAILER}\ncommit is protected.\n"
    assert not session_role._carries_auditor_trailer(body)


def test_trailer_in_a_non_final_paragraph_is_not_auditor_authored() -> None:
    body = f"feat: gate\n\n{TRAILER}\n\nThe last paragraph is prose, not trailers.\n"
    assert not session_role._carries_auditor_trailer(body)


def test_trailer_quoted_in_prose_then_real_trailers_without_it() -> None:
    body = (
        f"feat: gate\n\nQuote: {TRAILER}\n{TRAILER}\nexplained above.\n\n"
        "Co-Authored-By: A <a@example.invalid>\nClaude-Session: x\n"
    )
    assert not session_role._carries_auditor_trailer(body)


def test_fc51aa18_message_shape_is_not_auditor_authored() -> None:
    body = (FIXTURES / "commit_message_fc51aa18.txt").read_text(encoding="utf-8")
    assert "L9-Session-Role: auditor" in body  # the fixture does quote it
    assert not session_role._carries_auditor_trailer(body)


def test_fc51aa18_shape_with_an_exact_prose_line_is_not_auditor_authored() -> None:
    # The misclassification the lane removes: the quoted trailer on a line of its own.
    body = (FIXTURES / "commit_message_fc51aa18.txt").read_text(encoding="utf-8")
    body = body.replace("Spec:", f"{TRAILER}\nSpec:", 1)
    assert any(line.strip() == TRAILER for line in body.splitlines())
    assert not session_role._carries_auditor_trailer(body)


def test_the_parse_runs_no_git(monkeypatch: pytest.MonkeyPatch) -> None:
    # The authorship budget allows one ``git log`` per decision; the trailer parse
    # must not add a git call per commit.
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("git must not run")

    monkeypatch.setattr(session_role.subprocess, "run", boom)
    assert session_role._carries_auditor_trailer(f"test: red\n\n{TRAILER}\n")
    assert not session_role._carries_auditor_trailer(f"feat: x\n\n{TRAILER}\n\nprose\n")


# Message shapes whose verdict must agree with ``git interpret-trailers --parse``.
GIT_CORPUS = [
    f"test: red\n\n{TRAILER}",
    f"test: red\n\n{TRAILER}\nClaude-Session: x\n",
    f"test: red\n\nWhy.\n\nCo-Authored-By: A <a@x>\n{TRAILER}\n\n\n",
    f"feat: x\n\n{TRAILER}\n\nprose closes it\n",
    f"feat: x\n\nquoted\n{TRAILER}\nin prose\n",
    f"{TRAILER}\n",  # the title is never a trailer
    f"feat: x\n{TRAILER}\n",  # still the title paragraph
    f"feat: x\n\nnot a trailer line\n{TRAILER}\nSigned-off-by: A <a@x>\n",
    f"feat: x\n\nnot a trailer\nnor this\nnor this one\nnor four\n{TRAILER}\n"
    "Signed-off-by: A <a@x>\n",
    f"feat: x\n\nSee: link\n  continued value\n{TRAILER}\n",
    "feat: x\n\nl9-session-role: auditor\n",
    "feat: x\n\nL9-Session-Role : auditor\n",
    "feat: x\n\nL9-Session-Role: auditor-ish\n",
    f"feat: x\n\n{TRAILER}\n# a comment line\n",
    (FIXTURES / "commit_message_fc51aa18.txt").read_text(encoding="utf-8"),
]


def _git_says(body: str) -> bool:
    out = subprocess.run(
        ["git", "interpret-trailers", "--parse", "--no-divider"],
        input=body.encode(),
        capture_output=True,
        check=True,
    ).stdout.decode()
    for line in out.splitlines():
        token, _, value = line.partition(":")
        if token.strip().lower() == "l9-session-role" and value.strip() == "auditor":
            return True
    return False


@pytest.mark.parametrize("body", GIT_CORPUS, ids=range(len(GIT_CORPUS)))
def test_parse_agrees_with_git_interpret_trailers(body: str) -> None:
    assert session_role._carries_auditor_trailer(body) is _git_says(body)


# --- both call sites, against real git history ---------------------------------


def test_auditor_commits_counts_only_a_real_trailer(repo: Path) -> None:
    real = _commit(repo, "tests/test_real.py", f"test: red\n\n{TRAILER}")
    prose = _commit(
        repo, "tests/test_prose.py", f"feat: gate\n\n{TRAILER}\n\nprose closes the message"
    )
    assert session_role.auditor_commits(real)
    assert session_role.auditor_commits(prose) == []
    assert session_role.auditor_authored(real)
    assert not session_role.auditor_authored(prose)


def test_auditor_touched_counts_only_a_real_trailer(repo: Path) -> None:
    _commit(repo, "tests/test_real.py", f"test: red\n\n{TRAILER}")
    _commit(repo, "tests/test_prose.py", f"feat: gate\n\nquoted:\n{TRAILER}\nin prose.")
    touched = session_role._auditor_touched(repo, ["tests"], time.monotonic() + 30, time.monotonic)
    assert touched == {"tests/test_real.py"}
