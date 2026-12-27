"""Every test file of the repository runs in the nightly ``make test``.

Founder rule, 2026-12-22: "nightly = full scans on whole repo (deep and thorough);
pr's = scoped scans on new code (Fast)". This replaces the guard that every test file
runs on some pull request (test_pr_ci_test_coverage.py and the directory allowlist of
test_required_ci_collects_all_tests.py). It took ``make test-fast`` to run on every
pull request into main, and since TEST-NIGHTLY (2026-12-21) it runs on none, so the
guard proved nothing; it made every new test file edit Repo.mk; and it allowlisted 27
Program Execution directories that ran nowhere. The scoped test jobs that still run on
such a pull request (governance-self-check and others) are unaffected.

What runs is derived, never listed: from the suites of
``ops/config/python-contract.json`` for pytest, and from what each command suite's own
runner discovers. A new test file needs no entry anywhere unless no suite reaches it.
"""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = Path("ops/config/python-contract.json")


def _module(relative: str) -> ModuleType:
    path = ROOT / relative
    name = f"_nightly_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


coverage = _module("ops/scripts/fast_selection_nightly_coverage.py")
shell = _module("tests/ops/scripts/test_shell_suites.py")


def _command_suites(root: Path, contract: dict) -> set[str]:
    """What the suites that are not pytest run, each read from what it executes."""
    ran = {
        str(path.relative_to(root))
        for path in _module("ops/scripts/run_skill_self_tests.py").discover_self_tests(root)
    }
    wave3 = _module("environment/agents/generated-data/tests/run_wave3_tests.py")
    for directory, pattern in wave3.SUITES:
        ran |= {str(path.relative_to(ROOT)) for path in directory.glob(pattern)}
    for suite in contract["suites"]:
        if suite["kind"] != "command_sequence":
            continue
        for argv in suite["profiles"]["local"]["argv"]:
            for found in re.finditer(r"find (\S+) -maxdepth 1 -name '([^']+)'", " ".join(argv)):
                base = root / suite["working_directory"] / found[1]
                ran |= {str(path.relative_to(root)) for path in base.glob(found[2])}
    return ran


def unrun(root: Path) -> list[str]:
    """The tracked test files that no nightly suite runs."""
    contract = json.loads((root / CONTRACT).read_text(encoding="utf-8"))
    ignored = coverage.conftest_collect_ignore((root / "conftest.py").read_text(encoding="utf-8"))
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    config = coverage.pytest_config(pyproject, ignored)
    python = coverage.tracked_files(root)
    ran = set(coverage.pytest_owners(python, config, coverage._registry(contract)))
    ran |= _command_suites(root, contract)
    ran |= {entry["path"] for entry in contract["non_test_exclusions"]}
    ran |= set(shell.shell_tests(root))

    def is_test(name: str) -> bool:
        path = PurePosixPath(name)
        # Any spelling, wider than the shell runner's: an unusual name fails here
        # instead of never running.
        patterns = (*config.python_files, "test[_-]*.sh", "*[_-]test.sh", "*.bats")
        return any(fnmatch.fnmatch(path.name, p) for p in patterns) and not any(
            fnmatch.fnmatch(part, retired)
            for part in path.parts[:-1]
            for retired in config.norecursedirs
        )

    done = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True, text=True
    )
    return sorted(n for n in done.stdout.split("\0") if n and is_test(n) and n not in ran)


def test_every_test_file_runs_nightly() -> None:
    missing = unrun(ROOT)
    assert not missing, (
        f"no nightly suite runs these; give one of the suites in {CONTRACT} their directory "
        f"(Repo.mk REPO_TEST_FAST_PATHS needs no entry): {missing}"
    )


def test_the_shell_tests_are_themselves_collected() -> None:
    assert len(shell.shell_tests()) >= 29
    python = coverage.tracked_files(ROOT)
    contract = json.loads((ROOT / CONTRACT).read_text(encoding="utf-8"))
    config = coverage.pytest_config((ROOT / "pyproject.toml").read_text(encoding="utf-8"), ())
    owners = coverage.pytest_owners(python, config, coverage._registry(contract))
    assert owners["tests/ops/scripts/test_shell_suites.py"] == coverage.ROOT_SUITE


@pytest.fixture
def planted(tmp_path: Path) -> Path:
    """The repository's own configuration over a tree of planted test files."""
    for name in ("conftest.py", "pyproject.toml", str(CONTRACT)):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def _plant(root: Path, name: str) -> list[str]:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text("", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "-f", name], check=True)
    return unrun(root)


@pytest.mark.parametrize(
    "name",
    [
        "tests/brand_new/test_x.py",
        "brand/new/x_test.py",
        "ops/scripts/tests/test_new.sh",
        "skills/l9-new/tests/test-new.sh",
        # "docs" is a retired directory name, not a retired ending.
        "skills/l9-update-agent-docs/tests/test_new.sh",
        "environment/program-execution/adapters/new/tests/test_x.py",
        "docs/evidence/test_x.py",  # documentation, never collected
    ],
)
def test_a_new_test_file_needs_no_entry(planted: Path, name: str) -> None:
    assert _plant(planted, name) == []


@pytest.mark.parametrize(
    "name",
    [
        # Under a tree the root conftest.py ignores, outside every suite's directories.
        "environment/program-execution/brand_new/tests/test_x.py",
        # Shell tests whose names the shell runner does not match.
        "ops/scripts/tests/new_test.sh",
        "ops/scripts/tests/new.bats",
    ],
)
def test_a_test_file_no_suite_runs_fails(planted: Path, name: str) -> None:
    assert _plant(planted, name) == [name]
