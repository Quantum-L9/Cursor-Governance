from __future__ import annotations

import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "ops" / "scripts" / "validate_surface_profile_authority.py"

SPEC = importlib.util.spec_from_file_location("validate_surface_profile_authority", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


class SurfaceProfileAuthorityTests(unittest.TestCase):
    def test_header_is_local_operating_binding(self) -> None:
        self.assertEqual(checker.main(), 0)

    def test_organization_ssot_claim_fails(self) -> None:
        before = hashlib.sha256(checker.PROFILE.read_bytes()).hexdigest()
        original = checker.PROFILE.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "surface_profile.yaml"
            copied.write_text(
                "# Autonomy Surface Profile — SSOT for adapter A4 velocity + L4 local autonomy.\n"
                + original,
                encoding="utf-8",
            )
            self.assertEqual(checker.main(copied), 1)
        after = hashlib.sha256(checker.PROFILE.read_bytes()).hexdigest()
        self.assertEqual(before, after)

    def test_ssot_claim_below_the_header_fails(self) -> None:
        original = checker.PROFILE.read_text(encoding="utf-8")
        self.assertIn("Local operating binding: `ops/autonomy/surface_profile.yaml`", original)
        reverted = original.replace(
            "Local operating binding: `ops/autonomy/surface_profile.yaml`",
            "Profile SSOT: `ops/autonomy/surface_profile.yaml`",
        )
        with tempfile.TemporaryDirectory() as tmp:
            copied = Path(tmp) / "surface_profile.yaml"
            copied.write_text(reverted, encoding="utf-8")
            self.assertEqual(checker.main(copied), 1)

    def test_empty_and_missing_profiles_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "surface_profile.yaml"
            empty.write_text("", encoding="utf-8")
            self.assertEqual(checker.main(empty), 1)
            self.assertEqual(checker.main(Path(tmp) / "absent.yaml"), 1)
