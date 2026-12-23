"""Hostile tests for compiler-input qualification that need no compiler.

They build a small authority repository in a temporary directory, so they run anywhere. What
the selected compiler itself refuses is covered by ``test_native_qualification.py``.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from typing import Any
from unittest import mock

import yaml

TESTS = Path(__file__).resolve().parent
SKILL = TESTS.parent
sys.dont_write_bytecode = True


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = load("l9_expression_specimens", TESTS / "specimens.py")
Q = load("l9_expression_qualification", SKILL / "scripts" / "qualify_compiler_input.py")

LEDGERS = {
    "product_kinds.yaml": {
        "artifact_id": "l9.product-kinds/global@1",
        "kinds": {"node": {"deployment_model": "independent_runtime"}},
    },
    "contracts.yaml": {
        "contracts": [
            {"id": f"l9.contract/{name}@1"}
            for name in (
                "identity-resolution",
                "identity-topology",
                "authority-boundary",
                "product-topology",
            )
        ]
    },
    "architecture_patterns.yaml": {
        "patterns": [
            {"id": f"l9.pattern/{name}@1"}
            for name in (
                "runnable-node",
                "semantic-core-gate-adapter",
                "authority-candidate-admission",
            )
        ]
    },
    "node_archetypes.yaml": {"archetypes": [{"id": "l9.node-archetype/semantic-capability@1"}]},
    "invariants.yaml": {"invariants": [{"id": "L9-UNKNOWN-001"}]},
    "workflow_calculus.yaml": {"artifact_id": "l9.workflow-calculus/global@1"},
}
GIT_ENV = {
    "PATH": os.environ.get("PATH", ""),
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    **{
        f"GIT_{who}_{what}": "t@invalid"
        for who in ("AUTHOR", "COMMITTER")
        for what in ("NAME", "EMAIL")
    },
}
DIGEST = re.compile(r"sha256:[0-9a-f]+")
TOPOLOGY, REPOSITORY = "product-topology.yaml", "repository-spec.yaml"


class Authority:
    """A throwaway authority repository with two revisions that differ in one ledger."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")
        self.first = self.commit(LEDGERS)
        later = {
            **LEDGERS,
            "product_kinds.yaml": {**LEDGERS["product_kinds.yaml"], "note": "moved"},
        }
        self.second = self.commit(later)

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=self.root, env=GIT_ENV, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def commit(self, ledgers: dict[str, Any]) -> str:
        (self.root / "semantics").mkdir(exist_ok=True)
        for name, document in ledgers.items():
            (self.root / "semantics" / name).write_text(yaml.safe_dump(document), encoding="utf-8")
        self.git("add", "-A", ".")
        self.git("commit", "-q", "--no-gpg-sign", "-m", "x")
        return self.git("rev-parse", "HEAD")


class QualificationCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.shared.cleanup)
        cls.authority = Authority(Path(cls.shared.name))

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)

    def specimen(self, kind: str = "node") -> Any:
        made = getattr(S, kind)(self.base, self.authority.first, self.authority.root)
        return made

    def qualify(self, made: Any, **options: Any) -> dict[str, Any]:
        defaults = {
            name: None
            for name in (
                "omission_review",
                "architecture_decision",
                "architecture_review",
                "baseline",
                "target_binding",
                "conformance_root",
                "conformance_revision",
                "compiler_root",
            )
        }
        args = Namespace(
            pack=str(made.pack),
            **{
                **defaults,
                "reference_donor": str(made.donor),
                "authority_root": str(self.authority.root),
                **options,
            },
        )
        return Q.qualify(args)

    def found(self, report: dict[str, Any], code: str) -> dict[str, Any]:
        matches = [f for f in report["findings"] if f["code"] == code]
        self.assertTrue(matches, [f["code"] for f in report["findings"]])
        return matches[0]

    def assert_repair(self, report: dict[str, Any], code: str) -> dict[str, Any]:
        finding = self.found(report, code)
        self.assertEqual(finding["owner"], "expression")
        self.assertEqual(report["outcome"], "REPAIR_REQUIRED")
        return finding


