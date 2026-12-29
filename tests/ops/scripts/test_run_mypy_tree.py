"""The mypy step checks the tree instead of stopping at a repeated module name, holds the
whole-tree count to a committed ceiling, and fails when there is no count."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "ops" / "scripts" / "run_mypy_tree.py"
CEILING = Path("ops") / "config" / "mypy-error-ceiling.json"
WORKFLOW = REPO / ".github" / "workflows" / "l9-lint-test.yml"
WRONG = "x: int = 'text'\n"
#: Whole-tree errors when the ceiling landed (2026-12-29, hosted run 52466870005 and a
#: local run at 3784bb945). The committed ceiling may go below this, never above: raising
#: it means editing this number too, in the same reviewed change.
AUDITED_CEILING = 2965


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


def run(
    repo: Path, *arguments: str, python: tuple[str, ...] = (), actions: bool = False
) -> tuple[int, str]:
    """Run the script in *repo*, off GitHub Actions unless *actions* (no step summary)."""
    env = {
        k: v for k, v in os.environ.items() if k not in {"GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY"}
    }
    if actions:
        env["GITHUB_ACTIONS"] = "true"
    done = subprocess.run(
        [sys.executable, *python, str(SCRIPT), *arguments],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env,
    )
    return done.returncode, done.stdout + done.stderr


def ceiling(repo: Path, errors: object) -> None:
    write(repo, str(CEILING), json.dumps({"errors": errors}))


def two_errors(repo: Path) -> None:
    write(repo, "a.py", WRONG)
    write(repo, "b.py", WRONG)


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


# -- the ceiling: the whole-tree count may not rise ---------------------------------


def test_whole_tree_at_the_ceiling_passes(repo: Path) -> None:
    two_errors(repo)
    ceiling(repo, 2)
    commit(repo)
    code, output = run(repo)
    assert code == 0, output
    assert "mypy: 2 error(s) in 2 tracked file(s)" in output
    assert "at the ceiling 2" in output


def test_whole_tree_above_the_ceiling_fails_and_names_both_numbers(repo: Path) -> None:
    two_errors(repo)
    ceiling(repo, 1)
    commit(repo)
    code, output = run(repo, actions=True)
    assert code == 1, output
    assert "::error title=mypy::mypy: 2 error(s) in 2 tracked file(s)" in output
    assert f"ABOVE the ceiling 1 by 1 ({CEILING})" in output


def test_whole_tree_below_the_ceiling_passes_and_names_the_lower_number(repo: Path) -> None:
    two_errors(repo)
    ceiling(repo, 5)
    commit(repo)
    code, output = run(repo)
    assert code == 0, output
    assert f"below the ceiling 5: lower {CEILING} to 2" in output
    assert json.loads((repo / CEILING).read_text(encoding="utf-8")) == {"errors": 5}


def test_no_ceiling_file_means_a_ceiling_of_zero(repo: Path) -> None:
    write(repo, "a.py", WRONG)
    commit(repo)
    code, output = run(repo)
    assert code == 1, output
    assert "ABOVE the ceiling 0 by 1" in output


@pytest.mark.parametrize("errors", [-1, "2965", 1.5, True, None])
@pytest.mark.parametrize("scope", [(), ("--changed",)])
def test_an_unreadable_ceiling_fails_instead_of_passing(
    repo: Path, errors: object, scope: tuple[str, ...]
) -> None:
    write(repo, "a.py", "y: int = 1\n")
    commit(repo)
    ceiling(repo, errors)
    commit(repo)
    code, output = run(repo, *scope)
    assert code == 2, output
    assert "NOT RUN" in output
    write(repo, str(CEILING), "{not json")
    assert run(repo, *scope)[0] == 2
    write(repo, str(CEILING), "{}")
    assert run(repo, *scope)[0] == 2


# -- changed files: errors already there do not fail the pull request -----------------


def test_changed_files_with_errors_already_in_them_pass(repo: Path) -> None:
    """The required check must not go red for the debt in a file a change touches."""
    two_errors(repo)
    ceiling(repo, 2)
    commit(repo)
    write(repo, "a.py", WRONG + "z: int = 2\n")
    commit(repo)
    code, output = run(repo, "--changed", actions=True)
    assert code == 0, output
    assert "::warning title=mypy::mypy: 1 error(s) in 1 changed file(s)" in output
    assert "not judged here, the whole-tree run holds the total to 2" in output


def test_changed_files_with_a_new_error_pass_and_the_whole_tree_run_fails(repo: Path) -> None:
    """The stated trade-off: the rise is caught by the whole-tree run, not on the change."""
    two_errors(repo)
    ceiling(repo, 2)
    commit(repo)
    write(repo, "c.py", WRONG)
    commit(repo)
    assert run(repo, "--changed")[0] == 0
    code, output = run(repo)
    assert code == 1, output
    assert "ABOVE the ceiling 2 by 1" in output


# -- no count is a failure, in both scopes ---------------------------------------------


@pytest.mark.parametrize("scope", [(), ("--changed",)])
def test_a_mypy_crash_fails(repo: Path, scope: tuple[str, ...]) -> None:
    """A plugin that cannot be imported: mypy exits without a count."""
    write(repo, "old.py", "y: int = 1\n")
    commit(repo)
    write(
        repo, "pyproject.toml", "[tool.mypy]\nexclude = ['^docs/']\nplugins = ['absent_plugin']\n"
    )
    write(repo, "new.py", "y: int = 1\n")
    ceiling(repo, 100)
    commit(repo)
    code, output = run(repo, *scope, actions=True)
    assert code == 2, output
    assert "::error title=mypy::" in output
    assert "NOT CHECKED" in output


@pytest.mark.parametrize("scope", [(), ("--changed",)])
def test_an_early_stop_fails_even_under_the_ceiling(repo: Path, scope: tuple[str, ...]) -> None:
    write(repo, "old.py", "y: int = 1\n")
    ceiling(repo, 100)
    commit(repo)
    write(repo, "broken.py", "def f(:\n")
    commit(repo)
    code, output = run(repo, *scope)
    assert code == 2, output
    assert f"NOT CHECKED: {1 if scope else 2} file(s)" in output


@pytest.mark.parametrize("scope", [(), ("--changed",)])
def test_a_missing_mypy_fails(repo: Path, scope: tuple[str, ...]) -> None:
    """`-S` hides site-packages: the interpreter has no mypy."""
    write(repo, "a.py", "y: int = 1\n")
    commit(repo)
    write(repo, "b.py", "y: int = 1\n")
    commit(repo)
    code, output = run(repo, *scope, python=("-S",))
    assert code == 2, output
    assert "::error title=mypy::mypy cannot be imported" in output


def test_a_whole_tree_with_no_file_to_check_fails(repo: Path) -> None:
    write(repo, "docs/skipped.py", WRONG)
    commit(repo)
    code, output = run(repo)
    assert code == 2, output
    assert "NOT RUN, the whole tree lists no Python file" in output


def test_a_change_whose_parent_cannot_be_read_fails(repo: Path) -> None:
    """A checkout without the first parent: the changed files cannot be listed."""
    write(repo, "a.py", "y: int = 1\n")
    commit(repo)
    code, output = run(repo, "--changed")
    assert code == 2, output
    assert "NOT RUN" in output


# -- this repository's ceiling and the step that enforces it ----------------------------


def test_the_committed_ceiling_never_goes_above_the_audited_number() -> None:
    record = json.loads((REPO / CEILING).read_text(encoding="utf-8"))
    assert record["schema"] == "l9.mypy-error-ceiling/v1"
    assert type(record["errors"]) is int
    assert 0 <= record["errors"] <= AUDITED_CEILING, record["errors"]


def test_the_workflow_step_can_fail_and_keeps_its_job_name() -> None:
    lint = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["lint"]
    assert lint["name"] == "Lint and Type Check"
    assert "continue-on-error" not in lint
    (step,) = [step for step in lint["steps"] if step.get("name") == "mypy"]
    assert "continue-on-error" not in step
    assert "if" not in step
    assert "set -euo pipefail" in step["run"]
    assert "python ops/scripts/run_mypy_tree.py\n" in step["run"]
    assert "python ops/scripts/run_mypy_tree.py --changed\n" in step["run"]
    assert "|| true" not in step["run"]
    whole = "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
    assert step["env"]["SCOPE"] == "${{ (" + whole + ") && 'whole' || 'changed' }}"


def test_make_lint_mypy_runs_the_same_script() -> None:
    fragment = (REPO / "ops" / "make" / "quality.mk").read_text(encoding="utf-8")
    assert "lint-mypy: venv\n\t$(PYTHON) ops/scripts/run_mypy_tree.py\n" in fragment
