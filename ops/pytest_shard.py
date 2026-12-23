"""Deterministic file shards of the repo-root pytest suite (CC-15 Part C).

The repo-root suite collects the whole repository (``.``) and outgrew the
runner's per-suite backstop (``run_python_test_suites.SUITE_TIMEOUT_SECONDS``):
Core's release builds of Cursor-Governance 4.0.0 timed out in it. The registry
(``ops/config/python-contract.json``) therefore declares it as N suites, each
with ``"shard": "<index>/<count>"`` and otherwise identical
(``validate_python_contract.check_shards``). For a full run of a shard suite
the runner loads this module as a pytest plugin,
``-p ops.pytest_shard --l9-shard=<index>/<count>``, and the shard collects
exactly the test files whose shard is its index.

A test file's shard is a pure function of its path relative to pytest's
rootdir, so:

* each test file runs in exactly one shard (the function has one value), and
  in some shard (indexes 1..count are all declared, which the validator
  checks);
* the assignment never depends on collection order, the machine, or which
  other files exist: adding a file moves no other file;
* a test file stays whole, so module- and class-scoped fixtures and xdist
  groups inside one file keep their meaning.

The plugin is opt-in. Nothing else loads it, so a plain ``pytest``, a scoped
run, every other suite, and every nested pytest a test spawns collect exactly
what they did before.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

import pytest

#: The command-line option the runner passes with ``-p ops.pytest_shard``.
OPTION = "--l9-shard"
#: ``<index>/<count>``, both positive, index at most count.
SPEC = re.compile(r"^([1-9][0-9]*)/([1-9][0-9]*)$")
#: Files pytest loads in every shard: they hold no tests of their own and
#: configure the files that do.
SHARED_FILES = frozenset({"conftest.py", "__init__.py"})


class ShardSpecError(ValueError):
    """A shard spec that names no shard."""


def parse(spec: str) -> tuple[int, int]:
    """``(index, count)`` from ``"<index>/<count>"``, or raise."""

    match = SPEC.match(spec.strip()) if isinstance(spec, str) else None
    if match is None:
        raise ShardSpecError(f"shard spec {spec!r} is not <index>/<count>")
    index, count = int(match.group(1)), int(match.group(2))
    if index > count:
        raise ShardSpecError(f"shard spec {spec!r}: index exceeds count")
    return index, count


def shard_of(relative_path: str, count: int) -> int:
    """The 1-based shard of a file, from its rootdir-relative POSIX path."""

    if count < 1:
        raise ShardSpecError(f"shard count {count} is not positive")
    normalised = PurePosixPath(relative_path).as_posix()
    digest = hashlib.sha256(normalised.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % count + 1


def is_shardable(relative_path: str) -> bool:
    """True for a Python file a shard may leave out; conftest and package
    ``__init__`` files load in every shard."""

    path = PurePosixPath(relative_path)
    return path.suffix == ".py" and path.name not in SHARED_FILES


def excludes(relative_path: str, spec: str) -> bool:
    """True when the shard ``spec`` leaves this file to another shard."""

    index, count = parse(spec)
    return is_shardable(relative_path) and shard_of(relative_path, count) != index


# --- pytest plugin ---------------------------------------------------------------


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        OPTION,
        dest="l9_shard",
        default=None,
        metavar="INDEX/COUNT",
        help="collect only the test files of this repo-root shard (ops/pytest_shard.py)",
    )


def pytest_configure(config: pytest.Config) -> None:
    spec = config.getoption("l9_shard")
    if spec is None:
        raise pytest.UsageError(f"ops.pytest_shard is loaded without {OPTION}")
    try:
        parse(spec)
    except ShardSpecError as error:
        raise pytest.UsageError(f"{OPTION}: {error}") from error


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    if collection_path.is_dir():
        return None
    try:
        relative = collection_path.resolve().relative_to(config.rootpath.resolve())
    except ValueError:
        return None
    return True if excludes(relative.as_posix(), config.getoption("l9_shard")) else None