class TestStates(QualificationCase):
    def test_sound_pack_is_still_not_compiler_verified_without_a_compiler(self) -> None:
        report = self.qualify(self.specimen().write())
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")
        verified = {k: v["verified"] for k, v in report["qualification"].items()}
        self.assertEqual(
            verified,
            {
                "donor_fidelity": True,
                "canonical_authority": True,
                "semantic_expression": True,
                "compiler_input_compatibility": False,
                "independent_architectural_review": False,
                "downstream_compilation_and_conformance": False,
            },
        )

    def test_mechanically_checked_capture_never_implies_compiler_compatibility(self) -> None:
        made = self.specimen()
        made.files = {TOPOLOGY: {"schema": "l9.product-topology/v1", "product": {"kind": "node"}}}
        report = self.qualify(made.write())
        donor = report["qualification"]["donor_fidelity"]
        self.assertEqual(donor["capture_status"], "MECHANICALLY_CHECKED")
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["verified"])

    def test_missing_reference_donor_leaves_the_other_states_alone(self) -> None:
        report = self.qualify(self.specimen().write(), reference_donor=None)
        self.assertEqual(self.found(report, "REFERENCE_DONOR_NOT_MATCHED")["owner"], "operator")
        self.assertFalse(report["qualification"]["donor_fidelity"]["verified"])
        self.assertTrue(report["qualification"]["semantic_expression"]["verified"])

    def test_concept_needs_no_product(self) -> None:
        report = self.qualify(self.specimen("concept").write())
        self.assertEqual((report["outcome"], report["findings"]), ("EXPRESSION_ONLY", []))
        self.assertFalse(report["qualification"]["compiler_input_compatibility"]["applicable"])

    def test_intended_software_without_roots_fails(self) -> None:
        made = self.specimen("concept")
        made.capture_extra = {"realization": {"intent": "software"}}
        self.assert_repair(self.qualify(made.write()), "NATIVE_ROOTS_MISSING")

    def test_native_roots_cannot_claim_no_software(self) -> None:
        made = self.specimen()
        made.capture_extra = {"realization": {"intent": "none"}}
        self.assert_repair(self.qualify(made.write()), "INTENT_CONTRADICTED")

    def test_review_is_recorded_only_for_the_exact_pack_and_never_as_proof(self) -> None:
        made = self.specimen().write()
        digest = self.qualify(made)["pack_digest"]
        review = self.base / "review.json"
        for stated, recorded in ((digest, True), ("sha256:other", False)):
            review.write_text(json.dumps({"pack_digest": stated, "reviewer": "someone else"}))
            report = self.qualify(made, architecture_review=str(review))
            state = report["qualification"]["independent_architectural_review"]
            self.assertEqual((state["recorded"], state["verified"]), (recorded, False))

    def test_report_cannot_be_mistaken_for_a_receipt_or_a_capture_report(self) -> None:
        report = self.qualify(self.specimen().write())
        self.assertNotIn("receipt", report["schema"])
        self.assertNotIn("assurance_boundary", report)
        self.assertNotIn("status", report)

    def test_qualifying_writes_nothing_into_the_pack_or_the_skill(self) -> None:
        made = self.specimen().write()
        before = (Q.tree_digest(made.pack), sorted(p for p in SKILL.rglob("*")))
        self.qualify(made)
        self.assertEqual(before, (Q.tree_digest(made.pack), sorted(p for p in SKILL.rglob("*"))))

    def test_report_path_inside_the_pack_is_refused(self) -> None:
        made = self.specimen().write()
        argv = ["x", "qualify", str(made.pack), "--out", str(made.pack / "report.json")]
        printed = io.StringIO()
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(printed):
            self.assertEqual(Q.main(), 3)
        self.assertEqual(json.loads(printed.getvalue())["outcome"], "NOT_RUN")


