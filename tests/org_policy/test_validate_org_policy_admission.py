"""Isolated tests for the consumer-source admission refusal (F-orgauthority-03).

Every case pins the candidate revision and digest and keeps signature_status
UNKNOWN, so the only claim under test is ``admission``. A finding at
``<path>.admission`` is therefore attributable to the admission check alone,
not to the VERIFIED refusal that already existed before it.
"""

from __future__ import annotations

import copy
import importlib.util
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = ROOT / "ops" / "scripts" / "validate_org_policy.py"

SPEC = importlib.util.spec_from_file_location("validate_org_policy_admission", VALIDATOR_PATH)
assert SPEC is not None
assert SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
# Register before exec_module so dataclasses can resolve the module for
# annotations evaluated under `from __future__ import annotations`.
sys.modules[SPEC.name] = validator
SPEC.loader.exec_module(validator)

NOT_A_CLAIM: tuple[Any, ...] = (False,)
REFUSED_CLAIMS: tuple[Any, ...] = (True, "true", "True", "yes", "false", 1, 0, None, "", [True])


def admission_only_source(admission: Any) -> dict[str, Any]:
    return {
        "repository": "Quantum-L9/.github",
        "path": "policies/ORG_INVARIANTS.yaml",
        "revision": validator.CONSUMER_SOURCE_REVISION,
        "payload_sha256": validator.CONSUMER_PAYLOAD_SHA256,
        "signature_status": "UNKNOWN",
        "admission": admission,
    }


def validate_source(source: dict[str, Any]) -> list[Any]:
    findings: list[Any] = []
    validator.validate_consumer_source(source, findings)
    return findings


class AdmissionClaimTests(unittest.TestCase):
    def test_absent_admission_is_not_a_claim(self) -> None:
        source = admission_only_source(False)
        del source["admission"]
        self.assertEqual(validate_source(source), [])

    def test_false_admission_is_not_a_claim(self) -> None:
        for value in NOT_A_CLAIM:
            with self.subTest(admission=value):
                self.assertEqual(validate_source(admission_only_source(value)), [])

    def test_admission_true_alone_is_refused(self) -> None:
        findings = validate_source(admission_only_source(True))
        self.assertEqual(
            [(f.code, f.path.rsplit(".", 1)[-1]) for f in findings],
            [("SIGNATURE_STATUS_UNVERIFIED", "admission")],
        )

    def test_truthy_or_unresolved_admission_values_are_refused(self) -> None:
        for value in REFUSED_CLAIMS:
            with self.subTest(admission=value):
                findings = validate_source(admission_only_source(value))
                self.assertEqual(
                    [(f.code, f.path.rsplit(".", 1)[-1]) for f in findings],
                    [("SIGNATURE_STATUS_UNVERIFIED", "admission")],
                )

    def test_repository_policy_with_string_admission_fails(self) -> None:
        policy = copy.deepcopy(validator.load_yaml(ROOT / "ORG_INVARIANTS.yaml"))
        policy["metadata"]["canonical_source"]["admission"] = "true"
        assertions = validator.load_yaml(ROOT / "governance" / "ASSERTION_TYPES.yaml")
        registered = validator.assertion_versions(assertions, [])
        findings: list[Any] = []
        validator.validate_policy(policy, registered, findings)
        self.assertIn(
            ("SIGNATURE_STATUS_UNVERIFIED", "policy.metadata.canonical_source.admission"),
            {(f.code, f.path) for f in findings},
        )


if __name__ == "__main__":
    unittest.main()
