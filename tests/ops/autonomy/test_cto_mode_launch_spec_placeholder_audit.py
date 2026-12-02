"""E3 audit (#1324, Train C review comment 4765286862): a decorated placeholder is not a criterion.

Auditor-authored failing test (decision AUDIT-FLOW). Builders must not edit this file.

Contract (pinned by test_cto_mode_launch_spec_acceptance.py, SPEC-IN-PR): a builder brief's
``## SPEC`` names the lane spec (.md) and carries at least one acceptance criterion; a placeholder
item is not a criterion. ``_spec_acceptance`` at 835a4b95 matches placeholders exactly (``TBD``,
``TODO``, ``none``, ``n/a``, ``-``), so a placeholder with punctuation or a trailing note
("- TODO: define acceptance later", "- TBD.", "- ?") counts as a criterion and the launch is
admitted with no real acceptance. The auditor flagged "- TBD." / "- ?" as nits at audit
(issuecomment-7335724247) and under-rated them; this test covers the miss.
Harness: test_cto_mode_launch_spec_acceptance.py, loaded by path.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS = Path(__file__).with_name("test_cto_mode_launch_spec_acceptance.py")
_spec = importlib.util.spec_from_file_location("_e3_launch_harness_placeholder", _HARNESS)
assert _spec is not None and _spec.loader is not None
_h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_h)

CRITERION = "- launch-spec refuses an incomplete brief with exit 4"


@pytest.mark.parametrize(
    "item",
    [
        "- TODO: define acceptance later",
        "- TBD.",
        "- TBD (CTO to fill in)",
        "- ?",
        "- n/a for now",
        "- none yet",
        "- [ ] TODO",
    ],
)
def test_a_decorated_placeholder_is_not_a_criterion(tmp_path: Path, item: str) -> None:
    assert CRITERION in _h.BUILDER
    text = _h.BUILDER.replace(CRITERION, item)
    _h._refused(
        _h._launch(tmp_path, brief=_h._brief(tmp_path, text)), "BRIEF_SPEC_ACCEPTANCE_MISSING"
    )


def test_a_real_criterion_beside_a_placeholder_is_admitted(tmp_path: Path) -> None:  # control
    text = _h.BUILDER.replace(CRITERION, "- TODO: more later\n" + CRITERION)
    result = _h._launch(tmp_path, brief=_h._brief(tmp_path, text))
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