class TestDecisions(QualificationCase):
    def test_unauthorized_decision(self) -> None:
        for disposition, basis in (("proposed", "assistant_proposal"), ("inference", "inference")):
            with self.subTest(disposition):

                def demote(capture: dict[str, Any], d: str = disposition, b: str = basis) -> None:
                    claim = next(
                        c for c in capture["claims"] if c["semantic_key"].endswith("#deployment")
                    )
                    claim.update(disposition=d, decision_basis=b)

                report = self.qualify(self.specimen().write(demote))
                finding = self.assert_repair(report, "UNAUTHORIZED_DECISION")
                self.assertEqual(finding["pointer"], "/deployment/model")
                self.assertFalse(report["qualification"]["semantic_expression"]["verified"])

    def test_fabricated_defaults(self) -> None:
        cases = {
            "free text is no proof": ("/deployment/model", "sensible default"),
            "a true ledger value at the wrong place": (
                "/consumption/model",
                "canonical: semantics/product_kinds.yaml#/kinds/node/deployment_model",
            ),
            "a citation of nothing": ("/deployment/model", "canonical: semantics/no.yaml#/x"),
            "a boolean is not a coordinate": (
                "/providers/provider_independence_required",
                "coordinate: a setting",
            ),
            "prose is not a coordinate": ("/purpose/statement", "coordinate: a label"),
            "a value is not an unknown": ("/deployment/model", "unknown: open"),
            "a value is not a digest": ("/deployment/model", "derived: digest"),
            "no baseline was given": ("/deployment/model", "baseline: unchanged"),
            "an archetype is chosen, not derived": (
                "/product/archetype_ref",
                "canonical: semantics/node_archetypes.yaml#/archetypes/0/id",
            ),
        }
        for why, (pointer, reason) in cases.items():
            with self.subTest(why):
                made = self.specimen()
                made.untraced[(TOPOLOGY, pointer)] = reason
                finding = self.assert_repair(
                    self.qualify(made.write()), "FABRICATED_OR_UNPROVEN_VALUE"
                )
                self.assertEqual(finding["pointer"], pointer)

    def test_exclusion_that_holds_is_accepted_and_listed_for_review(self) -> None:
        made = self.specimen()
        reason = "canonical: semantics/product_kinds.yaml#/kinds/node/deployment_model"
        made.untraced[(TOPOLOGY, "/deployment/model")] = reason
        report = self.qualify(made.write())
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])
        listed = report["qualification"]["semantic_expression"]["exclusions_for_review"]
        self.assertEqual([e["pointer"] for e in listed], ["/deployment/model"])

    def test_compiler_input_outside_the_capture_record(self) -> None:
        def forget(capture: dict[str, Any]) -> None:
            path = f"{S.SOURCE}/conformance/invariants.yaml"
            capture["artifacts"] = [a for a in capture["artifacts"] if a["path"] != path]
            for claim in capture["claims"]:
                claim["expression"] = [e for e in claim["expression"] if e["path"] != path]

        self.assert_repair(self.qualify(self.specimen().write(forget)), "UNCAPTURED_COMPILER_INPUT")


