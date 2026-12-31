"""Scoped pytest runs selected paths inside every applicable pytest suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "ops" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import run_python_test_suites as runner  # noqa: E402
from run_python_test_suites import (  # noqa: E402
    REGISTRY_PATH,
    _load_json,
    _load_selector,
    _non_dot_roots,
    _pytest_option_tokens,
    _suite_relative_path,
    _suite_scoped_paths,
    run_suite,
    run_suites,
    validate_registry,
)
from select_pr_pytest_paths import select_pr_pytest_paths  # noqa: E402

SIX_FILE_CHANGE = [
    ".pre-commit-config.yaml",
    "ops/config/precommit-hook-contract.json",
    "ops/scripts/run_pr_precommit.sh",
    "ops/scripts/run_precommit_lint.sh",
    "tests/ops/scripts/test_pr_lifecycle.py",
    "tests/ops/scripts/test_precommit_lint_pipeline.py",
]
ALLOWLIST = "environment/program-execution/scripts/tests/test_declared_commands_allowlist.py"
MANIFEST_TEST = "tests/environment/program_execution/test_manifest_contract.py"
AUTONOMY_TEST = "environment/program-execution/peer_execution/autonomy/tests/test_cli.py"
FAST_ROOTS = "environment/program-execution/scripts/tests"


def _suites() -> dict[str, dict]:
    return {suite["id"]: suite for suite in validate_registry(_load_json(REGISTRY_PATH))}


def _record(monkeypatch) -> list[tuple[list[str], Path, dict[str, str]]]:
    recorded: list[tuple[list[str], Path, dict[str, str]]] = []

    def fake(argv: list[str], cwd: Path, env: dict[str, str]) -> int:
        recorded.append((list(argv), cwd, dict(env)))
        return 0

    monkeypatch.setattr(runner, "_run_subprocess", fake)
    return recorded


def test_option_tokens_keep_profile_flags_and_drop_collection_directories() -> None:
    tokens = [
        "environment/program-execution/scripts/tests",
        "-n",
        "auto",
        "--dist",
        "loadgroup",
        "--timeout=300",
        "--tb=short",
        "-v",
        "-o",
        "addopts=",
    ]
    assert _pytest_option_tokens(tokens) == [
        "-n",
        "auto",
        "--dist",
        "loadgroup",
        "--timeout=300",
        "--tb=short",
        "-v",
        "-o",
        "addopts=",
    ]


@pytest.mark.optional_consumer
def test_six_file_change_selects_the_allowlist_test_not_the_full_catalog() -> None:
    selected = select_pr_pytest_paths(SIX_FILE_CHANGE)
    assert ALLOWLIST in selected
    assert "." not in selected
    assert FAST_ROOTS not in selected
    selector = _load_selector()
    suite = _suites()["program-execution-fast-roots"]
    paths = _suite_scoped_paths(suite, selected, selector)
    assert paths == [ALLOWLIST]


@pytest.mark.optional_consumer
def test_scoped_fast_roots_runs_only_the_selected_file(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    selector = _load_selector()
    suites = _suites()
    selected = select_pr_pytest_paths(SIX_FILE_CHANGE)
    suite = suites["program-execution-fast-roots"]
    code = run_suite(
        suite,
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=selected,
        selector=selector,
        non_dot_roots=_non_dot_roots(list(suites.values()), selector),
    )
    assert code == 0
    assert len(recorded) == 1
    argv, cwd, env = recorded[0]
    assert ALLOWLIST in argv
    assert FAST_ROOTS not in argv
    assert "environment/program-execution/conformance" not in argv
    assert "environment/program-execution/tests" not in argv
    assert "tests/environment/program_execution" not in argv
    assert cwd == ROOT
    assert env["PYTHONPATH"].endswith("environment/program-execution") or (
        "environment/program-execution" in env["PYTHONPATH"]
    )
    assert env["TESTING"] == "true"


def test_directly_changed_manifest_test_runs_under_fast_roots(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    selector = _load_selector()
    suites = _suites()
    selected = select_pr_pytest_paths([MANIFEST_TEST])
    assert MANIFEST_TEST in selected
    code = run_suite(
        suites["program-execution-fast-roots"],
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=selected,
        selector=selector,
        non_dot_roots=_non_dot_roots(list(suites.values()), selector),
    )
    assert code == 0
    argv, cwd, env = recorded[0]
    assert MANIFEST_TEST in argv
    assert cwd == ROOT
    assert "environment/program-execution" in env["PYTHONPATH"]


def test_directly_changed_autonomy_test_uses_suite_relative_path(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    selector = _load_selector()
    suites = _suites()
    suite = suites["claude-code-autonomy"]
    selected = select_pr_pytest_paths([AUTONOMY_TEST])
    assert AUTONOMY_TEST in selected
    assert _suite_relative_path(suite, AUTONOMY_TEST) == "autonomy/tests/test_cli.py"
    code = run_suite(
        suite,
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=selected,
        selector=selector,
        non_dot_roots=_non_dot_roots(list(suites.values()), selector),
    )
    assert code == 0
    argv, cwd, env = recorded[0]
    assert "autonomy/tests/test_cli.py" in argv
    assert "autonomy/tests" not in argv
    assert "-o" in argv and "addopts=" in argv
    assert cwd == ROOT / "environment/program-execution/peer_execution"
    assert env["PYTHONPATH"].endswith("environment/program-execution/peer_execution")


def test_selected_owned_directory_stays_a_directory(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    selector = _load_selector()
    suites = _suites()
    code = run_suite(
        suites["program-execution-fast-roots"],
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=[FAST_ROOTS],
        selector=selector,
        non_dot_roots=_non_dot_roots(list(suites.values()), selector),
    )
    assert code == 0
    argv, _cwd, _env = recorded[0]
    assert FAST_ROOTS in argv
    assert "environment/program-execution/conformance" not in argv


def test_unscoped_fast_roots_keeps_the_full_collection_directories(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    suite = _suites()["program-execution-fast-roots"]
    code = run_suite(
        suite,
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=None,
        selector=None,
    )
    assert code == 0
    argv, _cwd, _env = recorded[0]
    for directory in (
        "environment/program-execution/conformance",
        "environment/program-execution/scripts/tests",
        "environment/program-execution/tests",
        "tests/environment/program_execution",
    ):
        assert directory in argv


@pytest.mark.optional_consumer
def test_controller_command_sequence_stays_unchanged(monkeypatch) -> None:
    recorded = _record(monkeypatch)
    selector = _load_selector()
    suites = _suites()
    suite = suites["program-execution-controller"]
    changed = [
        "environment/program-execution/core/program-execution-controller-template/"
        "scripts/tests/test_approval.py"
    ]
    run_suites(
        [suite],
        "local",
        [],
        {"PYTHON": sys.executable, "REPO_ROOT": str(ROOT)},
        scoped_paths=changed,
        selector=selector,
        changed=changed,
        non_dot_roots=_non_dot_roots(list(suites.values()), selector),
    )
    assert len(recorded) == 3
    assert recorded[0][0][1:] == ["scripts/validate_controller.py", ".", "--mode", "template"]
    assert recorded[1][0][0] == "bash"
    assert recorded[2][0][1:] == ["scripts/run_negative_tests.py"]


def test_unknown_scope_still_refuses(tmp_path: Path) -> None:
    changed = tmp_path / "changed.txt"
    changed.write_text("../outside.py\n", encoding="utf-8")
    assert runner.main(["--profile", "local", "--changed-file", str(changed)]) == 2


def test_precommit_config_alone_selects_the_mapped_catalog_tests() -> None:
    selected = select_pr_pytest_paths([".pre-commit-config.yaml"])
    assert "tests/ops/scripts/test_precommit_lint_pipeline.py" in selected
    assert "tests/ops/scripts/test_gov_only_hook_skip.py" in selected
    assert "tests/ops/scripts/test_pr_lifecycle.py" in selected
    assert "." not in selected


def test_selector_loads_from_the_rebound_repository_root() -> None:
    selector = _load_selector()
    assert selector.REPO_ROOT == runner.REPO_ROOT
    assert (selector.REPO_ROOT / "tests/ops/scripts/test_scoped_dedicated_suites.py").is_file()


def test_adr_identity_files_filter_includes_validator_and_inputs() -> None:
    config = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    block = config.split("- id: adr-identity", 1)[1].split("- id: ", 1)[0]
    assert "pass_filenames: false" in block
    assert "docs/decisions/" in block
    assert "docs/adr/" in block
    assert "environment/contracts/execution/adr/" in block
    assert "ops/scripts/validate_adr_identity" in block
