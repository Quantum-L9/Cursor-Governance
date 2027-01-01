"""``make test-fast`` finishes: a quick set always, then only what a change affects.

``REPO_TEST_FAST_PATHS`` grew from 3,117 tests to about 20,100, so Core stopped it at
120 s on every pull request and the check was green with most of it unrun. The recipe now
runs ``REPO_TEST_QUICK_PATHS`` first and to the end. The wide selection follows only when
Core's scope names the affected tests in an ``@argsfile`` (``PYTEST_ADDOPTS``).

The real recipe runs here with a stub interpreter that records each pytest call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

#: Entries only leave, or are swapped: the list this replaced grew one line at a time.
MAX_ENTRIES = 13
#: It reads every root file, so any change can change its result.
BOUNDARY = "tests/ops/autonomy/test_root_pe_boundary.py"


def _paths(name: str) -> list[str]:
    """``name`` as make expands it."""
    database = subprocess.run(
        ["make", "--no-print-directory", "-f", "Repo.mk", "-pnq", "."],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    ).stdout
    found = re.search(rf"(?m)^{name}\s*:?=\s*(.*)$", database)
    assert found is not None, f"Repo.mk does not define {name}"
    return found[1].split()


def _calls(tmp_path: Path, addopts: str | None, *, fail: str = "") -> tuple[int, list[list[str]]]:
    """The exit code and ``[PYTEST_ADDOPTS, *argv]`` of each pytest call the recipe makes."""
    record = tmp_path / "calls.txt"
    record.write_text("", encoding="utf-8")
    stub = tmp_path / "python"
    stub.write_text(
        f'#!/bin/sh\nprintf "%s|%s\\n" "$PYTEST_ADDOPTS" "$*" >> "{record}"\n'
        f'case "$*" in *"{fail or "never-matches"}"*) exit 1 ;; esac\nexit 0\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key != "PYTEST_ADDOPTS"}
    if addopts is not None:
        env["PYTEST_ADDOPTS"] = addopts
    done = subprocess.run(
        ["make", "--no-print-directory", "-o", "venv", "repo-test-fast", f"PYTHON={stub}"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    seen = [line.split("|", 1) for line in record.read_text(encoding="utf-8").splitlines()]
    return done.returncode, [[addopts_seen, *argv.split()] for addopts_seen, argv in seen]


def test_an_unclear_change_runs_the_quick_set_alone(tmp_path: Path) -> None:
    for addopts in (None, "", "--no-cov"):
        code, calls = _calls(tmp_path, addopts)
        assert code == 0
        assert len(calls) == 1, calls
        assert calls[0][0] == ""
        assert set(_paths("REPO_TEST_QUICK_PATHS")) <= set(calls[0])
        assert "tests/ops/scripts" not in calls[0]


def test_a_scoped_change_runs_the_quick_set_then_what_core_selected(tmp_path: Path) -> None:
    scope = "@/tmp/l9-pr-test-scope.args"
    code, calls = _calls(tmp_path, scope)
    assert code == 0
    assert len(calls) == 2, calls
    # Core's file deselects every unaffected test, the quick set's included.
    assert calls[0][0] == ""
    assert calls[1][0] == scope
    assert set(_paths("REPO_TEST_FAST_PATHS")) <= set(calls[1])


def test_a_failing_quick_test_fails_the_phase(tmp_path: Path) -> None:
    code, calls = _calls(tmp_path, "@/tmp/x.args", fail="test_gate_fail_closed.py")
    assert code != 0
    assert len(calls) == 1, "the phase must stop at the first failing call"


def test_every_pull_request_runs_the_boundary_test(tmp_path: Path) -> None:
    for addopts in (None, "@/tmp/l9-pr-test-scope.args"):
        code, calls = _calls(tmp_path, addopts)
        assert code == 0
        assert BOUNDARY in calls[0] and calls[0][0] == ""
    # As a literal path, for the readers of Repo.mk that do not run make.
    makefile = (ROOT / "Repo.mk").read_text(encoding="utf-8")
    last = makefile.rpartition("\nREPO_TEST_QUICK_PATHS := \\\n")[2]
    assert BOUNDARY in re.match(r"(?:\t.*\\\n)*\t.*", last)[0].replace("\\", " ").split()


def test_the_quick_set_needs_no_optional_consumer() -> None:
    """A path that an absent consumer takes with it would end pytest with exit 4."""
    contract = json.loads((ROOT / "ops/config/python-contract.json").read_text(encoding="utf-8"))
    roots = {
        s["optional_consumer_root"] for s in contract["suites"] if "optional_consumer_root" in s
    }
    assert roots
    for path in _paths("REPO_TEST_QUICK_PATHS"):
        assert not any(path.startswith(f"{root}/") for root in roots), path


def test_the_quick_set_is_literal_and_capped() -> None:
    quick = _paths("REPO_TEST_QUICK_PATHS")
    assert len(quick) == len(set(quick))
    assert len(quick) <= MAX_ENTRIES, "take an entry out for each one added"
    for path in quick:
        assert not path.startswith(("$", "@", "-")) and "*" not in path, path
        assert (ROOT / path).exists(), path


def test_the_wide_selection_collects_every_quick_path() -> None:
    # Its readers (the nightly proof, the merge policy) then hold for the quick set too.
    fast = [path.rstrip("/") for path in _paths("REPO_TEST_FAST_PATHS")]
    for path in _paths("REPO_TEST_QUICK_PATHS"):
        assert any(path == root or path.startswith(f"{root}/") for root in fast), path