class TestRequirementsAndUnknowns(QualificationCase):
    def lost(self) -> Any:
        made = self.specimen()
        made.files["notes.yaml"] = {
            "schema": "disposable.notes/v1",
            "rule": "Refuse over 100 entries.",
        }
        return made

    def test_requirement_left_where_the_compiler_never_looks(self) -> None:
        finding = self.assert_repair(
            self.qualify(self.lost().write()), "REQUIREMENT_NOT_COMPILER_VISIBLE"
        )
        self.assertIn("notes.yaml#rule", finding["detail"])

    def test_declared_non_executable_claim_needs_a_reason(self) -> None:
        for reason, codes in (("background only", []), (" ", ["REQUIREMENT_NOT_COMPILER_VISIBLE"])):
            with self.subTest(reason=reason):

                def exempt(capture: dict[str, Any], why: str = reason) -> None:
                    claim = next(
                        c for c in capture["claims"] if c["semantic_key"] == "notes.yaml#rule"
                    )
                    capture["realization"] = {
                        "non_executable_claims": [{"claim_id": claim["id"], "reason": why}]
                    }

                report = self.qualify(self.lost().write(exempt))
                self.assertEqual(
                    [f["code"] for f in report["findings"] if f["owner"] == "expression"], codes
                )

    def test_blocking_unknown_missing_from_the_roots(self) -> None:
        made = self.specimen()
        made.unknowns = [
            {
                "id": "U-RETENTION",
                "question": "How long?",
                "owner": "founder",
                "blocking": True,
                "resolution_needed": "a decision",
            }
        ]
        self.assert_repair(self.qualify(made.write()), "UNKNOWN_ERASED")

    def test_unknown_value_with_an_emptied_unknown_list(self) -> None:
        made = self.specimen().edit(
            TOPOLOGY,
            lambda d: d["identity"]["dimensions"]["release"].update(identity_ref="Unknown"),
        )
        finding = self.assert_repair(self.qualify(made.write()), "UNKNOWN_ERASED")
        self.assertEqual(finding["pointer"], "/identity/dimensions/release/identity_ref")

    def test_placeholder_is_not_a_value(self) -> None:
        made = self.specimen().edit(TOPOLOGY, lambda d: d["purpose"].update(statement="TBD"))
        self.assert_repair(self.qualify(made.write()), "PLACEHOLDER_VALUE")

    def test_material_unknown_blocks_on_its_owner_and_asks_for_no_repair(self) -> None:
        made = self.specimen()
        made.unknowns = [
            {
                "id": "U-RETENTION",
                "question": "How long?",
                "owner": "founder",
                "blocking": True,
                "resolution_needed": "a decision",
            }
        ]
        entry = {"id": "U-RETENTION", "subject": "retention", "blocks": ["implementation_build"]}
        made.edit(TOPOLOGY, lambda d: d["unknowns"]["material"].append(entry))
        report = self.qualify(made.write())
        self.assertEqual(self.found(report, "MATERIAL_UNKNOWN")["owner"], "architecture")
        self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")


class TestReferencesAndBehavior(QualificationCase):
    def test_unresolved_references(self) -> None:
        def required(document: dict[str, Any], ref: str) -> None:
            document["contracts"]["consumed"].append(ref)

        cases = {
            "unregistered global contract": lambda d: required(d, "l9.contract/invented@1"),
            "undeclared product contract": lambda d: required(d, "urn:disposable:tally:Ghost:1.0"),
            "unregistered pattern": lambda d: d["architecture"]["required_pattern_refs"].append(
                "l9.pattern/invented@1"
            ),
            "unregistered law": lambda d: d["requirements"]["invariant_refs"].append(
                "L9-GHOST-001"
            ),
            "undeclared result contract": lambda d: d["interfaces"]["actions"][0].update(
                result_contract_ref="urn:disposable:tally:Ghost:1.0"
            ),
        }
        for why, change in cases.items():
            with self.subTest(why):
                report = self.qualify(self.specimen().edit(TOPOLOGY, change).write())
                self.assert_repair(report, "UNRESOLVED_REFERENCE")

    def test_namespace_nobody_registers_is_reported_not_failed(self) -> None:
        made = self.specimen().edit(
            TOPOLOGY,
            lambda d: d["capabilities"]["requires"].append(
                {"capability_ref": "l9.capability/memory@1"}
            ),
        )
        report = self.qualify(made.write())
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])
        native = report["qualification"]["compiler_input_compatibility"]
        listed = native["references_no_ledger_registers"]
        self.assertEqual([e["ref"] for e in listed], ["l9.capability/memory@1"])

    def test_prose_masquerading_as_a_contract(self) -> None:
        made = self.specimen()
        name = "contracts/TallyResult.yaml"
        made.files[name] = {
            "schema": made.files[name]["schema"],
            "id": made.files[name]["id"],
            "description": "The service returns a sensible total and handles errors gracefully.",
        }
        self.assert_repair(self.qualify(made.write()), "PROSE_ONLY_CONTRACT")

    def test_operation_without_an_acceptance_case(self) -> None:
        extra = {
            "id": "tally.reset",
            "capability_ref": "disposable.tally-node.capability/tally",
            "contract_ref": "urn:disposable:tally:TallyRequest:1.0",
            "effect_class": "pure",
        }
        made = self.specimen().edit(TOPOLOGY, lambda d: d["interfaces"]["actions"].append(extra))
        finding = self.assert_repair(
            self.qualify(made.write()), "OPERATION_WITHOUT_ACCEPTANCE_CASE"
        )
        self.assertIn("tally.reset", finding["detail"])

    def test_roots_that_name_different_products(self) -> None:
        made = self.specimen().edit(
            REPOSITORY, lambda d: d["product_binding"].update(product_ref="disposable.other")
        )
        self.assert_repair(self.qualify(made.write()), "IDENTITY_MISMATCH")


