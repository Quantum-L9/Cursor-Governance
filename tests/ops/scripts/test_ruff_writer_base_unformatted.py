"""#890: the gate's ruff formatter leaves files that were unformatted at the merge base.

`make pr` ran `ruff format` on every changed Python file, so a one-line change
to a file its owner never formatted reformatted the whole file and buried the
authored hunk. A file that was formatted at the merge base, or is new, is still
formatted; one that was not keeps its untouched lines. `ruff check --fix`
behaviour is unchanged.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "ops" / "scripts"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _writer(repo: Path, tmp_path: Path, changed: list[str]) -> str:
    listing = tmp_path / "changed.txt"
    listing.write_text("".join(f"{p}\n" for p in changed), encoding="utf-8")
    observer = tmp_path / "observer.sh"
    observer.write_text("pre-commit() { return 0; }\n", encoding="utf-8")
    proc = subprocess.run(
        ["bash", str(SCRIPTS / "run_pr_precommit.sh"), str(repo)],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
        env={
            **os.environ,
            "WS": str(repo),
            "PR_BASE": "main",
            "PR_CHANGED_FILE": str(listing),
            "PR_PRECOMMIT_STAGE": "writers",
            "PR_PRECOMMIT_DEFER_DIRTY_STOP": "1",
            "BASH_ENV": str(observer),
        },
    )
    return proc.stdout + proc.stderr


def test_only_files_clean_at_base_or_new_are_formatted(tmp_path: Path) -> None:
    repo = tmp_path / "consumer"
    (repo / "src").mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    (repo / "pyproject.toml").write_text("[tool.ruff]\n", encoding="utf-8")
    (repo / "src" / "legacy.py").write_text("a=1\nb=2\n", encoding="utf-8")
    (repo / "src" / "clean.py").write_text("a = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base")
    _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-b", "feature")

    # The authored change: one line in each file, plus a new file.
    (repo / "src" / "legacy.py").write_text("a=1\nb=3\n", encoding="utf-8")
    (repo / "src" / "clean.py").write_text("a = 1\nc=3\n", encoding="utf-8")
    (repo / "src" / "new.py").write_text("n=1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "authored")

    out = _writer(repo, tmp_path, ["src/legacy.py", "src/clean.py", "src/new.py"])
    assert "ruff (changed): 3 file(s)" in out, out
    # Unformatted at base: whole-file formatting is not the PR's change.
    assert (repo / "src" / "legacy.py").read_text(encoding="utf-8") == "a=1\nb=3\n", out
    assert "src/legacy.py" in out and "unformatted at" in out, out
    # Clean at base, or new: formatted exactly as before.
    assert (repo / "src" / "clean.py").read_text(encoding="utf-8") == "a = 1\nc = 3\n", out
    assert (repo / "src" / "new.py").read_text(encoding="utf-8") == "n = 1\n", out


def test_ruff_check_fix_still_runs_on_a_base_unformatted_file(tmp_path: Path) -> None:
    repo = tmp_path / "consumer"
    (repo / "src").mkdir(parents=True)
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "test")
    (repo / "pyproject.toml").write_text('[tool.ruff.lint]\nselect = ["F401"]\n', encoding="utf-8")
    (repo / "src" / "legacy.py").write_text("x=1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base")
    _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-b", "feature")
    (repo / "src" / "legacy.py").write_text("import os\nx=1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "authored")

    out = _writer(repo, tmp_path, ["src/legacy.py"])
    assert (repo / "src" / "legacy.py").read_text(encoding="utf-8") == "x=1\n", out
