from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ops" / "scripts" / "validate_ci_governance_projection.py"

SPEC = importlib.util.spec_from_file_location("validate_ci_governance_projection", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


class CiGovernanceProjectionTests(unittest.TestCase):
    def test_projections_match_receipt(self) -> None:
        self.assertEqual(checker.main(), 0)
