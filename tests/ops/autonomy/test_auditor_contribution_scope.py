"""A3: what an assigned auditor may add outside a lane PR's footprint (SPEC §3 items 2-3).

The classifier judges changes, never identity. Only a NEW collected test module that does
not skip or neutralise itself is a verification contribution; a test path is not proof of
test semantics (advisory source §6, §10 "collection/config disabling denied",
"implementation change denied").
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import session_role  # noqa: E402

CLEAN = b'"""Regression for lane X."""\n\n\ndef test_defect_reproduced():\n    assert 1 + 1 == 3\n'


def _bytes(mapping: dict[str, bytes]):
    return lambda path: mapping.get(path)


def test_a_new_collected_test_module_is_a_contribution() -> None:
    path = "tests/ops/autonomy/test_lane_x_audit.py"
    assert session_role.contribution_scope_reasons([("A", path)], _bytes({path: CLEAN})) == []


def test_an_intentionally_failing_test_is_still_a_valid_contribution() -> None:
    # Expected-red: the classifier does not run or judge the assertion; a failing
    # criterion is admissible for publication and leaves the implementation rejected.
    path = "pkg/tests/test_red.py"
    assert session_role.contribution_scope_reasons([("A", path)], _bytes({path: CLEAN})) == []


@pytest.mark.parametrize(
    "status, path",
    [
        ("M", "tests/ops/autonomy/test_existing.py"),  # weakens an existing test
        ("D", "tests/ops/autonomy/test_existing.py"),
        ("R100", "tests/ops/autonomy/test_moved.py"),
        ("A", "ops/autonomy/first_publication_gate.py"),  # implementation
        ("A", "tests/ops/autonomy/helper_impl.py"),  # implementation hidden under tests/
        ("A", "tests/conftest.py"),
        ("A", "tests/ops/__init__.py"),
        ("A", "pytest.ini"),
        ("A", "pyproject.toml"),
        ("A", "ops/config/python-contract.json"),
        ("A", ".github/workflows/tests/test_ci.py"),
        ("A", "archived/tests/test_old.py"),
        ("A", "test_toplevel.py"),
    ],
)
def test_anything_else_outside_the_footprint_is_refused(status: str, path: str) -> None:
    reasons = session_role.contribution_scope_reasons([(status, path)], _bytes({path: CLEAN}))
    assert reasons and path in reasons[0]


@pytest.mark.parametrize(
    "body",
    [
        b"import pytest\npytestmark = pytest.mark.skip\n",
        b"import pytest\n\n@pytest.mark.skip(reason='x')\ndef test_a():\n    assert 0\n",
        b"import pytest\n\n@pytest.mark.xfail\ndef test_a():\n    assert 0\n",
        b"import pytest\n\n@pytest.mark.skipif(True, reason='x')\ndef test_a():\n    assert 0\n",
        b"import pytest\n\ndef test_a():\n    pytest.skip('later')\n",
        b"import pytest\nmod = pytest.importorskip('nope')\n",
        b"collect_ignore = ['test_other.py']\n",
        b"__test__ = False\n\ndef test_a():\n    assert 0\n",
        b"import unittest\n\n@unittest.skip('x')\ndef test_a():\n    assert 0\n",
        b"from pytest import skip\n\ndef test_a():\n    skip('x')\n",
    ],
)
def test_an_added_test_that_disables_itself_is_refused(body: bytes) -> None:
    path = "tests/ops/autonomy/test_lane_x_audit.py"
    reasons = session_role.contribution_scope_reasons([("A", path)], _bytes({path: body}))
    assert reasons and "disables or skips itself" in reasons[0]


def test_unreadable_bytes_are_refused_not_passed() -> None:
    path = "tests/ops/autonomy/test_lane_x_audit.py"
    reasons = session_role.contribution_scope_reasons([("A", path)], _bytes({}))
    assert reasons == [f"{path}: outgoing bytes unreadable"]


def test_one_bad_path_refuses_the_whole_contribution() -> None:
    good, bad = "tests/a/test_ok.py", "ops/autonomy/x.py"
    reasons = session_role.contribution_scope_reasons(
        [("A", good), ("A", bad)], _bytes({good: CLEAN, bad: CLEAN})
    )
    assert len(reasons) == 1 and bad in reasons[0]


def test_no_change_is_not_a_contribution() -> None:
    assert session_role.contribution_scope_reasons([], _bytes({})) != []
