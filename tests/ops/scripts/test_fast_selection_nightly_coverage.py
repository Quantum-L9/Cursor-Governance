"""CI-LAT-1: every ``make test-fast`` test file also runs in a nightly suite.

Core's scoped pull-request selection (l9-ci-core ``docs/pr-test-scope.md``)
leaves unaffected test files out of a pull request. This guard keeps the
claim that each of them still runs nightly (Core ``nightly-full-suite.yml``
runs ``make test`` -> the ``ops/config/python-contract.json`` registry)
machine-checked, and pins the pytest semantics the static proof models
against hand-built repositories.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "ops/scripts/fast_selection_nightly_coverage.py"


def _load():
    spec = importlib.util.spec_from_file_location("fast_selection_nightly_coverage", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cov = _load()

PYPROJECT = """
[tool.pytest.ini_options]
norecursedirs = ["_archived"]
addopts = "--import-mode=importlib --ignore=skip/test_skip.py"
"""
CONTRACT = {
    "suites": [
        {"id": "repo-root", "profiles": {"local": {"argv": [".", "--ignore=gen/tests"]}}},
        {"id": "owned-suite", "owned_paths": ["owned"]},
    ]
}


def _repo(tmp_path: Path, repo_mk: str, files: list[str], conftest: str = "") -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "Repo.mk").write_text(repo_mk, encoding="utf-8")
    (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (root / "ops/config").mkdir(parents=True)
    (root / "ops/config/python-contract.json").write_text(json.dumps(CONTRACT), encoding="utf-8")
    if conftest:
        (root / "conftest.py").write_text(conftest, encoding="utf-8")
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("def test_x():\n    pass\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    return root


# --- the live repository ----------------------------------------------------

# The test-fast roots no nightly registry suite collected when this guard was
# taken (2026-12-07, main @ ea11dc9: 125 files; the root conftest.py
# collect_ignores them). CTO answer A-CL-001 gave them a registry suite, so
# the frozen shrink-only list this guard started with is empty and the proof
# must PASS outright. They must stay owned by that named nightly suite.
PE_FAST_ROOTS = (
    "environment/program-execution/conformance",
    "environment/program-execution/scripts/tests",
    "environment/program-execution/tests",
)
PE_SUITE = "suite:program-execution-fast-roots"


def test_live_repository_every_fast_file_has_a_nightly_suite() -> None:
    report = cov.evaluate(REPO)
    assert report.status == "PASS", (report.detail, report.uncovered[:20])
    assert report.uncovered == ()


def test_live_program_execution_roots_are_owned_by_the_named_nightly_suite() -> None:
    report = cov.evaluate(REPO)
    pe_files = {
        path: owner
        for path, owner in report.owners.items()
        if any(cov._under(path, root) for root in PE_FAST_ROOTS)
    }
    assert len(pe_files) >= 125, len(pe_files)
    assert set(pe_files.values()) == {PE_SUITE}
    for root in PE_FAST_ROOTS:
        assert any(cov._under(path, root) for path in pe_files), root


def test_live_registry_suite_names_its_import_root_explicitly() -> None:
    contract = json.loads((REPO / "ops/config/python-contract.json").read_text(encoding="utf-8"))
    suite = next(s for s in contract["suites"] if s["id"] == PE_SUITE.removeprefix("suite:"))
    assert suite["kind"] == "pytest"
    assert sorted(suite["owned_paths"]) == sorted(PE_FAST_ROOTS)
    assert suite["working_directory"] == "."
    assert suite["allow_exit_5"] is False
    assert "${REPO_ROOT}/environment/program-execution" in suite["env"]["PYTHONPATH"].split(":")
    for profile in ("local", "ci"):
        argv = suite["profiles"][profile]["argv"]
        assert [token for token in argv if token in PE_FAST_ROOTS] == list(PE_FAST_ROOTS)


def test_live_cli_exit_code_and_report_agree() -> None:
    result = subprocess.run(
        ["python3", str(SCRIPT), "--root", str(REPO), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads(result.stdout)
    assert data["schema"] == cov.SCHEMA
    assert data["status"] == "PASS"
    assert result.returncode == 0, result.stdout + result.stderr
    assert sum(data["covered_by"].values()) + len(data["uncovered"]) == data["fast_file_count"]


# --- Make parsing -----------------------------------------------------------


def test_make_list_resets_appends_and_joins_continuations() -> None:
    text = "A := x \\\n\ty\nA += z\nB := q\nA += w # trailing comment\n"
    assert cov.make_list(text, "A") == ("x", "y", "z", "w")
    assert cov.make_list("A := x\nA := y\n", "A") == ("y",)
    assert cov.make_list("", "A") == ()


@pytest.mark.parametrize("word", ["$(SEL)", "${SEL}", "tests/*", "test?.py"])
def test_make_list_refuses_a_non_literal_word(word: str) -> None:
    with pytest.raises(cov.CoverageUnknown):
        cov.make_list(f"A := tests {word}\n", "A")


# --- conftest parsing -------------------------------------------------------


def test_collect_ignore_reads_assign_augassign_append_extend() -> None:
    source = (
        'collect_ignore = ["a"]\n'
        'collect_ignore += ["b"]\n'
        'collect_ignore.append("c")\n'
        'collect_ignore.extend(["d/e"])\n'
    )
    assert cov.conftest_collect_ignore(source) == ("a", "b", "c", "d/e")
    assert cov.conftest_collect_ignore(source, "sub") == ("sub/a", "sub/b", "sub/c", "sub/d/e")


@pytest.mark.parametrize(
    "source",
    [
        "collect_ignore = [NAME]\n",
        "collect_ignore_glob = ['*.py']\n",
        "def pytest_ignore_collect(collection_path):\n    return None\n",
        "collect_ignore.insert(0, 'x')\n",
        "collect_ignore = other = ['x']\n",
    ],
)
def test_collect_ignore_non_literal_is_unknown(source: str) -> None:
    with pytest.raises(cov.CoverageUnknown):
        cov.conftest_collect_ignore(source)


# --- pytest collection semantics the proof models ---------------------------


def test_an_ignore_never_removes_an_initial_path_or_what_is_below_an_ignore_above_it() -> None:
    config = cov.PytestConfig(("test_*.py",), (), ("pe", "pe/tests/test_b.py"))
    files = ["pe/tests/test_a.py", "pe/tests/test_b.py"]
    # From ".", the ignore "pe" is strictly below the initial path: both gone.
    assert cov.collected(files, ".", config) == set()
    # Named explicitly, "pe/tests" sits below the ignore "pe": not removed,
    # but test_b.py is strictly below the initial path and is removed.
    assert cov.collected(files, "pe/tests", config) == {"pe/tests/test_a.py"}
    # A file named on the command line is collected whatever ignores it.
    assert cov.collected(files, "pe/tests/test_b.py", config) == {"pe/tests/test_b.py"}


def test_norecursedirs_and_python_files_apply_below_the_initial_path() -> None:
    config = cov.PytestConfig(("test_*.py",), ("_archived",), ())
    files = ["t/_archived/test_old.py", "t/test_new.py", "t/helper.py", "_archived/test_x.py"]
    assert cov.collected(files, "t", config) == {"t/test_new.py"}
    assert cov.collected(files, "_archived", config) == {"_archived/test_x.py"}


# --- the verdict on hand-built repositories ---------------------------------

CONFTEST_PE = 'collect_ignore = ["pe"]\n'


def test_a_fast_file_the_nightly_ignores_fails_and_is_named(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := tests pe/tests\n",
        ["tests/test_a.py", "pe/tests/test_pe.py"],
        CONFTEST_PE,
    )
    report = cov.evaluate(root)
    assert report.status == "FAIL"
    assert report.uncovered == ("pe/tests/test_pe.py",)
    assert report.owners == {"tests/test_a.py": "repo-root"}
    assert cov.main(["--root", str(root)]) == 1


def test_a_registry_suite_owning_the_ignored_root_closes_the_gap(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := tests owned/tests\n",
        ["tests/test_a.py", "owned/tests/test_pe.py"],
        'collect_ignore = ["owned"]\n',
    )
    report = cov.evaluate(root)
    assert report.status == "PASS"
    assert report.owners["owned/tests/test_pe.py"] == "suite:owned-suite"
    assert cov.main(["--root", str(root)]) == 0


def test_a_registry_suite_owned_path_covers_and_root_ignores_apply(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := owned gen/tests skip/test_skip.py\n",
        ["owned/test_o.py", "gen/tests/test_g.py", "skip/test_skip.py"],
        'collect_ignore = ["owned"]\n',
    )
    report = cov.evaluate(root)
    assert report.owners == {"owned/test_o.py": "suite:owned-suite"}
    # gen/tests is ignored by the root suite's own argv, skip/ by pyproject addopts.
    assert report.uncovered == ("gen/tests/test_g.py", "skip/test_skip.py")


@pytest.mark.parametrize(
    ("repo_mk", "detail"),
    [
        ("", "is empty"),
        ("REPO_TEST_FAST_PATHS := $(SEL)\n", "not a literal path"),
        ("REPO_TEST_FAST_PATHS := tests missing\n", "hold no tracked file"),
    ],
)
def test_unreadable_or_empty_inputs_are_unknown_never_pass(
    tmp_path: Path, repo_mk: str, detail: str
) -> None:
    root = _repo(tmp_path, repo_mk, ["tests/test_a.py"])
    report = cov.evaluate(root)
    assert report.status == "UNKNOWN"
    assert detail in report.detail
    assert cov.main(["--root", str(root)]) == 2


def test_a_missing_registry_is_unknown(tmp_path: Path) -> None:
    root = _repo(tmp_path, "REPO_TEST_FAST_PATHS := tests\n", ["tests/test_a.py"])
    (root / "ops/config/python-contract.json").unlink()
    assert cov.evaluate(root).status == "UNKNOWN"


def test_a_non_literal_conftest_is_unknown(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := tests\n",
        ["tests/test_a.py"],
        "collect_ignore = sorted(NAMES)\n",
    )
    assert cov.evaluate(root).status == "UNKNOWN"
