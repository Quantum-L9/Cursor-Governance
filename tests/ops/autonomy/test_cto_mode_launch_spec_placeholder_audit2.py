"""E3 audit round 2 (#1324 @ 9a584b7a): placeholder spellings and deferrals the class rule misses.

Auditor-authored failing test (decision AUDIT-FLOW). Builders must not edit this file.

The class-level rule at 9a584b7a (an item is a criterion only when it carries no unfinished
marker, no deferral phrase and at least one substantive word) still admits:
- ``n.a.`` / ``N.A.``: a dotted spelling of the ``n/a`` placeholder;
- ``will be added in the next PR`` / ``to follow in a later PR``: a deferral that names no
  ``later``/``eventually``/``soon`` word;
- ``see the spec``: a pointer, not a checkable statement.
Each leaves the brief with no real acceptance criterion, so the launch must be refused
``BRIEF_SPEC_ACCEPTANCE_MISSING``. Harness: test_cto_mode_launch_spec_acceptance.py, by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_cto_mode_launch_spec_acceptance.py")
_spec = importlib.util.spec_from_file_location("_e3_launch_harness_placeholder2", _HARNESS)
assert _spec is not None and _spec.loader is not None
_h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_h)

CRITERION = "- launch-spec refuses an incomplete brief with exit 4"


@pytest.mark.parametrize(
    "item",
    [
        "- n.a.",
        "- N.A.",
        "- will be added in the next PR",
        "- to follow in a later PR",
        "- see the spec",
    ],
)
def test_a_placeholder_spelling_or_deferral_is_not_a_criterion(tmp_path: Path, item: str) -> None:
    assert CRITERION in _h.BUILDER
    text = _h.BUILDER.replace(CRITERION, item)
    _h._refused(
        _h._launch(tmp_path, brief=_h._brief(tmp_path, text)), "BRIEF_SPEC_ACCEPTANCE_MISSING"
    )
