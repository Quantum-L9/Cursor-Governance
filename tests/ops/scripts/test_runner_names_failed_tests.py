"""ops/scripts/run_python_test_suites.py: a red run names its failed tests last.

Core's release builder (l9-ci-core tools/l9_release/build.py ``_run``) reports only
the last 2000 characters of stderr. Release runs 52053442178 and 52064406967 failed
in suite repo-root-3 and that tail named no test.

These run the real suites of ops/config/python-contract.json, with their declared
arguments, in both profiles over a scratch tree, and read the stderr the processes
really wrote. claude-code-autonomy is here because its import path leaves out the
repository root, so a plugin that needed ``ops`` would not load in it.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
CORE_TAIL = 2000
STDERR_CHATTER = ["${PYTHON}", "-c", "import sys; print('noise ' * 1000, file=sys.stderr)"]


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runner = _load(
    "run_python_test_suites_names_test", REPO / "ops" / "scripts" / "run_python_test_suites.py"
)
shards = _load("pytest_shard_names_test", REPO / "ops" / "pytest_shard.py")

# suite id -> the directory of its tests, relative to the suite's working directory
SUITES = {"repo-root-3": "tests", "claude-code-autonomy": "autonomy/tests"}

RED_TESTS = """\
import os
import subprocess
import sys
import time

import pytest


@pytest.fixture
def broken():
    raise RuntimeError("no fixture")


def test_fails():
    assert False


def test_errors(broken):
    pass


@pytest.mark.timeout(1, method="signal")
def test_hangs():
    time.sleep(60)


@pytest.mark.xdist_group("one")
def test_fails_in_a_group():
    assert False


def test_passes():
    path = os.environ["PYTHONPATH"]
    assert "pytest_plugins" not in path
    code = "import os; print(os.environ['PYTHONPATH'])"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.stdout.strip() == path
