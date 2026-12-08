"""#1254 / #1146 / #1002: untracked `.l9/` runtime state is not a changed file.

`make pr` resolves its change set with resolve_changed_files.sh, which
includes untracked files. In a consumer repository whose `.gitignore` does not
cover `.l9/`, the author's `.l9/pr/pr-intent.json` (rule 48) was therefore
handed to the pre-commit fixers and the security scan: end-of-file-fixer
rewrote it and failed the first gate run. Untracked `.l9/` paths are now
dropped; a tracked `.l9/` contract file the branch changes is still gated.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
RESOLVER = REPO_ROOT / "ops" / "scripts" / "resolve_changed_files.sh"


def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)


def run_resolver(cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(RESOLVER)],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={
            "PATH": "/usr/bin:/bin:/usr/local/bin",
            "HOME": str(cwd),
            "PR_ALLOW_EMPTY": "1",
            "PR_BASE": "origin/main",
            "WS": str(cwd),
        },
        check=False,
        timeout=120,
    )


def _consumer(tmp_path: Path) -> Path:
    repo = tmp_path / "consumer"
    repo.mkdir()
    git("init", "-q", "-b", "main", cwd=repo)
    git("config", "user.email", "t@example.invalid", cwd=repo)
    git("config", "user.name", "t", cwd=repo)
    (repo / "README.md").write_text("x\n")
    (repo / ".l9").mkdir()
    (repo / ".l9" / "ci.json").write_text("{}\n")
    git("add", "--", "README.md", ".l9/ci.json", cwd=repo)
    git("commit", "-q", "-m", "init", cwd=repo)
    git("update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)
    git("switch", "-q", "-c", "feature", cwd=repo)
    return repo


def test_untracked_runtime_state_is_not_a_changed_file(tmp_path: Path) -> None:
    repo = _consumer(tmp_path)
    (repo / ".l9" / "pr").mkdir()
    (repo / ".l9" / "pr" / "pr-intent.json").write_text('{"schema": "l9.pr_intent.v1"}')
    (repo / ".l9" / "autonomy").mkdir()
    (repo / ".l9" / "autonomy" / "l4-phase.json").write_text("{}")
    (repo / "new.py").write_text("x = 1\n")
    proc = run_resolver(repo)
    assert proc.returncode == 0, proc.stderr
    files = proc.stdout.split()
    assert "new.py" in files
    assert not [f for f in files if f.startswith(".l9/")], files


def test_a_tracked_l9_contract_change_is_still_gated(tmp_path: Path) -> None:
    repo = _consumer(tmp_path)
    (repo / ".l9" / "ci.json").write_text('{"changed": true}\n')
    git("commit", "-q", "-am", "contract", cwd=repo)
    (repo / ".l9" / "pr").mkdir()
    (repo / ".l9" / "pr" / "pr-intent.json").write_text("{}")
    proc = run_resolver(repo)
    assert proc.returncode == 0, proc.stderr
    files = proc.stdout.split()
    assert ".l9/ci.json" in files
    assert ".l9/pr/pr-intent.json" not in files


def test_an_explicit_l9_path_still_wins(tmp_path: Path) -> None:
    repo = _consumer(tmp_path)
    (repo / ".l9" / "pr").mkdir()
    (repo / ".l9" / "pr" / "pr-intent.json").write_text("{}")
    proc = subprocess.run(
        ["bash", str(RESOLVER), ".l9/pr/pr-intent.json"],
        cwd=repo,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(repo), "WS": str(repo)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.split() == [".l9/pr/pr-intent.json"]