class TestAuthority(QualificationCase):
    def judge(self, made: Any, pinned: str) -> list[str]:
        """State 2 alone, for a compiler that implements ``pinned``."""
        result = Q.Qualification()
        args = Namespace(authority_root=str(self.authority.root))
        pack = Q.fidelity.open_pack(made.pack)
        Q.judge_authority(result, pack, args, {"authority_revision": pinned})
        return [f"{f.code}:{f.owner}" for f in result.findings]

    def test_stale_binding_is_judged_by_the_bytes_that_moved(self) -> None:
        made = self.specimen().write()
        self.assertEqual(self.judge(made, self.authority.first), [])
        self.assertEqual(
            self.judge(made, self.authority.second), ["STALE_AUTHORITY_BINDING:expression"]
        )

        def cite_unmoved(capture: dict[str, Any]) -> None:
            raw = yaml.safe_dump(LEDGERS["contracts.yaml"]).encode()
            digest = hashlib.sha256(raw).hexdigest()
            capture["canonical"]["sources"] = [
                {"ref": "semantics/contracts.yaml", "digest": digest}
            ]

        self.assertEqual(self.judge(self.specimen().write(cite_unmoved), self.authority.second), [])

    def test_coordinates_that_are_not_real(self) -> None:
        cases = {
            "AUTHORITY_REVISION_UNAVAILABLE:expression": {"revision": "f" * 40},
            "AUTHORITY_SOURCE_UNKNOWN:expression": {"sources": [{"ref": "semantics/made_up.yaml"}]},
            "AUTHORITY_SOURCE_MISMATCH:expression": {
                "sources": [{"ref": "l9.product-kinds/global@1", "digest": "0" * 64}]
            },
            "AUTHORITY_UNRESOLVED:expression": {"resolution": "partial"},
        }
        for expected, change in cases.items():
            with self.subTest(expected):
                made = self.specimen().write(lambda c, x=change: c["canonical"].update(x))
                self.assertIn(expected, self.judge(made, self.authority.first))

    def test_compiler_revision_missing_from_the_checkout_is_the_operators(self) -> None:
        self.assertEqual(
            self.judge(self.specimen().write(), "e" * 40),
            ["AUTHORITY_REVISION_UNAVAILABLE:operator"],
        )


class TestExistingProduct(QualificationCase):
    def changed(self) -> tuple[Any, Path]:
        return S.change(self.base, self.authority.first, self.authority.root)

    def test_accepted_addition_passes(self) -> None:
        made, baseline = self.changed()
        report = self.qualify(made.write(), baseline=str(baseline))
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])

    def test_lost_requirement(self) -> None:
        made, baseline = self.changed()
        made.edit(TOPOLOGY, lambda d: d["requirements"]["hard_constraints"].pop(0))
        finding = self.assert_repair(
            self.qualify(made.write(), baseline=str(baseline)), "BASELINE_MEANING_LOST"
        )
        self.assertEqual(finding["pointer"], "/requirements/hard_constraints/0")

    def test_accepted_removal_must_name_its_claim(self) -> None:
        for accepted in (True, False):
            with self.subTest(accepted=accepted):
                made, baseline = S.change(
                    self.base / str(accepted), self.authority.first, self.authority.root
                )
                made.edit(TOPOLOGY, lambda d: d["requirements"]["hard_constraints"].pop(0))

                def account(capture: dict[str, Any], real: bool = accepted) -> None:
                    claim = next(
                        c for c in capture["claims"] if c["semantic_key"].endswith("#requirements")
                    )
                    capture["realization"] = {
                        "baseline_changes": [
                            {
                                "artifact": TOPOLOGY,
                                "pointer": "/requirements/hard_constraints/0",
                                "claim_id": claim["id"] if real else "C-INVENTED",
                            }
                        ]
                    }

                report = self.qualify(made.write(account), baseline=str(baseline))
                lost = any(f["code"] == "BASELINE_MEANING_LOST" for f in report["findings"])
                self.assertEqual(lost, not accepted)

    def test_changed_content_needs_a_new_revision(self) -> None:
        made, baseline = self.changed()
        old = "disposable.tally-node/product-topology@1"
        made.edit(TOPOLOGY, lambda d: d["provenance"].update(current_revision=old))
        report = self.qualify(made.write(), baseline=str(baseline))
        self.assert_repair(report, "REVISION_NOT_ADVANCED")


