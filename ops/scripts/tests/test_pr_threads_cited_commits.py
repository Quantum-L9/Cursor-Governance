"""pr_threads.py reply refuses a commit citation origin does not carry (#1473).

The single-reply route had the same defect as reply_threads.py. The checkout is a
real repository with a real bare origin; only the gh transport is faked.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import pr_threads  # noqa: E402

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, env=ENV
    ).stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


def _summary(root: Path) -> None:
    path = root / ".l9" / "pr" / "pr-summary.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"schema": "l9.pr_summary.v1", "repo": "o/r", "number": 612, "state": "open"}),
        encoding="utf-8",
    )


@pytest.fixture()
def checkout(tmp_path: Path) -> tuple[Path, str, str]:
    origin, root = tmp_path / "origin.git", tmp_path / "ws"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    _git(root, "remote", "add", "origin", str(origin))
    published = _commit(root, "a")
    _git(root, "push", "-q", "origin", "main")
    _git(root, "fetch", "-q", "origin")
    local = _commit(root, "b")
    _summary(root)
    return root, published, local


def _reply(root: Path, body: str) -> list[list[str]]:
    seen: list[list[str]] = []

    def fake(argv: list[str], *, input_text: str | None = None) -> str:
        seen.append(argv)
        return "{}"

    pr_threads.execute(
        ["reply", "--pr", "612", "--comment-id", "5"],
        workspace=root,
        origin="o/r",
        run=fake,
        stdin=body,
    )
    return seen


def test_a_reply_citing_an_unpublished_commit_posts_nothing(
    checkout: tuple[Path, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    root, _, local = checkout
    seen: list[list[str]] = []
    with pytest.raises(SystemExit) as exc:
        seen = _reply(root, f"**Fixed** in `{local[:7]}`\n")
    assert exc.value.code == 1
    assert seen == []
    assert "origin does not carry" in capsys.readouterr().err


def test_a_reply_citing_a_published_commit_is_posted(checkout: tuple[Path, str, str]) -> None:
    root, published, _ = checkout
    seen = _reply(root, f"**Fixed** in `{published[:7]}`\n")
    assert any(a[-3].endswith("/replies") for a in seen if len(a) >= 3)


def test_a_container_local_line_is_exempt(checkout: tuple[Path, str, str]) -> None:
    root, _, local = checkout
    seen = _reply(root, f"Reproduced at {local[:7]} (container-local)\n")
    assert seen, "a line marked container-local is exempt, as in reply_threads.py"


def test_a_citation_that_cannot_be_checked_fails_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "plain"
    root.mkdir()
    _summary(root)
    with pytest.raises(SystemExit) as exc:
        _reply(root, "**Fixed** in `abcdef1`\n")
    assert exc.value.code == 1
    assert "cannot verify" in capsys.readouterr().err


def test_a_hand_made_remote_tracking_ref_publishes_nothing(
    checkout: tuple[Path, str, str],
) -> None:
    """Same rule as reply_threads: only what origin serves now counts."""
    root, _, local = checkout
    _git(root, "update-ref", "refs/remotes/origin/forged", local)
    with pytest.raises(SystemExit) as exc:
        _reply(root, f"**Fixed** in `{local[:7]}`\n")
    assert exc.value.code == 1


def test_a_pushed_but_unfetched_commit_is_posted(checkout: tuple[Path, str, str]) -> None:
    root, _, local = checkout
    _git(root, "push", "-q", "origin", f"{local}:refs/heads/fix")
    assert _reply(root, f"**Fixed** in `{local[:7]}`\n")
