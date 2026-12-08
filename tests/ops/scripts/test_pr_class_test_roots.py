"""CI-LAT-4: Cursor-Governance's declared CI-CLASS test roots cover its tests.

Core's classifier (l9-ci-core ``tools/pr_class.py``) classes a pull request
``tests`` only when every changed path matches the repository's ``test_roots``.
Cursor-Governance's tests live in ``tests/`` and in about eighty directories
beside the code they test, so ``tests/**`` alone classes most test-only changes
``code``. ``ops/config/pr-class-test-roots.json`` is the declared list that
Core's entry mirrors.

While Cursor-Governance is in ``shadow`` the class is recorded only, and
``tests`` runs exactly as ``code`` does (CI-CLASS spec section 1), so this list
changes no check.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[3]
DECLARATION = ROOT / "ops" / "config" / "pr-class-test-roots.json"
TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|conftest\.py)$")


def glob_regex(pattern: str) -> re.Pattern[str]:
    """Core's repository glob (l9-ci-core ``tools/pr_class.py`` ``glob_regex``).

    ``**/`` spans zero or more directories, ``**`` spans anything, ``*`` and
    ``?`` stay inside one path segment. Mirrored, not imported: Core is not a
    dependency of this repository.
    """

    assert pattern and not pattern.startswith("/") and "\\" not in pattern, pattern
    out, index = [], 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif pattern[index] == "*":
            out.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    return re.compile("^" + "".join(out) + "$")


def _roots() -> list[str]:
    data = json.loads(DECLARATION.read_text(encoding="utf-8"))
    assert data["schema"] == "l9.pr-class-test-roots/v1"
    roots = data["test_roots"]
    assert isinstance(roots, list) and roots and all(isinstance(r, str) for r in roots)
    return roots


def _tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")
    files = [p for p in out.split("\0") if p]
    if not files:
        pytest.skip("not a git checkout: no tracked files to judge")
    return files


def _matches(path: str, roots: list[str]) -> bool:
    return any(glob_regex(root).match(path) for root in roots)


def _is_test_path(path: str) -> bool:
    return bool(TEST_FILE.search(path)) or "tests" in PurePosixPath(path).parts[:-1]


def test_every_tracked_test_file_is_under_a_declared_root() -> None:
    roots = _roots()
    tests = [p for p in _tracked() if TEST_FILE.search(p)]
    assert len(tests) > 100, "the scan found too few test files to vouch for anything"
    uncovered = [p for p in tests if not _matches(p, roots)]
    assert uncovered == []


def test_no_root_reaches_a_non_test_module() -> None:
    roots = _roots()
    reached = [
        p for p in _tracked() if p.endswith(".py") and _matches(p, roots) and not _is_test_path(p)
    ]
    assert reached == []


def test_tests_only_is_not_the_whole_story() -> None:
    """The regression this list fixes: ``tests/**`` alone misses most roots."""

    outside = [p for p in _tracked() if TEST_FILE.search(p) and not glob_regex("tests/**").match(p)]
    assert outside, "every test now lives under tests/: the wider roots can go"
    assert all(_matches(p, _roots()) for p in outside)


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [
        ("**/tests/**", "autonomy/tests/test_x.py", True),
        ("**/tests/**", "tests/ops/test_x.py", True),
        ("**/test_*.py", "test_top.py", True),
        ("**/test_*.py", "skills/a/scripts/test_b.py", True),
        ("**/conftest.py", "conftest.py", True),
        ("tests/**", "ops/scripts/tests/test_x.py", False),
        ("**/test_*.py", "skills/a/scripts/contest_b.py", False),
        ("*.md", "docs/a.md", False),
    ],
)
def test_glob_semantics_match_core(pattern: str, path: str, expected: bool) -> None:
    assert bool(glob_regex(pattern).match(path)) is expected