"""


@pytest.fixture(autouse=True)
def _outer_pytest_does_not_leak(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith(("PYTEST_", "COV_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("PYTEST_XDIST_AUTO_NUM_WORKERS", "2")


def _file_in_shard_3(directory: str) -> str:
    names = (f"{directory}/test_red_{number}.py" for number in range(1000))
    return next(name for name in names if shards.shard_of(name, 4) == 3)


def _run(
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    root: Path,
    suite_id: str,
    profile: str,
    source: str,
) -> tuple[int, str, str]:
    """Run one registry suite over ``source``; return exit code, test file, stderr."""
    registry = json.loads(runner.REGISTRY_PATH.read_text(encoding="utf-8"))
    suite = copy.deepcopy(next(s for s in registry["suites"] if s["id"] == suite_id))
    chatter: dict[str, Any] = {
        "id": "later",
        "kind": "command",
        "working_directory": ".",
        "owned_paths": ["."],
        "env": {},
        "append_user_pytest_args": False,
        "allow_exit_5": False,
        "profiles": {name: {"argv": STDERR_CHATTER} for name in runner.PROFILES},
    }
    test_file = _file_in_shard_3(SUITES[suite_id])
    cwd = root / suite["working_directory"]
    (cwd / test_file).parent.mkdir(parents=True)
    (cwd / test_file).write_text(source, encoding="utf-8")
    (cwd / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    monkeypatch.setattr(runner, "REPO_ROOT", root.resolve())
    mapping = {"REPO_ROOT": str(REPO), "PYTHON": sys.executable}
    capfd.readouterr()
    code = runner.run_suites([suite, chatter], profile, [], mapping)
    captured = capfd.readouterr()
    print(captured.out)  # shown by pytest when an assertion below fails
    return code, test_file, captured.err


@pytest.mark.parametrize("profile", ["local", "ci"])
@pytest.mark.parametrize("suite_id", list(SUITES))
def test_failed_errored_and_timed_out_tests_are_named_in_cores_tail(
    monkeypatch, capfd, tmp_path: Path, suite_id: str, profile: str
) -> None:
    code, file, err = _run(monkeypatch, capfd, tmp_path, suite_id, profile, RED_TESTS)
    assert code == 1
    lines = err[-CORE_TAIL:].splitlines()
    start = lines.index(f"[runner] FAILED suite={suite_id} exit=1") + 1
    assert sorted(lines[start:-1]) == [
        f"[runner]   ERROR {file}::test_errors",
        f"[runner]   FAILED {file}::test_fails",
        f"[runner]   FAILED {file}::test_fails_in_a_group",
        f"[runner]   FAILED {file}::test_hangs",
    ]
    assert lines[-1] == "[runner] overall: FAIL(exit=1)"


@pytest.mark.parametrize(("profile", "label"), [("local", "UNFINISHED"), ("ci", "FAILED")])
def test_a_timeout_that_kills_the_process_is_named(
    monkeypatch, capfd, tmp_path: Path, profile: str, label: str
) -> None:
    """pytest-timeout's thread method calls os._exit: no report is ever written.
    Without xdist that ends the suite; under xdist the controller reports a crash."""
    source = (
        "import time\nimport pytest\n\n\ndef test_passes():\n    pass\n\n\n"
        "@pytest.mark.timeout(1, method='thread')\n"
        "def test_hangs():\n    time.sleep(60)\n"
    )
    code, file, err = _run(monkeypatch, capfd, tmp_path, "repo-root-3", profile, source)
    assert code == 1
    assert err[-CORE_TAIL:].splitlines()[-3:] == [
        "[runner] FAILED suite=repo-root-3 exit=1",
        f"[runner]   {label} {file}::test_hangs",
        "[runner] overall: FAIL(exit=1)",
    ]


@pytest.mark.parametrize("profile", ["local", "ci"])
def test_a_file_that_does_not_import_is_named(
    monkeypatch, capfd, tmp_path: Path, profile: str
) -> None:
    code, file, err = _run(
        monkeypatch, capfd, tmp_path, "repo-root-3", profile, "import no_such_module\n"
    )
    assert code != 0
    assert err[-CORE_TAIL:].splitlines()[-3:] == [
        f"[runner] FAILED suite=repo-root-3 exit={code}",
        f"[runner]   ERROR {file}",
        f"[runner] overall: FAIL(exit={code})",
    ]


# --- the bound ------------------------------------------------------------------


def _names(count: int, length: int = 0) -> list[tuple[str, str]]:
    return [("FAILED", f"tests/a.py::test_{n}{'x' * length}") for n in range(count)]


def test_ten_names_then_a_count() -> None:
    summary = runner._failure_summary([("one", 1, _names(25))], "[runner] overall: FAIL(exit=1)")
    assert summary == [
        "[runner] FAILED suite=one exit=1",
        *[f"[runner]   FAILED tests/a.py::test_{n}" for n in range(10)],
        "[runner]   and 15 more",
        "[runner] overall: FAIL(exit=1)",
    ]


def test_exactly_ten_names_have_no_count() -> None:
    summary = runner._failure_summary([("one", 1, _names(10))], "end")
    assert len(summary) == 12
    assert not any(" more" in line for line in summary)


@pytest.mark.parametrize("length", [0, 90, 5000])
def test_every_suite_red_at_once_still_fits_and_names_a_test_of_each(length: int) -> None:
    registry = json.loads(runner.REGISTRY_PATH.read_text(encoding="utf-8"))
    red = [
        (s["id"], 1, _names(5000, length) if s["kind"] == "pytest" else [])
        for s in registry["suites"]
    ]
    summary = runner._failure_summary(red, "[runner] overall: FAIL(exit=1)")
    assert len("\n".join(summary)) + 1 <= runner.STDERR_SUMMARY_LIMIT < CORE_TAIL
    for suite_id, code, names in red:
        at = summary.index(f"[runner] FAILED suite={suite_id} exit={code}")
        if names:
            assert summary[at + 1].startswith("[runner]   FAILED tests/a.py::test_0")
    assert summary[-1] == "[runner] overall: FAIL(exit=1)"


def test_a_long_node_id_keeps_its_file_and_its_end() -> None:
    clipped = runner._clip("tests/a.py::test_b[" + "x" * 500 + "-last]", 100)
    assert len(clipped) == 100
    assert clipped.startswith("tests/a.py::test_b[") and clipped.endswith("-last]")


# --- the record -----------------------------------------------------------------


def test_a_killed_session_names_the_running_test_once(tmp_path: Path) -> None:
    record = tmp_path / "events.jsonl"
    events = [
        ["START", "t.py::done"],
        ["FINISH", "t.py::done"],
        ["START", "t.py::red"],
        ["FAILED", "t.py::red"],
        ["ERROR", "t.py::red"],
        ["START", "t.py::hung"],
    ]
    text = "".join(json.dumps(event) + "\n" for event in events) + '["FAILED", "t.p'
    record.write_text(text, encoding="utf-8")
    assert runner._read_failed_tests(record) == [
        ("FAILED", "t.py::red"),
        ("UNFINISHED", "t.py::hung"),
    ]


def test_no_record_means_no_names(tmp_path: Path) -> None:
    assert runner._read_failed_tests(tmp_path / "absent") == []


@pytest.mark.parametrize(
    ("node_id", "plain"),
    [
        ("t.py::test_a@group", "t.py::test_a"),
        ("t.py::test_a[x]@group", "t.py::test_a[x]"),
        ("t.py::test_a[me@host]", "t.py::test_a[me@host]"),
        ("dir@2/t.py::test_a", "dir@2/t.py::test_a"),
        ("dir@2/t.py", "dir@2/t.py"),
    ],
)
def test_only_the_xdist_group_suffix_is_dropped(node_id: str, plain: str) -> None:
    assert runner._plain_node_id(node_id) == plain
