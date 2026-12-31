"""A test of an optional consumer is skipped, and says why, only while it is uninstalled.

A test says itself that it tests the consumer: ``@pytest.mark.optional_consumer``, or its
folder's ``conftest.py``. The root ``conftest.py`` decides when that means a skip: the
consumer's folder and its manifest entry are both gone. In every other state the test runs,
so a broken or half-removed consumer fails it.

The nested runs use this repository's root ``conftest.py`` in a small tree with a consumer of
its own, declared the way the real one is.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = "ops/config/python-contract.json"
MANIFEST = "environment/contracts/autonomy/MANIFEST.yaml"
CONSUMER = "vendor/consumer"
REASON = f"optional consumer not installed: {CONSUMER} and its manifest entry"
READ = f"(Path(__file__).resolve().parents[{{up}}] / '{CONSUMER}/driver.py').read_text()"
FOLDER_CONFTEST = """
def pytest_pycollect_makemodule(module_path, parent):
    root = parent.config.pluginmanager.get_plugin(str(parent.config.rootpath / "conftest.py"))
    return root.uninstalled_module(module_path, parent)
"""
MARKED = """
import pytest
from pathlib import Path

@pytest.mark.optional_consumer
def test_marked():
    {read}

def test_neighbour():
    pass

def test_paths(installed_only):
    paths = ["ops/x.py", "vendor/consumer/driver.py", "vendor/consumer-notes/x.py"]
    kept = installed_only(iter(paths))
    print("KEPT", len(kept), "vendor/consumer/driver.py" in kept)
    assert "ops/x.py" in kept and "vendor/consumer-notes/x.py" in kept
"""


def _write(root: Path, rel: str, text: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(text, encoding="utf-8")


def _state(tree: Path, *, registered: bool, folder: str | None) -> None:
    """Put the consumer in one state; ``folder`` is None, ``whole``, ``broken`` or ``link``."""
    artifacts = [{"artifact_id": "root", "canonical_path": "ops/root.yaml"}]
    if registered:
        artifacts.append({"artifact_id": "consumer", "canonical_path": f"{CONSUMER}/bridge/"})
    _write(tree, MANIFEST, yaml.safe_dump({"artifacts": artifacts}))
    if folder == "link":
        (tree / CONSUMER).parent.mkdir()
        (tree / CONSUMER).symlink_to(tree / "nowhere")
    elif folder:
        _write(tree, f"{CONSUMER}/{'driver' if folder == 'whole' else 'other'}.py", "")


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    shutil.copy(ROOT / "conftest.py", tmp_path / "conftest.py")
    _write(tmp_path, "pytest.ini", "[pytest]\naddopts = --import-mode=importlib\n")
    suites = [{"id": "repo-root"}, {"id": "consumer", "optional_consumer_root": CONSUMER}]
    _write(tmp_path, CONTRACT, json.dumps({"suites": suites}))
    _write(tmp_path, "tests/test_mixed.py", MARKED.format(read=READ.format(up=1)))
    _write(tmp_path, "tests/consumer/conftest.py", FOLDER_CONFTEST)
    body = f"from pathlib import Path\n{READ.format(up=2)}\ndef test_in_folder():\n    pass\n"
    _write(tmp_path, "tests/consumer/test_folder.py", body)
    return tmp_path


def _run(tree: Path, *args: str) -> tuple[dict[str, int], str, int]:
    """``(the summary's counts, output, exit code)`` of a nested pytest over ``tree``."""
    outer = ("PYTEST_", "COV_CORE_")
    env = {key: value for key, value in os.environ.items() if not key.startswith(outer)}
    command = [sys.executable, "-m", "pytest", "-rPpfE", "-p", "no:cacheprovider"]
    done = subprocess.run(
        [*command, "--continue-on-collection-errors", *(args or ("tests",))],
        cwd=tree,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    last = done.stdout.splitlines()[-1] if done.stdout else ""
    counts = {what.rstrip("s"): int(n) for n, what in re.findall(r"(\d+) ([a-z]+)", last)}
    return counts, done.stdout + done.stderr, done.returncode


@pytest.mark.parametrize("workers", [(), ("-n", "2", "tests")], ids=["one_process", "xdist"])
def test_uninstalled_its_tests_are_skipped_with_the_reason(tree: Path, workers) -> None:
    _state(tree, registered=False, folder=None)
    counts, output, code = _run(tree, *workers)
    assert (counts.get("passed"), counts.get("skipped"), code) == (2, 2, 0), output
    assert "failed" not in counts and "error" not in counts
    assert output.count(f"\n2 skipped: {REASON}\n") == output.count(REASON) == 1, output
    assert "KEPT 2 False" in output
    assert "PytestUnknownMarkWarning" not in output


def test_uninstalled_a_file_named_on_the_command_line_is_skipped_too(tree: Path) -> None:
    _state(tree, registered=False, folder=None)
    counts, output, _ = _run(tree, "tests/consumer/test_folder.py")
    assert (counts.get("skipped"), "error" in counts) == (1, False), output


def test_installed_every_test_runs(tree: Path) -> None:
    _state(tree, registered=True, folder="whole")
    counts, output, code = _run(tree)
    assert (counts.get("passed"), counts.get("skipped"), code) == (4, None, 0), output
    assert "KEPT 3 True" in output


@pytest.mark.parametrize(
    ("registered", "folder"),
    [(True, "broken"), (False, "broken"), (True, None), (False, "link"), (True, "link")],
    ids=["module_deleted", "unregistered", "folder_gone", "dangling_link", "registered_link"],
)
def test_a_broken_or_half_removed_consumer_fails_its_tests(
    tree: Path, registered: bool, folder: str | None
) -> None:
    _state(tree, registered=registered, folder=folder)
    counts, output, code = _run(tree)
    assert (counts.get("failed"), counts.get("error")) == (1, 1), output
    assert counts.get("passed") == 2 and "skipped" not in counts, output
    assert code != 0


@pytest.mark.parametrize("missing", [CONTRACT, MANIFEST])
def test_an_unreadable_declaration_is_never_read_as_uninstalled(tree: Path, missing: str) -> None:
    _state(tree, registered=False, folder=None)
    (tree / missing).unlink()
    counts, output, code = _run(tree)
    assert code != 0 and "skipped" not in counts, output


def test_a_second_declared_consumer_needs_a_marker_that_names_one(tree: Path) -> None:
    _state(tree, registered=False, folder=None)
    suites = [{"optional_consumer_root": CONSUMER}, {"optional_consumer_root": "vendor/two"}]
    _write(tree, CONTRACT, json.dumps({"suites": suites}))
    _, output, code = _run(tree)
    assert code != 0 and "means one consumer" in output, output


def test_every_root_test_a_consumer_folder_keeps_still_exists() -> None:
    """A renamed test would otherwise be skipped with the folder it lives in."""
    seen = 0
    for number, path in enumerate(sorted((ROOT / "tests").rglob("conftest.py"))):
        if "ROOT_TESTS = " not in path.read_text(encoding="utf-8"):
            continue
        spec = importlib.util.spec_from_file_location(f"_consumer_folder_{number}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name, tests in module.ROOT_TESTS.items():
            source = (path.parent / name).read_text(encoding="utf-8")
            for test in tests:
                assert re.search(rf"(?m)^def {test}\(", source), f"{path.parent / name}: {test}"
                seen += 1
    assert seen
