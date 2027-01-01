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
        {
            "id": "owned-suite",
            "kind": "pytest",
            "working_directory": ".",
            "owned_paths": ["owned"],
            "profiles": {"local": {"argv": ["owned"]}, "ci": {"argv": ["owned", "-n", "auto"]}},
        },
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


@pytest.mark.optional_consumer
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
    assert sorted(suite["owned_paths"]) == sorted(
        [*PE_FAST_ROOTS, "tests/environment/program_execution"]
    )
    assert suite["working_directory"] == "."
    assert suite["allow_exit_5"] is False
    assert "${REPO_ROOT}/environment/program-execution" in suite["env"]["PYTHONPATH"].split(":")
    for profile in ("local", "ci"):
        argv = suite["profiles"][profile]["argv"]
        assert [token for token in argv if token in PE_FAST_ROOTS] == list(PE_FAST_ROOTS)
        assert "tests/environment/program_execution" in argv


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


# --- F1 (auditor) repair: collection, not owned_paths -----------------------


def _suite_repo(tmp_path: Path, suite: dict[str, object]) -> Path:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := pe/tests\n",
        ["pe/tests/test_a.py", "pe/tests/deep/test_b.py"],
        'collect_ignore = ["pe"]\n',
    )
    contract = {"suites": [CONTRACT["suites"][0], suite]}
    (root / "ops/config/python-contract.json").write_text(json.dumps(contract), encoding="utf-8")
    return root


def test_a_file_only_an_opaque_suite_claims_is_unknown_not_fail_or_pass(
    tmp_path: Path,
) -> None:
    for kind in ("command", "command_sequence"):
        (tmp_path / kind).mkdir()
        root = _suite_repo(
            tmp_path / kind,
            {"id": "opaque", "kind": kind, "owned_paths": ["pe"], "profiles": {}},
        )
        report = cov.evaluate(root)
        assert report.status == "UNKNOWN", report
        assert report.unproven == ("pe/tests/deep/test_b.py", "pe/tests/test_a.py")
        assert report.uncovered == ()
        assert cov.main(["--root", str(root)]) == 2


def test_every_declared_profile_must_collect_the_file(tmp_path: Path) -> None:
    root = _suite_repo(
        tmp_path,
        {
            "id": "split",
            "kind": "pytest",
            "working_directory": ".",
            "owned_paths": ["pe"],
            "profiles": {
                "local": {"argv": ["pe/tests"]},
                "ci": {"argv": ["pe/tests", "--ignore=pe/tests/deep", "-n", "auto"]},
            },
        },
    )
    report = cov.evaluate(root)
    assert report.status == "FAIL"
    assert report.owners == {"pe/tests/test_a.py": "suite:split"}
    assert report.uncovered == ("pe/tests/deep/test_b.py",)


def test_suite_argv_paths_are_relative_to_its_working_directory(tmp_path: Path) -> None:
    root = _suite_repo(
        tmp_path,
        {
            "id": "nested",
            "kind": "pytest",
            "working_directory": "pe",
            "owned_paths": ["pe/tests"],
            "profiles": {"local": {"argv": ["tests", "-o", "addopts="]}},
        },
    )
    report = cov.evaluate(root)
    assert report.status == "PASS", report
    assert set(report.owners.values()) == {"suite:nested"}


@pytest.mark.parametrize(
    "argv",
    [
        ["pe/tests", "--unknown-option", "value"],
        ["pe/tests", "--deselect", "pe/tests/test_a.py"],
        ["${REPO_ROOT}/pe/tests"],
        "pe/tests",
    ],
)
def test_an_argv_the_proof_cannot_model_is_unknown(tmp_path: Path, argv: object) -> None:
    root = _suite_repo(
        tmp_path,
        {
            "id": "odd",
            "kind": "pytest",
            "working_directory": ".",
            "owned_paths": ["pe"],
            "profiles": {"local": {"argv": argv}},
        },
    )
    assert cov.evaluate(root).status == "UNKNOWN"


# --- AUDITOR SECTION (lane CI-LAT-1; by the campaign auditor) -----------------
# Builders never edit, move or delete anything from this marker to the end of
# the file. It is here, not in its own module, because the publication plane
# refuses a new file on this PR (ADR-0052 file scope).
#
# Finding F1 (audited head 908d11524cbc6825b405b400a53759c47209de65): the
# coverage proof attributes a test-fast file to a non-root registry suite on
# ``owned_paths`` alone. ``owned_paths`` is a declaration the registry runner
# uses for change scoping, not evidence that the suite collects the file. The
# lane claims every file leaving the pull-request path provably runs in a named
# nightly suite, and the proof must fail closed (L9-UNKNOWN-001): a file is
# covered by a suite only when that suite is a pytest suite whose nightly argv
# collects it. A suite whose kind the proof cannot model (``command``,
# ``command_sequence``) never turns the verdict PASS.

