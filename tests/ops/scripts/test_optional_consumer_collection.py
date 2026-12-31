"""The root ``conftest.py`` leaves out an absent consumer's own tests, and nothing else.

Its table (``_CONSUMER_TESTS``) names the root tests that test Program Execution's own
code. They are not collected while its folder is absent, and the run says so. A folder
that is there but broken must still fail them: they never vanish quietly.

The nested runs use this repository's own ``conftest.py`` in a small tree whose test files
sit at paths the table names. Each stub reads one module of the consumer.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _load_rule():
    spec = importlib.util.spec_from_file_location("_root_conftest_rule", ROOT / "conftest.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RULE = _load_rule()
WHOLE = next(
    path for path, names in RULE._CONSUMER_TESTS.items() if path.endswith(".py") and not names
)
FOLDER = next(path for path, names in RULE._CONSUMER_TESTS.items() if not path.endswith(".py"))
MIXED, (NAMED, *_) = next((p, n) for p, n in RULE._CONSUMER_TESTS.items() if n and "::" not in n[0])
AMONG, (AMONG_ROOT, *_) = next(iter(RULE._ROOT_TESTS_AMONG_THEM.items()))
MODULE = f"{RULE._CONSUMER}/driver.py"

READ = f"(Path(__file__).resolve().parents[{{depth}}] / {MODULE!r}).read_text()"


def _stub(root: Path, rel: str, *tests: tuple[str, bool], at_import: bool = False) -> None:
    """A test file at ``rel``; each ``(name, reads the consumer)`` becomes one test."""
    read = READ.format(depth=len(Path(rel).parts) - 1)
    lines = ["from pathlib import Path", read if at_import else ""]
    lines += [f"def {name}():\n    {read if reads else 'pass'}" for name, reads in tests]
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    shutil.copy(ROOT / "conftest.py", tmp_path / "conftest.py")
    (tmp_path / "pytest.ini").write_text(
        "[pytest]\naddopts = --import-mode=importlib\n", encoding="utf-8"
    )
    _stub(tmp_path, WHOLE, ("test_whole", False), at_import=True)
    _stub(tmp_path, f"{FOLDER}/test_in_folder.py", ("test_folder", False), at_import=True)
    _stub(tmp_path, MIXED, (NAMED, True), ("test_root_neighbour", False))
    _stub(tmp_path, AMONG, (AMONG_ROOT, False), ("test_consumer_neighbour", True))
    _stub(tmp_path, "tests/test_plain.py", ("test_plain", False))
    return tmp_path


def _run(tree: Path, *args: str) -> tuple[dict[str, str], str, int]:
    """``({test or file: outcome}, output, exit code)`` of a nested pytest over ``tree``."""
    outer = ("PYTEST_", "COV_CORE_")
    env = {key: value for key, value in os.environ.items() if not key.startswith(outer)}
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-rA", "-p", "no:cacheprovider", *(args or ("tests",))],
        cwd=tree,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    found = re.findall(r"(?m)^(PASSED|FAILED|ERROR) (\S+)", done.stdout)
    return {node.rsplit("::", 1)[-1]: what for what, node in found}, done.stdout, done.returncode


ROOT_ONLY = {AMONG_ROOT: "PASSED", "test_root_neighbour": "PASSED", "test_plain": "PASSED"}
BROKEN = {
    **ROOT_ONLY,
    WHOLE: "ERROR",
    f"{FOLDER}/test_in_folder.py": "ERROR",
    NAMED: "FAILED",
    "test_consumer_neighbour": "FAILED",
}


@pytest.mark.parametrize("workers", [(), ("-n", "2", "tests")], ids=["one_process", "xdist"])
def test_absent_the_consumers_tests_are_left_out_and_named(tree: Path, workers) -> None:
    outcomes, output, code = _run(tree, *workers)
    assert outcomes == ROOT_ONLY, output
    assert code == 0
    assert "Program Execution is not installed" in output
    assert f"{RULE._CONSUMER} is absent" in output
    for path, names in RULE._CONSUMER_TESTS.items():
        for name in names or ("every test",):
            assert f"  {path}: {name.replace('::', '.')}" in output
    summary = output.split("Program Execution is not installed", 1)[1].split("=====\n")[1]
    assert "::" not in summary.split("\n=====")[0]
    assert f"still collected, tests root: {AMONG}: {AMONG_ROOT}" in output


def test_absent_a_file_named_on_the_command_line_is_left_out_too(tree: Path) -> None:
    outcomes, output, _ = _run(tree, WHOLE, f"{FOLDER}/test_in_folder.py", MIXED)
    assert outcomes == {"test_root_neighbour": "PASSED"}, output


def test_installed_every_test_runs(tree: Path) -> None:
    (tree / MODULE).parent.mkdir(parents=True)
    (tree / MODULE).write_text("", encoding="utf-8")
    outcomes, output, code = _run(tree)
    assert outcomes == {
        **ROOT_ONLY,
        "test_whole": "PASSED",
        "test_folder": "PASSED",
        NAMED: "PASSED",
        "test_consumer_neighbour": "PASSED",
    }, output
    assert code == 0
    assert "not installed" not in output


def test_a_present_consumer_missing_a_module_fails_its_tests(tree: Path) -> None:
    (tree / MODULE).parent.mkdir(parents=True)
    outcomes, output, code = _run(tree, "--continue-on-collection-errors", "tests")
    assert outcomes == BROKEN, output
    assert code != 0
    assert "not installed" not in output


def test_a_dangling_link_is_not_absence(tree: Path) -> None:
    (tree / RULE._CONSUMER).parent.mkdir(parents=True)
    (tree / RULE._CONSUMER).symlink_to(tree / "nowhere")
    outcomes, output, code = _run(tree, "--continue-on-collection-errors", "tests")
    assert outcomes == BROKEN, output
    assert code != 0


def _defined(path: Path) -> set[str]:
    """``name`` and ``Class::name`` of every test ``path`` defines."""
    names: set[str] = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ClassDef):
            names |= {f"{node.name}::{n.name}" for n in node.body if isinstance(n, ast.FunctionDef)}
        elif isinstance(node, ast.FunctionDef):
            names.add(node.name)
    return names


def test_every_entry_of_the_table_names_a_test_that_exists() -> None:
    """A renamed test would otherwise leave its entry behind, covering nothing."""
    for path, names in {**RULE._CONSUMER_TESTS, **RULE._ROOT_TESTS_AMONG_THEM}.items():
        assert (ROOT / path).exists(), path
        if names:
            assert set(names) <= _defined(ROOT / path), path
    for path in RULE._ROOT_TESTS_AMONG_THEM:
        assert RULE._consumer_entry(ROOT / path) == (), f"{path} is not in a folder named whole"


def test_installed_only_drops_only_an_absent_consumers_paths(
    installed_only, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = ["ops/x.py", MODULE, f"{RULE._CONSUMER}-notes/x.py", RULE._CONSUMER]
    rule = installed_only.__globals__
    monkeypatch.setitem(rule, "_consumer_absent", lambda: False)
    assert installed_only(paths) == paths
    monkeypatch.setitem(rule, "_consumer_absent", lambda: True)
    assert installed_only(paths) == ["ops/x.py", f"{RULE._CONSUMER}-notes/x.py"]
