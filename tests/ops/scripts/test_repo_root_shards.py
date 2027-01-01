"""The repo-root suite runs as file shards, each test file in exactly one.

CC-15 Part C: Core's release builds of 4.0.0 timed the repo-root suite out at the
runner's per-suite backstop. ``ops/config/python-contract.json`` now declares it
as shard suites; ``ops/pytest_shard.py`` assigns every test file one shard from
its path; ``validate_python_contract.check_shards`` proves the shards are one
suite; and ``run_python_test_suites.py`` loads the shard plugin for a full run
only. These tests prove the partition (no file dropped, none run twice) on the
pure function, through real pytest collection, and on the live registry, and
pin the runner's full and scoped behaviour.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
REGISTRY = REPO / "ops" / "config" / "python-contract.json"
RUNNER = REPO / "ops" / "scripts" / "run_python_test_suites.py"
VALIDATOR = REPO / "ops" / "scripts" / "validate_python_contract.py"
SHARD = REPO / "ops" / "pytest_shard.py"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


shards = _load("pytest_shard_under_test", SHARD)


def _registry() -> dict[str, Any]:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def _shard_suites() -> list[dict[str, Any]]:
    return [suite for suite in _registry()["suites"] if "shard" in suite]


# --- the pure function ---------------------------------------------------------


def test_parse_accepts_index_over_count_and_refuses_anything_else() -> None:
    assert shards.parse("1/4") == (1, 4)
    assert shards.parse(" 4/4 ") == (4, 4)
    for bad in ("0/4", "5/4", "1/0", "a/4", "1-4", "", "1/4/2", "01/4"):
        with pytest.raises(shards.ShardSpecError):
            shards.parse(bad)


def test_shard_of_is_a_stable_function_of_the_path() -> None:
    # Pinned: a change to the function would silently move every file.
    assert shards.shard_of("tests/ops/autonomy/test_example.py", 4) == shards.shard_of(
        "tests/ops/autonomy/test_example.py", 4
    )
    assert shards.shard_of("tests/ops/autonomy/test_example.py", 1) == 1
    expected = int.from_bytes(
        __import__("hashlib").sha256(b"tests/x/test_y.py").digest()[:8], "big"
    )
    assert shards.shard_of("tests/x/test_y.py", 7) == expected % 7 + 1
    with pytest.raises(shards.ShardSpecError):
        shards.shard_of("tests/x/test_y.py", 0)


def test_conftest_and_package_init_load_in_every_shard() -> None:
    for shared in ("conftest.py", "tests/conftest.py", "tests/ops/__init__.py"):
        assert not shards.is_shardable(shared)
        assert not any(shards.excludes(shared, f"{i}/4") for i in range(1, 5))
    assert shards.is_shardable("tests/test_x.py")
    assert not shards.is_shardable("tests/data.json")


def _tracked_python_files() -> list[str]:
    listed = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--", "*.py"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [path for path in listed.split("\0") if path]


def test_every_tracked_python_file_belongs_to_exactly_one_shard() -> None:
    (count,) = {shards.parse(suite["shard"])[1] for suite in _shard_suites()}
    files = [path for path in _tracked_python_files() if shards.is_shardable(path)]
    assert len(files) > 1000
    owners: Counter[int] = Counter()
    for path in files:
        kept = [i for i in range(1, count + 1) if not shards.excludes(path, f"{i}/{count}")]
        assert len(kept) == 1, (path, kept)
        owners[kept[0]] += 1
    assert set(owners) == set(range(1, count + 1))
    # Roughly even by file: no shard holds more than twice its fair share.
    assert max(owners.values()) < 2 * len(files) / count, owners


# --- the plugin, through real pytest collection ---------------------------------


def _collect(cwd: Path, *args: str) -> tuple[int, list[str]]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTHONPATH"] = str(REPO)
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-p",
            "no:cacheprovider",
            "--import-mode=importlib",
            *args,
        ],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    nodes = [line for line in completed.stdout.splitlines() if "::" in line]
    return completed.returncode, nodes


def _fixture_tree(root: Path) -> None:
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root / "conftest.py").write_text(
        "import pytest\n\n@pytest.fixture\ndef shared():\n    return 1\n", encoding="utf-8"
    )
    for group in ("alpha", "beta", "gamma"):
        package = root / "tests" / group
        package.mkdir(parents=True)
        (package / "conftest.py").write_text("", encoding="utf-8")
        for number in range(8):
            (package / f"test_{group}_{number}.py").write_text(
                "def test_one(shared):\n    assert shared == 1\n\ndef test_two():\n    pass\n",
                encoding="utf-8",
            )


def test_shards_collect_a_disjoint_cover_of_the_unsharded_run(tmp_path: Path) -> None:
    _fixture_tree(tmp_path)
    code, everything = _collect(tmp_path, ".")
    assert code == 0 and len(everything) == 48
    seen: Counter[str] = Counter()
    for index in range(1, 5):
        code, nodes = _collect(tmp_path, "-p", "ops.pytest_shard", f"--l9-shard={index}/4", ".")
        assert code in (0, 5), (index, code)
        seen.update(nodes)
    assert set(seen) == set(everything)
    assert max(seen.values()) == 1


def test_the_live_tree_shards_cover_a_real_directory_exactly(tmp_path: Path) -> None:
    """The real repository configuration (root conftest, pyproject addopts,
    importlib mode) over one real test directory: the four shards' node ids are
    the unsharded node ids, each once."""

    target = "tests/ops/hooks"
    code, everything = _collect(REPO, target)
    assert code == 0 and len(everything) > 50, code
    seen: Counter[str] = Counter()
    for index in range(1, 5):
        code, nodes = _collect(REPO, "-p", "ops.pytest_shard", f"--l9-shard={index}/4", target)
        assert code in (0, 5), (index, code)
        seen.update(nodes)
    assert Counter(everything) == seen


def test_xdist_workers_apply_the_shard_too(tmp_path: Path) -> None:
    """The ci profile runs the shards under xdist: each worker collects, so each
    must load the plugin and its option. The shards' passed counts sum to the
    whole tree."""

    _fixture_tree(tmp_path)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTHONPATH"] = str(REPO)
    total = 0
    for index in range(1, 5):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                "--import-mode=importlib",
                "-n",
                "2",
                "-p",
                "ops.pytest_shard",
                f"--l9-shard={index}/4",
                ".",
            ],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        assert completed.returncode in (0, 5), completed.stdout + completed.stderr
        found = re.search(r"(\d+) passed", completed.stdout)
        total += int(found.group(1)) if found else 0
    assert total == 48


def test_the_plugin_refuses_to_run_without_a_valid_shard(tmp_path: Path) -> None:
    _fixture_tree(tmp_path)
    code, nodes = _collect(tmp_path, "-p", "ops.pytest_shard", ".")
    assert code == 4 and not nodes
    code, nodes = _collect(tmp_path, "-p", "ops.pytest_shard", "--l9-shard=5/4", ".")
    assert code == 4 and not nodes


# --- the registry and its validator -------------------------------------------


def test_live_registry_declares_one_complete_shard_group_led_by_repo_root() -> None:
    suites = _registry()["suites"]
    group = _shard_suites()
    specs = [shards.parse(suite["shard"]) for suite in group]
    count = specs[0][1]
    assert sorted(index for index, _ in specs) == list(range(1, count + 1))
    assert count >= 2
    assert group[0]["id"] == "repo-root" and group[0]["shard"] == f"1/{count}"
    first = suites.index(group[0])
    assert suites[first : first + count] == group  # declared together, in order
    for suite in group:
        assert "." in suite["profiles"]["local"]["argv"]


validator = _load("validate_python_contract_under_test", VALIDATOR)


def _check(suites: list[dict[str, Any]]) -> None:
    validator.check_shards(suites)


def _contract_error() -> type[Exception]:
    return validator.ContractError


def test_validator_accepts_the_live_shard_group() -> None:
    _check(_registry()["suites"])


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda g: g.pop(), r"not exactly 1\.\.4"),
        (lambda g: g[1].__setitem__("shard", "3/4"), r"not exactly 1\.\.4"),
        (lambda g: g[2].__setitem__("shard", "3/5"), "different counts"),
        (lambda g: g[3]["env"].__setitem__("EXTRA", "1"), "env differs"),
        (lambda g: g[3]["env"].__setitem__("L9_PYTEST_SHARD", "4/4"), "sets L9_PYTEST_SHARD"),
        (lambda g: g[1]["profiles"]["ci"]["argv"].remove("--cov-append"), "ci argv"),
        (lambda g: g[0]["profiles"]["ci"]["argv"].append("--cov-append"), "afresh"),
        (lambda g: g[2]["profiles"]["local"]["argv"].append("-x"), "local profile"),
        (lambda g: g.insert(0, g.pop(1)), "not shard 1"),
    ],
)
def test_validator_refuses_a_group_that_is_not_one_partitioned_suite(mutate, message) -> None:
    group = copy.deepcopy(_shard_suites())
    mutate(group)
    with pytest.raises(_contract_error(), match=message):
        _check(group)


# --- the runner -----------------------------------------------------------------


def _runner() -> Any:
    return _load("run_python_test_suites_shard_test", RUNNER)


def _run(monkeypatch, suite: dict[str, Any], **kwargs: Any) -> list[list[str]]:
    runner = _runner()
    calls: list[list[str]] = []

    def fake(argv: list[str], cwd: Path, env: dict[str, str]) -> int:
        calls.append(list(argv))
        return 0

    monkeypatch.setattr(runner, "_run_subprocess", fake)
    mapping = {"REPO_ROOT": str(REPO), "PYTHON": sys.executable}
    assert runner.run_suite(suite, "local", [], mapping, **kwargs) == 0
    return calls


def test_a_full_run_loads_the_shard_plugin_with_the_suite_shard(monkeypatch, capsys) -> None:
    for suite in _shard_suites():
        (argv,) = _run(monkeypatch, suite)
        at = argv.index("-p")
        assert argv[at : at + 3] == ["-p", "ops.pytest_shard", f"--l9-shard={suite['shard']}"]
        assert "." in argv
    out = capsys.readouterr().out
    assert re.search(r"END   suite=repo-root-4 result=PASS seconds=\d+\.\d", out)


def test_an_unsharded_suite_never_loads_the_plugin(monkeypatch) -> None:
    other = next(s for s in _registry()["suites"] if s["kind"] == "pytest" and "shard" not in s)
    (argv,) = _run(monkeypatch, other)
    assert "ops.pytest_shard" not in argv
    assert not any(token.startswith("--l9-shard") for token in argv)


class _Selector:
    @staticmethod
    def is_dot_owned(suite: dict[str, Any]) -> bool:
        return "." in suite.get("owned_paths", [])


def test_a_scoped_run_is_one_unsharded_root_pytest(monkeypatch, capsys) -> None:
    runner = _runner()
    monkeypatch.setattr(runner, "_root_suite_paths", lambda scoped, roots, selector: list(scoped))
    group = _shard_suites()
    calls: list[list[str]] = []
    for suite in group:
        calls += _run(
            monkeypatch,
            suite,
            scoped_paths=["tests/ops/hooks/test_x.py"],
            selector=_Selector(),
            non_dot_roots=[],
        )
    # Only shard 1 ran, with the scoped path and without the plugin.
    assert len(calls) == 1
    assert "tests/ops/hooks/test_x.py" in calls[0]
    assert "ops.pytest_shard" not in calls[0]
    skipped = capsys.readouterr().out.count("reason=scoped_run_is_shard_1")
    assert skipped == len(group) - 1


def test_the_runner_refuses_a_malformed_shard_in_the_registry() -> None:
    runner = _runner()
    registry = _registry()
    registry["suites"][0]["shard"] = "9/4"
    with pytest.raises(runner.RegistryError, match="index exceeds count"):
        runner.validate_registry(registry)
    registry["suites"][0]["shard"] = "1/4"
    command = next(s for s in registry["suites"] if s["kind"] != "pytest")
    command["shard"] = "1/1"
    with pytest.raises(runner.RegistryError, match="only a pytest suite is sharded"):
        runner.validate_registry(registry)


# --- suites of an optional consumer (P1-CI) -------------------------------------

PE = "environment/program-execution"


def _consumer_suites() -> list[dict[str, Any]]:
    return [s for s in _registry()["suites"] if s.get("optional_consumer_root") == PE]


def _lay_out(root: Path, suites: list[dict[str, Any]]) -> None:
    for suite in suites:
        for owned in suite["owned_paths"]:
            (root / owned).mkdir(parents=True, exist_ok=True)


def test_every_suite_owning_a_program_execution_path_is_marked_optional() -> None:
    owning = [
        suite["id"]
        for suite in _registry()["suites"]
        if any(owned.startswith(PE + "/") for owned in suite["owned_paths"])
    ]
    assert owning and [suite["id"] for suite in _consumer_suites()] == owning


def test_the_validator_accepts_an_absent_consumer_and_refuses_a_partial_one(
    tmp_path: Path,
) -> None:
    suites = _consumer_suites()
    validator.check_optional_consumers(suites, tmp_path)
    validator.check_owned_paths_exist(suites, tmp_path)  # folder absent: nothing to miss

    _lay_out(tmp_path, suites)
    validator.check_owned_paths_exist(suites, tmp_path)
    gone = suites[-1]["owned_paths"][-1]
    (tmp_path / gone).rmdir()
    with pytest.raises(_contract_error(), match=re.escape(gone)):
        validator.check_owned_paths_exist(suites, tmp_path)


def test_a_broken_link_or_an_empty_consumer_folder_is_not_absence(tmp_path: Path) -> None:
    suites = _consumer_suites()
    (tmp_path / "environment").mkdir()
    (tmp_path / PE).symlink_to(tmp_path / "nowhere")
    with pytest.raises(_contract_error(), match="does not exist"):
        validator.check_owned_paths_exist(suites, tmp_path)
    (tmp_path / PE).unlink()
    (tmp_path / PE).mkdir()
    with pytest.raises(_contract_error(), match="does not exist"):
        validator.check_owned_paths_exist(suites, tmp_path)


@pytest.mark.parametrize(
    ("consumer", "message"),
    [
        ("environment/program-executoin", "owns no path under"),
        (".", "must not be the repository root"),
        ("../outside", "escapes repository root"),
        ("", "non-empty string"),
        (7, "non-empty string"),
    ],
)
def test_a_wrong_consumer_root_is_refused_not_read_as_absent(
    tmp_path: Path, consumer: object, message: str
) -> None:
    suite = {**_consumer_suites()[0], "optional_consumer_root": consumer}
    with pytest.raises(_contract_error(), match=message):
        validator.check_optional_consumers([suite], tmp_path)


@pytest.mark.parametrize("profile", ["local", "ci"])
def test_the_runner_reports_an_absent_consumer_and_runs_the_rest(
    monkeypatch, capsys, tmp_path: Path, profile: str
) -> None:
    runner = _runner()
    monkeypatch.setattr(runner, "REPO_ROOT", tmp_path)
    ran: list[str] = []

    def run_suite(suite: dict, *_args: object, **_options: object) -> int:
        ran.append(suite["id"])
        return 0

    monkeypatch.setattr(runner, "run_suite", run_suite)
    suites = _registry()["suites"]
    optional = [suite["id"] for suite in _consumer_suites()]
    others = [suite["id"] for suite in suites if suite["id"] not in optional]

    assert runner.run_suites(suites, profile, [], {}) == 0
    out = capsys.readouterr().out
    assert ran == others
    for suite_id in optional:
        assert f"ABSENT suite={suite_id} reason=optional_consumer_not_installed root={PE}" in out
        assert f"  {suite_id}: ABSENT (not run)" in out
        assert f"  {suite_id}: PASS" not in out

    # Installed: the same call runs every suite, in order, and reports none absent.
    ran.clear()
    (tmp_path / PE).mkdir(parents=True)
    assert runner.run_suites(suites, profile, [], {}) == 0
    assert ran == [suite["id"] for suite in suites]
    assert "ABSENT" not in capsys.readouterr().out
