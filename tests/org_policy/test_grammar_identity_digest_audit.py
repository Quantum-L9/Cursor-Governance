"""Auditor tests for ARC-G (PR #1561): a derived header must bind real digests.

A header that names the right upstream path and revision but a wrong digest
must fail. A digest the validator only format-checks is decoration, not a
binding to the upstream bytes it claims to derive from.
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = ROOT / "ops/scripts/validate_org_policy.py"
SPEC = importlib.util.spec_from_file_location("validate_org_policy_digest_audit", VALIDATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = validator
SPEC.loader.exec_module(validator)

# sha256 of the upstream bytes, Quantum-L9/.github@ec3f5c6734530a3a90438a80827ebd8edd876734
# (governing release schema at aa10386465ed4945be11b1ce4c37678c8219fd39).
UPSTREAM = {
    "policy_schema": (
        "policies/org-invariants.schema.json",
        "ba69d5712d893dce7b43229e88a2656465949c3bbbb01ab6a45f12e0f6ca5832",
    ),
    "release_schema": (
        "policies/POLICY_RELEASE.schema.yaml",
        "35bc73b7020e81d4cb1aee101d48e39748f270896d43d00a2fefd4065decbd2a",
    ),
    "assertion_registry": (
        "policies/ASSERTION_TYPES.yaml",
        "c9fe11f8886ba5851e6497131f8984d4628008d780bfa2f77529ec759566aa93",
    ),
}
WRONG = "a" * 64


def _header(kind: str, digest: str) -> dict[str, Any]:
    return {
        "upstream_repository": validator.CONSUMER_SOURCE_REPOSITORY,
        "upstream_path": UPSTREAM[kind][0],
        "upstream_revision": validator.CONSUMER_SOURCE_REVISION,
        "upstream_sha256": digest,
    }


class DerivedDigestBindingTests(unittest.TestCase):
    def test_true_upstream_digest_is_accepted(self) -> None:
        for kind, (_, digest) in UPSTREAM.items():
            with self.subTest(kind=kind):
                findings: list[Any] = []
                validator.validate_derived_header(_header(kind, digest), kind, "x", findings)
                self.assertEqual([], [f.code for f in findings])

    def test_wrong_upstream_digest_is_rejected(self) -> None:
        for kind in UPSTREAM:
            with self.subTest(kind=kind):
                findings: list[Any] = []
                validator.validate_derived_header(_header(kind, WRONG), kind, "x", findings)
                self.assertIn("DERIVED_HEADER_INVALID", {f.code for f in findings})

    def test_wrong_governing_release_schema_digest_is_rejected(self) -> None:
        header = {
            "release_schema": False,
            "governing_schema": {
                "repository": validator.CONSUMER_SOURCE_REPOSITORY,
                "path": "policies/POLICY_RELEASE.schema.yaml",
                "revision": "aa10386465ed4945be11b1ce4c37678c8219fd39",
                "sha256": WRONG,
            },
        }
        findings: list[Any] = []
        validator.validate_release_snapshot_governance(header, "x", findings)
        self.assertIn("RELEASE_SNAPSHOT_GOVERNOR_MISSING", {f.code for f in findings})


if __name__ == "__main__":
    unittest.main()
