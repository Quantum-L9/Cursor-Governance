from __future__ import annotations

import copy
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = ROOT / "ops" / "scripts" / "validate_org_policy.py"

SPEC = importlib.util.spec_from_file_location("validate_org_policy", VALIDATOR_PATH)
assert SPEC is not None
assert SPEC.loader is not None
validator = importlib.util.module_from_spec(SPEC)
# Register before exec_module so dataclasses can resolve the module for
# annotations evaluated under `from __future__ import annotations`.
sys.modules[SPEC.name] = validator
SPEC.loader.exec_module(validator)


class PolicyValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.policy = validator.load_yaml(ROOT / "ORG_INVARIANTS.yaml")
        cls.assertions = validator.load_yaml(ROOT / "governance" / "ASSERTION_TYPES.yaml")
        cls.registered = validator.assertion_versions(cls.assertions, [])

    def validate(self, policy: Any) -> list[Any]:
        findings: list[Any] = []
        validator.validate_policy(policy, self.registered, findings)
        return findings

    def codes(self, findings: list[Any]) -> set[str]:
        return {finding.code for finding in findings}

    def test_repository_policy_passes(self) -> None:
        findings = validator.run_validation(ROOT)
        self.assertEqual([], findings)

    def test_duplicate_invariant_id_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["invariants"].append(copy.deepcopy(policy["invariants"][0]))
        findings = self.validate(policy)
        self.assertIn("INVARIANT_ID_DUPLICATE", self.codes(findings))

    def test_unknown_assertion_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        target = policy["invariants"][0]
        target["assertion"] = {
            "type": "unregistered_assertion",
            "version": 1,
        }
        findings = self.validate(policy)
        self.assertIn("ASSERTION_REFERENCE_UNRESOLVED", self.codes(findings))

    def test_unsupported_assertion_version_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        target = policy["invariants"][0]
        existing = target.get("assertion")
        if not isinstance(existing, dict):
            existing = {
                "type": "repository_owner",
                "version": 1,
            }
            target["assertion"] = existing
        existing["version"] = 999
        findings = self.validate(policy)
        self.assertIn("ASSERTION_REFERENCE_UNRESOLVED", self.codes(findings))

    def test_invalid_policy_state_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["invariants"][0]["policy_state"] = "finished"
        findings = self.validate(policy)
        self.assertIn("INVARIANT_POLICY_STATE_INVALID", self.codes(findings))

    def test_invalid_enforcement_state_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["invariants"][0]["assurance"] = {"effective_enforcement_state": "magical"}
        findings = self.validate(policy)
        self.assertIn("ASSURANCE_ENFORCEMENT_STATE_INVALID", self.codes(findings))

    def test_critical_invariant_requires_violation(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["invariants"][0]["severity"] = "critical"
        policy["invariants"][0].pop("violation", None)
        findings = self.validate(policy)
        self.assertIn("CRITICAL_VIOLATION_MISSING", self.codes(findings))

    def test_blocking_control_without_evidence_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["control_registry"] = [
            {
                "id": "L9-CTRL-999",
                "title": "Invalid blocking claim",
                "implementation_state": "implemented",
                "enforcement_state": "blocking",
                "covers": [policy["invariants"][0]["id"]],
                "evidence": [],
            }
        ]
        findings = self.validate(policy)
        codes = self.codes(findings)
        self.assertIn("FALSE_BLOCKING_CLAIM", codes)
        self.assertIn("FALSE_BLOCKING_IMPLEMENTATION_STATE", codes)

    def test_duplicate_yaml_key_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.yaml"
            path.write_text("a: 1\na: 2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                validator.load_yaml(path)

    def test_mutable_canonical_ref_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        source = policy["metadata"]["canonical_source"]
        source.pop("revision", None)
        source["branch"] = "main"
        findings = self.validate(policy)
        self.assertIn("CANONICAL_REF_MUTABLE", self.codes(findings))

    def test_unknown_critical_assertion_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        target = next(
            invariant
            for invariant in policy["invariants"]
            if invariant.get("severity") == "critical"
        )
        target["assertion"] = {
            "type": "not_a_registered_assertion",
            "version": 1,
        }
        findings = self.validate(policy)
        self.assertIn("UNKNOWN_CRITICAL_ASSERTION", self.codes(findings))

    def test_tampered_digest_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        policy["metadata"]["canonical_source"]["payload_sha256"] = "0" * 64
        findings = self.validate(policy)
        self.assertIn("CANONICAL_PAYLOAD_MISMATCH", self.codes(findings))

    def test_unverified_verified_claim_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        source = policy["metadata"]["canonical_source"]
        source["signature_status"] = "VERIFIED"
        source["admission"] = True
        findings = self.validate(policy)
        self.assertIn("SIGNATURE_STATUS_UNVERIFIED", self.codes(findings))

    def test_verified_release_matches_verifier_result(self) -> None:
        policy = copy.deepcopy(self.policy)
        source = policy["metadata"]["canonical_source"]
        source["signature_status"] = "VERIFIED"
        source["admission"] = True
        source["verification_result"] = "verified"
        findings = self.validate(policy)
        self.assertIn("SIGNATURE_STATUS_UNVERIFIED", self.codes(findings))

    def test_fabricated_verified_revision_fails(self) -> None:
        findings: list[Any] = []
        source = {
            "repository": "Quantum-L9/.github",
            "path": "policies/ORG_INVARIANTS.yaml",
            "revision": "0" * 40,
            "payload_sha256": validator.CONSUMER_PAYLOAD_SHA256,
            "signature_status": "VERIFIED",
            "verification_result": "verified",
            "admission": True,
        }
        validator.validate_consumer_source(source, findings)
        codes = self.codes(findings)
        self.assertIn("SIGNATURE_STATUS_UNVERIFIED", codes)
        self.assertIn("CANONICAL_SOURCE_MISMATCH", codes)

    def test_verified_claim_without_a_release_verifier_fails(self) -> None:
        findings: list[Any] = []
        source = {
            "repository": "Quantum-L9/.github",
            "path": "policies/ORG_INVARIANTS.yaml",
            "revision": validator.CONSUMER_SOURCE_REVISION,
            "payload_sha256": validator.CONSUMER_PAYLOAD_SHA256,
            "signature_status": "VERIFIED",
            "admission": True,
        }
        validator.validate_consumer_source(source, findings)
        self.assertIn("SIGNATURE_STATUS_UNVERIFIED", self.codes(findings))

    def test_caller_supplied_evidence_cannot_admit_a_revision(self) -> None:
        source = {
            "repository": "Quantum-L9/.github",
            "path": "policies/ORG_INVARIANTS.yaml",
            "revision": "0" * 40,
            "payload_sha256": validator.CONSUMER_PAYLOAD_SHA256,
            "signature_status": "VERIFIED",
            "admission": True,
        }
        forged = {
            "verification_result": "verified",
            "signature_status": "VERIFIED",
            "admission": True,
            "revision": "0" * 40,
            "payload_sha256": validator.CONSUMER_PAYLOAD_SHA256,
        }
        with self.assertRaises(TypeError):
            validator.validate_consumer_source(source, [], forged)  # type: ignore[call-arg]
        findings: list[Any] = []
        validator.validate_consumer_source(source, findings)
        self.assertIn("CANONICAL_SOURCE_MISMATCH", self.codes(findings))

    def test_verified_claim_with_mutable_main_ref_fails(self) -> None:
        policy = copy.deepcopy(self.policy)
        source = policy["metadata"]["canonical_source"]
        source["signature_status"] = "VERIFIED"
        source["admission"] = True
        source["verification_result"] = "verified"
        source["revision"] = "main"
        findings = self.validate(policy)
        self.assertIn("CANONICAL_REF_MUTABLE", self.codes(findings))

    def test_release_schema_requires_full_commit(self) -> None:
        schema = validator.load_yaml(ROOT / "releases" / "POLICY_RELEASE.schema.yaml")
        findings: list[Any] = []
        validator.validate_release_schema(schema, findings)
        self.assertEqual([], findings)


if __name__ == "__main__":
    unittest.main()
