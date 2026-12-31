"""The pack's tests close the verifier's git readers, with the skill tests' fixture."""

from __future__ import annotations

import runpy
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

# The verifier keeps a git reader open per authority folder; this closes them after each test.
close_admission_readers = runpy.run_path(str(REPO / "tests/skills/conftest.py"))[
    "close_admission_readers"
]
