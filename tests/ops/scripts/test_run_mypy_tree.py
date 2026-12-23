"""The advisory mypy step checks the tree instead of stopping at a repeated module name."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "ops" / "scripts" / "run_mypy_tree.py"
WRONG = "x: int = 'text'\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    write(tmp_path, "pyproject.toml", "[tool.mypy]\nexclude = ['^docs/']\n")
    return tmp_path


def git(repo: Path, *arguments: str) -> None:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    subprocess.run(["git", *identity, *arguments], cwd=repo, check=True, capture_output=True)


def write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(repo: Path) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "c")


def run(repo: Path, *arguments: str) -> tuple[int, str]:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *arguments], cwd=repo, capture_output=True, text=True
    )
    return done.returncode, done.stdout + done.stderr


def test_files_sharing_a_module_name_are_all_checked(repo: Path) -> None:
    """Two `tests` packages: the shape at which `mypy .` stops here."""
    for name in ("pack-a/tests/__init__.py", "pack-b/tests/__init__.py", "docs/skipped.py"):
        write(repo, name, WRONG)
    commit(repo)
    stopped = subprocess.run(
        [sys.executable, "-m", "mypy", "."], cwd=repo, capture_output=True, text=True
    )
    assert "errors prevented further checking" in stopped.stdout
    code, output = run(repo)
    assert code == 1, output
    assert "mypy: 2 error(s) in 2 tracked file(s)" in output


def test_changed_judges_only_the_files_the_revision_changes(repo: Path) -> None:
    write(repo, "old.py", WRONG)
    commit(repo)
    write(repo, "new.py", "y: int = 1\n")
    commit(repo)
    code, output = run(repo, "--changed")
    assert code == 0, output
    assert "mypy: 0 error(s) in 1 changed file(s)" in output
    write(repo, "README.md", "no Python\n")
    commit(repo)
    assert run(repo, "--changed")[0] == 0


def test_an_error_in_an_imported_file_is_not_charged_to_the_change(repo: Path) -> None:
    write(repo, "lib.py", WRONG)
    commit(repo)
    write(repo, "new.py", "import lib\n\nprint(lib.x)\n")
    commit(repo)
    code, output = run(repo, "--changed")
    assert code == 0, output
    assert "mypy: 0 error(s) in 1 changed file(s)" in output
    code, output = run(repo)
    assert code == 1
    assert "mypy: 1 error(s) in 2 tracked file(s)" in output


def test_a_run_that_stops_is_not_reported_as_clean(repo: Path) -> None:
    write(repo, "broken.py", "def f(:\n")
    commit(repo)
    code, output = run(repo)
    assert code == 2, output
    assert "NOT CHECKED: 1 file(s)" in output


def test_a_package_name_mypy_refuses_does_not_stop_the_other_files(repo: Path) -> None:
    write(repo, "foo-bar/__init__.py", "")
    write(repo, "other.py", WRONG)
    commit(repo)
    code, output = run(repo)
    assert code == 2, output
    assert "mypy: 1 error(s) in 2 tracked file(s)" in output
    assert "NOT CHECKED: 1 file(s)" in output
