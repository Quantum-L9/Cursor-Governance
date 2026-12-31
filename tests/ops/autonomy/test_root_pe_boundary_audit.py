"""Auditor criteria for the root boundary guard (test_root_pe_boundary.py), PR #2481.

Lane spec P1-GUARD: the guard "detects imports" and "subprocess and make invocations".
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

GUARD = Path(__file__).with_name("test_root_pe_boundary.py")


@pytest.fixture(scope="module")
def guard() -> ModuleType:
    spec = importlib.util.spec_from_file_location("root_boundary_guard_under_audit", GUARD)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _found(guard: ModuleType, root: Path, rel: str, text: str) -> list[tuple[str, str]]:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return [(ref.kind, ref.text) for ref in guard.scan(root, [rel])]


@pytest.mark.parametrize(
    "line",
    ["from pec import controller", "import pec", "import pec.common", "from pec.common import x"],
)
def test_an_import_of_the_controller_package_is_a_reference(
    guard: ModuleType, tmp_path: Path, line: str
) -> None:
    """``pec`` is the controller's own package. Root tests import it today, uncounted."""
    found = _found(guard, tmp_path, "ops/a.py", f"import sys\n{line}\n")
    assert [kind for kind, _ in found] == ["import"], found


def test_a_similar_package_name_is_not_the_controller(guard: ModuleType, tmp_path: Path) -> None:
    assert _found(guard, tmp_path, "ops/a.py", "import pecan\nfrom specs import pec_like\n") == []


def _make_call(options: str, target: str) -> str:
    # The target arrives as an argument, so this file holds no reference of its own.
    return f'make {options} \\\n    {target} PLAN="$1"\n'


@pytest.mark.parametrize("rel", ["ops/a.sh", "ops/make/a.mk", ".github/workflows/a.yml"])
def test_a_make_call_continued_on_the_next_line_is_a_reference(
    guard: ModuleType, tmp_path: Path, rel: str
) -> None:
    """A backslash continuation is one command to the shell, make and a CI run step."""
    lead = {"ops/make/a.mk": "x:\n\t", ".github/workflows/a.yml": "- run: |\n    "}.get(rel, "")
    found = _found(guard, tmp_path, rel, lead + _make_call('-C "$GOV"', "campaign"))
    assert "process" in {kind for kind, _ in found}, found


def test_a_continued_call_to_another_target_is_not_a_reference(
    guard: ModuleType, tmp_path: Path
) -> None:
    assert _found(guard, tmp_path, "ops/a.sh", _make_call('-C "$GOV"', "test")) == []