class TestArchitectureDecision(QualificationCase):
    def decide(self, made: Any, document: dict[str, Any], **options: Any) -> dict[str, Any]:
        path = self.base / "decision.json"
        path.write_text(json.dumps(document))
        return self.qualify(made, architecture_decision=str(path), **options)

    def decision(self, **architecture: Any) -> dict[str, Any]:
        ref, digest = "fixture:ref", "sha256:" + "0" * 64
        return {
            "schema": "l9.gar.product-architecture-decision/v3",
            "status": "ACCEPTED",
            "idea_execute": {
                "envelope_digest": digest,
                "graph_digest": digest,
                "graph_unit_ids": ["g"],
                "lifecycle_run_id": "run",
                "authority_refs": [ref],
            },
            "reasoning": {
                "first_order_decision_ref": ref,
                "solution_surface_census_ref": ref,
                "intervention_class": "BUILD_NEW",
                "second_order_before_ref": ref,
                "signal_prediction_propagation_ref": ref,
                "predicted_leverage_ref": ref,
            },
            "architecture": {
                "topology": "NEW_PRODUCT_REPOSITORY",
                "selected": "tally",
                "rejected_alternatives": [],
                "intervention_class": "BUILD_NEW",
                "owner_dispositions": [],
                "constraints": [],
                "material_unknowns": [],
                **architecture,
            },
            "plan_obligations": [],
            "validation_obligations": [],
            "currentness": {"input_digests": [digest, "sha256:" + "1" * 64]},
        }

    def test_accepted_decision_is_consumed_and_its_owner_validates_it(self) -> None:
        report = self.decide(self.specimen().write(), self.decision())
        record = report["architecture_decision"]
        self.assertTrue(record["accepted"])
        if (SKILL.parent / "l9-global-architect").is_dir():
            self.assertEqual(record["owner_validation"], "passed", report["findings"])
        self.assertEqual([f["code"] for f in report["findings"]], ["COMPILER_NOT_SUPPLIED"])

    def test_constraint_gar_set_but_the_capture_lost(self) -> None:
        document = self.decision(constraints=["Totals never leave the tenant."])
        self.assert_repair(
            self.decide(self.specimen().write(), document), "ARCHITECTURE_CONSTRAINT_LOST"
        )

    def test_unaccepted_or_foreign_documents_give_no_authority(self) -> None:
        receipt = {"schema": "l9.gar.receipt/v2", "payload": {"convergence": {"status": "BLOCKED"}}}
        cases = {
            "ARCHITECTURE_NOT_ACCEPTED": receipt,
            "ARCHITECTURE_DECISION_UNRECOGNIZED": {
                "schema": "l9.gar.made-up/v1",
                "status": "ACCEPTED",
            },
        }
        for code, document in cases.items():
            with self.subTest(code):
                report = self.decide(self.specimen().write(), document)
                self.assertEqual(self.found(report, code)["owner"], "architecture")
                self.assertEqual(report["outcome"], "BLOCKED_ON_OWNER")

    def test_change_to_an_existing_system_needs_its_baseline(self) -> None:
        document = self.decision(topology="EXISTING_SYSTEM_CAMPAIGN")
        report = self.decide(self.specimen().write(), document)
        self.assertEqual(self.found(report, "BASELINE_NOT_SUPPLIED")["owner"], "operator")


