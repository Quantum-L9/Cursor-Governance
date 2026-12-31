"""Hostile mechanical regression suite for the local expression capture contract."""

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_expression.py"
SPEC = importlib.util.spec_from_file_location("expression_validator", SCRIPT)
V = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


class TestExpression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "sources").mkdir()
        (self.root / "semantics").mkdir()
        rows = [
            {
                "id": "m1",
                "role": "user",
                "content": "Please express the converged design in L9 semantics without assuming a Node.",
            },
            {
                "id": "m2",
                "role": "assistant",
                "content": "I suggest forcing every architecture into a Node template.",
            },
            {
                "id": "m3",
                "role": "user",
                "content": "No forced Node classification. A concept is valid without a product.",
            },
            {
                "id": "m4",
                "role": "user",
                "content": "Preserve decisions and trace them to the original conversation.",
            },
            {
                "id": "m5",
                "role": "assistant",
                "content": "The exact admitted authority root will require verification.",
            },
        ]
        self.external = tempfile.TemporaryDirectory()
        self.reference = Path(self.external.name) / "original_complete.jsonl"
        self.donor = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows).encode()
        (self.root / "sources/conversation.jsonl").write_bytes(self.donor)
        self.reference.write_bytes(self.donor)
        self.semantic = {
            "schema": "local.example/v1",
            "constraints": ["No forced Node classification."],
            "capabilities": ["Preserve decisions and trace them to the original conversation."],
        }
        self.write_artifact()
        self.cap = {
            "schema": V.SCHEMA,
            "subject": {
                "ref": "l9-architecture-expression-demo",
                "scope": "complete",
                "semantic_owner": "candidate",
            },
            "source": {
                "path": "sources/conversation.jsonl",
                "sha256": sha(self.donor),
                "completeness": "full_declared",
                "accessibility": "bundled",
                "independent_access_ref": "fixture://independent-original-transcript",
            },
            "canonical": {
                "repository": "Quantum-L9/.github",
                "revision": "1" * 40,
                "resolution": "resolved",
                "receipt_ref": "local-fixture-only",
                "sources": [{"ref": "l9.example/canonical@1", "digest": "2" * 64}],
            },
            "message_coverage": [
                {
                    "message_id": f"m{i}",
                    "assessment": "material" if i in (2, 3, 4) else "immaterial",
                    "note": "Architectural commitment/proposal"
                    if i in (2, 3, 4)
                    else "Task request or procedural observation",
                    "claim_ids": {2: ["C3"], 3: ["C1"], 4: ["C2"]}.get(i, []),
                }
                for i in range(1, 6)
            ],
            "claims": [
                {
                    "id": "C1",
                    "semantic_key": "product.kind",
                    "statement": "Never force a node",
                    "disposition": "converged",
                    "material": True,
                    "decision_basis": "user_decision",
                    "evidence": [{"message_id": "m3", "quote": "No forced Node classification"}],
                    "semantic_owner": "architecture-owner",
                    "expression": [
                        {"path": "semantics/architecture.yaml", "pointer": "/constraints/0"}
                    ],
                    "superseded_by": None,
                },
                {
                    "id": "C2",
                    "semantic_key": "provenance.original",
                    "statement": "Preserve traceability",
                    "disposition": "converged",
                    "material": True,
                    "decision_basis": "user_decision",
                    "evidence": [
                        {
                            "message_id": "m4",
                            "quote": "Preserve decisions and trace them to the original conversation.",
                        }
                    ],
                    "semantic_owner": "architecture-owner",
                    "expression": [
                        {"path": "semantics/architecture.yaml", "pointer": "/capabilities/0"}
                    ],
                    "superseded_by": None,
                },
                {
                    "id": "C3",
                    "semantic_key": "product.kind",
                    "statement": "Force a node",
                    "disposition": "superseded",
                    "material": True,
                    "decision_basis": "assistant_proposal",
                    "evidence": [
                        {
                            "message_id": "m2",
                            "quote": "forcing every architecture into a Node template",
                        }
                    ],
                    "semantic_owner": "unknown",
                    "expression": [],
                    "superseded_by": "C1",
                },
            ],
            "artifacts": [
                {
                    "path": "semantics/architecture.yaml",
                    "sha256": sha((self.root / "semantics/architecture.yaml").read_bytes()),
                    "authority_class": "candidate",
                }
            ],
            "unknowns": [],
            "coverage": {
                "material_claim_ids": ["C1", "C2", "C3"],
                "reviewed_full_source": True,
                "external_omission_review": "not_run",
            },
            "independent_reconstruction": {"status": "not_run", "comparison_ref": None},
        }
        self.write_capture()

    def tearDown(self):
        self.tmp.cleanup()
        self.external.cleanup()

    def write_artifact(self):
        (self.root / "semantics/architecture.yaml").write_text(
            yaml.safe_dump(self.semantic, sort_keys=False), encoding="utf-8"
        )

    def write_capture(self):
        (self.root / "capture.yaml").write_text(
            yaml.safe_dump(self.cap, sort_keys=False), encoding="utf-8"
        )

    def assert_invalid(self, code):
        self.write_capture()
        r = V.audit(self.root, reference_donor=self.reference)
        self.assertEqual(r["status"], "INVALID", r)
        self.assertIn(code, [x["code"] for x in r["errors"]], r)

    def test_happy_path(self):
        r = V.audit(self.root, reference_donor=self.reference)
        self.assertEqual(r["status"], "MECHANICALLY_CHECKED", r)
        self.assertIn("INDEPENDENT_RECONSTRUCTION", [x["code"] for x in r["warnings"]])

    def test_cli_and_compare(self):
        p = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "validate",
                str(self.root),
                "--reference-donor",
                str(self.reference),
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertEqual(json.loads(p.stdout)["status"], "MECHANICALLY_CHECKED")
        r = V.compare(self.root, self.root, reference_donor=self.reference)
        self.assertEqual(r["status"], "STRUCTURAL_MATCH_REQUIRES_INDEPENDENT_SEMANTIC_AUDIT")

    def test_missing_material_expression(self):
        self.cap["claims"][0]["expression"] = []
        self.assert_invalid("MISSING_EXPRESSION")

    def test_assistant_only_cannot_converge(self):
        self.cap["claims"][0]["decision_basis"] = "assistant_proposal"
        self.assert_invalid("ACCEPTANCE_LEAK")

    def test_user_approval_needs_user_evidence(self):
        self.cap["claims"][0]["evidence"] = [
            {"message_id": "m2", "quote": "forcing every architecture into a Node template"}
        ]
        self.assert_invalid("ACCEPTANCE_WITNESS")

    def test_superseded_cannot_publish(self):
        self.cap["claims"][2]["expression"] = [
            {"path": "semantics/architecture.yaml", "pointer": "/constraints/0"}
        ]
        self.assert_invalid("STALE_PROMOTION")

    def test_forced_product_classification(self):
        doc = {"schema": "l9.product-topology/v1", "product": {"kind": "node"}}
        path = self.root / "semantics/architecture.yaml"
        path.write_text(yaml.safe_dump(doc))
        self.cap["artifacts"][0]["sha256"] = sha(path.read_bytes())
        self.cap["claims"][0]["expression"][0]["pointer"] = "/product/kind"
        self.cap["claims"][1]["expression"][0]["pointer"] = "/schema"
        self.assert_invalid("PRODUCT_KIND_UNJUSTIFIED")

    def test_source_digest_drift(self):
        (self.root / "sources/conversation.jsonl").write_bytes(self.donor + b"\n")
        self.assert_invalid("SOURCE_DIGEST")

    def test_source_quote_hallucination(self):
        self.cap["claims"][0]["evidence"][0]["quote"] = "This is invented by a model"
        self.assert_invalid("EVIDENCE_MISMATCH")

    def test_missing_message(self):
        self.cap["message_coverage"] = self.cap["message_coverage"][:-1]
        self.assert_invalid("MESSAGE_COVERAGE_MISMATCH")

    def test_missing_material_id(self):
        self.cap["coverage"]["material_claim_ids"] = ["C1", "C2"]
        self.assert_invalid("MATERIAL_COVERAGE")

    def test_artifact_digest(self):
        self.semantic["capabilities"].append("injected")
        self.write_artifact()
        self.assert_invalid("ARTIFACT_DIGEST")

    def test_output_semantics_cannot_hide_untraced_scalar(self):
        self.semantic["capabilities"].append("Untraced external promotion allowed")
        self.write_artifact()
        self.cap["artifacts"][0]["sha256"] = sha(
            (self.root / "semantics/architecture.yaml").read_bytes()
        )
        self.assert_invalid("UNTRACED_OUTPUT")

    def test_exclusions_require_reviewable_reasons(self):
        self.semantic["capabilities"].append("Metadata note")
        self.write_artifact()
        self.cap["artifacts"][0]["sha256"] = sha(
            (self.root / "semantics/architecture.yaml").read_bytes()
        )
        self.cap["artifacts"][0]["non_semantic_pointers"] = [
            {"pointer": "/capabilities/1", "reason": ""}
        ]
        self.assert_invalid("IGNORE_REASON")

    def test_pointer_must_target_leaf(self):
        self.cap["claims"][0]["expression"][0]["pointer"] = "/constraints"
        self.assert_invalid("EXPRESSION_NONLEAF")

    def test_pointer_invalid(self):
        self.cap["claims"][0]["expression"][0]["pointer"] = "/nonexistent/0"
        self.assert_invalid("EXPRESSION_POINTER")

    def test_unsafe_output_path(self):
        self.cap["claims"][0]["expression"][0]["path"] = "../outside.yaml"
        self.cap["artifacts"][0]["path"] = "../outside.yaml"
        self.assert_invalid("ARTIFACT_READ")

    def test_unknown_cannot_be_expressed_as_truth(self):
        self.cap["claims"][0]["disposition"] = "unknown"
        self.cap["claims"][0]["decision_basis"] = "unresolved"
        self.assert_invalid("UNKNOWN_COERCION")

    def test_unbound_canonical_cannot_call_resolved(self):
        self.cap["canonical"]["revision"] = "main"
        self.assert_invalid("CANONICAL_REVISION")

    def test_partial_donor_is_provisional(self):
        self.cap["source"]["completeness"] = "partial"
        self.write_capture()
        self.assertEqual(
            V.audit(self.root, reference_donor=self.reference)["status"], "PROVISIONAL_CHECKED"
        )

    def test_comparator_detects_omitted_material_decision(self):
        with tempfile.TemporaryDirectory() as otherdir:
            import shutil

            other = Path(otherdir)
            shutil.copytree(self.root, other, dirs_exist_ok=True)
            b = yaml.safe_load((other / "capture.yaml").read_text())
            b["claims"] = b["claims"][0:2]
            b["coverage"]["material_claim_ids"] = ["C1", "C2"]
            (other / "capture.yaml").write_text(yaml.safe_dump(b))
            result = V.compare(self.root, other, reference_donor=self.reference)
            self.assertEqual(result["status"], "DIVERGED", result)
            self.assertIn(("product.kind", "superseded"), result["missing_in_b"])

    def test_self_declared_full_is_only_provisional_without_external_donor(self):
        result = V.audit(self.root)
        self.assertEqual(result["status"], "PROVISIONAL_CHECKED", result)
        self.assertFalse(result["source_reference_matched"])
        self.assertIn("FULL_SOURCE_UNPROVEN", [x["code"] for x in result["warnings"]])

    def test_external_donor_is_truncated_compared_with_real_full_reference(self):
        rows = [json.loads(line) for line in self.donor.decode().splitlines()]
        rows.insert(
            2,
            {
                "id": "m2b",
                "role": "user",
                "content": "Material architecture decision omitted by capture.",
            },
        )
        self.reference.write_bytes("".join(json.dumps(x) + "\n" for x in rows).encode())
        self.assert_invalid("SOURCE_REFERENCE_MISMATCH")

    def test_fake_full_metadata_cannot_upgrade_partial_donor(self):
        self.cap["source"]["completeness"] = "full_declared"
        self.cap["coverage"]["reviewed_full_source"] = True
        self.write_capture()
        result = V.audit(self.root)
        self.assertEqual(result["status"], "PROVISIONAL_CHECKED", result)

    def test_source_reference_must_be_external_to_pack(self):
        result = V.audit(self.root, reference_donor=self.root / "sources/conversation.jsonl")
        self.assertEqual(result["status"], "INVALID")
        self.assertIn("SOURCE_REFERENCE_READ", [x["code"] for x in result["errors"]])

    def test_material_message_requires_claim_link(self):
        self.cap["message_coverage"][3]["claim_ids"] = []
        self.assert_invalid("MATERIAL_MESSAGE_UNACCOUNTED")

    def test_material_message_cannot_link_unrelated_claim_without_quote(self):
        self.cap["message_coverage"][3]["claim_ids"] = ["C1"]
        self.assert_invalid("MATERIAL_MESSAGE_EVIDENCE")

    def test_material_message_cannot_link_unknown_claim(self):
        self.cap["message_coverage"][3]["claim_ids"] = ["does-not-exist"]
        self.assert_invalid("MATERIAL_MESSAGE_CLAIM_REF")

    def test_material_claim_must_have_message_accounting(self):
        self.cap["message_coverage"][2]["assessment"] = "immaterial"
        self.cap["message_coverage"][2]["claim_ids"] = []
        self.assert_invalid("MATERIAL_CLAIM_UNACCOUNTED")

    def test_message_coverage_must_preserve_source_order(self):
        self.cap["message_coverage"][2], self.cap["message_coverage"][3] = (
            self.cap["message_coverage"][3],
            self.cap["message_coverage"][2],
        )
        self.assert_invalid("MESSAGE_COVERAGE_MISMATCH")

    def write_review(self, mutate=None):
        content = {
            "schema": "l9.arch-expression.omission-review-local/v1",
            "source_sha256": sha(self.donor),
            "reviewer": "separately-commissioned-blind-reviewer-fixture",
            "message_findings": [
                {
                    "message_id": f"m{i}",
                    "assessment": "material" if i in (2, 3, 4) else "immaterial",
                    "semantic_keys": {
                        2: ["product.kind"],
                        3: ["product.kind"],
                        4: ["provenance.original"],
                    }.get(i, []),
                    "evidence_quote": {
                        2: "forcing every architecture into a Node template",
                        3: "No forced Node classification",
                        4: "Preserve decisions and trace them to the original conversation",
                    }.get(i, ""),
                }
                for i in range(1, 6)
            ],
        }
        if mutate:
            mutate(content)
        review_path = Path(self.external.name) / "blind_review.json"
        review_path.write_text(json.dumps(content))
        return review_path

    def test_matching_independent_review_inventory(self):
        review = self.write_review()
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertEqual(result["status"], "MECHANICALLY_CHECKED", result)
        self.assertTrue(result["independent_omission_inventory_reconciled"])
        self.assertIn("NOT mechanically proven", result["assurance_boundary"])

    def test_blind_review_detects_shared_omission(self):
        # Two copies agreeing with each other cannot override independently recovered decision.
        review = self.write_review(
            lambda x: x["message_findings"][4].update(
                {
                    "assessment": "material",
                    "semantic_keys": ["architectural.secret-constraint"],
                    "evidence_quote": "The exact admitted authority root will require verification.",
                }
            )
        )
        result = V.compare(
            self.root, self.root, reference_donor=self.reference, omission_review=review
        )
        self.assertEqual(result["status"], "DIVERGED", result)
        self.assertFalse(result["pack_a_omission_reconciled"])

    def test_blind_review_detects_semantic_key_omission(self):
        review = self.write_review(
            lambda x: x["message_findings"][2]["semantic_keys"].append("missing.constraint")
        )
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertEqual(result["status"], "INVALID", result)
        self.assertIn("OMISSION_REVIEW_GAP", [x["code"] for x in result["errors"]])

    def test_blind_review_needs_exact_source_quotes(self):
        review = self.write_review(
            lambda x: x["message_findings"][2].update({"evidence_quote": "invented"})
        )
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertIn("OMISSION_REVIEW_QUOTE", [x["code"] for x in result["errors"]])

    def test_review_file_inside_candidate_pack_rejected(self):
        review = self.write_review()
        within = self.root / "review.json"
        within.write_bytes(review.read_bytes())
        result = V.audit(self.root, reference_donor=self.reference, omission_review=within)
        self.assertIn("OMISSION_REVIEW_READ", [x["code"] for x in result["errors"]])

    def test_comparator_flags_changed_claim_meaning(self):
        with tempfile.TemporaryDirectory() as d:
            import shutil

            other = Path(d)
            shutil.copytree(self.root, other, dirs_exist_ok=True)
            changed = yaml.safe_load((other / "capture.yaml").read_text())
            changed["claims"][0]["statement"] = "Force every project into a Node"
            (other / "capture.yaml").write_text(yaml.safe_dump(changed))
            result = V.compare(self.root, other, reference_donor=self.reference)
            self.assertEqual(result["status"], "DIVERGED", result)
            self.assertIn(
                ("product.kind", "converged"), result["different_classification_or_meaning"]
            )

    def test_comparator_flags_changed_expression_value(self):
        with tempfile.TemporaryDirectory() as d:
            import shutil

            other = Path(d)
            shutil.copytree(self.root, other, dirs_exist_ok=True)
            dest = other / "semantics/architecture.yaml"
            doc = yaml.safe_load(dest.read_text())
            doc["constraints"][0] = "Forcing classification is mandatory"
            dest.write_text(yaml.safe_dump(doc))
            changed = yaml.safe_load((other / "capture.yaml").read_text())
            changed["artifacts"][0]["sha256"] = sha(dest.read_bytes())
            (other / "capture.yaml").write_text(yaml.safe_dump(changed))
            result = V.compare(self.root, other, reference_donor=self.reference)
            self.assertEqual(result["status"], "DIVERGED", result)
            self.assertIn(
                ("product.kind", "converged"), result["different_classification_or_meaning"]
            )

    def test_multiple_material_decisions_in_one_message_detected_by_blind_review(self):
        review = self.write_review(
            lambda x: x["message_findings"][3]["semantic_keys"].append(
                "unaccounted.second-decision"
            )
        )
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertIn("OMISSION_REVIEW_GAP", [x["code"] for x in result["errors"]])

    def test_repeated_semantic_key_observations_are_counted(self):
        review = self.write_review(
            lambda x: x["message_findings"][2]["semantic_keys"].append("product.kind")
        )
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertIn("OMISSION_REVIEW_GAP", [x["code"] for x in result["errors"]])

    def test_blind_review_different_original_source_detected(self):
        review = self.write_review(lambda x: x.update({"source_sha256": "0" * 64}))
        result = V.audit(self.root, reference_donor=self.reference, omission_review=review)
        self.assertIn("OMISSION_REVIEW_DIGEST", [x["code"] for x in result["errors"]])

    def test_unverified_external_proof_declaration_gets_warning(self):
        self.cap["independent_reconstruction"] = {
            "status": "externally_proven",
            "comparison_ref": "claimed-proof",
        }
        self.write_capture()
        result = V.audit(self.root, reference_donor=self.reference)
        self.assertEqual(result["status"], "MECHANICALLY_CHECKED", result)
        self.assertIn("INDEPENDENT_PROOF_UNVERIFIED", [x["code"] for x in result["warnings"]])

    def test_cli_self_declared_full_is_nonzero(self):
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "validate", str(self.root), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 2)
        self.assertEqual(json.loads(done.stdout)["status"], "PROVISIONAL_CHECKED")

    def test_compare_rejects_reference_inside_other_pack(self):
        with tempfile.TemporaryDirectory() as d:
            import shutil

            other = Path(d)
            shutil.copytree(self.root, other, dirs_exist_ok=True)
            result = V.compare(
                self.root, other, reference_donor=other / "sources/conversation.jsonl"
            )
            self.assertEqual(result["status"], "DIVERGED", result)
            self.assertIn("reference donor must be outside BOTH candidate packs", result["errors"])

    def test_duplicate_yaml_key_rejected(self):
        with (self.root / "capture.yaml").open("a") as f:
            f.write("schema: evil\n")
        self.assertEqual(V.audit(self.root)["status"], "INVALID")

    def trace_to(self, name, text, pointer):
        """Point the first claim at one value of an artifact written exactly as given."""
        path = self.root / "semantics" / name
        path.write_text(text, encoding="utf-8")
        self.cap["artifacts"][0].update(path=f"semantics/{name}", sha256=sha(path.read_bytes()))
        self.cap["claims"][0]["expression"] = [{"path": f"semantics/{name}", "pointer": pointer}]
        self.cap["claims"][1]["expression"] = [{"path": f"semantics/{name}", "pointer": "/id"}]
        self.write_capture()
        report = V.audit(self.root, reference_donor=self.reference)
        return [e["code"] for e in report["errors"] if e["code"] != "UNTRACED_OUTPUT"]

    def test_empty_literal_of_a_rule_or_a_test_is_a_value(self):
        # Regression (SX-3): the constant of "must not be empty" could not be traced at all.
        rule = '{"id": "x", "steps": [{"op": "ne", "args": [{"var": "a"}, {"const": %s}]}]}'
        test = (
            '{"id": "x", "schema": "l9.fixture-ir/v1", "fixture_cases": [{"when": {"steps": '
            '[{"id": "s", "request": {"tenant": {"ref": %s}}}]}, "expect": {"assertions": '
            '[{"operand": %s}]}}]}'
        )
        schema = '{"id": "x", "properties": {"note": {"not": {"enum": ["", "none"]}}}}'
        cases = [("a schema", schema, "/properties/note/not/enum/0")]
        for empty in ('""', "null"):
            step = "/fixture_cases/0/when/steps/0/request/tenant/ref"
            cases += [
                ("a rule", rule % empty, "/steps/0/args/1/const"),
                ("a request", test % (empty, 1), step),
                (
                    "an expectation",
                    test % (1, empty),
                    "/fixture_cases/0/expect/assertions/0/operand",
                ),
            ]
        for why, text, pointer in cases:
            for name in ("case.yaml", "case.json"):  # the same text is both
                with self.subTest(why, name=name, text=text):
                    self.assertEqual(self.trace_to(name, text, pointer), [])

    def test_empty_value_anywhere_else_is_still_missing(self):
        case = '"fixture_cases": [{"id": %s, "when": {"request": {}}}]'
        for why, text, pointer in (
            ("a statement", '{"id": "x", "purpose": {"statement": %s}}', "/purpose/statement"),
            ("a rule's operator", '{"id": "x", "steps": [{"op": %s}]}', "/steps/0/op"),
            (
                "a case id",
                '{"id": "x", "schema": "l9.fixture-ir/v1", ' + case + "}",
                "/fixture_cases/0/id",
            ),
            (
                "a request outside a fixture document",
                '{"id": "x", "fixture_cases": [{"request": {"a": %s}}]}',
                "/fixture_cases/0/request/a",
            ),
        ):
            for empty in ('""', "null"):
                with self.subTest(why, empty=empty):
                    found = self.trace_to("case.yaml", text % empty, pointer)
                    self.assertEqual(found, ["EXPRESSION_EMPTY"])

    def test_json_artifact_is_read_as_strictly_as_yaml(self):
        self.assertEqual(self.trace_to("a.json", '{"id": "x", "rule": "y"}', "/rule"), [])
        found = self.trace_to("a.json", '{"id": "x", "rule": "y", "rule": "z"}', "/rule")
        self.assertEqual(found, ["ARTIFACT_READ"])
        self.assertIn("EXPRESSION_POINTER", self.trace_to("a.json", '{"id": "x"}', "/rule"))

    def test_message_with_unicode_line_separators_is_one_line(self):
        for separator in ("\u2028", "\u2029", "\u0085"):
            with self.subTest(hex(ord(separator))):
                rows = [json.loads(line) for line in self.donor.decode().split("\n") if line]
                rows[0]["content"] += f" Pasted{separator}text."
                blob = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()
                self.assertIn(separator.encode(), blob)
                self.assertEqual(V.parse_donor(blob)["m1"]["content"], rows[0]["content"])
        for broken in (blob + b"\n", blob.replace(b"\n", b"\n\n", 1)):
            with self.assertRaisesRegex(ValueError, "empty original donor line"):
                V.parse_donor(broken)

    def test_file_missing_from_artifacts_is_a_warning(self):
        def unlisted():
            report = V.audit(self.root, self.reference)
            self.assertEqual(report["status"], "MECHANICALLY_CHECKED", report)
            return [w["message"] for w in report["warnings"] if w["code"] == "UNLISTED_FILE"]

        self.assertEqual(unlisted(), [])
        (self.root / "README.md").write_text("allowed")
        (self.root / "sources/attachment.txt").write_text("donor material")
        self.assertEqual(unlisted(), [])
        (self.root / "semantics/refund.yaml").write_text("forgotten: true\n")
        self.assertIn("semantics/refund.yaml", unlisted()[0])
        # Regression: twenty names were shown and the rest were dropped without a word.
        for number in range(25):
            (self.root / f"a-{number:02}.py").write_text("x")
        self.assertIn("semantics/refund.yaml", unlisted()[0])
        self.assertIn("26 file(s)", unlisted()[0])
        self.assertIn("6 more", unlisted()[0])


if __name__ == "__main__":
    unittest.main()
