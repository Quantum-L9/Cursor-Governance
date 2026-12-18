#!/usr/bin/env python3
"""Prove every ``make test-fast`` test file also runs in a nightly target (CI-LAT-1).

Core's pull-request scope (l9-ci-core ``tools/pr_test_scope.py``) may run only
the test files a change affects. A file it leaves out must still run
somewhere. Core's ``nightly-full-suite.yml`` runs ``make test`` here, which is
``repo-test``: the registry suites of ``ops/config/python-contract.json`` (the
repository's own nightly ``l9-lint-test.yml`` runs the same registry). This
check answers, for every test file ``REPO_TEST_FAST_PATHS`` collects, which
suite collects it:

* ``repo-root``: the registry's root suite, ``.`` minus its ``--ignore``s, the
  ``pyproject.toml`` ``--ignore``s and ``norecursedirs``, and the root
  ``conftest.py`` ``collect_ignore``;
* ``suite:<id>``: another registry ``pytest`` suite whose nightly argv
  collects it, under every profile the suite declares (Core's nightly runs
  ``local``; the repository's own nightly runs ``ci``).

``owned_paths`` is a change-scoping declaration, not proof that a suite collects
a file (auditor finding F1). A file that only a ``command`` or
``command_sequence`` suite owns is *unproven*: the proof cannot see what an
opaque command collects, so the verdict is UNKNOWN, never PASS.

pytest semantics the check models: a path named on the command line is an
initial path, and an ignore entry never removes an initial path or anything
above it, only what lies strictly below it. ``norecursedirs`` likewise applies
only to directories below an initial path.

The check is static and file-level. It runs no test and imports no test
module. Every input it cannot read literally (a Make value with ``$``, a
non-literal ``collect_ignore``, a missing file) is UNKNOWN, never PASS.

Exit status: 0 PASS, 1 FAIL (uncovered files listed), 2 UNKNOWN (an input
the check cannot read, or files only an opaque suite claims).
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import shlex
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

SCHEMA = "l9.fast-selection-nightly-coverage/v1"
FAST_VAR = "REPO_TEST_FAST_PATHS"
ROOT_SUITE = "repo-root"
DEFAULT_PYTHON_FILES = ("test_*.py", "*_test.py")


class CoverageUnknown(Exception):
    """An input the check cannot read literally: the verdict is UNKNOWN."""


@dataclass(frozen=True)
class Report:
    status: str
    fast_paths: tuple[str, ...]
    owners: dict[str, str]
    uncovered: tuple[str, ...]
    detail: str = ""
    unproven: tuple[str, ...] = ()

    def as_json(self) -> dict[str, object]:
        counts: dict[str, int] = {}
        for owner in self.owners.values():
            counts[owner] = counts.get(owner, 0) + 1
        return {
            "schema": SCHEMA,
            "status": self.status,
            "detail": self.detail,
            "fast_paths": list(self.fast_paths),
            "fast_file_count": len(self.owners) + len(self.uncovered) + len(self.unproven),
            "covered_by": dict(sorted(counts.items())),
            "uncovered": list(self.uncovered),
            "unproven": list(self.unproven),
        }


_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(:=|::=|\+=|=)\s*(.*)$")


def make_list(makefile_text: str, name: str) -> tuple[str, ...]:
    """The literal words of ``name`` after every top-level assignment, in order.

    ``:=``/``=`` reset the list, ``+=`` appends; continuation lines join. A
    word holding ``$`` is not literal: UNKNOWN.
    """

    lines = makefile_text.splitlines()
    words: list[str] = []
    index = 0
    while index < len(lines):
        match = _ASSIGN.match(lines[index])
        index += 1
        if not match or match.group(1) != name:
            continue
        chunk = match.group(3)
        while chunk.rstrip().endswith("\\") and index < len(lines):
            chunk = chunk.rstrip()[:-1] + " " + lines[index]
            index += 1
        chunk = chunk.split("#", 1)[0]
        new = chunk.rstrip("\\").split()
        for word in new:
            if "$" in word or "*" in word or "?" in word:
                raise CoverageUnknown(f"{name} word {word!r} is not a literal path")
        words = words + new if match.group(2) == "+=" else new
    return tuple(_normal(word) for word in words)


def _normal(path: str) -> str:
    text = str(PurePosixPath(path))
    return "." if text in ("", ".") else text.removeprefix("./")


def _parts(path: str) -> tuple[str, ...]:
    return () if path == "." else PurePosixPath(path).parts


def _under(path: str, ancestor: str) -> bool:
    """``path`` equals ``ancestor`` or lies below it."""

    a = _parts(ancestor)
    return _parts(path)[: len(a)] == a


def _strictly_under(path: str, ancestor: str) -> bool:
    return path != ancestor and _under(path, ancestor)


def conftest_collect_ignore(source: str, conftest_dir: str = ".") -> tuple[str, ...]:
    """Every ``collect_ignore`` entry of a conftest, relative to the repository.

    Literal assignment, ``+=``, ``.append`` and ``.extend`` are read. Anything
    else that touches ``collect_ignore`` (or any ``collect_ignore_glob`` or
    ``pytest_ignore_collect``) is UNKNOWN.
    """

    tree = ast.parse(source)
    entries: list[str] = []

    def literal(node: ast.AST) -> list[str]:
        try:
            value = ast.literal_eval(node)
        except ValueError as error:
            raise CoverageUnknown("collect_ignore holds a non-literal value") from error
        if isinstance(value, str):
            return [value]
        if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
            return list(value)
        raise CoverageUnknown("collect_ignore holds a non-string value")

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "pytest_ignore_collect":
            raise CoverageUnknown("conftest defines pytest_ignore_collect")
        if isinstance(node, ast.Name) and node.id == "collect_ignore_glob":
            raise CoverageUnknown("conftest uses collect_ignore_glob")
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "collect_ignore" for t in node.targets):
                if len(node.targets) != 1:
                    raise CoverageUnknown("collect_ignore chained assignment")
                entries = literal(node.value)
        elif isinstance(node, ast.AugAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "collect_ignore":
                entries += literal(node.value)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id == "collect_ignore":
                if node.func.attr not in ("append", "extend") or len(node.args) != 1:
                    raise CoverageUnknown(f"collect_ignore.{node.func.attr} is not read")
                entries += literal(node.args[0])
    return tuple(_normal(str(PurePosixPath(conftest_dir) / e)) for e in entries)


def _addopts_ignores(addopts: object) -> list[str]:
    words = shlex.split(addopts) if isinstance(addopts, str) else list(addopts or [])
    ignores: list[str] = []
    for index, word in enumerate(words):
        if word.startswith("--ignore="):
            ignores.append(_normal(word.split("=", 1)[1]))
        elif word == "--ignore" and index + 1 < len(words):
            ignores.append(_normal(words[index + 1]))
        elif word.startswith("--ignore-glob") or word.startswith("--deselect"):
            raise CoverageUnknown(f"addopts {word} is not modelled")
    return ignores


@dataclass(frozen=True)
class PytestConfig:
    python_files: tuple[str, ...]
    norecursedirs: tuple[str, ...]
    ignores: tuple[str, ...]


def pytest_config(pyproject_text: str, conftest_ignores: Sequence[str]) -> PytestConfig:
    options = tomllib.loads(pyproject_text).get("tool", {}).get("pytest", {})
    options = options.get("ini_options", {})
    files = options.get("python_files", DEFAULT_PYTHON_FILES)
    if isinstance(files, str):
        files = files.split()
    return PytestConfig(
        python_files=tuple(files),
        norecursedirs=tuple(options.get("norecursedirs", ())),
        ignores=tuple(_addopts_ignores(options.get("addopts", ""))) + tuple(conftest_ignores),
    )


def collected(
    files: Iterable[str], initial: str, config: PytestConfig, extra_ignores: Sequence[str] = ()
) -> set[str]:
    """The tracked files pytest collects from one initial path."""

    ignores = tuple(config.ignores) + tuple(_normal(i) for i in extra_ignores)
    initial = _normal(initial)
    out: set[str] = set()
    for path in files:
        if not _under(path, initial):
            continue
        if path != initial:
            name = PurePosixPath(path).name
            if not any(fnmatch.fnmatch(name, pattern) for pattern in config.python_files):
                continue
            below = _parts(path)[len(_parts(initial)) : -1]
            if any(fnmatch.fnmatch(part, pat) for part in below for pat in config.norecursedirs):
                continue
            if any(_strictly_under(ignore, initial) and _under(path, ignore) for ignore in ignores):
                continue
        elif not path.endswith(".py"):
            continue
        out.add(path)
    return out


# pytest options whose value is the next argv token. A bare token after any
# other option is a collection path; an option the proof does not know that
# could take a value makes the suite's collection UNKNOWN (fail closed).
_VALUE_OPTIONS = frozenset(
    {
        "-n",
        "--numprocesses",
        "--dist",
        "-o",
        "--override-ini",
        "-k",
        "-m",
        "-p",
        "-c",
        "--rootdir",
        "--confcutdir",
        "--basetemp",
        "--timeout",
        "--tb",
        "--maxfail",
        "--durations",
        "--cov",
        "--cov-report",
        "--cov-fail-under",
        "--import-mode",
    }
)
_FLAG_OPTIONS = frozenset({"-v", "-vv", "-q", "-qq", "-x", "-s", "-rA", "-ra", "--strict-markers"})


@dataclass(frozen=True)
class SuiteArgv:
    paths: tuple[str, ...]
    ignores: tuple[str, ...]


def suite_argv(argv: object, working_directory: str, where: str) -> SuiteArgv:
    """Collection paths and ``--ignore``s of one pytest argv, repository-relative."""

    if not isinstance(argv, list) or not all(isinstance(t, str) for t in argv):
        raise CoverageUnknown(f"{where} argv is not a list of strings")
    base = _normal(working_directory)
    paths: list[str] = []
    ignores: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        if "$" in token:
            raise CoverageUnknown(f"{where} argv token {token!r} is not literal")
        if token.startswith("--ignore="):
            ignores.append(_normal(str(PurePosixPath(base) / token.split("=", 1)[1])))
        elif token in ("--ignore", "--deselect") or token.startswith(
            ("--ignore-glob", "--deselect", "--pyargs")
        ):
            raise CoverageUnknown(f"{where} argv option {token} is not modelled")
        elif token.startswith("-"):
            name = token.split("=", 1)[0]
            if "=" in token or name in _FLAG_OPTIONS:
                continue
            if name in _VALUE_OPTIONS:
                index += 1
                continue
            raise CoverageUnknown(f"{where} argv option {token} is not modelled")
        else:
            paths.append(_normal(str(PurePosixPath(base) / token)))
    return SuiteArgv(tuple(paths), tuple(ignores))


@dataclass(frozen=True)
class Registry:
    root_ignores: tuple[str, ...]
    #: pytest suites: id -> one SuiteArgv per declared profile.
    pytest_suites: dict[str, tuple[SuiteArgv, ...]]
    #: command / command_sequence suites: id -> owned paths.
    opaque_suites: dict[str, tuple[str, ...]]


def _registry(contract: dict[str, object]) -> Registry:
    """The root suite's ``--ignore``s and every other suite's collection."""

    suites = contract.get("suites")
    if not isinstance(suites, list):
        raise CoverageUnknown("python-contract.json has no suites list")
    root_ignores: list[str] | None = None
    pytest_suites: dict[str, tuple[SuiteArgv, ...]] = {}
    opaque: dict[str, tuple[str, ...]] = {}
    for suite in suites:
        if not isinstance(suite, dict) or not isinstance(suite.get("id"), str):
            raise CoverageUnknown("python-contract.json suite without an id")
        suite_id = suite["id"]
        if suite_id == ROOT_SUITE:
            argv = suite.get("profiles", {}).get("local", {}).get("argv")
            if not isinstance(argv, list) or "." not in argv:
                raise CoverageUnknown("repo-root local profile does not collect '.'")
            root_ignores = _addopts_ignores(argv)
            continue
        paths = suite.get("owned_paths")
        if not isinstance(paths, list):
            raise CoverageUnknown(f"suite {suite_id} has no owned_paths")
        if suite.get("kind") != "pytest":
            opaque[suite_id] = tuple(_normal(p) for p in paths)
            continue
        profiles = suite.get("profiles")
        if not isinstance(profiles, dict) or not profiles:
            raise CoverageUnknown(f"suite {suite_id} declares no profiles")
        workdir = suite.get("working_directory", ".")
        if not isinstance(workdir, str):
            raise CoverageUnknown(f"suite {suite_id} working_directory is not a string")
        pytest_suites[suite_id] = tuple(
            suite_argv(
                (profile or {}).get("argv") if isinstance(profile, dict) else None,
                workdir,
                f"suite {suite_id} profile {name}",
            )
            for name, profile in sorted(profiles.items())
        )
    if root_ignores is None:
        raise CoverageUnknown("python-contract.json has no repo-root suite")
    return Registry(tuple(root_ignores), pytest_suites, opaque)


def tracked_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise CoverageUnknown("git ls-files failed")
    return [p for p in result.stdout.decode("utf-8").split("\0") if p.endswith(".py")]


@dataclass(frozen=True)
class RegistryCoverage:
    """Which registry suite collects each file (CI-TEST-SCOPE).

    ``owners`` maps a file to ``repo-root`` or ``suite:<id>``; ``unproven`` are
    files only an opaque ``command`` / ``command_sequence`` suite owns, so
    their collection cannot be read; every other file is uncovered.
    """

    owners: dict[str, str]
    unproven: frozenset[str]


def registry_coverage(root: Path, files: Iterable[str]) -> RegistryCoverage:
    """Which of ``files`` the registry suites collect, as the merge queue and nightly run them.

    The merge queue (Core's ``make test`` on ``merge_group``) and both nightlies
    run the registry suites of ``ops/config/python-contract.json``. A file is
    owned by a pytest suite only when every profile that suite declares collects
    it. Raises :class:`CoverageUnknown` when an input cannot be read literally.
    """

    conftest = root / "conftest.py"
    conftest_ignores = (
        conftest_collect_ignore(conftest.read_text(encoding="utf-8")) if conftest.is_file() else ()
    )
    config = pytest_config((root / "pyproject.toml").read_text(encoding="utf-8"), conftest_ignores)
    contract = json.loads((root / "ops/config/python-contract.json").read_text(encoding="utf-8"))
    registry = _registry(contract)
    candidates = sorted(set(files))
    tracked = tracked_files(root)
    universe = sorted(set(tracked) | set(candidates))
    root_files = collected(universe, ".", config, registry.root_ignores)
    suite_files: dict[str, set[str]] = {}
    for suite_id, profiles in registry.pytest_suites.items():
        per_profile = []
        for argv in profiles:
            got: set[str] = set()
            for path in argv.paths:
                got |= collected(universe, path, config, argv.ignores)
            per_profile.append(got)
        suite_files[suite_id] = set.intersection(*per_profile) if per_profile else set()
    owners: dict[str, str] = {}
    unproven: set[str] = set()
    for path in candidates:
        if path in root_files:
            owners[path] = ROOT_SUITE
            continue
        suite = next((s for s, got in sorted(suite_files.items()) if path in got), None)
        if suite is not None:
            owners[path] = f"suite:{suite}"
        elif any(_under(path, p) for owned in registry.opaque_suites.values() for p in owned):
            unproven.add(path)
    return RegistryCoverage(owners, frozenset(unproven))


def evaluate(root: Path, files: Sequence[str] | None = None) -> Report:
    try:
        makefile = (root / "Repo.mk").read_text(encoding="utf-8")
        fast = make_list(makefile, FAST_VAR)
        conftest = root / "conftest.py"
        conftest_ignores = (
            conftest_collect_ignore(conftest.read_text(encoding="utf-8"))
            if conftest.is_file()
            else ()
        )
        config = pytest_config(
            (root / "pyproject.toml").read_text(encoding="utf-8"), conftest_ignores
        )
        contract = json.loads(
            (root / "ops/config/python-contract.json").read_text(encoding="utf-8")
        )
        registry = _registry(contract)
        files = list(files) if files is not None else tracked_files(root)
    except (OSError, ValueError, CoverageUnknown) as error:
        return Report("UNKNOWN", (), {}, (), detail=str(error))
    if not fast:
        return Report("UNKNOWN", fast, {}, (), detail=f"{FAST_VAR} is empty")
    missing = [p for p in fast if not any(_under(f, p) for f in files)]
    if missing:
        return Report("UNKNOWN", fast, {}, (), detail=f"paths hold no tracked file: {missing}")

    fast_files: set[str] = set()
    for path in fast:
        fast_files |= collected(files, path, config)
    root_files = collected(files, ".", config, registry.root_ignores)
    suite_files: dict[str, set[str]] = {}
    for suite_id, profiles in registry.pytest_suites.items():
        per_profile = []
        for argv in profiles:
            got: set[str] = set()
            for path in argv.paths:
                got |= collected(files, path, config, argv.ignores)
            per_profile.append(got)
        # Covered only when every nightly profile collects the file.
        suite_files[suite_id] = set.intersection(*per_profile) if per_profile else set()

    owners: dict[str, str] = {}
    uncovered: list[str] = []
    unproven: list[str] = []
    for path in sorted(fast_files):
        if path in root_files:
            owners[path] = ROOT_SUITE
            continue
        suite = next((s for s, got in sorted(suite_files.items()) if path in got), None)
        if suite is not None:
            owners[path] = f"suite:{suite}"
        elif any(_under(path, p) for owned in registry.opaque_suites.values() for p in owned):
            unproven.append(path)
        else:
            uncovered.append(path)
    if uncovered:
        status = "FAIL"
    elif unproven:
        status = "UNKNOWN"
    else:
        status = "PASS"
    detail = (
        f"{len(unproven)} file(s) claimed only by a command suite the proof cannot read"
        if unproven
        else ""
    )
    return Report(status, fast, owners, tuple(uncovered), detail, tuple(unproven))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true", help="print the full report")
    args = parser.parse_args(argv)
    report = evaluate(args.root)
    data = report.as_json()
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(
            f"{report.status}: {data['fast_file_count']} test-fast file(s); "
            f"covered_by={data['covered_by']}; uncovered={len(report.uncovered)}"
            + (f"; {report.detail}" if report.detail else "")
        )
        for path in report.uncovered:
            print(f"  UNCOVERED {path}")
        for path in report.unproven:
            print(f"  UNPROVEN  {path}")
    return {"PASS": 0, "FAIL": 1}.get(report.status, 2)


if __name__ == "__main__":
    sys.exit(main())
