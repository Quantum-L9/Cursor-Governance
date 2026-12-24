"""validate_skill_pack.py does not mistake a Python identifier for an unfinished marker.

ORG-ISSUE-CONVERGENCE-01 finding OIC-3: the marker pattern is case-insensitive and
anchored at the start of a line, so `todo = [n]` in a pack script failed the pack. The
`l9-pr-audit` pack failed its own validation on three scripts for that reason.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills" / "l9-skill-compiler" / "scripts" / "validate_skill_pack.py"


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_skill_pack_unfinished", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


validator = _load_validator()


@pytest.mark.parametrize(
    "source",
    [
        "todo = [1]\n",
        "def f(found):\n    todo: list[int] = []\n    todo.append(1)\n    todo += found\n",
        "items = [\n    tbd,\n    placeholder,\n]\n",
        "total = (\n    done\n    - todo\n)\n",
        "f(\n    *todo,\n)\n",
        "for x in y:\n    todo if x else y\n",
        "def render(\n    template: str,\n    placeholder: str,\n) -> str:\n    return template\n",
        "d = {\n    todo: 1,\n}\n",
    ],
)
def test_python_identifier_is_not_a_marker(source: str) -> None:
    assert validator.has_unfinished_marker(source, python=True) is False


@pytest.mark.parametrize(
    "source",
    [
        'def f():\n    """Do it.\n\n    TODO: finish this.\n    """\n',
        'NOTE = """\nFIXME\n"""\n',
        "def broken(:\nTODO: not Python at all\n",
        "def main():\n    TODO: implement\n",
        "def handler(event):\n    TODO(owner): implement the handler\n",
        "TODO for the next release\n",
        "TBD.\n",
        "FIXME!\n",
        "TODO: set timeout = 30\n",
        "* TODO: write\n",
        "def main():\n    TODO\n",
        "X = (\n    TBD\n)\n",
        "x = 1\nComing soon\n",
        "import os\nTODO: write this module\n",
        "Lorem ipsum dolor\n",
        'DOC = """\nTODO: write this""" if DEBUG else ""\n',
        'assert """\nFIXME""" in out\n',
        'DOC = f"""\nTODO: {x}""" if DEBUG else ""\n',
        'def f():\n    """Steps.\n\n    - TODO\n    """\n',
    ],
)
def test_marker_in_python_prose_is_still_reported(source: str) -> None:
    assert validator.has_unfinished_marker(source, python=True) is True


@pytest.mark.parametrize(
    "text", ["TODO: write this\n", "- tbd\n", "todo = later\n", "\n\n  Coming soon\n"]
)
def test_markdown_markers_are_unchanged(text: str) -> None:
    assert validator.has_unfinished_marker(text) is True


def test_clean_text_has_no_marker() -> None:
    assert validator.has_unfinished_marker("The todo list is done.\n") is False


def test_pr_audit_pack_has_no_unfinished_marker() -> None:
    errors = validator.validate(ROOT / "skills" / "l9-pr-audit")
    assert [e for e in errors if e.startswith("unfinished marker")] == []