_AUDIT_PYPROJECT = '[tool.pytest.ini_options]\naddopts = "--import-mode=importlib"\n'
_AUDIT_REPO_MK = "REPO_TEST_FAST_PATHS := owned\n"
_AUDIT_ROOT_SUITE = {
    "id": "repo-root",
    "kind": "pytest",
    "owned_paths": ["."],
    "profiles": {"local": {"argv": [".", "--ignore=owned"]}},
}


def _audit_repo(tmp_path: Path, owning_suite: dict[str, object]) -> Path:
    root = tmp_path / "audit-repo"
    root.mkdir()
    (root / "Repo.mk").write_text(_AUDIT_REPO_MK, encoding="utf-8")
    (root / "pyproject.toml").write_text(_AUDIT_PYPROJECT, encoding="utf-8")
    (root / "ops/config").mkdir(parents=True)
    (root / "ops/config/python-contract.json").write_text(
        json.dumps({"suites": [_AUDIT_ROOT_SUITE, owning_suite]}), encoding="utf-8"
    )
    for name in ("owned/a/test_a.py", "owned/b/test_b.py"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("def test_x():\n    pass\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    return root


def test_audit_f1_pytest_suite_owning_a_root_its_argv_does_not_collect_is_not_coverage(
    tmp_path: Path,
) -> None:
    # The suite declares the whole root but its nightly argv collects only
    # owned/a. owned/b/test_b.py runs on a pull request and in no nightly.
    root = _audit_repo(
        tmp_path,
        {
            "id": "partial",
            "kind": "pytest",
            "owned_paths": ["owned"],
            "profiles": {"local": {"argv": ["owned/a"]}, "ci": {"argv": ["owned/a"]}},
        },
    )
    report = cov.evaluate(root)
    assert report.status == "FAIL", (report.status, report.owners, report.detail)
    assert "owned/b/test_b.py" in report.uncovered
    assert report.owners.get("owned/a/test_a.py") == "suite:partial"


def test_audit_f1_non_pytest_suite_owned_paths_never_prove_a_pytest_file_runs(
    tmp_path: Path,
) -> None:
    # An opaque command suite (the registry's `command` / `command_sequence`
    # kinds, e.g. subagent-generated-data-wave3, skill-contracts) owns the
    # root. The proof cannot show the command collects these pytest files, so
    # the verdict must not be PASS.
    argv = ["${PYTHON}", "owned/run_something.py"]
    root = _audit_repo(
        tmp_path,
        {
            "id": "opaque",
            "kind": "command",
            "owned_paths": ["owned"],
            "profiles": {"local": {"argv": argv}, "ci": {"argv": argv}},
        },
    )
    report = cov.evaluate(root)
    assert report.status != "PASS", (report.status, report.owners)
    assert "suite:opaque" not in set(report.owners.values()), report.owners


# --- an optional consumer that is not installed (P1-CI) ---------------------


def _optional_repo(tmp_path: Path, files: list[str]) -> Path:
    root = _repo(
        tmp_path,
        "REPO_TEST_FAST_PATHS := tests pe/tests outside/pe\n",
        files,
        'collect_ignore = ["pe", "outside/pe"]\n',
    )
    suite = {
        "id": "pe-suite",
        "kind": "pytest",
        "optional_consumer_root": "pe",
        "working_directory": ".",
        "owned_paths": ["pe/tests", "outside/pe"],
        "profiles": {"local": {"argv": ["pe/tests", "outside/pe"]}},
    }
    contract = {"suites": [CONTRACT["suites"][0], suite]}
    (root / "ops/config/python-contract.json").write_text(json.dumps(contract), encoding="utf-8")
    return root


def test_an_absent_optional_consumer_leaves_the_proof_and_is_named(tmp_path: Path, capsys) -> None:
    root = _optional_repo(tmp_path, ["tests/test_a.py", "outside/pe/test_o.py"])
    report = cov.evaluate(root)
    assert report.status == "PASS", report
    assert report.owners == {"tests/test_a.py": "repo-root"}
    assert report.absent == ("pe/tests", "outside/pe")
    assert cov.main(["--root", str(root)]) == 0
    assert "ABSENT    pe/tests" in capsys.readouterr().out


def test_an_installed_optional_consumer_missing_a_listed_path_is_unknown(tmp_path: Path) -> None:
    root = _optional_repo(tmp_path, ["tests/test_a.py", "outside/pe/test_o.py", "pe/driver.py"])
    report = cov.evaluate(root)
    assert report.status == "UNKNOWN" and "pe/tests" in report.detail
    assert report.absent == ()
