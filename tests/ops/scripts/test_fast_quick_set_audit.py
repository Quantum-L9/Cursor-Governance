"""GUARD-QUICK audit, F2574-1: the binding texts admit what the live quick set holds.

CANONICAL_LAW.md (TEST_FAST_SMOKE_BASELINE_V1) says what the quick set holds only, and AGENTS.md
(TEST_FAST_QUICK_SET_V1) what an entry must guard. Neither names the boundary between the root
and Program Execution, so a text that is added has to.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("text", ["CANONICAL_LAW.md", "AGENTS.md"])
def test_the_text_admits_the_boundary_test_to_the_quick_set(text: str) -> None:
    sections = re.split(r"(?m)^#+ ", (ROOT / text).read_text(encoding="utf-8"))
    assert [
        section
        for section in sections
        if "quick set" in section and "test_root_pe_boundary.py" in section
    ]