class TestNativeAttribution(QualificationCase):
    """Who owns a native refusal. The rows have the shape the bridge emits."""

    def attribute(self, *rows: dict[str, Any], kind: str = "node") -> tuple[list[str], list[str]]:
        result = Q.Qualification()
        pack = Q.fidelity.open_pack(self.specimen(kind).write().pack)
        ran = {row["check"] for row in rows}
        rest = [r for r in self.COMPLETE if r["check"] not in ran]
        Q.Attribution(result, pack, [*rows, *rest]).run()
        return [f"{f.code}:{f.owner}" for f in result.findings], [
            str(p["obligation"]) for p in result.pending
        ]

    COMPLETE = (
        {"check": "workflow_lowering", "status": "passed"},
        {"check": "product_build", "status": "passed", "failed_gates": []},
        {
            "check": "conformance_closure",
            "status": "passed",
            "requirements": {"conformance": {"required": True}},
        },
    )

    def test_checks_that_stop_early_without_a_refusal_do_not_pass(self) -> None:
        for missing in self.COMPLETE:
            with self.subTest(missing["check"]):
                result = Q.Qualification()
                pack = Q.fidelity.open_pack(self.specimen().write().pack)
                rows = [r for r in self.COMPLETE if r is not missing]
                Q.Attribution(result, pack, rows).run()
                self.assertEqual([f.code for f in result.findings], ["NATIVE_CHECKS_INCOMPLETE"])

    def closure(self, *refusals: tuple[str, str]) -> dict[str, Any]:
        listed = [{"stage": "s", "code": c, "field": f, "detail": "d"} for c, f in refusals]
        return {
            "check": "conformance_closure",
            "status": "refused",
            "code": "x",
            "diagnostics": {"refusals": listed},
        }

    def test_code_that_does_not_exist_yet_is_not_a_specification_defect(self) -> None:
        port = "urn:disposable:tally:port:Tally:1.0"
        findings, pending = self.attribute(
            self.closure(("implementation_not_realizable", port), ("driver_module_unresolved", "d"))
        )
        self.assertEqual((findings, len(pending)), ([], 2))

    def test_same_refusal_is_a_defect_once_the_code_exists(self) -> None:
        port = "urn:disposable:tally:port:Tally:1.0"
        made = self.specimen().write()
        source = made.pack / S.SOURCE / "src/disposable_tally/service.py"
        source.parent.mkdir(parents=True)
        source.write_text("class Wrong: ...\n")
        result = Q.Qualification()
        rows = [self.closure(("implementation_not_realizable", port))]
        Q.Attribution(result, Q.fidelity.open_pack(made.pack), rows).run()
        self.assertEqual([f.owner for f in result.findings], ["expression"])

    def test_unknown_refusal_naming_a_codeless_operation_is_still_a_defect(self) -> None:
        # Regression: "tally.sum" is inside "tally.sums_whole_numbers", and a substring match
        # once filed a case with no law under code-not-written-yet, so the pack qualified.
        row = self.closure(("some_fixture_rule", "fixture_ir"))
        row["diagnostics"]["refusals"][0]["detail"] = "case tally.sums_whole_numbers cites no law"
        self.assertEqual(self.attribute(row), (["some_fixture_rule:expression"], []))

    def test_binding_the_compiler_cannot_realize_is_never_the_packs_defect(self) -> None:
        findings, _ = self.attribute(
            self.closure(
                (
                    "implementation_not_realizable",
                    "l9.binding/python-dependency-package@1#composition_root",
                ),
                ("conformance_driver_not_declared", "repository_structure.conformance_driver"),
            ),
            kind="dependency",
        )
        self.assertEqual(set(findings), {"COMPILER_CAPABILITY_GAP:compiler"})

    def test_workflow_the_compiler_cannot_lower_is_unchecked_not_passed(self) -> None:
        row = {"check": "workflow_lowering", "status": "unavailable", "detail": "absent"}
        self.assertEqual(self.attribute(row)[0], ["COMPILER_CAPABILITY_GAP:compiler"])

    def test_workflow_residuals_split_into_defects_and_code(self) -> None:
        kinds = (
            "transition_rule",
            "signal_routing",
            "input_binding",
            "pass_state_binding",
            "pass_body",
            "guard_predicate",
            "outcome_classifier",
        )
        row = {
            "check": "workflow_lowering",
            "status": "passed",
            "residual_obligations": [{"kind": k, "field": "f"} for k in kinds],
        }
        findings, pending = self.attribute(row)
        self.assertEqual(findings, ["WORKFLOW_NOT_EXECUTABLE:expression"] * 4)
        self.assertEqual(pending, ["pass_body", "guard_predicate", "outcome_classifier"])

    def test_gates_this_skill_does_not_know_still_fail_the_pack(self) -> None:
        row = {"check": "product_build", "status": "passed", "failed_gates": ["added_later"]}
        self.assertEqual(self.attribute(row)[0], ["added_later:expression"])

    def test_unrequired_acceptance_and_untyped_crashes_are_findings(self) -> None:
        findings, _ = self.attribute(
            {"check": "conformance_closure", "status": "passed", "requirements": {}},
            {"check": "product_build", "status": "crashed", "code": "TypeError", "detail": "d"},
        )
        self.assertEqual(
            findings, ["ACCEPTANCE_NOT_REQUIRED:expression", "NATIVE_CHECK_CRASHED:expression"]
        )


