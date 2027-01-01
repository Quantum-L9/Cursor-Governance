"""The two pytest plugins ``make test-fast`` loads (Repo.mk ``repo-test-fast``).

``pytest_ignore_once`` must ignore exactly what pytest ignores, only cheaper.
``pytest_cutoff_report`` must say what a run Core stopped at its ceiling did not prove
(Cursor-Governance#2471: the stop hid one test that had already failed).
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from ops.scripts import pytest_cutoff_report as cutoff

ROOT = Path(__file__).resolve().parents[3]
IGNORE_ONCE = "ops.scripts.pytest_ignore_once"
CUTOFF = "ops.scripts.pytest_cutoff_report"


def _command(plugin: str | None, *args: str) -> list[str]:
    named = ["-p", plugin] if plugin else []
    return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *named, *args]


def _env(**extra: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key != "GITHUB_ACTIONS"}
    return {**env, "PYTHONPATH": str(ROOT), **extra}


def _write(root: Path, files: dict[str, str]) -> Path:
    for name, text in {"pytest.ini": "[pytest]\n", **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


# --- pytest_ignore_once -------------------------------------------------------------


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    one = "def test_one():\n    pass\n"
    names = (
        "a/test_a",
        "a/test_b",
        "a/sub/test_c",
        "b/test_d",
        "b/sub/test_e",
        "test_f",
        "c/test_g",
    )
    files = {f"{name}.py": one for name in names}
    files["conftest.py"] = 'collect_ignore = ["c/test_g.py"]\n'
    return _write(tmp_path, files)


def _collected(tree: Path, plugin: str | None, *args: str) -> list[str]:
    done = subprocess.run(
        _command(plugin, "--collect-only", *args),
        cwd=tree,
        env=_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode in (0, 5), done.stdout + done.stderr
    return sorted(line for line in done.stdout.splitlines() if "::" in line)


@pytest.mark.parametrize(
    ("args", "left"),
    [
        ((), 6),
        (("--ignore=a/test_a.py",), 5),
        (("--ignore={root}/a/test_a.py", "--ignore=./b/../b/test_d.py"), 4),
        (("--ignore=a", "--ignore=b/sub/"), 2),
        (("--ignore=a/test", "--ignore=nowhere/test_x.py"), 6),
        (("--ignore=a/test_a.py", "--ignore-glob={root}/b/*", "a", "b"), 2),
        # The shape of Core's argsfile: a directory, a file in it, its neighbours ignored.
        (("a", "{root}/a/test_b.py", "--ignore={root}/a/test_a.py", "--deselect=a/sub"), 1),
    ],
)
def test_it_ignores_exactly_what_pytest_ignores(
    tree: Path, args: tuple[str, ...], left: int
) -> None:
    named = [arg.format(root=tree) for arg in args]
    expected = _collected(tree, None, *named)
    assert len(expected) == left
    assert _collected(tree, IGNORE_ONCE, *named) == expected


def test_pytest_has_no_ignored_path_left_to_resolve(tree: Path) -> None:
    probe = (
        "def pytest_collection_finish(session):\n    print('LEFT', session.config.option.ignore)\n"
    )
    with (tree / "conftest.py").open("a", encoding="utf-8") as stream:
        stream.write(probe)
    done = subprocess.run(
        _command(IGNORE_ONCE, "--collect-only", "--ignore=a/test_a.py", "-s"),
        cwd=tree,
        env=_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert "LEFT []" in done.stdout, done.stdout + done.stderr


def test_xdist_workers_ignore_the_same_paths(tree: Path) -> None:
    done = subprocess.run(
        _command(IGNORE_ONCE, "-n", "2", "--ignore=a/test_a.py", "--ignore=b"),
        cwd=tree,
        env=_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "3 passed" in done.stdout


# --- pytest_cutoff_report -----------------------------------------------------------


def _cut(root: Path, *args: str, **env: str) -> str:
    """The output of a run interrupted as Core does it: SIGINT to the process group."""
    process = subprocess.Popen(
        _command(CUTOFF, *args),
        cwd=root,
        env=_env(**env),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 60
        while not (root / "slow-started").exists():
            assert process.poll() is None and time.monotonic() < deadline, "never got there"
            time.sleep(0.05)
        os.killpg(process.pid, signal.SIGINT)
        return process.communicate(timeout=60)[0]
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


@pytest.fixture
def slow_tree(tmp_path: Path) -> Path:
    slow = (
        "import pathlib, time\n\n"
        "def test_slow():\n"
        "    while not pathlib.Path('failed').exists():\n"
        "        time.sleep(0.05)\n"
        "    time.sleep(0.5)\n"
        "    pathlib.Path('slow-started').touch()\n"
        "    time.sleep(120)\n\n"
        "def test_after():\n    pass\n"
    )
    fails = (
        "import pathlib\n\ndef test_bad():\n    pathlib.Path('failed').touch()\n    assert False\n"
    )
    return _write(tmp_path, {"test_a_fails.py": fails, "test_b_slow.py": slow})


@pytest.mark.parametrize("workers", [(), ("-n", "2", "--dist=loadfile")])
def test_a_cut_off_run_ends_with_what_it_did_not_prove(
    slow_tree: Path, workers: tuple[str, ...]
) -> None:
    out = _cut(slow_tree, *workers)
    end = out[out.index("CUT OFF: ") :]
    assert "2 of 3 selected test(s) did not finish; 1 had already FAILED." in end
    assert "FAILED test_a_fails.py::test_bad" in end
    assert "NOT RUN" in end and "  test_b_slow.py" in end
    assert "Do not re-run this check" in end
    # Core repeats only the last 40 lines of a failed phase.
    assert len(end.splitlines()) < 40


def test_an_annotation_names_the_failure_on_github(slow_tree: Path) -> None:
    last = _cut(slow_tree, GITHUB_ACTIONS="true").strip().splitlines()[-1]
    assert last.startswith("::error title=make test-fast::CUT OFF: 2 of 3 ")
    assert last.endswith("First: test_a_fails.py::test_bad.")


def test_a_stop_while_the_session_closes_still_names_the_failure(tmp_path: Path) -> None:
    """#2471 itself: every test had run, and the interrupt came in xdist's teardown."""
    conftest = "def pytest_sessionfinish():\n    raise KeyboardInterrupt\n"
    _write(tmp_path, {"conftest.py": conftest, "test_x.py": "def test_x():\n    assert 0\n"})
    done = subprocess.run(
        _command(CUTOFF),
        cwd=tmp_path,
        env=_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode != 0
    end = done.stdout[done.stdout.rindex("CUT OFF: ") :]
    assert end.startswith("CUT OFF: 0 of 1 selected test(s) did not finish; 1 had already FAILED.")
    assert "FAILED test_x.py::test_x" in end
    assert "Traceback" not in end


@pytest.mark.parametrize("body", ["pass", "assert False"])
def test_a_run_that_ends_by_itself_says_nothing_more(tmp_path: Path, body: str) -> None:
    _write(tmp_path, {"test_x.py": f"def test_x():\n    {body}\n"})
    runs = [
        subprocess.run(
            _command(plugin),
            cwd=tmp_path,
            env=_env(),
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        for plugin in (None, CUTOFF)
    ]
    assert runs[0].returncode == runs[1].returncode == (0 if body == "pass" else 1)
    assert "CUT OFF" not in runs[1].stdout


def test_a_cut_during_collection_claims_no_test_ran() -> None:
    assert cutoff.summary(set(), set(), [])[0].endswith("NO selected test was run.")


def test_a_stop_with_nothing_left_and_no_failure_asks_for_nothing() -> None:
    lines = cutoff.summary({"a::x"}, {"a::x"}, [])
    assert lines == ["CUT OFF: 0 of 1 selected test(s) did not finish; 0 had already FAILED."]


def test_the_lists_are_bounded() -> None:
    selected = {f"t{number:03}.py::x" for number in range(500)}
    lines = cutoff.summary(selected, set(), sorted(selected))
    assert len(lines) < 40
    assert "first 8 of 500" in "\n".join(lines) and "and 480 more" in "\n".join(lines)


# --- the recipe ---------------------------------------------------------------------


def test_both_calls_of_the_recipe_load_both_plugins() -> None:
    env = {**os.environ, "PYTEST_ADDOPTS": "@/tmp/l9-pr-test-scope.args"}
    shown = subprocess.run(
        ["make", "--no-print-directory", "-n", "-o", "venv", "repo-test-fast"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout.replace("\\\n", " ")
    calls = [line for line in shown.splitlines() if " -m pytest " in line]
    assert len(calls) == 2
    for call in calls:
        assert f"-p {IGNORE_ONCE}" in call and f"-p {CUTOFF}" in call
