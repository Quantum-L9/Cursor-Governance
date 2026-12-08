"""validate_cited_commits reads a draft body from --body-file or --stdin (#1473).

A review reply is a draft text, not a tracked file; the remediator checks it
before posting. Each source is proved both ways against a real bare origin.
"""

from __future__ import annotations

import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "ops" / "scripts" / "validate_cited_commits.py"
spec = importlib.util.spec_from_file_location("validate_cited_commits_sources", SCRIPT)
assert spec is not None and spec.loader is not None
validator = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = validator
spec.loader.exec_module(validator)

ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, check=True, env={**os.environ, **ENV}
    )
    return out.stdout.decode().strip()


@pytest.fixture()
def shas(tmp_path: Path) -> tuple[Path, str, str]:
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    for name in ("a", "b"):
        (work / name).write_text(name, encoding="utf-8")
        git(work, "add", name)
        git(work, "commit", "-q", "-m", name)
        if name == "a":
            git(work, "push", "-q", "origin", "main")
            git(work, "fetch", "-q", "origin")
    return work, git(work, "rev-parse", "origin/main"), git(work, "rev-parse", "HEAD")


def test_body_file_is_checked(tmp_path: Path, shas: tuple[Path, str, str]) -> None:
    repo, published, local = shas
    body = tmp_path / "reply.md"
    body.write_text(f"**Fixed** in `{local[:8]}`\n", encoding="utf-8")
    assert validator.main(["--repo", str(repo), "--body-file", str(body)]) == 1
    body.write_text(f"**Fixed** in `{published[:8]}`\n", encoding="utf-8")
    assert validator.main(["--repo", str(repo), "--body-file", str(body)]) == 0


def test_stdin_is_checked(monkeypatch: pytest.MonkeyPatch, shas: tuple[Path, str, str]) -> None:
    repo, published, local = shas
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"Fixed in {local}\n"))
    assert validator.main(["--repo", str(repo), "--stdin"]) == 1
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"Fixed in {published}\n"))
    assert validator.main(["--repo", str(repo), "--stdin"]) == 0


def test_no_source_is_a_usage_error(shas: tuple[Path, str, str]) -> None:
    with pytest.raises(SystemExit) as exc:
        validator.main(["--repo", str(shas[0])])
    assert exc.value.code == 2


def test_an_unreadable_body_file_is_unresolved(tmp_path: Path, shas: tuple[Path, str, str]) -> None:
    assert validator.main(["--repo", str(shas[0]), "--body-file", str(tmp_path / "missing")]) == 2


def test_scan_texts_labels_findings(shas: tuple[Path, str, str]) -> None:
    repo, _, local = shas
    findings, _ = validator.scan_texts([("reply 1", f"x\nFixed in {local[:7]}")], repo, [])
    assert [(f.path, f.line, f.status) for f in findings] == [("reply 1", 2, "unreachable")]


def test_live_origin_ignores_a_forged_remote_tracking_ref(
    tmp_path: Path, shas: tuple[Path, str, str]
) -> None:
    repo, published, local = shas
    git(repo, "update-ref", "refs/remotes/origin/forged", local)
    body = tmp_path / "reply.md"
    body.write_text(f"Fixed in {local[:8]}\n", encoding="utf-8")
    # The local-ref mode is fooled by the forged name; live origin is not.
    assert validator.main(["--repo", str(repo), "--body-file", str(body)]) == 0
    assert validator.main(["--repo", str(repo), "--live-origin", "--body-file", str(body)]) == 1
    body.write_text(f"Fixed in {published[:8]}\n", encoding="utf-8")
    assert validator.main(["--repo", str(repo), "--live-origin", "--body-file", str(body)]) == 0


def test_live_origin_refuses_a_local_evidence_ref(
    tmp_path: Path, shas: tuple[Path, str, str]
) -> None:
    repo, _, _ = shas
    body = tmp_path / "reply.md"
    body.write_text("nothing cited\n", encoding="utf-8")
    argv = ["--repo", str(repo), "--live-origin", "--evidence-ref", "HEAD"]
    assert validator.main([*argv, "--body-file", str(body)]) == 2