class TestRebind(QualificationCase):
    def test_rebinds_every_derived_digest_and_names_the_claims_to_review(self) -> None:
        made = self.specimen().write()
        root = made.pack / S.SOURCE
        invariants = root / "conformance/invariants.yaml"
        invariants.write_text(invariants.read_text().replace("is the sum", "equals the sum"))
        self.assertIn("ARTIFACT_DIGEST", [f["code"] for f in self.qualify(made)["findings"]])
        changed = S.fidelity.rebind(made.pack)
        self.assertEqual(
            set(changed["rebound"]),
            {f"{S.SOURCE}/{n}" for n in ("conformance/fixture-cases.yaml", TOPOLOGY, REPOSITORY)}
            | {"capture.yaml"},
        )
        keys = {c["id"]: c["semantic_key"] for c in made.load()["claims"]}
        self.assertIn(
            "conformance/invariants.yaml#invariants", [keys[c] for c in changed["review_claims"]]
        )
        self.assertEqual(
            [f["code"] for f in self.qualify(made)["findings"]], ["COMPILER_NOT_SUPPLIED"]
        )
        self.assertEqual(S.fidelity.rebind(made.pack), {"rebound": {}, "review_claims": []})

    def test_changes_digests_only(self) -> None:
        made = self.specimen().write()
        path = made.pack / S.SOURCE / TOPOLOGY
        # Multi-byte text before a digest would shift the edit if positions counted bytes.
        text = "# kept — naïve comment ✓ 𝛴\n" + path.read_text(encoding="utf-8")
        text = text.replace("sha256:", "sha256:0", 1)
        path.write_text(text, encoding="utf-8")
        S.fidelity.rebind(made.pack)
        after = path.read_text(encoding="utf-8")
        self.assertNotEqual(after, text)
        self.assertEqual(DIGEST.sub("D", after), DIGEST.sub("D", text))

    def test_external_digest_is_evidence_and_is_left_alone(self) -> None:
        outside = {"ref": "urn:elsewhere:thing:1.0", "digest": "sha256:" + "a" * 64}
        made = self.specimen().edit(TOPOLOGY, lambda d: d["provenance"].update(evidence=outside))
        made.untraced[(TOPOLOGY, "/provenance/evidence/digest")] = "derived: digest"
        report = self.qualify(made.write())
        self.assertIn(outside["digest"], (made.pack / S.SOURCE / TOPOLOGY).read_text())
        self.assert_repair(report, "FABRICATED_OR_UNPROVEN_VALUE")


if __name__ == "__main__":
    unittest.main()
